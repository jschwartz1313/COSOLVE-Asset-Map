import csv
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Case, Count, IntegerField, Max, Q, When
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.api.query import filter_public_assets
from apps.assets.access import (
    can_access_all_states,
    can_view_asset_verification,
    inventory_object_allowed,
    restrict_peer_assets,
)
from apps.assets.geography import current_state
from apps.assets.models import Asset, AssetReviewComment, DuplicateCandidate
from apps.assets.quality import sync_duplicate_candidates
from apps.catalog.models import Region
from apps.sources.models import Source

from .services import (
    TAXONOMY_COLUMNS,
    WORKING_CSV_COLUMNS,
    parse_csv,
    prepare_import_asset,
    preview_revision,
    save_import_source,
    split_values,
    working_csv_row,
)

STAFF_DOCUMENTS = (
    (
        "staff_orientation.md",
        "Staff orientation",
        "Roles and a practice review and publication workflow.",
    ),
    (
        "data_dictionary.md",
        "Data dictionary",
        "Field definitions, accepted values, and review boundaries.",
    ),
    (
        "import_guide.md",
        "CSV import guide",
        "Required columns, import decisions, and safe update procedure.",
    ),
    (
        "virginia_aims_launch_checklist.md",
        "Asset Map checklist",
        "Deliverables, coverage, and acceptance checks.",
    ),
)


@staff_member_required
@permission_required("assets.view_asset", raise_exception=True)
def staff_guide(request):
    return render(request, "imports/staff_guide.html", {"documents": STAFF_DOCUMENTS})


@staff_member_required
@permission_required("assets.view_asset", raise_exception=True)
def staff_document(request, filename):
    if filename not in {name for name, _title, _summary in STAFF_DOCUMENTS}:
        raise Http404
    document = settings.BASE_DIR / "docs" / filename
    if not document.is_file():
        raise Http404
    return FileResponse(document.open("rb"), as_attachment=True, filename=filename,
                        content_type="text/markdown; charset=utf-8")


@staff_member_required
@permission_required("assets.add_asset", raise_exception=True)
@require_http_methods(["GET", "POST"])
def preview(request):
    context = {}
    if request.method == "POST":
        request.session.pop("asset_import_rows", None)
        upload = request.FILES.get("file")
        if not upload:
            context["file_errors"] = ["Choose a CSV file."]
        elif upload.size > 2 * 1024 * 1024:
            context["file_errors"] = ["CSV files are limited to 2 MB."]
        else:
            try:
                rows, file_errors = parse_csv(
                    upload, allowed_states=None if can_access_all_states(request.user) else ("VA",),
                )
            except UnicodeDecodeError:
                rows, file_errors = [], ["The file must use UTF-8 encoding."]
            except csv.Error:
                rows, file_errors = [], ["The file contains malformed CSV data."]
            context.update({"rows": rows, "file_errors": file_errors})
            if not file_errors:
                context["can_commit"] = bool(rows) and not any(row["errors"] for row in rows)
            if context.get("can_commit"):
                request.session["asset_import_rows"] = rows
    return render(request, "imports/preview.html", context)


@staff_member_required
@permission_required("assets.add_asset", raise_exception=True)
@require_POST
@transaction.atomic
def commit(request):
    update_existing = request.POST.get("update_existing") == "1"
    if update_existing and not request.user.has_perm("assets.change_asset"):
        raise PermissionDenied
    rows = request.session.pop("asset_import_rows", [])
    if not rows or any(row["errors"] for row in rows):
        messages.error(request, "No valid import preview is available.")
        return redirect("imports:preview")
    created = 0
    updated = 0
    skipped = 0
    existing = restrict_peer_assets(Asset.objects.all(), request.user).filter(
        pk__in=[row["asset_id"] for row in rows if row["asset_id"]]
    ).order_by("pk")
    # Consistent lock order also permits two staff batches with overlapping rows.
    if update_existing:
        existing = existing.select_for_update()
    matched = {str(asset.pk): asset for asset in existing}
    for row in rows:
        data = row["data"]
        asset = matched.get(row["asset_id"])
        if row["asset_id"] and asset is None:
            raise PermissionDenied("This import record is not available.")
        was_created = asset is None
        if asset and not update_existing:
            skipped += 1
            continue
        try:
            if asset and row.get("revision") != preview_revision(asset, data):
                raise ValidationError("The record changed since preview. Review a fresh CSV.")
            asset = prepare_import_asset(data, asset)
            if data.get("region") and asset.region_id is None:
                raise ValidationError("The region changed since preview.")
            if (not inventory_object_allowed(asset, request.user)
                    or not inventory_object_allowed(asset.region, request.user)):
                raise PermissionDenied("This import is outside your inventory access.")
            asset.save()
            for column, model in TAXONOMY_COLUMNS.items():
                if column in data:
                    requested = set(split_values(data[column]))
                    values = list(model.objects.filter(slug__in=requested))
                    if len(values) != len(requested):
                        raise ValidationError("A classification changed since preview.")
                    getattr(asset, column).set(values)
            for source_data in row["sources"]:
                save_import_source(asset, source_data)
        except (ValidationError, IntegrityError) as error:
            transaction.set_rollback(True)
            reason = (
                "; ".join(error.messages) if isinstance(error, ValidationError)
                else "A database constraint changed. Review a fresh CSV."
            )
            messages.error(
                request, f"Import cancelled at row {row['number']}: {reason}"
            )
            return redirect("imports:preview")
        created += int(was_created)
        updated += int(not was_created)
    messages.success(
        request,
        f"Import complete: {created} created, {updated} updated, {skipped} skipped.",
    )
    return redirect("admin:assets_asset_changelist")


