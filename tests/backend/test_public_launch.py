from io import StringIO
from unittest.mock import patch

from allauth.mfa.models import Authenticator
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import OperationalError, connection
from django.test import TestCase, override_settings
from redis.exceptions import RedisError

COMMAND = "apps.core.management.commands.check_public_launch"


@override_settings(
    REQUIRE_SITE_LOGIN=True,
    DEBUG=False,
    SECRET_KEY="test-public-launch-placeholder-not-for-deployment-123",
    SECURE_SSL_REDIRECT=True,
    SESSION_COOKIE_SECURE=True,
    CSRF_COOKIE_SECURE=True,
    ALLAUTH_TRUSTED_PROXY_COUNT=1,
    CACHE_URL="redis://cache.example.test",
    PRIVATE_OPTIONAL_MFA_OWNER="",
)
class PublicLaunchTests(TestCase):
    def setUp(self):
        self.cache = self.enterContext(patch(f"{COMMAND}.cache"))
        self.cache.add.return_value = True
        self.cache.incr.return_value = 2
        self.enterContext(patch(f"{COMMAND}.connection", vendor="postgresql"))

    def check(self, *args):
        output = StringIO()
        call_command("check_public_launch", *args, stdout=output)
        return output.getvalue()

    def test_private_start_skips_probes_but_manual_preflight_still_checks(self):
        with self.assertNumQueries(0):
            self.assertEqual(self.check("--if-public"), "")
        self.assertFalse(self.cache.mock_calls)
        with self.assertRaisesMessage(CommandError, "No active owner"):
            self.check()

    @override_settings(REQUIRE_SITE_LOGIN=False)
    def test_public_start_uses_existing_staff_and_cache_checks(self):
        owner = get_user_model().objects.create_superuser("test-owner", password=None)
        with self.assertRaisesMessage(CommandError, "Every active staff"):
            self.check("--if-public")
        Authenticator.objects.create(user=owner, type=Authenticator.Type.TOTP, data={})
        self.assertIn("prerequisites passed", self.check("--if-public"))
        self.assertEqual(self.cache.incr.call_count, 2)

    @override_settings(SECRET_KEY="short-test-key", CSRF_COOKIE_SECURE=False)
    def test_staging_reports_insecure_configuration_before_public_switch(self):
        with self.assertRaises(CommandError) as error:
            self.check()
        self.assertIn("secret key", str(error.exception))
        self.assertIn("secure-cookie", str(error.exception))

    def test_cache_failure_cleans_up_only_our_probe(self):
        self.cache.add.return_value = False
        with self.assertRaisesMessage(CommandError, "counter readiness"):
            self.check()
        self.cache.delete.assert_not_called()
        self.cache.add.return_value = True
        self.cache.incr.side_effect = RedisError("private cache details")
        with self.assertRaisesMessage(CommandError, "Shared cache is unavailable") as error:
            self.check()
        self.cache.delete.assert_called_once_with(self.cache.add.call_args.args[0])
        self.assertNotIn("private cache details", str(error.exception))

    def test_reports_both_outages_without_connection_details(self):
        self.cache.add.side_effect = OSError("private cache details")
        with patch.object(connection, "cursor", side_effect=OperationalError("private DB details")):
            with self.assertRaises(CommandError) as error:
                self.check()
        self.assertIn("Shared cache is unavailable", str(error.exception))
        self.assertIn("database", str(error.exception))
        self.assertNotIn("private", str(error.exception))
