import csv
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.assets.models import Asset, SavedView


@override_settings(
    REQUIRE_SITE_LOGIN=False, MULTISTATE_PUBLIC=False, MULTISTATE_PREVIEW_USERS=("owner",),
    VIRGINIA_PRESENTATION_MODE=False,
)
class LocalityDeliverablesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.owner = users.objects.create_superuser("owner", password="test")
        cls.staff = users.objects.create_user("staff", is_staff=True)
        cls.staff.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="assets", codename__in={"view_asset", "can_export_asset"},
        ))
        cls.readonly = users.objects.create_user("reader", is_staff=True)
        cls.readonly.user_permissions.add(Permission.objects.get(
            content_type__app_label="assets", codename="view_asset",
        ))
        base = dict(
            record_type="facility", status="source-backed", visibility="public",
            short_description="Catalog example.", unmanned_systems_relevance="Research test fixture.",
        )
        Asset.objects.create(name="First facility", city="Virginia Beach", **base)
        Asset.objects.create(name="Second facility", city="Norfolk", **base)
        Asset.objects.create(name="Private facility", city="Private locality",
                             **{**base, "visibility": "internal"})
        Asset.objects.create(name="Peer facility", city="London", state="OH",
                             benchmark_starter=True, **{**base, "visibility": "internal"})

    def test_locality_matches_scoped_catalog_field_not_text_or_private_records(self):
        params = {"locality": "virginia beach"}
        response = self.client.get(reverse("api:asset-geojson"), params)
        self.assertEqual(response.json()["result_count"], 1)
        self.assertEqual(response.json()["active_filters"], params)
        self.assertEqual(response.json()["features"][0]["properties"]["name"], "First facility")
        response = self.client.get(reverse("core:directory"), params)
        self.assertContains(response, "First facility")
        self.assertNotContains(response, "Second facility")
        self.assertNotContains(response, "Private locality")
        self.assertEqual(
            self.client.get(reverse("api:filter-values")).json()["localities"],
            ["Norfolk", "Virginia Beach"],
        )
        self.assertEqual(self.client.get("/states/ohio/api/filters/").status_code, 404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/states/ohio/api/filters/").json()["localities"], ["London"])

    def test_locality_filter_carries_through_filtered_csv_and_saved_view(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("imports:export"), {"locality": "Norfolk"})
        self.assertContains(response, "Second facility")
        self.assertNotContains(response, "First facility")
        view = SavedView(owner=self.staff, name="Virginia Beach",
                         view_type="map", query_string="locality=Virginia+Beach&map_layers=assets,state,localities")
        view.full_clean()

    def test_coverage_download_keeps_staff_and_peer_boundaries(self):
        path = reverse("imports:data-quality") + "?download=coverage"
        self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(self.readonly)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.staff)
        response = self.client.get(path)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        rows = list(csv.DictReader(response.content.decode().splitlines()))
        self.assertTrue(any(row["Group"] == "Locality" and row["Name"] == "Norfolk" for row in rows))
        self.assertEqual({row["Inventory"] for row in rows}, {"VA"})


class LocalityGeometryTests(SimpleTestCase):
    def test_generated_overlay_contains_virginia_places_only(self):
        path = Path(settings.BASE_DIR) / "static/data/virginia-localities.geojson"
        document = json.loads(path.read_text())
        features = document["features"]
        self.assertGreater(len(features), 500)
        self.assertEqual({feature["properties"]["kind"] for feature in features},
                         {"census-designated", "incorporated"})
        self.assertEqual(len(features), len({feature["properties"]["GEOID"] for feature in features}))
        for feature in features:
            self.assertTrue(feature["properties"]["GEOID"].startswith("51"))
            self.assertIn(feature["geometry"]["type"], {"Polygon", "MultiPolygon"})


@override_settings(VIRGINIA_AIMS_LANDING=False, VIRGINIA_AIMS_RESOURCES=(
    ("Opportunity Brief", ""), ("Events", "https://vipc.org/events/"),
))
class AimsLandingTests(TestCase):
    @override_settings(REQUIRE_SITE_LOGIN=True)
    def test_preview_does_not_bypass_site_sign_in(self):
        self.assertRedirects(self.client.get("/virginia-aims/"), "/login/?next=%2Fvirginia-aims%2F",
                             fetch_redirect_response=False)

    @override_settings(REQUIRE_SITE_LOGIN=False)
    def test_preview_links_only_configured_resources_and_does_not_replace_map(self):
        self.assertContains(self.client.get("/"), "data-map-app")
        preview = self.client.get("/virginia-aims/")
        self.assertContains(preview, "Open the asset map")
        self.assertContains(preview, "https://vipc.org/events/")
        self.assertNotContains(preview, "Opportunity Brief")

    @override_settings(REQUIRE_SITE_LOGIN=False, VIRGINIA_AIMS_LANDING=True)
    def test_launch_landing_and_map_can_share_virginia_hostname(self):
        self.assertContains(self.client.get("/"), "Open the asset map")
        map_response = self.client.get("/map/")
        self.assertContains(map_response, "data-map-app")
        self.assertContains(map_response, 'aria-label="Virginia AIMS home"')
        self.assertContains(map_response, "Locality boundaries")
