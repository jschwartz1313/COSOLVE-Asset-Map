from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


@override_settings(REQUIRE_SITE_LOGIN=True, MULTISTATE_PUBLIC=False)
class AboutGuideTests(TestCase):
    def test_existing_login_requirement_allows_regular_viewers_to_use_the_guide(self):
        response = self.client.get("/about/")
        self.assertRedirects(response, "/login/?next=%2Fabout%2F", fetch_redirect_response=False)

        self.client.force_login(get_user_model().objects.create_user("viewer"))
        guide = self.client.get("/about/")
        self.assertContains(guide, "About the Asset Map")
        self.assertContains(guide, 'href="/directory/"')
        self.assertContains(guide, 'href="/about-data/"')
        self.assertNotContains(guide, 'href="/admin/"')
        self.assertEqual(self.client.get("/states/ohio/about/").status_code, 404)

    @override_settings(REQUIRE_SITE_LOGIN=False)
    def test_guide_is_available_without_login_on_public_deployments(self):
        self.assertContains(self.client.get("/about/"), "Find assets")
