import os
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from allauth.account.signals import authentication_step_completed
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    generate_totp_secret,
    hotp_value,
    yield_hotp_counters_from_time,
)
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.core.cache.backends.redis import RedisCache
from django.core.management import CommandError, call_command
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from redis.exceptions import ConnectionError as RedisConnectionError

from apps.core.request_security import (
    STAFF_MFA_SESSION_KEY,
    RequestSizeMiddleware,
    rate_identity,
    take_request_budget,
)


@override_settings(
    REQUIRE_SITE_LOGIN=False,
    PROTECT_BROWSER_RESPONSES=True,
    ENABLE_REQUEST_BUDGETS=True,
    ALLAUTH_TRUSTED_PROXY_COUNT=0,
    REQUEST_BUDGETS={"browse": (2, 60), "submission": (1, 60), "account": (2, 300)},
)
class RequestSecurityTests(TestCase):
    def setUp(self):
        for backend in (cache, caches["request_budget_fallback"]):
            backend.clear()
            self.addCleanup(backend.clear)
        self.clock = patch("apps.core.request_security.time.time", return_value=6007)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)

    def test_api_budget_is_shared_across_endpoints_and_reopens_at_boundary(self):
        for path in ("/api/filters/", "/directory/"):
            self.assertEqual(self.client.get(path).status_code, 200)
        response = self.client.get("/api/assets.geojson")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json(), {"code": "rate_limited", "retry_after_seconds": 53})
        self.assertEqual(response["Retry-After"], "53")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(self.client.get("/health/").status_code, 200)
        self.assertEqual(self.client.get(
            "/api/assets.geojson", REMOTE_ADDR="192.0.2.10",
        ).status_code, 200)
        self.now.return_value = 6060
        self.assertEqual(self.client.get("/api/assets.geojson").status_code, 200)

    @override_settings(REQUIRE_SITE_LOGIN=True, PRIVATE_SHARED_VIEWER_USERNAME="demo")
    def test_shared_viewer_reads_have_session_and_aggregate_limits(self):
        user = get_user_model().objects.create_user("demo")
        clients = [Client() for _ in range(6)]
        for client in clients:
            client.force_login(user)
        for client in clients[:5]:
            for path in ("/map/", "/api/assets.geojson"):
                self.assertEqual(client.get(path).status_code, 200)
            self.assertEqual(client.get("/directory/").status_code, 429)
        self.assertEqual(clients[5].get("/map/").status_code, 429)
        self.now.return_value = 6060
        self.assertEqual(clients[5].get("/map/").status_code, 200)
        self.assertNotEqual(clients[0].post("/suggest-update/").status_code, 429)
        self.assertEqual(clients[1].post("/suggest-update/").status_code, 429)

    @override_settings(PRIVATE_SHARED_VIEWER_USERNAME="demo")
    def test_shared_viewer_exception_is_private_and_never_for_staff(self):
        user = get_user_model().objects.create_user("demo")
        for private, staff in [(False, False), (True, True)]:
            with self.subTest(private=private), override_settings(REQUIRE_SITE_LOGIN=private):
                cache.clear()
                user.is_staff = staff
                user.save()
                for expected in (200, 200, 429):
                    client = Client()
                    client.force_login(user)
                    self.assertEqual(client.get("/map/").status_code, expected)

    def test_paths_form_sizes_and_filter_complexity_are_bounded(self):
        self.assertEqual(self.client.get("/directory/?q=" + "x" * 8192).status_code, 414)
        self.assertEqual(self.client.get("/" + "x" * 2048).status_code, 414)
        response = self.client.post(
            "/suggest-update/", b"x" * (64 * 1024 + 1),
            content_type="application/x-www-form-urlencoded",
        )
        self.assertEqual(response.status_code, 413)
        response = self.client.get("/api/assets/", {"capability": ["value"] * 51})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result_count"], 0)

    def test_search_and_profile_pages_only_accept_read_methods(self):
        for path in ("/", "/map/", "/directory/", "/test-sites/", "/manufacturing/",
                     "/regions/compare/", "/assets/example/", "/health/"):
            with self.subTest(path=path), self.assertNumQueries(0):
                response = self.client.post(path)
                self.assertEqual(response.status_code, 405)
                self.assertEqual(response["Allow"], "GET, HEAD")

    def test_public_forms_also_share_the_read_budget(self):
        self.client.get("/suggest-update/")
        self.client.get("/operator-review/" + str(uuid4()) + "/")
        self.assertEqual(self.client.get("/saved-views/").status_code, 429)
        self.assertEqual(self.client.get("/health/").status_code, 200)

    def test_forms_keep_csrf_protection_and_have_a_submission_budget(self):
        secure_client = Client(enforce_csrf_checks=True)
        self.assertEqual(secure_client.post(
            "/suggest-update/", REMOTE_ADDR="192.0.2.3",
        ).status_code, 403)
        self.assertEqual(self.client.post("/suggest-update/").status_code, 200)
        self.assertEqual(self.client.post("/suggest-update/").status_code, 429)

    def test_declared_body_limits_run_before_reading_the_request(self):
        from django.http import HttpResponse

        check = RequestSizeMiddleware(lambda request: HttpResponse(status=204))
        cases = [
            ("/map/", 65537, 413), ("/admin/login/", 65537, 413),
            ("/admin/imports/preview/", 2 * 1024**2 + 1024, 204),
            ("/states/ohio/admin/imports/preview/", 3 * 1024**2 + 1, 413),
        ]
        for path, declared, expected in cases:
            request = RequestFactory().post(path)
            request.META["CONTENT_LENGTH"] = str(declared)
            with self.subTest(path=path):
                self.assertEqual(check(request).status_code, expected)

    def test_protection_headers_block_inline_scripts_and_private_caching(self):
        response = self.client.get("/login/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("script-src 'self';", response["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])
        self.assertIn("geolocation=()", response["Permissions-Policy"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")
        with override_settings(REQUIRE_SITE_LOGIN=True):
            response = self.client.get("/api/assets.geojson")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_cache_outage_keeps_reads_available_but_pauses_writes(self):
        with patch("apps.core.request_security.cache.add", side_effect=[
            RedisConnectionError, TimeoutError, RedisConnectionError, TimeoutError,
        ]):
            with self.assertLogs("apps.core.request_security", "ERROR") as logs:
                self.assertEqual(self.client.get("/api/assets.geojson").status_code, 200)
                self.assertEqual(self.client.get("/api/assets.geojson").status_code, 429)
                self.assertEqual(self.client.post("/suggest-update/").status_code, 503)
                self.assertEqual(self.client.post("/login/").status_code, 503)
            self.assertEqual(len(logs.output), 1)

    def test_identity_uses_only_the_configured_proxy_and_groups_ipv6(self):
        request = RequestFactory().get("/", REMOTE_ADDR="192.0.2.4", HTTP_X_FORWARDED_FOR=(
            "192.0.2.10, 2001:db8:2:1::51, 192.0.2.3"
        ))
        request.user = self.client.get("/").wsgi_request.user
        self.assertEqual(rate_identity(request, "browse"), "192.0.2.4")
        with override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=2):
            self.assertEqual(rate_identity(request, "browse"), "2001:db8:2:1::")

    @override_settings(REQUIRE_STAFF_MFA=True)
    def test_admin_requires_an_enrolled_factor_and_a_verified_session(self):
        user = get_user_model().objects.create_superuser("security-owner", password=None)
        self.client.force_login(user)
        self.assertContains(self.client.get("/admin/"), "Two-factor sign-in", status_code=403)
        factor = Authenticator.objects.create(user=user, type=Authenticator.Type.TOTP, data={})
        self.assertEqual(self.client.get("/admin/").status_code, 403)

        request = self.client.get("/login/").wsgi_request
        authentication_step_completed.send(
            sender=type(user), request=request, method="mfa", user=user,
        )
        self.assertEqual(request.session[STAFF_MFA_SESSION_KEY], str(user.pk))
        request.session.save()
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        factor.delete()
        self.assertEqual(self.client.get("/admin/").status_code, 403)

    @override_settings(
        REQUIRE_STAFF_MFA=True, REQUIRE_SITE_LOGIN=True,
        PRIVATE_OPTIONAL_MFA_OWNER="preview-owner",
    )
    def test_optional_enrollment_is_limited_to_the_private_unenrolled_owner(self):
        users = get_user_model().objects
        owner = users.create_superuser("preview-owner", password="test-only-owner-password")
        response = self.client.post("/login/", {
            "login": owner.username, "password": "test-only-owner-password",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertNotIn(STAFF_MFA_SESSION_KEY, self.client.session)
        with override_settings(REQUIRE_SITE_LOGIN=False):
            self.assertEqual(self.client.get("/admin/").status_code, 403)
        with override_settings(PRIVATE_OPTIONAL_MFA_OWNER=""):
            self.assertEqual(self.client.get("/admin/").status_code, 403)
        with self.assertRaisesMessage(CommandError, "Remove PRIVATE_OPTIONAL_MFA_OWNER"):
            call_command("check_public_launch")
        TOTP.activate(owner, generate_totp_secret())
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        self.client.force_login(users.create_superuser("other-owner", password=None))
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        staff = users.create_user("other-staff", is_staff=True)
        self.client.force_login(staff)
        with override_settings(PRIVATE_OPTIONAL_MFA_OWNER=staff.username):
            self.assertEqual(self.client.get("/admin/").status_code, 403)

    @override_settings(REQUIRE_STAFF_MFA=True)
    def test_real_mfa_sign_in_unlocks_admin(self):
        password = "test-only-MFA-password"
        user = get_user_model().objects.create_superuser("mfa-owner", password=password)
        secret = generate_totp_secret()
        TOTP.activate(user, secret)

        response = self.client.post("/login/", {"login": user.username, "password": password})
        challenge = reverse("mfa_authenticate")
        self.assertEqual(response.url, challenge)
        self.assertNotIn("_auth_user_id", self.client.session)
        counter = next(yield_hotp_counters_from_time())
        code = format_hotp_value(hotp_value(secret, counter))
        response = self.client.post(challenge, {"code": code})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session[STAFF_MFA_SESSION_KEY], str(user.pk))
        self.assertEqual(self.client.get("/admin/").status_code, 200)


@skipUnless(os.getenv("TEST_SHARED_CACHE_URL"), "Requires an isolated Redis-compatible cache")
class SharedBudgetTests(SimpleTestCase):
    def test_independent_cache_connections_share_atomic_counts(self):
        prefix = "cosolve-test-" + uuid4().hex
        url = os.environ["TEST_SHARED_CACHE_URL"]
        stores = [RedisCache(url, {"KEY_PREFIX": prefix}) for _ in range(2)]
        self.addCleanup(stores[0].delete, "read-window")

        def read(index):
            return take_request_budget(stores[index % 2], "read-window", 60)

        with ThreadPoolExecutor(max_workers=4) as pool:
            counts = list(pool.map(read, range(16)))
        self.assertEqual(sorted(counts), list(range(1, 17)))
