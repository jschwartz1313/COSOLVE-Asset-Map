import os
import re

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, InterfaceError, connection

from apps.core.models import CompletedRelease

RELEASE_LOCK = 678655001


class Command(BaseCommand):
    help = "Apply database release steps once per commit, serializing PostgreSQL releases."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--force", action="store_true", help="Reapply a completed release.")
        mode.add_argument("--check-only", action="store_true",
                          help="Require the deployed revision to have completed; never write.")

    def handle(self, *args, **options):
        version = (os.getenv("APP_RELEASE_SHA") or os.getenv("RENDER_GIT_COMMIT", "")).strip()
        if version and not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", version):
            raise CommandError("The release identifier must be a full commit SHA.")
        if not version and getattr(settings, "REQUIRE_RELEASE_REVISION", False):
            raise CommandError("Set APP_RELEASE_SHA to the deployed commit before releasing.")
        try:
            self._release(version.lower(), check_only=options["check_only"], force=options["force"])
        except (DatabaseError, InterfaceError) as exc:
            raise CommandError(
                "Database error during release or verification; server will not start."
            ) from exc

    def _release(self, version, *, check_only, force):
        if check_only:
            if not version:
                raise CommandError("Set APP_RELEASE_SHA before checking the database release.")
            if (
                CompletedRelease._meta.db_table not in connection.introspection.table_names()
                or not CompletedRelease.objects.filter(pk=version).exists()
            ):
                raise CommandError("This database has not completed the expected release.")
            self.stdout.write("Expected database release confirmed.")
            return

        # The process holding the session lock must also own the release work.
        postgres = connection.vendor == "postgresql"
        if postgres:
            self.stdout.write("Waiting for the database release lock.")
            self.stdout.flush()
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [RELEASE_LOCK])
            self.stdout.write("Database release lock acquired.")
            self.stdout.flush()
        try:
            table_exists = CompletedRelease._meta.db_table in connection.introspection.table_names()
            if version and table_exists:
                marker = CompletedRelease.objects.filter(pk=version)
                if force:
                    # The steps are not atomic. A partial rerun invalidates the prior success.
                    marker.delete()
                elif marker.exists():
                    self.stdout.write(
                        "Database release already completed; starting without data updates."
                    )
                    return
            try:
                call_command("apply_release_steps", stdout=self.stdout, stderr=self.stderr)
            except CommandError as exc:
                raise CommandError(
                    "Database release failed; completion was not recorded "
                    "and server will not start."
                ) from exc
            if version:
                CompletedRelease.objects.update_or_create(version=version)
            self.stdout.write(self.style.SUCCESS("Database release completed."))
        finally:
            if postgres:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_unlock(%s)", [RELEASE_LOCK])
