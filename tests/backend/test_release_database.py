from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.db import OperationalError, connection
from django.test import TestCase, override_settings

from apps.core.models import CompletedRelease


class ReleaseDatabaseTests(TestCase):
    @override_settings(ALLOW_LOCAL_CATALOG_REBUILD=False)
    def test_hosted_seed_commands_refuse_destructive_modes(self):
        for command, flags in [
            ("seed_real_data", []), ("seed_real_data", ["--prune"]),
            ("seed_real_data", ["--only-if-empty", "--replace-demo"]), ("seed_demo_data", []),
        ]:
            with self.subTest(command=command, flags=flags), self.assertRaisesMessage(
                CommandError, "outside local development"
            ):
                call_command(command, *flags)

    @override_settings(ALLOW_LOCAL_CATALOG_REBUILD=True)
    def test_partial_seed_cannot_prune_even_in_development(self):
        with self.assertRaisesMessage(CommandError, "partial catalog"):
            call_command("seed_real_data", "--prune", "--catalog", "batch.json")

    @override_settings(REQUIRE_RELEASE_REVISION=True)
    @patch("apps.assets.management.commands.release_database.call_command")
    def test_non_render_production_requires_and_reuses_its_build_revision(self, run):
        with patch.dict("os.environ", {"RENDER_GIT_COMMIT": "", "APP_RELEASE_SHA": ""}):
            with self.assertRaisesMessage(CommandError, "Set APP_RELEASE_SHA"):
                call_command("release_database")
            run.assert_not_called()
            for sha in ("A" * 40, "a" * 40):
                with patch.dict("os.environ", {"APP_RELEASE_SHA": sha}):
                    call_command("release_database", stdout=StringIO())
        run.assert_called_once()

    def run_release(self, version="a" * 40, *, force=False):
        with patch.dict("os.environ", {"RENDER_GIT_COMMIT": version, "APP_RELEASE_SHA": ""}):
            call_command("release_database", force=force, stdout=StringIO())

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_web_worker_only_checks_its_exact_release_without_writes(self, run):
        CompletedRelease.objects.create(version="a" * 40)
        for sha in ["", "b" * 40, "A" * 40]:
            with self.subTest(sha=sha), patch.dict(
                "os.environ", {"APP_RELEASE_SHA": sha, "RENDER_GIT_COMMIT": ""}
            ):
                if sha == "A" * 40:
                    call_command("release_database", "--check-only", stdout=StringIO())
                    with patch.object(connection.introspection, "table_names", return_value=[]):
                        with self.assertRaises(CommandError):
                            call_command("release_database", "--check-only")
                else:
                    with self.assertRaises(CommandError):
                        call_command("release_database", "--check-only")
        self.assertEqual(list(CompletedRelease.objects.values_list("version", flat=True)),
                         ["a" * 40])
        run.assert_not_called()

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_release_runs_once_per_version_and_repeats_for_new_version(self, run):
        self.run_release()
        self.run_release()
        self.assertEqual(run.call_count, 1)
        self.run_release("b" * 40)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(CompletedRelease.objects.count(), 2)

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_forced_release_reapplies_without_duplicate_record(self, run):
        self.run_release()
        self.run_release(force=True)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(CompletedRelease.objects.count(), 1)

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_failed_force_invalidates_only_its_own_marker_until_retry(self, run):
        self.run_release("b" * 40)
        self.run_release()
        run.side_effect = CommandError("Step failed")
        with self.assertRaises(CommandError):
            self.run_release(force=True)
        self.assertEqual(list(CompletedRelease.objects.values_list("version", flat=True)),
                         ["b" * 40])
        with patch.dict("os.environ", {"APP_RELEASE_SHA": "a" * 40}):
            with self.assertRaisesMessage(CommandError, "has not completed"):
                call_command("release_database", "--check-only")
            run.side_effect = None
            self.run_release()
            call_command("release_database", "--check-only", stdout=StringIO())
        self.assertEqual(run.call_count, 4)

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_database_outage_blocks_release_and_check_without_connection_details(self, run):
        with patch.object(connection.introspection, "table_names",
                          side_effect=OperationalError("private details")), patch.dict(
            "os.environ", {"APP_RELEASE_SHA": "a" * 40}
        ):
            for args in ([], ["--check-only"]):
                with self.subTest(args=args):
                    with self.assertRaises(CommandError) as error:
                        call_command("release_database", *args, stdout=StringIO())
                    self.assertNotIn("private details", str(error.exception))
        run.assert_not_called()

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_failed_release_is_not_marked_complete_and_can_retry(self, run):
        run.side_effect = CommandError("fixture step failed")
        with self.assertRaisesMessage(CommandError, "completion was not recorded"):
            self.run_release()
        self.assertFalse(CompletedRelease.objects.exists())
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' "
                               "AND pid = pg_backend_pid()")
                self.assertEqual(cursor.fetchone()[0], 0)
        run.side_effect = None
        self.run_release()
        self.assertTrue(CompletedRelease.objects.exists())

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_missing_version_runs_manual_release_without_recording(self, run):
        self.run_release("")
        self.assertEqual(run.call_count, 1)
        self.assertFalse(CompletedRelease.objects.exists())

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_invalid_version_fails_without_running_release(self, run):
        with self.assertRaisesMessage(CommandError, "full commit SHA"):
            self.run_release("invalid")
        run.assert_not_called()

    @patch("apps.assets.management.commands.release_database.call_command")
    def test_first_deployment_handles_missing_marker_table(self, run):
        with patch.object(connection.introspection, "table_names", return_value=[]):
            self.run_release()
        run.assert_called_once()
        self.assertTrue(CompletedRelease.objects.exists())
