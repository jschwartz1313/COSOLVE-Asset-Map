import json
from datetime import date
from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.assets.geography import BY_CODE
from apps.assets.management.commands.seed_peer_states import TAXONOMIES
from apps.assets.models import Asset

MANIFEST = settings.BASE_DIR / "data" / "facility_profiles_2026_12_03_followup.json"
PEER_MANIFEST = settings.BASE_DIR / "data/multistate/facility_expansion_2026_12_03_starter.json"


@override_settings(REQUIRE_SITE_LOGIN=False, PUBLIC_REGION_SLUG="")
class FacilityFollowupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.corrections = json.loads(MANIFEST.read_text())["corrections"]
        for item in cls.corrections:
            evidence = {}
            if item["before"].get("test_access"):
                evidence = {
                    "test_source_url": item["add_sources"][0]["url"],
                    "test_last_verified_at": date(2026, 11, 5),
                }
            asset = Asset.objects.create(
                name=item["name"], record_type=Asset.RecordType.FACILITY,
                state="VA", status=Asset.Status.SOURCE_BACKED, visibility=Asset.Visibility.PUBLIC,
                internal_notes=f"Catalog provenance: {item['provenance']}.",
                short_description="Virginia test or manufacturing facility.",
                unmanned_systems_relevance="Facility supports uncrewed-systems projects.",
                **item["before"],
                **evidence,
            )
            for replacement in item.get("replace_sources", []):
                asset.sources.create(**replacement["source"], is_public=True)

    def apply(self):
        output = StringIO()
        call_command("apply_catalog_corrections", corrections=MANIFEST, stdout=output)
        return output.getvalue()

    def test_updates_are_idempotent_and_do_not_change_editorial_review(self):
        self.assertIn("Applied 10 catalog corrections; preserved 0 conflicts", self.apply())
        for item in self.corrections:
            asset = Asset.objects.get(name=item["name"])
            for field, value in item["after"].items():
                self.assertEqual(getattr(asset, field), value, (asset.name, field))
            for source in item["add_sources"]:
                self.assertTrue(asset.sources.filter(url=source["url"], is_public=True).exists())
            self.assertIsNone(asset.last_verified_at)
            self.assertIsNone(asset.reviewed_at)
            self.assertEqual(asset.status, Asset.Status.SOURCE_BACKED)
        self.assertIn("Applied 0 catalog corrections; preserved 0 conflicts", self.apply())

    def test_public_profile_shows_refined_use_and_facility_request(self):
        self.apply()
        asset = Asset.objects.get(name="NASA Langley Landing and Impact Research Facility")
        response = self.client.get(asset.get_absolute_url())
        self.assertContains(response, "Lift+Cruise eVTOL research")
        self.assertContains(response, "https://www.nasa.gov/langley/frontdoor/partnership-interest-form/")
        self.assertContains(response, "larc-partnerships@mail.nasa.gov")
        self.assertNotContains(response, "Editorially reviewed")

    def test_previous_landing_facility_update_can_retire_unreachable_links(self):
        item = next(
            correction for correction in self.corrections if correction.get("replace_sources")
        )
        asset = Asset.objects.get(name=item["name"])
        for field, value in item["accepted_baselines"][0].items():
            setattr(asset, field, value)
        asset.save()
        for replacement in item["replace_sources"]:
            asset.sources.create(
                title="Previous NASA publication", url=replacement["old_url"], is_public=True,
                notes=f"Catalog provenance: {item['provenance']}",
            )
        self.assertIn("Applied 10 catalog corrections; preserved 0 conflicts", self.apply())
        asset.refresh_from_db()
        self.assertEqual(asset.contact_url, item["after"]["contact_url"])
        self.assertFalse(asset.sources.filter(
            url__startswith="https://researchdirectorate.larc.nasa.gov/", is_public=True,
        ).exists())

    def test_staff_contact_and_hidden_source_decisions_are_preserved(self):
        wallops = Asset.objects.get(name="NASA Wallops Flight Facility")
        wallops.contact_url = "https://example.com/updated-wallops-intake"
        wallops.save(update_fields=["contact_url"])
        radian = Asset.objects.get(name="Radian Forge Portsmouth Manufacturing Facility")
        source = radian.sources.create(
            title="Radian Forge quality page",
            url="https://radianforge.com/quality/",
            is_public=False,
        )
        self.assertIn("Applied 8 catalog corrections; preserved 2 conflicts", self.apply())
        wallops.refresh_from_db()
        source.refresh_from_db()
        self.assertEqual(wallops.contact_url, "https://example.com/updated-wallops-intake")
        self.assertFalse(source.is_public)


@override_settings(
    REQUIRE_SITE_LOGIN=False, PUBLIC_REGION_SLUG="", MULTISTATE_PUBLIC=False,
    VIRGINIA_PRESENTATION_MODE=False, MULTISTATE_PREVIEW_USERS=("catalog-owner",),
)
class PeerFacilityExpansionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.records = json.loads(PEER_MANIFEST.read_text())["records"]
        for field, model in TAXONOMIES.items():
            for name in sorted({name for item in cls.records for name in item.get(field, [])}):
                model.objects.get_or_create(name=name)
        call_command("seed_peer_states", catalog=[PEER_MANIFEST], apply=True, stdout=StringIO())
        cls.owner = get_user_model().objects.create_superuser("catalog-owner", "owner@example.org")
        cls.viewer = get_user_model().objects.create_user("catalog-viewer")

    def test_facilities_import_once_with_sources_and_matching_precision(self):
        self.assertEqual(Asset.objects.count(), 9)
        self.assertEqual(
            Asset.objects.filter(location_method=Asset.LocationMethod.GEOCODED).count(), 7
        )
        self.assertEqual(
            Asset.objects.filter(location_method=Asset.LocationMethod.PUBLISHED).count(), 1
        )
        self.assertEqual(
            Asset.objects.filter(location_method=Asset.LocationMethod.LOCALITY).count(), 1
        )
        for item in self.records:
            asset = Asset.objects.get(state=item["state"], name=item["name"])
            self.assertEqual(asset.record_type, Asset.RecordType.FACILITY)
            self.assertEqual(asset.visibility, Asset.Visibility.INTERNAL)
            self.assertEqual(asset.sources.filter(is_public=True).count(), len(item["sources"]))
            self.assertEqual(asset.address_line, item["address_line"])
            self.assertIsNone(asset.last_verified_at)
        output = StringIO()
        call_command("seed_peer_states", catalog=[PEER_MANIFEST], apply=True, stdout=output)
        self.assertIn("Inserted 0 internal peer assets; preserved 9", output.getvalue())

    def test_peer_profiles_are_owner_only_and_not_in_the_virginia_catalog(self):
        self.client.force_login(self.viewer)
        for state_code in sorted({item["state"] for item in self.records}):
            self.assertEqual(
                self.client.get(BY_CODE[state_code].prefix + "/directory/").status_code, 404
            )
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/api/assets.geojson").json()["result_count"], 0)
        for asset in Asset.objects.all():
            response = self.client.get(BY_CODE[asset.state].prefix + asset.get_absolute_url())
            self.assertContains(response, asset.public_name)
            self.assertContains(response, asset.contact_url)
            self.assertEqual(response["Cache-Control"], "private, no-store")
