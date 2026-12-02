from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.assets.models import Asset


@override_settings(
    REQUIRE_SITE_LOGIN=False, MULTISTATE_PUBLIC=False, VIRGINIA_PRESENTATION_MODE=False,
    MULTISTATE_PREVIEW_USERS=("jschwartz",), USE_LEGACY_SITE_LAYOUT=False,
)
class DesignPreviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_superuser("jschwartz", "", None)
        cls.others = [get_user_model().objects.create_superuser(name, "", None)
                      for name in ("Ale", "Chelsea", "OtherAdmin")]
        cls.guest = get_user_model().objects.create_user("Guest")
        base = dict(record_type="facility", short_description="Documented site",
                    unmanned_systems_relevance="Testing", status="source-backed")
        cls.va = Asset.objects.create(name="Virginia facility", state="VA",
                                      visibility="public", **base)
        cls.oh = Asset.objects.create(name="Ohio facility", state="OH", visibility="internal",
                                      benchmark_starter=True, **base)

    def test_default_is_v2_for_everyone(self):
        for user in (None, self.owner, *self.others, self.guest):
            if user:
                self.client.force_login(user)
            for path in ("/map/", "/directory/", self.va.get_absolute_url()):
                page = self.client.get(path)
                self.assertContains(page, "experience-v2.css")
                self.assertNotContains(page, "experience-v3.css")
                self.assertNotContains(page, 'value="standard"')
                self.assertNotContains(page, "experience-switch")

    def test_previous_sessions_start_on_v2_until_owner_selects_beta(self):
        self.client.force_login(self.owner)
        for previous in ("standard", "2.0", "3.0"):
            session = self.client.session
            session["design_preview"] = previous
            session.save()
            page = self.client.get("/map/")
            self.assertContains(page, "experience-v2.css")
            self.assertContains(page, "Beta version")
            self.assertNotContains(page, "experience-v3.css")

    def test_others_cannot_enable_preview_even_with_old_session_or_admin_access(self):
        for user in (*self.others, self.guest):
            self.client.force_login(user)
            for experience in ("default", "beta"):
                session = self.client.session
                session["design_preview"] = experience
                session.save()
                page = self.client.get("/map/")
                self.assertContains(page, "experience-v2.css")
                self.assertNotContains(page, "experience-v3.css")
                self.assertNotContains(page, "Beta version")
                self.assertNotContains(page, "data-beta-switch")
                self.assertEqual(self.client.post("/design-preview/", {
                    "experience": experience, "next": "/map/",
                }).status_code, 404)
            self.assertEqual(self.client.get("/states/ohio/map/").status_code, 404)

    def test_beta_and_default_use_the_same_catalog_and_preserve_location(self):
        self.client.force_login(self.owner)
        path = "/states/ohio/map/?q=facility&map_basemap=topo"
        api = "/states/ohio/api/assets.geojson?q=facility"
        before = self.client.get(api).json()
        for experience in ("beta", "default"):
            response = self.client.post("/states/ohio/design-preview/", {
                "experience": experience, "next": path,
            })
            self.assertRedirects(response, path)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            page = self.client.get(path)
            for version, suffix in (("default", "v2"), ("beta", "v3")):
                assertion = self.assertContains if experience == version else self.assertNotContains
                assertion(page, f"experience-{suffix}.css")
            self.assertEqual(self.client.get(api).json(), before)
            detail = self.client.get("/states/ohio" + self.oh.get_absolute_url())
            self.assertContains(detail, '<h1>Ohio facility</h1>')
        self.assertNotIn("design_preview", self.client.session)
        self.assertEqual(Asset.objects.count(), 2)

    @override_settings(USE_LEGACY_SITE_LAYOUT=True)
    def test_legacy_layout_is_available_only_via_deployment_configuration(self):
        self.client.force_login(self.owner)
        page = self.client.get("/directory/")
        self.assertContains(page, '<span>Classification</span>')
        self.assertNotContains(page, "experience-v2.css")
        self.assertNotContains(page, "experience-v3.css")
        self.assertNotContains(page, "data-beta-switch")
        response = self.client.post("/design-preview/", {"experience": "beta"})
        self.assertEqual(response.status_code, 404)

    def test_preview_requires_post_and_does_not_redirect_to_another_site(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/design-preview/").status_code, 405)
        for destination in ("https://example.org/", "//example.org/", "javascript:alert(1)"):
            response = self.client.post("/design-preview/", {
                "experience": "beta", "next": destination,
            })
            self.assertEqual(response.url, "/map/")
        for retired_choice in ("standard", "2.0", "3.0", "unknown"):
            response = self.client.post("/design-preview/", {"experience": retired_choice})
            self.assertEqual(response.status_code, 400)