@staff_member_required
@permission_required("assets.can_export_asset", raise_exception=True)
def export_assets(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="cosolve-assets.csv"'
    writer = csv.DictWriter(response, fieldnames=WORKING_CSV_COLUMNS)
    writer.writeheader()
    include_internal = request.GET.get("scope") == "all"
    if include_internal:
        queryset = (
            Asset.objects.select_related("region")
            .prefetch_related(
                "strategic_categories",
                "platform_domains",
                "capabilities",
                "missions",
                "sources",
            )
            .order_by("name")
        )
    else:
        queryset = filter_public_assets(
            request.GET, allow_verification=can_view_asset_verification(request.user),
        )
    queryset = restrict_peer_assets(queryset, request.user)
    state = current_state.get()
    if include_internal and state and state.code != "VA":
        queryset = queryset.filter(state=state.code)
    for asset in queryset:
        writer.writerow(working_csv_row(asset, include_internal=include_internal))
    return response


def coverage_rows(assets, group_field):
    rows = (
        assets.values(group_field)
        .annotate(
            total=Count("id", distinct=True),
            reviewed=Count(
                "id",
                filter=Q(reviewed_at__isnull=False, last_verified_at__isnull=False),
                distinct=True,
            ),
            verified_source=Count(
                "id",
                filter=Q(
                    sources__is_public=True,
                    sources__verification_status="verified",
                    sources__last_verified_at__isnull=False,
                ),
                distinct=True,
            ),
            located=Count(
                "id",
                filter=Q(
                    latitude__isnull=False,
                    longitude__isnull=False,
                    location_precision__in=[
                        Asset.LocationPrecision.EXACT,
                        Asset.LocationPrecision.SITE,
                    ],
                ),
                distinct=True,
            ),
        )
        .order_by(group_field)
    )
    for row in rows:
        total = row["total"]
        row["review_rate"] = round(row["reviewed"] * 100 / total)
        row["source_rate"] = round(row["verified_source"] * 100 / total)
        row["location_rate"] = round(row["located"] * 100 / total)
        yield row


def coverage_csv(assets):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="asset-coverage-assessment.csv"'
    response["Cache-Control"] = "private, no-store"
    writer = csv.writer(response)
    writer.writerow(["Inventory", "Group", "Name", "Active records", "Reviewed",
                     "With verified public source", "At exact or site precision"])
    record_types = dict(Asset.RecordType.choices)
    for state in assets.order_by("state").values_list("state", flat=True).distinct():
        state_assets = assets.filter(state=state)
        for field, kind in (("region__name", "Region"), ("record_type", "Asset type"),
                            ("city", "Locality")):
            for row in coverage_rows(state_assets, field):
                label = (
                    record_types.get(row[field], row[field])
                    if field == "record_type"
                    else row[field]
                )
                label = label or "Unassigned"
                if label.lstrip().startswith(("=", "+", "-", "@")):
                    label = "'" + label
                writer.writerow([state, kind, label, row["total"], row["reviewed"],
                                 row["verified_source"], row["located"]])
    return response


@staff_member_required
@permission_required("assets.view_asset", raise_exception=True)
def data_quality(request):
    active_assets = restrict_peer_assets(
        Asset.objects.exclude(status=Asset.Status.ARCHIVED), request.user,
    )
    if request.GET.get("download") == "coverage":
        if not request.user.has_perm("assets.can_export_asset"):
            raise PermissionDenied
        state = current_state.get()
        if state:
            active_assets = active_assets.filter(state=state.code)
        return coverage_csv(active_assets)
    sources = restrict_peer_assets(Source.objects.all(), request.user)
    stale_cutoff = timezone.localdate() - timedelta(days=settings.STALE_VERIFICATION_DAYS)
    stale = active_assets.filter(
        Q(last_verified_at__lt=stale_cutoff) | Q(last_verified_at__isnull=True)
    ).order_by("last_verified_at", "name")
    missing_sources = (
        active_assets.annotate(
            public_source_count=Count("sources", filter=Q(sources__is_public=True), distinct=True)
        )
        .filter(public_source_count=0)
        .order_by("name")
    )
    missing_coordinates = (
        active_assets.filter(Q(latitude__isnull=True) | Q(longitude__isnull=True))
        .exclude(location_precision=Asset.LocationPrecision.REGIONAL)
        .order_by("name")
    )
    incomplete_profiles = active_assets.filter(
        Q(overview="") | Q(contact_text="") | Q(contact_url="")
    ).order_by("name")
    generalized_locations = active_assets.filter(
        location_precision__in=[
            Asset.LocationPrecision.APPROXIMATE,
            Asset.LocationPrecision.LOCALITY,
        ]
    ).order_by("region__name", "name")
    activity_claims = (
        Q(activity_status__gt="") | Q(current_activity__gt="") | Q(partnership_opportunities__gt="")
    )
    development_claims = (
        Q(owner_operator__gt="")
        | Q(development_status__gt="")
        | Q(development_notes__gt="")
        | Q(infrastructure_access__gt="")
        | Q(available_acreage__isnull=False)
    )
    dynamic_claims_stale = active_assets.filter(
        (
            (Q(location_role__gt="") | Q(location_notes__gt=""))
            & (Q(location_last_verified_at__lt=stale_cutoff)
               | Q(location_last_verified_at__isnull=True) | Q(location_source_url=""))
        )
        |
        (
            (Q(test_aircraft__gt="") | Q(test_dimensions__gt="")
             | Q(test_runway_length_ft__isnull=False) | Q(test_access__gt=""))
            & (Q(test_last_verified_at__lt=stale_cutoff)
               | Q(test_last_verified_at__isnull=True) | Q(test_source_url=""))
        )
        |
        (
            activity_claims
            & (
                Q(activity_last_verified_at__lt=stale_cutoff)
                | Q(activity_last_verified_at__isnull=True)
                | Q(activity_source_url="")
            )
        )
        | (
            development_claims
            & (
                Q(development_last_verified_at__lt=stale_cutoff)
                | Q(development_last_verified_at__isnull=True)
                | Q(development_source_url="")
            )
        )
    ).order_by("name")
    needs_review = active_assets.filter(
        Q(reviewed_at__isnull=True) | Q(status__in=[Asset.Status.DRAFT, Asset.Status.NEEDS_REVIEW])
    ).order_by("status", "name")
    source_issues = (
        sources.filter(
            Q(verification_status__in=["unreviewed", "stale", "rejected"])
            | Q(last_verified_at__lt=stale_cutoff)
            | Q(last_verified_at__isnull=True)
        )
        .select_related("asset")
        .order_by("verification_status", "asset__name")
    )
    broken_sources = (
        sources.filter(is_public=True)
        .exclude(link_review_status=Source.LinkReviewStatus.ACCEPTED)
        .filter(
            Q(link_review_status=Source.LinkReviewStatus.NEEDS_REPLACEMENT)
            | Q(check_error__gt="")
            | Q(http_status__gte=400)
        )
        .select_related("asset")
        .order_by("asset__name", "title")
    )
    undated_sources = (
        sources.filter(is_public=True, source_date__isnull=True)
        .select_related("asset")
        .order_by("asset__name", "title")
    )
    missing_taxonomy = active_assets.annotate(
        category_count=Count("strategic_categories", distinct=True),
        domain_count=Count("platform_domains", distinct=True),
        capability_count=Count("capabilities", distinct=True),
    ).filter(
        Q(category_count=0)
        | (
            ~Q(record_type=Asset.RecordType.UNIVERSITY)
            & (Q(domain_count=0) | Q(capability_count=0))
        )
    )
    disconnected = active_assets.annotate(
        outgoing_count=Count("outgoing_relationships", distinct=True),
        incoming_count=Count("incoming_relationships", distinct=True),
    ).filter(outgoing_count=0, incoming_count=0)
    outside_virginia = active_assets.filter(state="VA").filter(
        Q(latitude__lt=36.45)
        | Q(latitude__gt=39.65)
        | Q(longitude__lt=-83.75)
        | Q(longitude__gt=-75.05)
    )
    repeated_values = list(
        active_assets.exclude(unmanned_systems_relevance="")
        .values("unmanned_systems_relevance")
        .annotate(copy_count=Count("id"))
        .filter(copy_count__gt=1)
        .values_list("unmanned_systems_relevance", flat=True)
    )
    repeated_copy = active_assets.filter(unmanned_systems_relevance__in=repeated_values)
    today = timezone.localdate()
    priority_order = Case(
        When(review_priority=Asset.ReviewPriority.URGENT, then=0),
        When(review_priority=Asset.ReviewPriority.HIGH, then=1),
        When(review_priority=Asset.ReviewPriority.NORMAL, then=2),
        default=3,
        output_field=IntegerField(),
    )
    review_queue = (
        needs_review.select_related("review_assignee", "region")
        .annotate(priority_order=priority_order)
        .order_by("priority_order", "review_due_at", "name")
    )
    my_review_queue = review_queue.filter(review_assignee=request.user)
    overdue_reviews = review_queue.filter(review_due_at__lt=today)
    unassigned_reviews = review_queue.filter(review_assignee__isnull=True)
    reviewer_workload = list(
        review_queue.values(
            "review_assignee_id",
            "review_assignee__username",
            "review_assignee__first_name",
            "review_assignee__last_name",
        )
        .annotate(
            total=Count("id"),
            overdue=Count("id", filter=Q(review_due_at__lt=today)),
        )
        .order_by("-total", "review_assignee__username")
    )

    region_coverage = list(coverage_rows(active_assets, "region__name"))
    type_coverage = list(coverage_rows(active_assets, "record_type"))
    record_type_labels = dict(Asset.RecordType.choices)
    for row in type_coverage:
        row["label"] = record_type_labels.get(row["record_type"], row["record_type"])
    last_source_check = sources.filter(is_public=True).aggregate(
        latest=Max("last_checked_at")
    )["latest"]
    coverage_counts = {
        (row["region_id"], row["record_type"]): row["total"]
        for row in active_assets.values("region_id", "record_type").annotate(
            total=Count("id", distinct=True)
        )
    }
    gap_rows = []
    for region in restrict_peer_assets(Region.objects.filter(is_active=True), request.user):
        cells = []
        for record_type, label in Asset.RecordType.choices:
            count = coverage_counts.get((region.pk, record_type), 0)
            status = "missing" if count == 0 else "sparse" if count <= 2 else "documented"
            cells.append(
                {
                    "record_type": record_type,
                    "label": label,
                    "count": count,
                    "status": status,
                }
            )
        gap_rows.append(
            {
                "region": region,
                "cells": cells,
                "gap_count": sum(cell["status"] != "documented" for cell in cells),
            }
        )
    open_duplicates = restrict_peer_assets(DuplicateCandidate.objects.all(), request.user).filter(
        status=DuplicateCandidate.Status.OPEN
    ).select_related("left_asset", "right_asset")
    public_sources = sources.filter(is_public=True)
    source_check_cutoff = timezone.now() - timedelta(days=7)
    recently_checked_sources = public_sources.filter(last_checked_at__gte=source_check_cutoff)
    healthy_sources = (
        recently_checked_sources.filter(http_status__gte=200, http_status__lt=400)
        .exclude(Q(check_error__gt="") | Q(http_status__gte=400))
        .exclude(link_review_status=Source.LinkReviewStatus.NEEDS_REPLACEMENT)
    )
    unchecked_sources = public_sources.filter(
        Q(last_checked_at__lt=source_check_cutoff) | Q(last_checked_at__isnull=True)
    )
    return render(
        request,
        "imports/data_quality.html",
        {
            "stale_cutoff": stale_cutoff,
            "stale": stale[:100],
            "stale_count": stale.count(),
            "missing_sources": missing_sources[:100],
            "missing_sources_count": missing_sources.count(),
            "missing_coordinates": missing_coordinates[:100],
            "missing_coordinates_count": missing_coordinates.count(),
            "incomplete_profiles": incomplete_profiles[:100],
            "incomplete_profiles_count": incomplete_profiles.count(),
            "generalized_locations": generalized_locations[:100],
            "generalized_locations_count": generalized_locations.count(),
            "dynamic_claims_stale": dynamic_claims_stale[:100],
            "dynamic_claims_stale_count": dynamic_claims_stale.count(),
            "needs_review": needs_review[:100],
            "needs_review_count": needs_review.count(),
            "my_review_queue": my_review_queue[:100],
            "my_review_queue_count": my_review_queue.count(),
            "overdue_reviews": overdue_reviews[:100],
            "overdue_review_count": overdue_reviews.count(),
            "unassigned_reviews": unassigned_reviews[:100],
            "unassigned_review_count": unassigned_reviews.count(),
            "reviewer_workload": reviewer_workload,
            "source_issues": source_issues[:100],
            "source_issues_count": source_issues.count(),
            "broken_sources": broken_sources[:100],
            "broken_sources_count": broken_sources.count(),
            "undated_sources": undated_sources[:100],
            "undated_sources_count": undated_sources.count(),
            "missing_taxonomy": missing_taxonomy[:100],
            "missing_taxonomy_count": missing_taxonomy.count(),
            "disconnected": disconnected[:100],
            "disconnected_count": disconnected.count(),
            "outside_virginia": outside_virginia[:100],
            "outside_virginia_count": outside_virginia.count(),
            "repeated_copy": repeated_copy[:100],
            "repeated_copy_count": repeated_copy.count(),
            "region_coverage": region_coverage,
            "type_coverage": type_coverage,
            "gap_rows": gap_rows,
            "record_type_choices": Asset.RecordType.choices,
            "open_duplicates": open_duplicates[:100],
            "open_duplicate_count": open_duplicates.count(),
            "public_source_count": public_sources.count(),
            "healthy_source_count": healthy_sources.count(),
            "unchecked_source_count": unchecked_sources.count(),
            "last_source_check": last_source_check,
        },
    )


@staff_member_required
@permission_required("assets.change_duplicatecandidate", raise_exception=True)
@require_POST
def scan_duplicates(request):
    result = sync_duplicate_candidates(restrict_peer_assets(
        Asset.objects.exclude(status=Asset.Status.ARCHIVED), request.user,
    ))
    messages.success(
        request,
        "Duplicate scan complete: "
        f"{result['detected']} candidates detected, "
        f"{result['created']} created, "
        f"{result['updated']} refreshed.",
    )
    return redirect("imports:data-quality")


def _history_events(
    history_manager,
    object_type,
    label_field,
    limit=75,
    related_fields=(),
):
    events = []
    records = history_manager.select_related("history_user", *related_fields).order_by(
        "-history_date"
    )[:limit]
    for record in records:
        changed_fields = []
        if record.history_type == "~":
            previous = record.prev_record
            if previous:
                changed_fields = [
                    change.field.replace("_", " ").title()
                    for change in record.diff_against(previous).changes
                ]
        events.append(
            {
                "date": record.history_date,
                "action": {"+": "Created", "~": "Updated", "-": "Deleted"}[record.history_type],
                "object_type": object_type,
                "object_label": (
                    label_field(record)
                    if callable(label_field)
                    else getattr(record, label_field, str(record))
                ),
                "editor": record.history_user,
                "reason": record.history_change_reason,
                "changed_fields": changed_fields,
            }
        )
    return events


@staff_member_required
@permission_required("assets.view_asset", raise_exception=True)
def audit_log(request):
    duplicate_decisions = restrict_peer_assets(
        DuplicateCandidate.history.all(), request.user,
    ).exclude(
        history_user__isnull=True,
        status=DuplicateCandidate.Status.OPEN,
    )

    def duplicate_label(record):
        left = getattr(record.left_asset, "name", None) or str(record.left_asset_id)
        right = getattr(record.right_asset, "name", None) or str(record.right_asset_id)
        return f"{left} / {right}"

    events = [
        *_history_events(restrict_peer_assets(Asset.history.all(), request.user), "Asset", "name"),
        *_history_events(
            restrict_peer_assets(Source.history.all(), request.user), "Source", "title",
        ),
        *_history_events(
            restrict_peer_assets(AssetReviewComment.history.all(), request.user),
            "Review comment", "body", limit=40,
        ),
        *_history_events(
            duplicate_decisions,
            "Duplicate review",
            duplicate_label,
            limit=40,
            related_fields=("left_asset", "right_asset"),
        ),
    ]
    events.sort(key=lambda event: event["date"], reverse=True)
    return render(request, "imports/audit_log.html", {"events": events[:200]})
