import uuid
from datetime import timedelta
from decimal import Decimal
from math import isfinite
from urllib.parse import parse_qsl

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from simple_history.models import HistoricalRecords

from apps.catalog.models import Capability, MissionArea, PlatformDomain, Region, StrategicCategory

from .geography import BY_CODE, internal_preview
from .scoping import apply_public_scope
from .testing import (
    ACCESS_CHOICES,
    ACTIVITY_CHOICES,
    LAUNCH_CHOICES,
)

SPECIALIZED_HIGHER_ED_EXCLUSIONS = frozenset(
    {
        "Appalachian College of Pharmacy",
        "Ascent College",
        "Bon Secours Memorial College of Nursing",
        "Bon Secours St Mary's Hospital School of Medical Imaging",
        "Centra College",
        "Divine Mercy University",
        "Edward Via College of Osteopathic Medicine",
        "Riverside College of Health Careers",
        "Sentara College of Health Sciences",
        "Southside College of Health Sciences",
        "Union Presbyterian Seminary",
        "Virginia Beach Theological Seminary",
        "Virginia University of Integrative Medicine",
    }
)


class PublicAssetManager(models.Manager):
    def get_queryset(self):
        visibility = models.Q(visibility=Asset.Visibility.PUBLIC)
        if internal_preview.get():
            visibility |= models.Q(
                visibility=Asset.Visibility.INTERNAL,
                benchmark_starter=True,
            )
        queryset = (
            super()
            .get_queryset()
            .filter(visibility, status__in=Asset.public_status_values())
            .exclude(
                record_type=Asset.RecordType.UNIVERSITY,
                name__in=SPECIALIZED_HIGHER_ED_EXCLUSIONS,
            )
        )
        return apply_public_scope(queryset)


