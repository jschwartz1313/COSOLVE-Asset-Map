from django.test import Client, SimpleTestCase, TestCase, override_settings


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
    @override_settings(PLANNED_MAINTENANCE=True, REQUIRE_SITE_LOGIN=True)
    def test_render_probe_keeps_real_database_check(self):
        with self.assertNumQueries(1) as queries:
            response = self.client.get("/health/")
        self.assertEqual(queries.captured_queries[0]["sql"].strip(), "SELECT 1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertNotIn("Retry-After", response)
