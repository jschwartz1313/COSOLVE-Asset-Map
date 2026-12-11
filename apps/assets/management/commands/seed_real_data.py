import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from apps.assets.discovery import IDENTITY_FIELDS, LOCATION_EVIDENCE_FIELDS
from apps.assets.models import Asset, Relationship
from apps.assets.testing import STRUCTURED_TEST_FIELDS
from apps.catalog.models import Capability, MissionArea, PlatformDomain, Region, StrategicCategory
from apps.sources.models import Source

TAXONOMY_FIELDS = {
    "strategic_categories": StrategicCategory,
    "platform_domains": PlatformDomain,
    "capabilities": Capability,
    "missions": MissionArea,
}

LEGACY_CATALOG_NAMES = {
    "Former Dedrone Washington-Area Headquarters": "Dedrone Washington-Area Headquarters",
    "Fort Walker": "Fort A.P. Hill",
    "Fort Lee": "Fort Gregg-Adams",
    "Fort Pickett": "Fort Barfoot",
    "VCU ARVL Robotic Drone System": "VCU UAV Research Laboratory",
    "Amherst County Fire and EMS Drone Program": (
        "Amherst County First Responder UAS Capability"
    ),
    "Ashland Police Department Drone Program": (
        "Town of Ashland First Responder UAS Capability"
    ),
    "Haymarket Police Department Drone Program": (
        "Town of Haymarket First Responder UAS Capability"
    ),
    "Madison County Sheriff's Office UAS Program": (
        "Madison County First Responder UAS Capability"
    ),
    "Occoquan Police Department Public Safety Drone Program": (
        "Town of Occoquan First Responder UAS Capability"
    ),
    "Radford City Police Department Drone Program": (
        "City of Radford First Responder UAS Capability"
    ),
    "Staunton Police Department UAS Program": (
        "City of Staunton First Responder UAS Capability"
    ),
    "Wise County Sheriff's Office Drone Program": (
        "Wise County First Responder UAS Capability"
    ),
    "Wythe County Sheriff's Office Drone Program": (
        "Wythe County First Responder UAS Capability"
    ),
}


