import csv
import json
import sys
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, InterfaceError, OperationalError, connection, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.api.query import filter_public_assets, public_localities
from apps.api.search import PUBLIC_NAME_ORDER
from apps.assets.access import (
    can_browse_peer_states,
    can_preview_peer_states,
    can_view_asset_verification,
)
from apps.assets.consolidations import catalog_consolidations, consolidation_marker
from apps.assets.discovery import RESOURCE_CHOICES
from apps.assets.geography import BY_CODE, BY_SLUG, current_state, scoped_regions
from apps.assets.manufacturing import compare_manufacturing
from apps.assets.models import Asset, SavedView
from apps.assets.operator_review import get_public_operator_details
from apps.assets.profile_media import public_profile_photo
from apps.assets.public_details import public_contact_details
from apps.assets.scoping import public_region_slug
from apps.assets.testing import (
    ACCESS_CHOICES,
    ACTIVITY_CHOICES,
    LAUNCH_CHOICES,
    access_labels,
    compare_site,
    evidence_usable,
    testing_candidates,
)
from apps.catalog.models import Capability, MissionArea, PlatformDomain, Region, StrategicCategory
from apps.sources.models import Source

from .forms import SavedViewForm, TestSiteSearchForm, UpdateSubmissionForm
from .map_layers import layer_freshness
from .middleware import unavailable_response

DIRECTORY_SORTS = (
    ("relevance", "Best match"),
    ("name", "Name A-Z"),
    ("region", "Region"),
    ("type", "Asset type"),
)
DIRECTORY_ORDERING = {
    "name": (PUBLIC_NAME_ORDER, "pk"),
    "region": ("region__name", PUBLIC_NAME_ORDER, "pk"),
    "type": ("record_type", PUBLIC_NAME_ORDER, "pk"),
}


def filter_context():
    regions = scoped_regions()
    if public_region_slug():
        regions = regions.filter(slug=public_region_slug())
    return {
        "record_types": Asset.RecordType.choices,
        "resource_choices": RESOURCE_CHOICES,
        "test_access_choices": ACCESS_CHOICES,
        "activity_choices": Asset.ActivityStatus.choices,
        "categories": StrategicCategory.objects.filter(is_active=True),
        "domains": PlatformDomain.objects.filter(is_active=True),
        "capabilities": Capability.objects.filter(is_active=True),
        "missions": MissionArea.objects.filter(is_active=True),
        "regions": regions,
        "localities": public_localities(),
    }


@require_safe
def connect(request):
    return render(request, "core/connect.html", {"contact_assets": Asset.public.exclude(
        contact_url=""
    ).order_by(PUBLIC_NAME_ORDER)[:12]})


@require_safe
def select_state(request):
    state = BY_SLUG.get(request.GET.get("state", ""))
    if not state:
        raise Http404
    if state.code != "VA" and not can_browse_peer_states(request.user):
        raise Http404
    view = request.GET.get("view", "map")
    if view not in {
        "map", "directory", "test-sites", "manufacturing-search",
        "asset-compare", "about", "about-data", "region-compare",
    }:
        view = "map"
    if (view == "region-compare" and state.code != "VA"
            and not Region.objects.filter(state=state.code, is_active=True).exists()):
        view = "map"
    response = redirect(state.prefix + reverse(f"core:{view}", urlconf="config.urls"))
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def design_preview(request):
    if settings.USE_LEGACY_SITE_LAYOUT or not can_preview_peer_states(request.user):
        raise Http404
    experience = request.POST.get("experience")
    if experience not in {"default", "beta"}:
        return HttpResponseBadRequest("Unknown experience.")
    if experience == "beta":
        request.session["design_preview"] = experience
    else:
        request.session.pop("design_preview", None)
    destination = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        destination, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        destination = reverse("core:map")
    response = redirect(destination)
    response["Cache-Control"] = "private, no-store"
    return response


