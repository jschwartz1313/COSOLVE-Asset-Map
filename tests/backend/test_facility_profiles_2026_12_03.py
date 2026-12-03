import json
from datetime import date
from io import StringIO

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase

from apps.assets.models import Asset


MANIFEST = settings.BASE_DIR / "data" / "facility_profiles_2026_12_03.json"


class FacilityProfileCorrectionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.corrections = json.loads(MANIFEST.read_text())["corrections"]
        for item in cls.corrections:
            evidence = {}
            if item["before"].get("test_access"):
                evidence = {
                    "test_source_url": item["add_sources"][0]["url"],
                    "test_last_verified_at": date(2026, 11, 10),
                }
            Asset.objects.create(
                name=item["name"], record_type=Asset.RecordType.FACILITY,
                state="VA", status=Asset.Status.SOURCE_BACKED, visibility=Asset.Visibility.PUBLIC,
                internal_notes=f"Catalog provenance: {item['provenance']}.",
                short_description="Documented Virginia facility.",
                unmanned_systems_relevance="Facility supports uncrewed-systems projects.",
                **item["before"],
                **evidence,
            )

    def apply(self):
        output = StringIO()
        call_command("apply_catalog_corrections", corrections=MANIFEST, stdout=output)
        return output.getvalue()

    def test_profiles_are_idempotent_and_keep_review_state(self):
        self.assertIn("Applied 5 catalog corrections; preserved 0 conflicts", self.apply())
        for item in self.corrections:
            asset = Asset.objects.get(name=item["name"])
            for field, value in item["after"].items():
                self.assertEqual(getattr(asset, field), value)
            for source in item["add_sources"]:
                self.assertTrue(asset.sources.filter(url=source["url"], is_public=True).exists())
            self.assertEqual(asset.status, Asset.Status.SOURCE_BACKED)
            self.assertIsNone(asset.last_verified_at)
        self.assertIn("Applied 0 catalog corrections; preserved 0 conflicts", self.apply())

    def test_different_contact_is_preserved(self):
        asset = Asset.objects.get(name="Zenith Aerotech")
        asset.contact_url = "https://example.com/current-contact"
        asset.save(update_fields=["contact_url"])
        self.assertIn("Applied 4 catalog corrections; preserved 1 conflicts", self.apply())
        asset.refresh_from_db()
        self.assertEqual(asset.contact_url, "https://example.com/current-contact")
