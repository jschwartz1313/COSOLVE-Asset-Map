from unittest.mock import patch

from django.db import OperationalError
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings

from apps.core.views import server_error


@override_settings(PLANNED_MAINTENANCE=True, REQUIRE_SITE_LOGIN=True)
class MaintenanceResponseTests(SimpleTestCase):
    # Database access is forbidden in SimpleTestCase, including during template rendering.
    def assert_maintenance_headers(self, response):
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Retry-After"], "300")
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertNotIn("Location", response)

    def test_page_routes_get_standalone_html(self):
        for path in ("/map/", "/login/", "/admin/", "/health/nested/", "/apiary/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assert_maintenance_headers(response)
                self.assertTemplateUsed(response, "maintenance.html")
                self.assertTemplateNotUsed(response, "base.html")
                self.assertContains(response, "<h1>Planned maintenance</h1>", status_code=503)

    def test_api_contract_including_scoped_and_slashless_routes(self):
        for path in ("/api", "/api/assets.geojson", "/states/maryland/api/assets/"):
            with self.subTest(path=path):
                response = self.client.get(path, HTTP_ACCEPT="*/*")
                self.assert_maintenance_headers(response)
                self.assertEqual(
                    response.json(), {"code": "maintenance", "retry_after_seconds": 300}
                )

    def test_submission_is_stopped_before_csrf_or_view(self):
        response = Client(enforce_csrf_checks=True).post("/suggest-update/", {"name": "test"})
        self.assert_maintenance_headers(response)

    def test_head_has_status_and_retry_but_no_body(self):
        response = self.client.head("/map/")
        self.assert_maintenance_headers(response)
        self.assertEqual(response.content, b"")

    def test_off_restores_normal_private_site_redirect(self):
        self.assert_maintenance_headers(self.client.get("/map/"))
        with override_settings(PLANNED_MAINTENANCE=False):
            response = self.client.get("/map/?maintenance=true")
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith("/login/?next="))
            self.assertNotIn("Retry-After", response)


class MaintenanceHealthTests(TestCase):
    @override_settings(DEBUG=False, REQUIRE_SITE_LOGIN=True)
    def test_database_failure_during_session_lookup_returns_standalone_responses(self):
        client = Client(raise_request_exception=False)
        client.cookies["sessionid"] = "a" * 32
        for path in ("/map/", "/login/", "/api/assets.geojson", "/states/ohio/api/assets/"):
            with self.subTest(path=path), patch(
                "django.contrib.sessions.backends.db.SessionStore.load",
                side_effect=OperationalError("private connection details"),
            ):
                response = client.get(path)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response["Retry-After"], "30")
                self.assertIn("no-store", response["Cache-Control"])
                self.assertNotIn(b"private connection details", response.content)
                if "/api/" in path:
                    self.assertEqual(response.json()["code"], "temporarily_unavailable")
                else:
                    self.assertContains(response, "temporarily unavailable", status_code=503)

    @override_settings(REQUIRE_SITE_LOGIN=True)
    def test_outage_probe_is_generic_and_not_cached(self):
        with patch("apps.core.views.connection.cursor", side_effect=OperationalError("private")):
            response = self.client.get("/health/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["Retry-After"], "30")

    def test_outage_page_needs_no_database_or_session(self):
        with self.assertNumQueries(0):
            response = server_error(RequestFactory().get("/map/"))
        self.assertContains(response, "Something went wrong", status_code=500)
        self.assertEqual(response["Cache-Control"], "no-store")

    @override_settings(PLANNED_MAINTENANCE=True, REQUIRE_SITE_LOGIN=True)
    def test_render_probe_keeps_real_database_check(self):
        with self.assertNumQueries(1) as queries:
            response = self.client.get("/health/")
        self.assertEqual(queries.captured_queries[0]["sql"].strip(), "SELECT 1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertNotIn("Retry-After", response)