@require_safe
def test_sites(request):
    form = TestSiteSearchForm(request.GET)
    rows = []
    if form.is_valid():
        criteria = form.cleaned_data
        filters = request.GET.copy()
        for name in list(filters):
            if name != "access":
                filters.pop(name)
        candidates = testing_candidates(filter_public_assets(filters))
        rows = [compare_site(asset, criteria) for asset in candidates]
        if criteria.get("outcome") and not form.outcome_notice:
            rows = [row for row in rows if row["state"] == criteria["outcome"]]
        rows.sort(key=lambda row: (
            {"match": 0, "reference": 1, "unknown": 2, "conflict": 3}[row["state"]],
            row["asset"].public_name.lower(),
        ))
    if form.is_valid() and request.GET.get("download") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="cosolve-test-site-comparison.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "Planning comparison only; not aircraft acceptance or flight authorization",
        ])
        if form.outcome_notice:
            writer.writerow([form.outcome_notice])
        writer.writerow(["Requirement", "Value"])
        for field in form:
            if field.name != "outcome":
                writer.writerow([field.label, form.cleaned_data.get(field.name) or "Not specified"])
        writer.writerow([])
        writer.writerow(["Asset", "Outcome", "Documented access", "Comparison", "Profile",
                         "Criteria source", "Runway source"])
        for row in rows:
            asset = row["asset"]
            values = [asset.public_name, row["label"], "; ".join(row["access_labels"]),
                      "; ".join(f"{c['label']}: {c['status']} - {c['text']}"
                                for c in row["checks"]),
                      request.build_absolute_uri(asset.get_absolute_url()),
                      asset.test_suitability_source_url if row["evidence_usable"] else "",
                      asset.test_source_url if criteria.get("runway") and evidence_usable(
                          asset, asset.test_source_url, asset.test_last_verified_at) else ""]
            writer.writerow(["'" + value if isinstance(value, str)
                             and value.lstrip().startswith(("=", "+", "-", "@")) else value
                             for value in values])
        return response
    params = request.GET.copy()
    params.pop("page", None)
    params["download"] = "csv"
    return render(request, "assets/test_sites.html", {
        "form": form, "page_obj": Paginator(rows, 12).get_page(request.GET.get("page")),
        "result_count": len(rows), "download_query": params.urlencode(),
    })


@require_safe
def map_view(request):
    context = filter_context()
    context["allow_verification_filter"] = can_view_asset_verification(request.user)
    context["total_assets"] = Asset.public.count()
    context["layer_freshness"] = layer_freshness()
    return render(request, "map/viewer.html", context)


@require_safe
def directory_view(request):
    queryset = filter_public_assets(
        request.GET, include_related=False,
        allow_verification=can_view_asset_verification(request.user),
    ).select_related("manufacturing_profile").prefetch_related("strategic_categories", "sources")
    default_sort = "relevance" if request.GET.get("q", "").strip() else "name"
    sort_key = request.GET.get("sort", default_sort)
    if sort_key not in {*DIRECTORY_ORDERING, "relevance"}:
        sort_key = default_sort
    if sort_key != "relevance":
        queryset = queryset.order_by(*DIRECTORY_ORDERING[sort_key])
    paginator = Paginator(queryset, 12)
    context = filter_context()
    context.update(
        {
            "page_obj": paginator.get_page(request.GET.get("page")),
            "result_count": paginator.count,
            "sort_key": sort_key,
            "sort_options": DIRECTORY_SORTS,
        }
    )
    return render(request, "assets/directory.html", context)


