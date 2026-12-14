import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class ReleaseScriptTests(SimpleTestCase):
    def test_new_host_requires_opt_in_to_trust_forwarded_https(self):
        for extras, expected in [
            ({}, False),
            ({"DJANGO_TRUST_PROXY_HTTPS": "true"}, True),
            ({"RENDER_EXTERNAL_HOSTNAME": "app.onrender.com"}, True),
            ({"RENDER_EXTERNAL_HOSTNAME": "app.onrender.com",
              "DJANGO_TRUST_PROXY_HTTPS": "false"}, False),
        ]:
            with self.subTest(config=extras):
                result = subprocess.run(
                    [sys.executable, "-c", "from unittest.mock import patch\n"
                     "with patch('dotenv.load_dotenv'):\n"
                     " from config.settings import production as s\n"
                     " assert s.DATABASES['default']['OPTIONS']['connect_timeout'] == 5\n"
                     " print(bool(s.SECURE_PROXY_SSL_HEADER))"],
                    cwd=settings.BASE_DIR, check=True, capture_output=True, text=True,
                    env={"DJANGO_SECRET_KEY": "test-production-secret-not-used-on-any-real-server!",
                         "DJANGO_ALLOWED_HOSTS": "example.org",
                         "DATABASE_URL": "postgresql://localhost/test", **extras},
                )
                self.assertEqual(result.stdout.strip(), str(expected))

    def test_production_requires_approval_and_shared_protections_to_publish(self):
        for value, configured, expected in [
            (None, False, "True"), ("", False, "True"), ("false", False, None),
            ("false", True, "False"),
        ]:
            with self.subTest(value=value, configured=configured):
                environment = {
                    "DJANGO_SECRET_KEY": "test-production-secret-not-used-on-any-real-server!123",
                    "DJANGO_ALLOWED_HOSTS": ".onrender.com,example.com",
                    "DATABASE_URL": "postgresql://db.example.com/cosolve",
                }
                if value is not None:
                    environment["REQUIRE_SITE_LOGIN"] = value
                if configured:
                    environment.update(
                        PUBLIC_LAUNCH_APPROVED="true",
                        CACHE_URL="redis://cache.example.com:6379",
                        DJANGO_TRUSTED_PROXY_COUNT="1",
                        DATABASE_URL="postgresql://db.example.com/cosolve",
                    )
                result = subprocess.run(
                    [sys.executable, "-c",
                     "from unittest.mock import patch\n"
                     "with patch('dotenv.load_dotenv'):\n"
                     " from config.settings import production\n"
                     " assert production.ALLOWED_HOSTS == ['example.com']\n"
                     " assert production.REQUIRE_STAFF_MFA\n"
                     " print(production.REQUIRE_SITE_LOGIN)"],
                    cwd=settings.BASE_DIR, env=environment, capture_output=True,
                    text=True, check=False,
                )
                if expected is None:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Public launch requires explicit approval", result.stderr)
                else:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), expected)

    def test_optional_owner_enrollment_requires_explicit_private_settings(self):
        environment = {
            "DJANGO_SECRET_KEY": "test-only-long-secret-used-for-private-setting-tests",
            "DJANGO_ALLOWED_HOSTS": "preview.example.org",
            "DATABASE_URL": "postgresql://localhost/test",
            "DJANGO_SUPERUSER_USERNAME": "owner",
            "REQUIRE_SITE_LOGIN": "true",
            "PRIVATE_OPTIONAL_MFA_OWNER": "owner",
        }
        for changes, expected in [
            ({}, "owner"),
            ({"PRIVATE_OPTIONAL_MFA_OWNER": ""}, ""),
            ({"PRIVATE_OPTIONAL_MFA_OWNER": "other"}, ""),
            ({"DJANGO_SUPERUSER_USERNAME": ""}, ""),
            ({"REQUIRE_SITE_LOGIN": ""}, ""),
            ({"REQUIRE_STAFF_MFA": "true"}, ""),
            ({"PUBLIC_LAUNCH_APPROVED": "true"}, ""),
            ({"PUBLIC_LAUNCH_APPROVED": "true", "REQUIRE_SITE_LOGIN": "false",
              "CACHE_URL": "redis://localhost:6379", "DJANGO_TRUSTED_PROXY_COUNT": "1"}, ""),
        ]:
            with self.subTest(changes=changes):
                result = subprocess.run(
                    [sys.executable, "-c", "from unittest.mock import patch\n"
                     "with patch('dotenv.load_dotenv'):\n"
                     " from config.settings import production as s\n"
                     " assert s.REQUIRE_STAFF_MFA\n"
                     " print(s.PRIVATE_OPTIONAL_MFA_OWNER)"],
                    cwd=settings.BASE_DIR, env={**environment, **changes},
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(result.stdout.strip(), expected)

    def test_private_deployment_also_requires_postgres(self):
        result = subprocess.run(
            [sys.executable, "-c", "from unittest.mock import patch\n"
             "with patch('dotenv.load_dotenv'):\n from config.settings import production"],
            cwd=settings.BASE_DIR, capture_output=True, text=True, check=False,
            env={"DJANGO_SECRET_KEY": "test-only-not-used-on-a-server",
                 "DJANGO_ALLOWED_HOSTS": "map.example.test", "DATABASE_URL": "sqlite:///:memory:"},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Production requires PostgreSQL", result.stderr)

    def run_script(self, name, *args, failure="", **environment):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            log = root / "commands.log"
            stub = (
                '#!/bin/bash\n'
                'printf "%s %s\\n" "$(basename "$0")" "$*" >> "$COMMAND_LOG"\n'
                'if [[ -n "$FAIL_COMMAND" && "$*" == *"$FAIL_COMMAND"* ]]; then exit 23; fi\n'
            )
            for binary in ["python", "gunicorn"]:
                path = root / binary
                path.write_text(stub)
                path.chmod(0o700)
            result = subprocess.run(
                ["bash", name, *args], cwd=settings.BASE_DIR, capture_output=True, text=True,
                env={**environment, "PATH": f"{root}:{os.environ['PATH']}",
                     "COMMAND_LOG": str(log), "FAIL_COMMAND": failure, "PORT": "8123"},
                check=False,
            )
            return result.returncode, log.read_text().splitlines() if log.exists() else []

    def test_build_never_mutates_database(self):
        code, commands = self.run_script("build.sh")
        self.assertEqual(code, 0)
        self.assertEqual(commands, [
            "python -m pip install --upgrade pip>=26.2,<27",
            "python -m pip install -e .",
            "python manage.py collectstatic --noinput",
        ])

    def test_failed_build_stops_without_database_changes(self):
        code, commands = self.run_script("build.sh", failure="pip install")
        self.assertEqual(code, 23)
        self.assertEqual(len(commands), 1)

    def test_start_checks_release_before_serving(self):
        for args in ([], ["--check-only"]):
            with self.subTest(args=args):
                release = " ".join(["python manage.py release_database", *args])
                launch = "python manage.py check_public_launch --if-public"
                serve = "gunicorn config.wsgi:application --bind 0.0.0.0:8123"
                self.assertEqual(self.run_script("start.sh", *args, REQUIRE_SITE_LOGIN="true"),
                                 (0, [release, serve]))
                self.assertEqual(self.run_script("start.sh", *args, REQUIRE_SITE_LOGIN="false"),
                                 (0, [release, launch, serve]))
                # Unset in the shell can still mean public in Django's .env.
                self.assertEqual(self.run_script("start.sh", *args, failure="check_public_launch"),
                                 (23, [release, launch]))
                self.assertEqual(self.run_script("start.sh", *args, failure="release_database"),
                                 (23, [release]))

    def test_start_rejects_local_settings_before_database_work(self):
        result = self.run_script("start.sh", DJANGO_SETTINGS_MODULE="config.settings.local")
        self.assertEqual(result, (2, []))

    def test_release_never_recovers_accounts(self):
        code, commands = self.run_script("release.sh")
        self.assertEqual(code, 0)
        self.assertEqual(commands[0], "python manage.py migrate --noinput")
        self.assertEqual(commands[-1], "python manage.py ensure_admin_user --skip-recovery")

    def test_separate_release_host_checks_before_listening(self):
        for template in ("Procfile", "render.production.yaml"):
            self.assertIn("bash start.sh --check-only", (settings.BASE_DIR / template).read_text())

    def test_failed_migration_stops_catalog_updates(self):
        code, commands = self.run_script("release.sh", failure="migrate")
        self.assertEqual(code, 23)
        self.assertEqual(commands, ["python manage.py migrate --noinput"])

    def test_paid_release_is_separate_and_both_blueprints_are_private(self):
        root = settings.BASE_DIR
        for filename in ["render.yaml", "render.production.yaml"]:
            blueprint = (root / filename).read_text()
            self.assertIn('key: REQUIRE_SITE_LOGIN\n        value: "true"', blueprint)
        self.assertIn("startCommand: bash start.sh", (root / "render.yaml").read_text())
        self.assertIn(
            "preDeployCommand: python manage.py release_database",
            (root / "render.production.yaml").read_text()
        )
