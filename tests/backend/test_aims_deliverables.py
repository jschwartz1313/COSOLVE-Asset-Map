import csv
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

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
        cls.viewer = users.objects.create_user("viewer")
        cls.unprivileged_staff = users.objects.create_user("staff_without_assets", is_staff=True)
        base = dict(
            record_type="facility",
            status="source-backed",
            visibility="public",
            short_description="Catalog example.",
            unmanned_systems_relevance="Research test fixture.",
        )
        Asset.objects.create(
            name="First facility",
            city="Virginia Beach",
            reviewed_at=timezone.now(),
            reviewed_by=cls.owner,
            last_verified_at=timezone.localdate(),
            published_at=timezone.now(),
            **{**base, "status": "published"},
        )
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
        self.assertEqual(
            self.client.get("/states/ohio/api/filters/").json()["localities"], ["London"]
        )

    def test_locality_filter_carries_through_filtered_csv_and_saved_view(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("imports:export"), {"locality": "Norfolk"})
        self.assertContains(response, "Second facility")
        self.assertNotContains(response, "First facility")
        view = SavedView(
            owner=self.staff,
            name="Virginia Beach",
            view_type="map",
            query_string="locality=Virginia+Beach&map_layers=assets,state,localities",
        )
        view.full_clean()

    def test_full_export_links_follow_staff_permissions_and_mfa(self):
        for user in (self.viewer, self.readonly, self.staff):
            self.client.force_login(user)
            for path in ("/map/", "/directory/"):
                with self.subTest(path=path, user=user):
                    response = self.client.get(path)
                    self.assertEqual(b"Export CSV" in response.content, user == self.staff)
            if user == self.readonly:
                self.assertEqual(self.client.get(reverse("imports:export")).status_code, 403)
        with override_settings(REQUIRE_STAFF_MFA=True):
            for path in ("/map/", "/directory/"):
                self.assertNotContains(self.client.get(path), "Export CSV")
            self.assertEqual(self.client.get(reverse("imports:export")).status_code, 403)

    def test_coverage_download_keeps_staff_and_peer_boundaries(self):
        path = reverse("imports:data-quality") + "?download=coverage"
        self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(self.readonly)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.staff)
        response = self.client.get(path)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        rows = list(csv.DictReader(response.content.decode().splitlines()))
        self.assertTrue(
            any(row["Group"] == "Locality" and row["Name"] == "Norfolk" for row in rows)
        )
        self.assertEqual({row["Inventory"] for row in rows}, {"VA"})

    def test_staff_verification_filters_map_directory_api_and_filtered_csv(self):
        self.client.force_login(self.staff)
        verified = {"verification": "verified"}
        result = self.client.get(reverse("api:asset-geojson"), verified)
        self.assertEqual(result.json()["active_filters"], verified)
        self.assertEqual(
            [feature["properties"]["name"] for feature in result.json()["features"]],
            ["First facility"],
        )
        self.assertIn("no-store", result["Cache-Control"])
        map_page = self.client.get("/map/", verified)
        self.assertContains(map_page, "data-allow-verification-filter")
        self.assertNotContains(map_page, 'name="verification"')
        directory = self.client.get("/directory/", {"verification": "pending"})
        self.assertNotContains(directory, 'name="verification"')
        self.assertContains(directory, "Second facility")
        self.assertNotContains(directory, "First facility")
        exported = self.client.get(reverse("imports:export"), verified)
        self.assertContains(exported, "First facility")
        self.assertNotContains(exported, "Second facility")
        SavedView(owner=self.staff, view_type="map", name="Reviewed",
                  query_string="verification=verified&locality=Virginia+Beach").full_clean()

    def test_unauthorized_users_cannot_infer_review_status_by_filtering(self):
        for user in (None, self.viewer, self.unprivileged_staff):
            with self.subTest(user=user):
                if user is not None:
                    self.client.force_login(user)
                params = {"verification": "verified"}
                result = self.client.get(reverse("api:asset-geojson"), params).json()
                self.assertEqual(result["result_count"], 2)
                self.assertNotIn("verification", result["active_filters"])
                self.assertNotIn("verification", self.client.get("/api/filters/").json())
                map_page = self.client.get("/map/", params)
                self.assertNotContains(map_page, "data-allow-verification-filter")
                self.assertNotContains(map_page, 'name="verification"')
                self.assertNotContains(
                    self.client.get("/directory/", params), "Editorially verified"
                )

    def test_staff_guide_offers_only_approved_project_docs(self):
        path = reverse("imports:staff-guide")
        self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(self.unprivileged_staff)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.readonly)
        self.assertContains(self.client.get(path), "Data dictionary")
        download_path = reverse("imports:staff-document", args=("data_dictionary.md",))
        response = self.client.get(download_path)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn(b"# Data dictionary", b"".join(response.streaming_content))
        unrelated = reverse("imports:staff-document", args=("deployment.md",))
        self.assertEqual(self.client.get(unrelated).status_code, 404)


class LocalityGeometryTests(SimpleTestCase):
    def test_generated_overlay_contains_virginia_places_only(self):
        path = Path(settings.BASE_DIR) / "static/data/virginia-localities.geojson"
        document = json.loads(path.read_text())
        features = document["features"]
        self.assertGreater(len(features), 500)
        self.assertEqual({feature["properties"]["kind"] for feature in features},
                         {"census-designated", "incorporated"})
        self.assertEqual(
            len(features), len({feature["properties"]["GEOID"] for feature in features})
        )
        for feature in features:
            self.assertTrue(feature["properties"]["GEOID"].startswith("51"))
            self.assertIn(feature["geometry"]["type"], {"Polygon", "MultiPolygon"})


class StandaloneMapTests(TestCase):
    @override_settings(REQUIRE_SITE_LOGIN=True)
    def test_direct_map_link_remains_private(self):
        self.assertRedirects(self.client.get("/map/"), "/login/?next=%2Fmap%2F",
                             fetch_redirect_response=False)

    @override_settings(REQUIRE_SITE_LOGIN=False)
    def test_map_is_home_and_retired_landing_page_only_redirects(self):
        self.assertContains(self.client.get("/"), "data-map-app")
        self.assertRedirects(self.client.get("/virginia-aims/"), "/map/")