@require_safe
def asset_detail(request, slug):
    public_assets = Asset.public.all()
    asset = public_assets.select_related("region", "manufacturing_profile").prefetch_related(
        "strategic_categories", "platform_domains", "capabilities", "missions", "sources"
    ).filter(slug=slug).first()
    if asset is None:
        # Upgraded catalogs retained the earlier slug when the garrison was renamed.
        if slug in {"fort-ap-hill", "fort-walker"}:
            alternate = "fort-walker" if slug == "fort-ap-hill" else "fort-ap-hill"
            garrison = get_object_or_404(
                public_assets, slug=alternate, name="Fort Walker", state="VA",
                internal_notes="Catalog provenance: virginia-military-factbook.",
            )
            return redirect(garrison)
        return redirect_consolidated_profile(public_assets, slug)
    relationships = list(asset.outgoing_relationships.filter(
        is_public=True,
        to_asset__in=public_assets,
        to_asset__visibility=Asset.Visibility.PUBLIC,
    ).select_related("to_asset").only(
        "from_asset_id", "relationship_type", "to_asset__name", "to_asset__display_name",
        "to_asset__slug",
    ))
    incoming_relationships = list(asset.incoming_relationships.filter(
        is_public=True,
        from_asset__in=public_assets,
        from_asset__visibility=Asset.Visibility.PUBLIC,
    ).select_related("from_asset").only(
        "to_asset_id", "relationship_type", "from_asset__name", "from_asset__display_name",
        "from_asset__slug",
    ))
    related_ids = {edge.to_asset_id for edge in relationships}
    related_ids.update(edge.from_asset_id for edge in incoming_relationships)
    similar_assets = (
        Asset.public.exclude(pk=asset.pk)
        .exclude(pk__in=related_ids)
        .filter(strategic_categories__in=asset.strategic_categories.all())
        .annotate(shared_categories=Count("strategic_categories", distinct=True))
        .select_related("region")
        .order_by("-shared_categories", "name")[:6]
    )
    public_sources = tuple(source for source in asset.sources.all() if source.is_public)
    summary = asset.short_description.strip()
    overview = asset.overview.strip()
    if summary and summary.endswith((".", "!", "?")) and overview.startswith(summary):
        remainder = overview[len(summary) :]
        if not remainder or remainder[0].isspace():
            overview = remainder.strip()
    about_paragraphs = []
    for paragraph in (overview, asset.unmanned_systems_relevance.strip()):
        if paragraph and paragraph != summary and paragraph not in about_paragraphs:
            about_paragraphs.append(paragraph)
    operator_details = get_public_operator_details(asset)
    return render(
        request,
        "assets/detail.html",
        {
            "asset": asset,
            "about_paragraphs": about_paragraphs,
            "relationships": relationships,
            "relationship_count": len(relationships),
            "incoming_relationships": incoming_relationships,
            "incoming_relationship_count": len(incoming_relationships),
            "similar_assets": similar_assets,
            "public_sources": public_sources,
            "site_diagrams": asset.site_diagrams.filter(
                publication_approved=True, image_kind="diagram",
            ),
            "profile_photo": public_profile_photo(asset),
            "manufacturing_details": compare_manufacturing(asset, {}),
            "operator_details": operator_details,
            "public_contact": public_contact_details(asset, operator_details),
            "test_access_labels": access_labels(asset),
            "test_criteria_supported": evidence_usable(
                asset, asset.test_suitability_source_url, asset.test_suitability_reviewed_at,
            ),
            "test_launch_labels": [label for code, label in LAUNCH_CHOICES
                                   if code in asset.test_launch_methods],
            "test_activity_labels": [label for code, label in ACTIVITY_CHOICES
                                     if code in asset.test_activities],
        },
    )


def redirect_consolidated_profile(public_assets, slug):
    item = catalog_consolidations().get(slug)
    if item and Asset.objects.filter(
        slug=slug,
        state="VA",
        status=Asset.Status.ARCHIVED,
        visibility=Asset.Visibility.PUBLIC,
        review_comments__body=consolidation_marker(item),
    ).exists():
        parent = get_object_or_404(public_assets, slug=item["parent"])
        return redirect(parent)
    raise Http404


def _browsable_saved_views(queryset, user):
    return queryset if can_browse_peer_states(user) else queryset.filter(state="VA")


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def saved_views(request):
    initial = {
        "view_type": request.GET.get("view_type", SavedView.ViewType.MAP),
        "query_string": request.GET.get("query", ""),
    }
    form = SavedViewForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        saved_view = form.save(commit=False)
        saved_view.owner = request.user
        saved_view.state = getattr(request, "inventory_state", BY_CODE["VA"]).code
        try:
            with transaction.atomic():
                saved_view.save()
        except (ValidationError, IntegrityError):
            # A concurrent save can win between model validation and INSERT.
            if not request.user.saved_asset_views.filter(
                name=saved_view.name, view_type=saved_view.view_type, state=saved_view.state,
            ).exists():
                raise
            form.add_error("name", "You already have a saved view with this name and type.")
        else:
            messages.success(request, f'Saved "{saved_view.name}".')
            return redirect("core:saved-views")
    return render(
        request,
        "saved_views/list.html",
        {"form": form, "saved_views": _browsable_saved_views(
            request.user.saved_asset_views.all(), request.user,
        )},
    )


@require_safe
def open_saved_view(request, token):
    saved_view = get_object_or_404(
        _browsable_saved_views(SavedView.objects.all(), request.user), share_token=token,
    )
    if saved_view.owner_id != request.user.pk and not saved_view.is_shared:
        if not request.user.is_authenticated:
            return redirect(f"{reverse('account_login')}?{urlencode({'next': request.path})}")
        return render(request, "403.html", status=403)
    state = BY_CODE.get(saved_view.state, BY_CODE["VA"])
    destination = state.prefix + reverse(saved_view.destination_url_name(), urlconf="config.urls")
    if saved_view.query_string:
        destination = f"{destination}?{saved_view.query_string}"
    return redirect(destination)


@login_required
@require_POST
def delete_saved_view(request, pk):
    saved_view = get_object_or_404(
        _browsable_saved_views(SavedView.objects.all(), request.user), pk=pk, owner=request.user,
    )
    name = saved_view.name
    saved_view.delete()
    messages.success(request, f'Deleted "{name}".')
    return redirect("core:saved-views")