class Asset(models.Model):
    class VipcPortfolioSector(models.TextChoices):
        AUTONOMOUS_SYSTEMS = "autonomous-systems", "Autonomous Systems"
        AEROSPACE = "aerospace", "Aerospace"

    class RecordType(models.TextChoices):
        UNIVERSITY = "university", "University"
        ORGANIZATION = "organization", "Organization"
        COMPANY = "company", "Company"
        FACILITY = "facility", "Facility"
        PROGRAM = "program", "Program"
        INFRASTRUCTURE = "infrastructure", "Infrastructure"
        OPERATING_ENVIRONMENT = "operating-environment", "Operating environment"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        NEEDS_REVIEW = "needs-review", "Needs source review"
        SOURCE_BACKED = "source-backed", "Source-backed listing"
        VERIFIED = "verified", "Verified"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        PARTNER = "partner", "Partner only"
        INTERNAL = "internal", "Internal"

    class LocationPrecision(models.TextChoices):
        EXACT = "exact", "Exact"
        SITE = "site", "Site or campus"
        APPROXIMATE = "approximate", "Approximate"
        LOCALITY = "locality", "Locality only"
        REGIONAL = "regional", "Regional; no single site"
        HIDDEN = "hidden", "Hidden"

    class ReviewPriority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class LocationRole(models.TextChoices):
        HEADQUARTERS = "headquarters", "Headquarters"
        MANUFACTURING = "manufacturing", "Manufacturing site"
        RESEARCH = "research", "Research facility"
        TEST_SITE = "test-site", "Test site"
        AIRPORT = "airport", "Airport reference point"
        CAMPUS = "campus", "Campus"
        OFFICE = "office", "Office / coordination"
        INSTALLATION = "installation", "General installation area"
        SERVICE_AREA = "service-area", "Service area / multiple sites"

    class LocationMethod(models.TextChoices):
        PUBLISHED = "published", "Published reference coordinates"
        GEOCODED = "geocoded", "Address geocoding"
        LOCALITY = "locality", "Locality reference only"
        UNMAPPED = "unmapped", "No single point"

    class ActivityStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        PILOT = "pilot", "Pilot or demonstration"
        DEVELOPING = "developing", "In development"
        PLANNED = "planned", "Planned"
        HISTORICAL = "historical", "Historical"

    class DevelopmentStatus(models.TextChoices):
        OPERATIONAL = "operational", "Operational"
        DEVELOPMENT_READY = "development-ready", "Development ready"
        IN_DEVELOPMENT = "in-development", "In development"
        PLANNED = "planned", "Planned"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=220)
    display_name = models.CharField(
        "Public display name", max_length=220, blank=True,
        help_text="Optional readable name; leaves the catalog identity and existing URL unchanged.",
    )
    search_aliases = models.TextField(
        "Search aliases", blank=True,
        help_text="Public acronyms, former names, or identifiers, one per line.",
    )
    slug = models.SlugField(max_length=240, unique=True, blank=True)
    record_type = models.CharField(max_length=30, choices=RecordType.choices)
    short_description = models.CharField(max_length=320)
    overview = models.TextField(blank=True)
    unmanned_systems_relevance = models.TextField()
    website_url = models.URLField(blank=True)
    vipc_portfolio_sector = models.CharField(
        "VIPC portfolio sector", max_length=24, choices=VipcPortfolioSector.choices, blank=True,
        help_text=(
            "VIPC portfolio listing, including grant recipients; not an editorial verification."
        ),
    )
    contact_text = models.CharField(max_length=240, blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_url = models.URLField(blank=True)

    activity_status = models.CharField(
        max_length=20, choices=ActivityStatus.choices, blank=True
    )
    current_activity = models.TextField(blank=True)
    partnership_opportunities = models.TextField(blank=True)
    activity_source_url = models.URLField(blank=True)
    activity_last_verified_at = models.DateField(null=True, blank=True)

    owner_operator = models.CharField(max_length=240, blank=True)
    available_acreage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    development_status = models.CharField(
        max_length=24, choices=DevelopmentStatus.choices, blank=True
    )
    development_notes = models.TextField(blank=True)
    infrastructure_access = models.TextField(blank=True)
    development_source_url = models.URLField(blank=True)
    development_last_verified_at = models.DateField(null=True, blank=True)

    test_aircraft = models.TextField("Published aircraft / testing scope", blank=True)
    test_dimensions = models.TextField(
        "Published site and launch / recovery dimensions", blank=True
    )
    test_runway_length_ft = models.PositiveIntegerField(
        "Published runway length (ft)", null=True, blank=True,
        validators=[MinValueValidator(1)],
    )
    test_access = models.TextField("Test-site access and operating constraints", blank=True)
    test_source_url = models.URLField("Test-site specification source", max_length=1000, blank=True)
    test_last_verified_at = models.DateField(
        "Test-site source review date", null=True, blank=True
    )
    test_max_weight_lb = models.DecimalField(
        "Published maximum aircraft weight (lb)", max_digits=10, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(Decimal("0.01"))],
    )
    test_max_span_ft = models.DecimalField(
        "Published maximum aircraft span / width (ft)", max_digits=8, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(Decimal("0.01"))],
    )
    test_max_weight_exclusive = models.BooleanField(
        "Weight limit is strictly less than the stated value", default=False,
    )
    test_launch_methods = models.JSONField(default=list, blank=True)
    test_activities = models.JSONField(default=list, blank=True)
    test_access_types = models.JSONField(default=list, blank=True)
    test_suitability_source_url = models.URLField(
        "Structured criteria source", max_length=1000, blank=True,
    )
    test_suitability_reviewed_at = models.DateField(
        "Structured criteria source checked", null=True, blank=True,
    )

    address_line = models.CharField(max_length=240, blank=True)
    city = models.CharField(max_length=120, blank=True)
    state = models.CharField(max_length=2, default="VA")
    benchmark_starter = models.BooleanField(default=False, editable=False)
    postal_code = models.CharField(max_length=12, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    location_precision = models.CharField(
        max_length=20, choices=LocationPrecision.choices, default=LocationPrecision.APPROXIMATE
    )
    location_role = models.CharField(max_length=24, choices=LocationRole.choices, blank=True)
    location_method = models.CharField(max_length=24, choices=LocationMethod.choices, blank=True)
    location_notes = models.TextField("What the mapped location represents", blank=True)
    location_source_url = models.URLField("Location evidence", max_length=1000, blank=True)
    location_last_verified_at = models.DateField(
        "Location evidence reviewed", null=True, blank=True
    )
    region = models.ForeignKey(
        Region, on_delete=models.SET_NULL, null=True, blank=True, related_name="assets"
    )

    strategic_categories = models.ManyToManyField(
        StrategicCategory, blank=True, related_name="assets"
    )
    platform_domains = models.ManyToManyField(PlatformDomain, blank=True, related_name="assets")
    capabilities = models.ManyToManyField(Capability, blank=True, related_name="assets")
    missions = models.ManyToManyField(MissionArea, blank=True, related_name="assets")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    visibility = models.CharField(
        max_length=12, choices=Visibility.choices, default=Visibility.INTERNAL
    )
    last_verified_at = models.DateField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_assets",
    )
    review_assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_asset_reviews",
    )
    review_due_at = models.DateField(null=True, blank=True)
    review_priority = models.CharField(
        max_length=12,
        choices=ReviewPriority.choices,
        default=ReviewPriority.NORMAL,
    )
    review_notes = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = models.Manager()
    public = PublicAssetManager()
    history = HistoricalRecords(
        m2m_fields=["strategic_categories", "platform_domains", "capabilities", "missions"]
    )

    class Meta:
        ordering = ("name",)
        permissions = [
            ("can_verify_asset", "Can verify asset records"),
            ("can_publish_asset", "Can publish or archive asset records"),
            ("can_export_asset", "Can export asset records"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("name", "city", "state"), name="unique_asset_name_city_state"
            )
        ]
        indexes = [
            models.Index(fields=("status", "visibility")),
            models.Index(fields=("record_type", "region")),
            models.Index(fields=("state", "status", "visibility")),
        ]

    def __str__(self):
        return self.public_name

    @classmethod
    def public_status_values(cls):
        return (cls.Status.SOURCE_BACKED, cls.Status.PUBLISHED)

    def clean(self):
        errors = {}
        self.state = (self.state or "").strip().upper()
        if self.region_id:
            try:
                if self.region.state != self.state:
                    errors["region"] = "Select a region in the asset's state."
            except Region.DoesNotExist:
                pass  # Foreign-key validation reports a missing region.
        if bool(self.latitude is None) != bool(self.longitude is None):
            errors["latitude"] = "Latitude and longitude must be provided together."
        if (
            self.location_precision == self.LocationPrecision.HIDDEN
            and self.visibility == self.Visibility.PUBLIC
        ):
            errors["location_precision"] = "Public records cannot expose a hidden location."
        if self.status == self.Status.PUBLISHED and self.visibility != self.Visibility.PUBLIC:
            errors["visibility"] = "Published records must use public visibility."
        if self.status == self.Status.PUBLISHED and not self.is_editorially_reviewed:
            errors["status"] = "Published records require a completed editorial review."
        activity_claims = (
            self.activity_status,
            self.current_activity,
            self.partnership_opportunities,
        )
        if any(activity_claims):
            if not self.activity_source_url:
                errors["activity_source_url"] = (
                    "Current activity and partnership claims require a public source."
                )
            if not self.activity_last_verified_at:
                errors["activity_last_verified_at"] = (
                    "Current activity and partnership claims require a review date."
                )
        development_claims = (
            self.owner_operator,
            self.available_acreage,
            self.development_status,
            self.development_notes,
            self.infrastructure_access,
        )
        if any(value not in (None, "") for value in development_claims):
            if not self.development_source_url:
                errors["development_source_url"] = (
                    "Development-readiness claims require a public source."
                )
            if not self.development_last_verified_at:
                errors["development_last_verified_at"] = (
                    "Development-readiness claims require a review date."
                )
        structured = (self.test_max_weight_lb, self.test_max_span_ft,
                      self.test_launch_methods, self.test_activities, self.test_access_types)
        for field, choices in (("test_launch_methods", LAUNCH_CHOICES),
                               ("test_activities", ACTIVITY_CHOICES),
                               ("test_access_types", ACCESS_CHOICES)):
            values = getattr(self, field)
            if (not isinstance(values, list) or any(not isinstance(v, str) for v in values)
                    or any(v not in dict(choices) for v in values)
                    or len(values) != len(set(values))):
                errors[field] = "Choose distinct documented values from the available options."
        if any(value is not None and value != [] for value in structured):
            if not self.test_suitability_source_url:
                errors["test_suitability_source_url"] = (
                    "Structured criteria require a public source."
                )
            if not self.test_suitability_reviewed_at:
                errors["test_suitability_reviewed_at"] = "Structured criteria require a check date."
        if (self.test_suitability_reviewed_at
                and self.test_suitability_reviewed_at > timezone.localdate()):
            errors["test_suitability_reviewed_at"] = "The check date cannot be in the future."
        if self.test_max_weight_exclusive and self.test_max_weight_lb is None:
            errors["test_max_weight_lb"] = "An exclusive limit requires a published weight value."
        if any(value not in (None, "") for value in (
            self.test_aircraft, self.test_dimensions, self.test_runway_length_ft, self.test_access,
        )):
            if not self.test_source_url:
                errors["test_source_url"] = "Test-site specifications require a public source."
            if not self.test_last_verified_at:
                errors["test_last_verified_at"] = (
                    "Test-site specifications require a source review date."
                )
        if any((self.location_role, self.location_method, self.location_notes)):
            if not self.location_source_url:
                errors["location_source_url"] = "Location context requires a public source."
            if not self.location_last_verified_at:
                errors["location_last_verified_at"] = "Location context requires a review date."
        if self.location_method == self.LocationMethod.UNMAPPED and (
            self.latitude is not None or self.longitude is not None
        ):
            errors["location_method"] = "An unmapped asset cannot have point coordinates."
        self.display_name = self.display_name.strip()
        self.search_aliases = "\n".join(dict.fromkeys(
            line.strip() for line in self.search_aliases.splitlines() if line.strip()
        ))
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.latitude is not None and not isinstance(self.latitude, Decimal):
            self.latitude = Decimal(str(self.latitude))
        if self.longitude is not None and not isinstance(self.longitude, Decimal):
            self.longitude = Decimal(str(self.longitude))
        if self.available_acreage is not None and not isinstance(
            self.available_acreage, Decimal
        ):
            self.available_acreage = Decimal(str(self.available_acreage))
        if not self.slug:
            base = slugify(self.name)
            slug = base
            suffix = 2
            while Asset.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f"{base}-{suffix}"
                suffix += 1
            self.slug = slug
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        self.full_clean()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:asset-detail", kwargs={"slug": self.slug})

    @property
    def public_name(self):
        return self.display_name or self.name

    @property
    def is_vipc_portfolio(self):
        return self.vipc_portfolio_sector in self.VipcPortfolioSector.values

    @property
    def vipc_portfolio_representative(self):
        # VIPC lists SURA on behalf of the lab, not the lab independently.
        if (
            self.vipc_portfolio_sector == self.VipcPortfolioSector.AUTONOMOUS_SYSTEMS
            and self.state == "VA"
            and self.slug == "thomas-jefferson-national-accelerator-facility-jefferson-lab"
        ):
            return "Southeastern Universities Research Association (SURA)"
        return ""

    @property
    def vipc_portfolio_label(self):
        if self.vipc_portfolio_representative:
            return "VIPC portfolio via SURA"
        return "VIPC portfolio organization" if self.is_vipc_portfolio else ""

    @property
    def has_test_details(self):
        return any(value not in (None, "") for value in (
            self.test_aircraft, self.test_dimensions, self.test_runway_length_ft, self.test_access,
        )) or bool(self.test_suitability_source_url)

    @property
    def is_editorially_reviewed(self):
        return self.reviewed_at is not None and self.last_verified_at is not None

    @property
    def verification_label(self):
        if self.is_editorially_reviewed:
            return "Editorially reviewed"
        return "Source-backed; editorial review pending"

    @property
    def verification_state(self):
        if not self.is_editorially_reviewed:
            return "source-backed"
        stale_after = timezone.localdate() - timedelta(days=settings.STALE_VERIFICATION_DAYS)
        if self.last_verified_at < stale_after:
            return "stale"
        return "reviewed"

    @property
    def verification_state_label(self):
        return {
            "reviewed": "Editorially reviewed",
            "stale": "Review is out of date",
            "source-backed": "Source-backed; review pending",
        }[self.verification_state]

    @property
    def has_public_coordinates(self):
        return (
            self.latitude is not None
            and self.longitude is not None
            and self.location_precision != self.LocationPrecision.HIDDEN
        )

    @property
    def public_location_label(self):
        if not self.has_public_coordinates and self.location_precision not in {
            self.LocationPrecision.REGIONAL, self.LocationPrecision.HIDDEN,
        }:
            return "Not mapped"
        return self.get_location_precision_display()


