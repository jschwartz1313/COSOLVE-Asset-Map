"""Absorb course-only records into existing Virginia education profiles."""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.assets.education import consolidation_marker, course_consolidations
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
    help = "Move sourced coursework into institution profiles and archive the old listings."

    @transaction.atomic
    def handle(self, *args, **options):
        merged = kept = 0
        for course_slug, entry in course_consolidations().items():
            candidates = Asset.objects.select_for_update().filter(
                state="VA", slug__in=(course_slug, entry["parent"])
            ).order_by("slug")
            by_slug = {asset.slug: asset for asset in candidates}
            course, parent = by_slug.get(course_slug), by_slug.get(entry["parent"])
            marker = consolidation_marker(entry["parent"])
            if course is None or course.review_comments.filter(body=marker).exists():
                continue
            if (
                course.name != entry["course_name"]
                or course.record_type != Asset.RecordType.PROGRAM
                or course.internal_notes != "Catalog provenance: curated-public-source."
                or course.is_vipc_portfolio
                or protected_asset(course)
                or parent is None
                or parent.record_type != Asset.RecordType.UNIVERSITY
                or parent.visibility != Asset.Visibility.PUBLIC
                or parent.status not in Asset.public_status_values()
                or not all(
                    source_can_be_used(asset, source["url"])
                    for asset in (course, parent)
                    for source in entry["sources"]
                )
            ):
                kept += 1
                self.stderr.write(f"Preserved {course_slug}: catalog guard did not match.")
                continue

            parent.overview = "\n\n".join(filter(None, (parent.overview.strip(), entry["summary"])))
            parent.search_aliases = "\n".join(
                dict.fromkeys([*parent.search_aliases.splitlines(), course.name])
            )
            parent._change_reason = "Consolidated sourced coursework into the college profile"
            parent.save(update_fields=["overview", "search_aliases", "updated_at"])
            for source in entry["sources"]:
                parent.sources.get_or_create(
                    url=source["url"], defaults={"title": source["title"], "is_public": True}
                )

            course.status = Asset.Status.ARCHIVED
            course._change_reason = "Course details now appear on the college profile"
            course.save(update_fields=["status", "updated_at"])
            AssetReviewComment.objects.create(asset=course, body=marker)
            merged += 1

        self.stdout.write(f"Consolidated {merged} college course records; preserved {kept}.")
