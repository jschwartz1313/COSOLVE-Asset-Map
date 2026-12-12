"""Move catalogue context into existing profiles without deleting history."""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.assets.consolidations import catalog_consolidations, consolidation_marker
from apps.assets.management.commands.apply_catalog_corrections import (
    protected_asset,
    protected_source_history,
)
from apps.assets.models import Asset, AssetReviewComment


def source_can_be_used(asset, url):
    source = asset.sources.filter(url=url).first()
    if source and (
        not source.is_public
        or source.verification_status in {"stale", "rejected"}
        or source.has_link_issue
    ):
        return False
    return not protected_source_history(asset, url, current_exists=source is not None)


class Command(BaseCommand):
    help = "Move sourced project and course details into retained profiles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--after-corrections", action="store_true",
            help="Apply entries whose guards depend on earlier catalog corrections.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        merged = kept = 0
        for slug, entry in catalog_consolidations().items():
            if slug != entry["slug"] or (
                entry.get("after_corrections", False) != options["after_corrections"]
            ):
                continue
            child_slugs = (slug, entry["legacy_slug"]) if entry.get("legacy_slug") else (slug,)
            candidates = Asset.objects.select_for_update().filter(
                state="VA", slug__in=(*child_slugs, entry["parent"])
            ).order_by("slug")
            by_slug = {asset.slug: asset for asset in candidates}
            children = [by_slug[key] for key in child_slugs if key in by_slug]
            if len(children) > 1:
                kept += len(children)
                self.stderr.write(f"Preserved {slug}: multiple matching listings.")
                continue
            if not children:
                continue
            child, parent = children[0], by_slug.get(entry["parent"])
            marker = consolidation_marker(entry)
            if child.review_comments.filter(body=marker).exists():
                continue
            if (
                child.name != entry["name"]
                or child.record_type != entry["type"]
                or child.internal_notes != "Catalog provenance: curated-public-source."
                or child.is_vipc_portfolio
                or protected_asset(child)
                or parent is None
                or parent.record_type != entry["parent_type"]
                or parent.visibility != Asset.Visibility.PUBLIC
                or parent.status not in Asset.public_status_values()
                or not all(
                    source_can_be_used(asset, source["url"])
                    for asset in (child, parent)
                    for source in entry["sources"]
                )
            ):
                kept += 1
                self.stderr.write(f"Preserved {slug}: catalog guard did not match.")
                continue

            parent.overview = "\n\n".join(filter(None, (parent.overview.strip(), entry["summary"])))
            parent.search_aliases = "\n".join(
                dict.fromkeys([*parent.search_aliases.splitlines(), child.name, child.public_name])
            )
            parent._change_reason = "Added sourced context from a consolidated catalog listing"
            parent.save(update_fields=["overview", "search_aliases", "updated_at"])
            for source in entry["sources"]:
                parent.sources.get_or_create(
                    url=source["url"], defaults={"title": source["title"], "is_public": True}
                )

            child.status = Asset.Status.ARCHIVED
            child._change_reason = "Listing consolidated into the retained profile"
            child.save(update_fields=["status", "updated_at"])
            AssetReviewComment.objects.create(asset=child, body=marker)
            merged += 1

        self.stdout.write(f"Consolidated {merged} catalog records; preserved {kept}.")