class Relationship(models.Model):
    class RelationshipType(models.TextChoices):
        OPERATES = "operates", "Operates"
        LOCATED_AT = "located-at", "Located at"
        PARTNERS_WITH = "partners-with", "Partners with"
        FUNDS = "funds", "Funds"
        SUPPORTS = "supports", "Supports"
        PARTICIPATES_IN = "participates-in", "Participates in"
        HOSTS = "hosts", "Hosts"
        MANUFACTURES_FOR = "manufactures-for", "Manufactures for"

    from_asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="outgoing_relationships"
    )
    to_asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="incoming_relationships"
    )
    relationship_type = models.CharField(max_length=24, choices=RelationshipType.choices)
    description = models.CharField(max_length=320, blank=True)
    is_public = models.BooleanField(default=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("relationship_type", "to_asset__name")
        constraints = [
            models.UniqueConstraint(
                fields=("from_asset", "to_asset", "relationship_type"),
                name="unique_asset_relationship",
            )
        ]

    def clean(self):
        if self.from_asset_id == self.to_asset_id:
            raise ValidationError("An asset cannot relate to itself.")

    @property
    def incoming_label(self):
        """Describe the source when this edge is shown on its target's profile."""
        return {
            self.RelationshipType.OPERATES: "Operated by",
            self.RelationshipType.LOCATED_AT: "Location of",
            self.RelationshipType.PARTNERS_WITH: "Partners with",
            self.RelationshipType.FUNDS: "Funded by",
            self.RelationshipType.SUPPORTS: "Supported by",
            self.RelationshipType.PARTICIPATES_IN: "Participants include",
            self.RelationshipType.HOSTS: "Hosted by",
            self.RelationshipType.MANUFACTURES_FOR: "Receives manufacturing from",
        }.get(self.relationship_type, "Related from")

    def __str__(self):
        return f"{self.from_asset} {self.get_relationship_type_display()} {self.to_asset}"


class AssetReviewComment(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="review_comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="asset_review_comments",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Comment on {self.asset}"


class DuplicateCandidate(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Needs review"
        NOT_DUPLICATE = "not-duplicate", "Confirmed distinct"
        MERGED = "merged", "Merged or archived"

    left_asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="duplicate_candidates_left"
    )
    right_asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="duplicate_candidates_right"
    )
    score = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    match_reasons = models.JSONField(default=list)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_duplicate_candidates",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    detected_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("-score", "left_asset__name", "right_asset__name")
        constraints = [
            models.UniqueConstraint(
                fields=("left_asset", "right_asset"),
                name="unique_asset_duplicate_candidate",
            )
        ]

    def clean(self):
        if self.left_asset_id == self.right_asset_id:
            raise ValidationError("A record cannot be a duplicate of itself.")

    def save(self, *args, **kwargs):
        if (
            self.left_asset_id
            and self.right_asset_id
            and str(self.left_asset_id) > str(self.right_asset_id)
        ):
            self.left_asset_id, self.right_asset_id = self.right_asset_id, self.left_asset_id
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.left_asset} / {self.right_asset}"


