"""Apply reviewed catalog changes only while their original values still match."""

import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import DecimalField

from apps.assets.discovery import IDENTITY_FIELDS, LOCATION_EVIDENCE_FIELDS, TEST_SPEC_FIELDS
from apps.assets.models import Asset, AssetReviewComment
from apps.catalog.models import Capability, MissionArea, PlatformDomain, Region, StrategicCategory
from apps.sources.models import Source

PREFIX = "Catalog correction:"
CONFLICT_PREFIX = "Catalog correction conflict:"
TAXONOMY_FIELDS = {
    "capabilities": Capability,
    "missions": MissionArea,
    "platform_domains": PlatformDomain,
    "strategic_categories": StrategicCategory,
}
ALLOWED_FIELDS = {
    *IDENTITY_FIELDS,
    *LOCATION_EVIDENCE_FIELDS,
    *TEST_SPEC_FIELDS,
    "record_type",
    "address_line",
    "city",
    "postal_code",
    "latitude",
    "longitude",
    "location_precision",
    "region",
    "website_url",
    "contact_url",
    "contact_text",
    "contact_phone",
    "contact_email",
    "overview",
    "short_description",
    "unmanned_systems_relevance",
    "activity_source_url",
    "activity_status",
    "current_activity",
    "partnership_opportunities",
    "activity_last_verified_at",
    "owner_operator",
    "development_status",
    "development_notes",
    "infrastructure_access",
    "development_source_url",
    "development_last_verified_at",
}


def same_value(current, expected):
    if isinstance(current, date):
        return current.isoformat() == expected
    if isinstance(current, list) and isinstance(expected, list):
        return sorted(current) == sorted(expected)
    if isinstance(current, Decimal):
        try:
            return current == Decimal(str(expected)).quantize(Decimal("0.000001"))
        except (InvalidOperation, TypeError, ValueError):
            return False
    return current == expected or current in (None, "") and expected in (None, "")


def current_value(asset, field):
    if field in TAXONOMY_FIELDS:
        return list(getattr(asset, field).values_list("name", flat=True))
    return asset.region.name if field == "region" and asset.region_id else getattr(asset, field)


def protected_asset(asset):
    return bool(
        asset.visibility != Asset.Visibility.PUBLIC
        or asset.status not in Asset.public_status_values()
        or asset.reviewed_by_id
        or asset.review_assignee_id
        or asset.review_due_at
        or asset.history.filter(history_user_id__isnull=False).exists()
        or asset.review_comments.filter(author_id__isnull=False).exists()
    )


def review_only_catalog_repair(asset, item):
    """Match only pinned corrections for unchanged, previously reviewed imports."""
    if (
        asset.visibility != Asset.Visibility.PUBLIC
        or asset.status not in Asset.public_status_values()
        or asset.review_assignee_id
        or asset.review_due_at
    ):
        return False
    # Pin the full item, including its accepted baselines. The ordinary
    # correction key deliberately ignores those and is not sufficient here.
    digest = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
    if (
        digest == "6c5cad7541557d025d9281c3bd9559b484431d1483eee75cc1248170b88bd71b"
        and asset.slug == "accomack-county"
        and asset.record_type == Asset.RecordType.INFRASTRUCTURE
        and asset.city == "Melfa"
    ):
        legacy = item["accepted_baselines"][-1]
        history_fields = {"included_fields": set(legacy)}
    elif (
        digest == "7106dd8ec4726c8f418456a256470aef5cc450a56133ee0e819c809828936cec"
        and asset.slug == "hampton-roads-mobility-innovation-center"
        and asset.record_type == Asset.RecordType.OPERATING_ENVIRONMENT
        and asset.city == "Newport News"
        and not asset.review_comments.filter(author_id__isnull=False).exists()
    ):
        legacy = item["before"]
        workflow = {
            "reviewed_by", "reviewed_at", "review_notes", "last_verified_at",
            "published_at", "updated_at", "status",
        }
        history_fields = {"excluded_fields": workflow}
    else:
        return False
    if not all(same_value(current_value(asset, k), v) for k, v in legacy.items()):
        return False
    # A verification toggle is not a field edit. Even a reverted staff change
    # to the profile or its platform tags requires manual reconciliation.
    for revision in asset.history.filter(history_user_id__isnull=False):
        previous = revision.prev_record
        if not previous or revision.diff_against(previous, **history_fields).changes:
            return False
    return True


def protected_source_history(asset, url, *, current_exists):
    history = Source.history.filter(asset_id=asset.pk, url=url)
    # A missing URL with prior history was deleted or changed. Absence of an
    # attributed actor is not permission to restore retired evidence.
    return history.filter(history_type="-").exists() or (
        not current_exists and history.exists()
    )


