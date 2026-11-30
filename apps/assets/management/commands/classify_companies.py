import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.assets.models import Asset

MANIFEST = "company_classification_2026_11_30.json"
CHANGE_REASON = "Separated documented private-sector companies from organizations."


def reviewed_companies():
    path = settings.BASE_DIR / "data" / MANIFEST
    return {state: {tuple(identity) for identity in rows}
            for state, rows in json.loads(path.read_text(encoding="utf-8")).items()}


class Command(BaseCommand):
    help = "Preview or apply reviewed Company classifications without changing publication status."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        apply = options["apply"]
        # A prior Company snapshot means this identity was already classified.
        # Leave any later editorial reclassification in place.
        classified = Asset.history.filter(record_type=Asset.RecordType.COMPANY).values("id")
        count = 0
        for state, identities in reviewed_companies().items():
            candidates = Asset.objects.filter(
                state=state,
                name__in={name for name, _city in identities},
                record_type=Asset.RecordType.ORGANIZATION,
            ).exclude(pk__in=classified)
            if apply:
                candidates = candidates.select_for_update()
            matches = [asset for asset in candidates if (asset.name, asset.city) in identities]
            for asset in matches:
                if apply:
                    asset.record_type = Asset.RecordType.COMPANY
                    asset._change_reason = CHANGE_REASON
                    # Persist only this choice and fire the normal history signal.
                    # Revalidating unchanged legacy fields could block a release.
                    asset.save_base(update_fields=["record_type"])
            count += len(matches)
            if matches:
                self.stdout.write(f"{state}: {len(matches)} company classification(s).")
        action = "Updated" if apply else "Would update"
        self.stdout.write(f"{action} {count} existing record(s).")