class UpdateSubmission(models.Model):
    class Kind(models.TextChoices):
        CORRECTION = "correction", "Correct an existing record"
        ADDITION = "addition", "Suggest a new asset"
        GENERAL = "general", "General feedback"

    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_REVIEW = "in-review", "In review"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    asset = models.ForeignKey(
        Asset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="update_submissions",
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    subject = models.CharField(max_length=220)
    state = models.CharField(max_length=2, default="VA")
    details = models.TextField(max_length=5000)
    source_url = models.URLField(blank=True)
    submitter_name = models.CharField(max_length=120)
    submitter_organization = models.CharField(max_length=180, blank=True)
    submitter_email = models.EmailField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.subject


class SavedView(models.Model):
    class ViewType(models.TextChoices):
        MAP = "map", "Map"
        DIRECTORY = "directory", "Directory"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_asset_views"
    )
    name = models.CharField(max_length=120)
    view_type = models.CharField(max_length=12, choices=ViewType.choices)
    query_string = models.CharField(max_length=4000, blank=True)
    state = models.CharField(max_length=2, default="VA")
    is_shared = models.BooleanField(default=False)
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("-updated_at", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("owner", "name", "view_type", "state"), name="unique_saved_view_name"
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.get_view_type_display()})"

    def clean(self):
        allowed = {
            "purpose", "activity", "test_specs", "min_runway", "access", "portfolio",
            "q",
            "record_type",
            "category",
            "domain",
            "capability",
            "mission",
            "region",
            "locality",
            "verification",
            "sort",
            "page",
            "map_lat",
            "map_lon",
            "map_zoom",
            "map_layers",
            "map_layers_v",
            "map_basemap",
            "map_analysis",
        }
        if self.state not in BY_CODE:
            raise ValidationError({"state": "Choose a supported inventory state."})
        pairs = parse_qsl(self.query_string, keep_blank_values=True)
        unexpected = {key for key, _value in pairs} - allowed
        if unexpected:
            raise ValidationError(
                {"query_string": f"Unsupported filter(s): {', '.join(sorted(unexpected))}"}
            )
        params = dict(pairs)
        numeric_map_values = {
            "map_lat": (-90, 90),
            "map_lon": (-180, 180),
            "map_zoom": (0, 20 if params.get("map_basemap") == "light" else 19),
        }
        for key, (minimum, maximum) in numeric_map_values.items():
            if key not in params:
                continue
            try:
                value = float(params[key])
            except ValueError as error:
                raise ValidationError({"query_string": f"Invalid {key} value."}) from error
            if not isfinite(value) or value < minimum or value > maximum:
                raise ValidationError({"query_string": f"Invalid {key} value."})
        if "map_layers" in params:
            allowed_layers = {
                "assets",
                "state",
                "regions",
                "mpz",
                "counties",
                "localities",
                "heliports",
                "controlled-airspace",
                "uas-facility-map",
                "flight-constraints",
                "uas-test-sites",
                "maap-flight-areas",
                "verification",
                "precision",
                "relationships",
            }
            layers = {value for value in params["map_layers"].split(",") if value}
            if layers - allowed_layers:
                raise ValidationError({"query_string": "Unsupported map layer selection."})
        if params.get("map_basemap", "street") not in {"street", "light", "topo", "imagery"}:
            raise ValidationError({"query_string": "Unsupported map basemap selection."})
        if "map_analysis" in params:
            analysis_type, separator, payload = params["map_analysis"].partition("|")
            try:
                if analysis_type == "rectangle" and separator:
                    values = [float(value) for value in payload.split(",")]
                    valid = (
                        len(values) == 4
                        and -90 <= values[0] <= values[2] <= 90
                        and -180 <= values[1] <= values[3] <= 180
                    )
                elif analysis_type == "polygon" and separator:
                    vertices = [
                        [float(value) for value in vertex.split(",")]
                        for vertex in payload.split(";")
                    ]
                    valid = len(vertices) >= 3 and all(
                        len(vertex) == 2
                        and -90 <= vertex[0] <= 90
                        and -180 <= vertex[1] <= 180
                        for vertex in vertices
                    )
                elif analysis_type == "radius" and separator:
                    values = [float(value) for value in payload.split(",")]
                    valid = (
                        len(values) == 3
                        and -90 <= values[0] <= 90
                        and -180 <= values[1] <= 180
                        and 1 <= values[2] <= 100
                    )
                else:
                    valid = False
            except ValueError:
                valid = False
            if not valid:
                raise ValidationError({"query_string": "Invalid saved map analysis."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def destination_url_name(self):
        return "core:map" if self.view_type == self.ViewType.MAP else "core:directory"

    def get_absolute_url(self):
        return reverse("core:open-saved-view", args=[self.share_token], urlconf="config.urls")


from .diagrams import SiteDiagram  # noqa: E402,F401
from .manufacturing import ManufacturingProfile  # noqa: E402,F401
from .operator_review import OperatorReview  # noqa: E402,F401