def history_reason(instance, reason):
    maximum = instance.history.model._meta.get_field("history_change_reason").max_length
    return reason[:maximum] if maximum else reason


def correction_key(item):
    # Recognizing an older baseline must not replay a previously approved change.
    identity = {name: value for name, value in item.items() if name != "accepted_baselines"}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:20]


def review_required_names():
    path = settings.BASE_DIR / "data" / "asset_corrections_2026_09_04.json"
    if not path.exists():
        return set()
    return {
        item["name"]
        for item in json.loads(path.read_text()).get("corrections", [])
        if item.get("review_required")
    }


class Command(BaseCommand):
    help = "Apply baseline-guarded catalog corrections without replacing later staff edits."

    def add_arguments(self, parser):
        parser.add_argument(
            "--corrections",
            type=Path,
            default=settings.BASE_DIR / "data" / "asset_corrections_2026_09_04.json",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        manifest = json.loads(options["corrections"].read_text())
        final_values = {}
        for item in manifest.get("corrections", []):
            final_values.setdefault(item["name"], {}).update(item.get("after", {}))
        applied = skipped = 0
        for item in manifest.get("corrections", []):
            before, after = item.get("before", {}), item.get("after", {})
            archive = item.get("archive_out_of_scope", False)
            if not isinstance(archive, bool) or (
                archive and (not before or item.get("review_required"))
            ):
                raise CommandError(f"Invalid scope decision for {item['name']}")
            if set(before) != set(after) or not set(after) <= ALLOWED_FIELDS | set(TAXONOMY_FIELDS):
                raise CommandError(f"Invalid correction fields for {item['name']}")
            accepted_baselines = item.get("accepted_baselines", [])
            if not isinstance(accepted_baselines, list) or any(
                not isinstance(baseline, dict) or set(baseline) != set(before)
                for baseline in accepted_baselines
            ):
                raise CommandError(f"Invalid accepted baselines for {item['name']}")
            matches = list(Asset.objects.select_for_update().filter(name=item["name"], state="VA"))
            key = correction_key(item)
            if len(matches) != 1:
                self.stdout.write(f"Preserved correction {key}; no unique Virginia match.")
                skipped += 1
                continue
            asset = matches[0]
            marker = f"{PREFIX} {key}"
            if asset.review_comments.filter(body__startswith=marker).exists():
                continue
            if (
                asset.internal_notes != f"Catalog provenance: {item['provenance']}."
                or (protected_asset(asset) and not review_only_catalog_repair(asset, item))
                or (archive and asset.is_vipc_portfolio)
            ):
                self.stdout.write(f"Preserved correction {key}; catalog ownership guard.")
                skipped += 1
                continue
            # Treat location/text groups atomically: never combine staff and catalog coordinates.
            current = {field: current_value(asset, field) for field in before}
            differences = min(
                (
                    [
                        field for field, value in baseline.items()
                        if not same_value(current[field], value)
                    ]
                    for baseline in [before, *accepted_baselines]
                ),
                key=len,
            )
            already_current = all(
                same_value(current[field], final_values[item["name"]][field])
                for field in after
            )
            baseline_matches = not differences
            if not baseline_matches and (archive or not already_current):
                # Only log the manifest key and field names, never staff-entered values.
                self.stdout.write(
                    f"Preserved correction {key}; closest baseline differs on: "
                    + ", ".join(sorted(differences))
                )
                conflict_marker = f"{CONFLICT_PREFIX} {key}"
                if not asset.review_comments.filter(body__startswith=conflict_marker).exists():
                    AssetReviewComment.objects.create(
                        asset=asset,
                        body=(
                            f"{conflict_marker}\n"
                            "Preserved values that differ from the correction baseline."
                        ),
                    )
                skipped += 1
                continue
            replacements = []
            source_conflict = False
            for replacement in item.get("replace_sources", []):
                old_matches = list(
                    asset.sources.select_for_update().filter(url=replacement["old_url"])
                )
                if (
                    len(old_matches) > 1
                    or protected_source_history(
                        asset, replacement["old_url"], current_exists=bool(old_matches)
                    )
                ):
                    source_conflict = True
                    break
                old = old_matches[0] if old_matches else None
                if (
                    old is None
                    and not asset.sources.filter(url=replacement["source"]["url"]).exists()
                ):
                    source_conflict = True
                    break
                expected_notes = replacement.get(
                    "old_notes", f"Catalog provenance: {item['provenance']}"
                )
                if old and (
                    old.notes != expected_notes
                    or not old.is_public
                    or old.history.filter(history_user_id__isnull=False).exists()
                ):
                    source_conflict = True
                    break
                replacements.append((old, replacement["source"]))
            # Do not expose a replacement that a staff member has deliberately hidden/rejected.
            new_sources = item.get("add_sources", []) + [x[1] for x in replacements]
            for data in new_sources:
                existing_matches = list(asset.sources.select_for_update().filter(url=data["url"]))
                if (
                    len(existing_matches) > 1
                    or protected_source_history(
                        asset, data["url"], current_exists=bool(existing_matches)
                    )
                ):
                    source_conflict = True
                    break
                existing = existing_matches[0] if existing_matches else None
                if existing and (
                    not existing.is_public
                    or existing.verification_status in {"stale", "rejected"}
                    or existing.link_review_status == Source.LinkReviewStatus.NEEDS_REPLACEMENT
                ):
                    source_conflict = True
            if source_conflict:
                self.stdout.write(f"Preserved correction {key}; source guard did not match.")
                conflict_marker = f"{CONFLICT_PREFIX} {key}"
                if not asset.review_comments.filter(body__startswith=conflict_marker).exists():
                    AssetReviewComment.objects.create(
                        asset=asset,
                        body=(
                            f"{conflict_marker}\n"
                            "Preserved an ambiguous or staff-managed source decision."
                        ),
                    )
                skipped += 1
                continue
            changed_values = after if baseline_matches else {}
            for field, value in changed_values.items():
                if field in TAXONOMY_FIELDS:
                    continue
                if field == "region":
                    asset.region = Region.objects.get(name=value)
                else:
                    model_field = asset._meta.get_field(field)
                    if isinstance(model_field, DecimalField) and value is not None:
                        value = Decimal(str(value))
                    setattr(asset, field, model_field.to_python(value))
            scalar_fields = set(changed_values) - set(TAXONOMY_FIELDS)
            if archive:
                asset.status = Asset.Status.ARCHIVED
                scalar_fields.add("status")
            if item.get("review_required"):
                asset.status = Asset.Status.SOURCE_BACKED
                asset.last_verified_at = None
                asset.reviewed_at = None
                asset.reviewed_by = None
                asset.published_at = None
                if asset.review_priority == Asset.ReviewPriority.NORMAL:
                    asset.review_priority = Asset.ReviewPriority.HIGH
                if not asset.review_notes:
                    asset.review_notes = item["reason"]
                scalar_fields.update(
                    {
                        "status",
                        "last_verified_at",
                        "reviewed_at",
                        "reviewed_by",
                        "published_at",
                        "review_priority",
                        "review_notes",
                    }
                )
            if scalar_fields:
                asset._change_reason = history_reason(asset, item["reason"])
                asset.save(update_fields=[*scalar_fields, "updated_at"])
            for field in set(changed_values) & set(TAXONOMY_FIELDS):
                model = TAXONOMY_FIELDS[field]
                getattr(asset, field).set([model.objects.get(name=name) for name in after[field]])
            for data in new_sources:
                asset.sources.get_or_create(
                    url=data["url"],
                    defaults={
                        "title": data["title"],
                        "is_public": True,
                        "notes": f"Catalog provenance: {item['provenance']}",
                    },
                )
            for old, data in replacements:
                if old and old.url != data["url"]:
                    # Retain the obsolete record and its history for staff instead of deleting it.
                    old.is_public = False
                    old.verification_status = "stale"
                    old.link_review_status = Source.LinkReviewStatus.NEEDS_REPLACEMENT
                    old.link_review_notes = (
                        f"Superseded on {manifest['reviewed_at']}: {data['url']}"
                    )
                    old._change_reason = history_reason(old, item["reason"])
                    old.save()
            AssetReviewComment.objects.create(
                asset=asset,
                body=f"{marker}\n{manifest['reviewed_at']}: {item['reason']}",
            )
            for conflict in asset.review_comments.filter(
                body__startswith=f"{CONFLICT_PREFIX} {key}\n",
                author_id__isnull=True,
            ):
                conflict.body = (
                    conflict.body.replace(
                        CONFLICT_PREFIX,
                        "Catalog correction conflict resolved:",
                        1,
                    )
                    + f"\nResolved after successful correction on {manifest['reviewed_at']}."
                )
                conflict.save(update_fields=["body"])
            applied += 1
        self.stdout.write(f"Applied {applied} catalog corrections; preserved {skipped} conflicts.")
