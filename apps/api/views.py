from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_GET

from apps.assets.access import can_view_asset_verification
from apps.assets.discovery import RESOURCE_CHOICES
from apps.assets.geography import scoped_regions
from apps.assets.models import Asset
from apps.assets.scoping import public_region_slug
from apps.assets.testing import ACCESS_CHOICES
from apps.catalog.models import Capability, MissionArea, PlatformDomain, Region, StrategicCategory

from .query import VERIFICATION_CHOICES, active_filters, filter_public_assets, public_localities
from .serializers import asset_feature, map_records, public_asset_dict


def taxonomy_values(model):
    queryset = model.objects.filter(is_active=True)
    if model is Region:
        queryset = scoped_regions()
        if public_region_slug():
            queryset = queryset.filter(slug=public_region_slug())
    return list(queryset.values("name", "slug"))


def requested_limit(request, default, maximum):
    try:
        return min(max(int(request.GET.get("limit", str(default))), 1), maximum)
    except ValueError:
        return default


def limited_assets(queryset, limit):
    # One extra row tells us whether a separate total-count query is actually necessary.
    assets = list(queryset[:limit + 1])
    result_count = queryset.count() if len(assets) > limit else len(assets)
    return assets[:limit], result_count


@require_GET
@gzip_page
def asset_list(request):
    allowed = can_view_asset_verification(request.user)
    queryset = filter_public_assets(request.GET, allow_verification=allowed, include_sources=False)
    limit = requested_limit(request, 100, 500)
    assets, result_count = limited_assets(queryset, limit)
    records = [public_asset_dict(asset, include_detail=False) for asset in assets]
    return JsonResponse(
        {
            "result_count": result_count,
            "returned_count": len(records),
            "truncated": result_count > len(records),
            "active_filters": active_filters(request.GET, allow_verification=allowed),
            "results": records,
        }
    )


@require_GET
@gzip_page
def asset_geojson(request):
    allowed = can_view_asset_verification(request.user)
    queryset = map_records(filter_public_assets(
        request.GET, allow_verification=allowed, include_related=False,
    ))
    limit = requested_limit(request, 2000, 5000)
    assets, result_count = limited_assets(queryset, limit)
    features = [asset_feature(asset) for asset in assets]
    return JsonResponse(
        {
            "type": "FeatureCollection",
            "result_count": result_count,
            "returned_count": len(features),
            "truncated": result_count > len(features),
            "active_filters": active_filters(request.GET, allow_verification=allowed),
            "features": features,
        }
    )


@require_GET
def asset_detail(request, slug):
    asset = get_object_or_404(
        Asset.public.select_related("region").prefetch_related(
            "strategic_categories", "platform_domains", "capabilities", "missions", "sources"
        ),
        slug=slug,
    )
    return JsonResponse(public_asset_dict(asset))


@require_GET
def filter_values(request):
    return JsonResponse(
        {
            "record_types": [
                {"slug": value, "name": label} for value, label in Asset.RecordType.choices
            ],
            "resources": [{"slug": value, "name": label} for value, label in RESOURCE_CHOICES],
            "access_types": [{"slug": value, "name": label} for value, label in ACCESS_CHOICES],
            "activity_statuses": [
                {"slug": value, "name": label} for value, label in Asset.ActivityStatus.choices
            ] + [{"slug": "undocumented", "name": "Not documented"}],
            "strategic_categories": taxonomy_values(StrategicCategory),
            "platform_domains": taxonomy_values(PlatformDomain),
            "capabilities": taxonomy_values(Capability),
            "missions": taxonomy_values(MissionArea),
            "regions": taxonomy_values(Region),
            "localities": public_localities(),
            **({"verification": [
                {"slug": value, "name": label} for value, label in VERIFICATION_CHOICES
            ]} if can_view_asset_verification(request.user) else {}),
        }
    )


@require_GET
def region_summary(request, slug):
    if public_region_slug() and slug != public_region_slug():
        raise Http404
    region = get_object_or_404(scoped_regions(), slug=slug)
    params = request.GET.copy()
    params.pop("region", None)
    allowed = can_view_asset_verification(request.user)
    queryset = filter_public_assets(
        params, include_related=False, allow_verification=allowed,
    ).filter(region=region).order_by()
    counts = dict(queryset.values("record_type").annotate(
        matches=Count("pk", distinct=True),
    ).values_list("record_type", "matches"))
    by_type = {value: counts.get(value, 0) for value, _label in Asset.RecordType.choices}
    # Count all memberships of matching assets, even when a category filter is active.
    by_category = dict(StrategicCategory.objects.filter(is_active=True).annotate(
        matches=Count("assets", filter=Q(assets__in=queryset.values("pk")), distinct=True),
    ).values_list("slug", "matches"))
    return JsonResponse(
        {
            "region": {"name": region.name, "slug": region.slug},
            "total": sum(counts.values()),
            "by_type": by_type,
            "by_category": by_category,
            "active_filters": active_filters(params, allow_verification=allowed),
        }
    )