class Command(BaseCommand):
    help = "Load the source-backed Virginia real-asset catalog."

    def add_arguments(self, parser):
        parser.add_argument(
            "--replace-demo",
            action="store_true",
            help="Delete the clearly labeled fictional demo fixtures before loading real records.",
        )
        parser.add_argument(
            "--catalog",
            type=Path,
            default=settings.BASE_DIR / "data" / "virginia_real_assets.json",
            help="Path to the generated real-asset catalog JSON.",
        )
        parser.add_argument(
            "--prune",
            action="store_true",
            help="Delete catalog-managed records that are no longer in the current catalog.",
        )
        parser.add_argument(
            "--only-if-empty",
            action="store_true",
            help="Load the catalog only when the database contains no assets.",
        )
        parser.add_argument(
            "--add-missing",
            action="store_true",
            help="Create missing catalog records without changing existing assets or sources.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not getattr(settings, "ALLOW_LOCAL_CATALOG_REBUILD", False) and (
            options["prune"] or options["replace_demo"]
            or not (options["add_missing"] or options["only_if_empty"])
        ):
            raise CommandError("Full catalog rebuild and deletion are disabled outside local "
                               "development. Use --add-missing or an approved correction batch.")
        if options["prune"] and options["catalog"].resolve() != (
            settings.BASE_DIR / "data" / "virginia_real_assets.json"
        ).resolve():
            raise CommandError("A partial catalog cannot be used with --prune.")
        if options["add_missing"] and options["prune"]:
            raise CommandError("--add-missing cannot be combined with --prune.")

        if options["only_if_empty"] and Asset.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    "Skipped catalog initialization because the database already contains assets."
                )
            )
            return

        catalog = json.loads(options["catalog"].read_text())
        records = catalog["records"]
        record_states = {record["name"]: record.get("state", "VA") for record in records}

        deleted = 0
        if options["replace_demo"]:
            deleted, _details = Asset.objects.filter(
                Q(name__startswith="Demo ")
                | Q(internal_notes__icontains="fictional development fixture")
            ).delete()

        created = 0
        updated = 0
        skipped = 0
        held_identities = set()
        catalog_names = {record["name"] for record in records}
        for record in records:
            state = record.get("state", "VA")
            asset = Asset.objects.filter(name=record["name"], state=state).first()
            legacy_name = LEGACY_CATALOG_NAMES.get(record["name"])
            if asset is None and legacy_name:
                asset = Asset.objects.filter(
                    name=legacy_name,
                    state=state,
                    internal_notes__startswith="Catalog provenance:",
                ).first()
                if asset is not None:
                    asset.name = record["name"]
                    asset.save(update_fields=["name", "slug", "updated_at"])
            if options["add_missing"] and asset is not None:
                if record.get("identity_guard_terms"):
                    held_identities.add(record["name"])
                skipped += 1
                continue
            if options["add_missing"] and asset is None and record.get("identity_guard_terms"):
                matches = Q()
                for term in record["identity_guard_terms"]:
                    matches |= (
                        Q(name__icontains=term) | Q(display_name__icontains=term)
                        | Q(search_aliases__icontains=term)
                    )
                if (
                    Asset.objects.filter(matches, state=state).exists()
                    or Asset.history.filter(matches, state=state).exists()
                ):
                    held_identities.add(record["name"])
                    skipped += 1
                    self.stdout.write(
                        f"Preserved possible existing or retired identity for {record['name']}."
                    )
                    continue

            region, _ = Region.objects.get_or_create(
                name=record["region"], defaults={"region_type": "Virginia ecosystem region"}
            )
            was_created = asset is None
            if was_created:
                asset = Asset(
                    name=record["name"],
                    record_type=record["record_type"],
                    status=Asset.Status.SOURCE_BACKED,
                    visibility=Asset.Visibility.PUBLIC,
                )
            for field in (
                "record_type",
                "vipc_portfolio_sector",
                "short_description",
                "overview",
                "unmanned_systems_relevance",
                "activity_status",
                "current_activity",
                "partnership_opportunities",
                "activity_source_url",
                "owner_operator",
                "development_status",
                "development_notes",
                "infrastructure_access",
                "development_source_url",
                "address_line",
                "city",
                "postal_code",
                "latitude",
                "longitude",
                "location_precision",
            ):
                setattr(asset, field, record.get(field, ""))
            asset.activity_last_verified_at = (
                date.fromisoformat(record["activity_last_verified_at"])
                if record.get("activity_last_verified_at")
                else None
            )
            asset.available_acreage = record.get("available_acreage")
            for field in ("test_aircraft", "test_dimensions", "test_access", "test_source_url"):
                setattr(asset, field, record.get(field, ""))
            asset.test_runway_length_ft = record.get("test_runway_length_ft")
            asset.test_last_verified_at = (
                date.fromisoformat(record["test_last_verified_at"])
                if record.get("test_last_verified_at") else None
            )
            for name in STRUCTURED_TEST_FIELDS:
                field = asset._meta.get_field(name)
                setattr(asset, name, field.to_python(record.get(name, field.get_default())))
            asset.development_last_verified_at = (
                date.fromisoformat(record["development_last_verified_at"])
                if record.get("development_last_verified_at")
                else None
            )
            for field in (*IDENTITY_FIELDS, *LOCATION_EVIDENCE_FIELDS):
                model_field = asset._meta.get_field(field)
                value = record.get(field, None if model_field.null else "")
                setattr(asset, field, model_field.to_python(value))
            asset.website_url = record.get("website_url", "")
            asset.contact_text = record.get("contact_text", "")
            asset.contact_phone = record.get("contact_phone", "")
            asset.contact_email = record.get("contact_email", "")
            asset.contact_url = record.get("contact_url", "")
            asset.state = record.get("state", "VA")
            asset.region = region
            asset.internal_notes = f"Catalog provenance: {record['provenance']}."
            asset.save()
            for field, model in TAXONOMY_FIELDS.items():
                values = [model.objects.get_or_create(name=name)[0] for name in record[field]]
                getattr(asset, field).set(values)

            source_urls = {source_data["url"] for source_data in record["sources"]}
            for source_data in record["sources"]:
                source = asset.sources.filter(url=source_data["url"]).first()
                source_created = source is None
                url_changed = False
                if source is None:
                    source = (
                        asset.sources.filter(
                            title=source_data["title"],
                            notes__startswith="Catalog provenance:",
                        )
                        .exclude(url__in=source_urls)
                        .first()
                    )
                    if source is not None:
                        source.url = source_data["url"]
                        source_created = False
                        url_changed = True
                if source is None:
                    source = Source(
                        asset=asset,
                        url=source_data["url"],
                        title=source_data["title"],
                        notes=f"Catalog provenance: {record['provenance']}",
                        is_public=True,
                    )
                source.title = source_data["title"]
                source.notes = f"Catalog provenance: {record['provenance']}"
                source.is_public = True
                if source_created or url_changed:
                    source.verification_status = "unreviewed"
                    source.last_verified_at = None
                    source.last_checked_at = None
                    source.http_status = None
                    source.check_error = ""
                source.save()
            asset.sources.filter(notes__startswith="Catalog provenance:").exclude(
                url__in=source_urls
            ).delete()
            created += int(was_created)
            updated += int(not was_created)

        relationships_created = 0
        for relationship_data in catalog.get("relationships", []):
            if {relationship_data["from"], relationship_data["to"]} & held_identities:
                continue
            from_asset = Asset.objects.get(
                name=relationship_data["from"],
                state=record_states.get(relationship_data["from"], "VA"),
            )
            to_asset = Asset.objects.get(
                name=relationship_data["to"],
                state=record_states.get(relationship_data["to"], "VA"),
            )
            if options["add_missing"]:
                identity = {
                    "from_asset_id": from_asset.pk,
                    "to_asset_id": to_asset.pk,
                    "relationship_type": relationship_data["type"],
                }
                if (
                    not Relationship.objects.filter(**identity).exists()
                    and Relationship.history.filter(**identity).exists()
                ):
                    self.stdout.write(
                        f"Preserved retired relationship: {from_asset.name} "
                        f"{relationship_data['type']} {to_asset.name}."
                    )
                    continue
            relationship_writer = (
                Relationship.objects.get_or_create if options["add_missing"]
                else Relationship.objects.update_or_create
            )
            _relationship, was_created = relationship_writer(
                from_asset=from_asset,
                to_asset=to_asset,
                relationship_type=relationship_data["type"],
                defaults={"is_public": True},
            )
            relationships_created += int(was_created)

        pruned = 0
        if options["prune"]:
            stale_ids = [
                asset.pk
                for asset in Asset.objects.filter(
                    state__in=set(record_states.values()),
                    internal_notes__startswith="Catalog provenance:",
                )
                if asset.name not in catalog_names
            ]
            if stale_ids:
                pruned, _details = Asset.objects.filter(pk__in=stale_ids).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(records)} real assets ({created} created, {updated} updated, "
                f"{skipped} preserved); "
                f"created {relationships_created} relationships; removed {deleted} demo-related "
                f"and {pruned} stale catalog database objects."
            )
        )