def region_metrics(region):
    queryset = Asset.public.filter(region=region)
    site_level_location = Q(
        latitude__isnull=False,
        longitude__isnull=False,
        location_precision__in=[
            Asset.LocationPrecision.EXACT,
            Asset.LocationPrecision.SITE,
        ],
    )
    groups = list(queryset.order_by().values("record_type").annotate(
        listed=Count("pk"), located=Count("pk", filter=site_level_location),
    ))
    counts = {group["record_type"]: group["listed"] for group in groups}
    total = sum(counts.values())
    site_level = sum(group["located"] for group in groups)

    def rate(value):
        return round(value * 100 / total) if total else 0

    return {
        "region": region,
        "total": total,
        "quality_metrics": [
            {"name": "Exact or site-level location", "count": site_level, "rate": rate(site_level)},
        ],
        "record_types": [
            {
                "name": label,
                "count": counts.get(value, 0),
            }
            for value, label in Asset.RecordType.choices
        ],
        "categories": StrategicCategory.objects.filter(assets__in=queryset)
        .annotate(asset_count=Count("assets", distinct=True))
        .order_by("-asset_count", "name")[:6],
        "domains": PlatformDomain.objects.filter(assets__in=queryset)
        .annotate(asset_count=Count("assets", distinct=True))
        .order_by("-asset_count", "name")[:6],
        "capabilities": Capability.objects.filter(assets__in=queryset)
        .annotate(asset_count=Count("assets", distinct=True))
        .order_by("-asset_count", "name")[:8],
    }


@require_safe
def region_compare(request):
    if public_region_slug():
        raise Http404
    regions = list(scoped_regions())
    if not regions:
        return render(
            request,
            "regions/compare.html",
            {"regions": [], "first": None, "second": None, "comparisons": []},
        )
    first_slug = request.GET.get("region_a", "hampton-roads")
    second_slug = request.GET.get("region_b", "northern-virginia")
    first = next((region for region in regions if region.slug == first_slug), regions[0])
    second = next((region for region in regions if region.slug == second_slug), regions[-1])
    first_metrics = region_metrics(first)
    second_metrics = region_metrics(second)
    return render(
        request,
        "regions/compare.html",
        {
            "regions": regions,
            "first": first_metrics,
            "second": second_metrics,
            "comparisons": [first_metrics, second_metrics],
        },
    )


@require_safe
def about(request):
    return render(request, "core/about.html")


@require_safe
def about_data(request):
    public_assets = Asset.public.all()
    return render(
        request,
        "core/about_data.html",
        {
            "asset_count": public_assets.count(),
            "source_count": Source.objects.filter(asset__in=public_assets, is_public=True)
            .values("url")
            .distinct()
            .count(),
            "region_count": Region.objects.filter(assets__in=public_assets).distinct().count(),
        },
    )


@require_safe
def maap_reference(request):
    state = current_state.get()
    if state and state.code != "VA":
        raise Http404
    reference = json.loads((settings.BASE_DIR / "data/maap_reference_2026_10_02.json").read_text())
    return render(request, "core/maap_reference.html", {"reference": reference})


@require_http_methods(["GET", "HEAD", "POST"])
def suggest_update(request, slug=None):
    asset = get_object_or_404(Asset.public, slug=slug) if slug else None
    form = UpdateSubmissionForm(request.POST or None, asset=asset)
    if request.method == "POST" and form.is_valid():
        submission = form.save(commit=False)
        submission.state = getattr(request, "inventory_state", BY_CODE["VA"]).code
        if asset:
            submission.asset = asset
            submission.kind = submission.Kind.CORRECTION
            submission.subject = asset.public_name
        submission.save()
        return redirect("core:update-thanks")
    return render(request, "core/suggest_update.html", {"form": form, "asset": asset})


def update_thanks(request):
    return render(request, "core/update_thanks.html")


def page_not_found(request, exception):
    return render(request, "404.html", status=404)


def server_error(request):
    # Django invokes handler500 from its exception handler, including middleware failures.
    if isinstance(sys.exception(), (OperationalError, InterfaceError)):
        return unavailable_response(request)
    # Rendering the normal site navigation can require the session and database.
    response = HttpResponse(render_to_string("500.html"), status=500)
    response["Cache-Control"] = "no-store"
    return response


@require_safe
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except (OperationalError, InterfaceError):
        response = JsonResponse({"status": "unavailable"}, status=503)
        response["Retry-After"] = "30"
    else:
        response = JsonResponse({"status": "ok"})
    response["Cache-Control"] = "no-store"
    return response
