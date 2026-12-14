from uuid import uuid4

from allauth.mfa.models import Authenticator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import BaseCommand, CommandError
from django.db import DatabaseError, InterfaceError, connection
from redis.exceptions import RedisError


def _cache_counter_ready():
    key = "launch-check:" + uuid4().hex
    if not cache.add(key, 1, timeout=30):
        return False
    try:
        return cache.incr(key) == 2
    finally:
        cache.delete(key)


class Command(BaseCommand):
    help = "Check launch prerequisites from a private staging or production environment."

    def add_arguments(self, parser):
        parser.add_argument("--if-public", action="store_true",
                            help="Skip startup probes when the site requires login.")

    def handle(self, *args, **options):
        if options["if_public"] and settings.REQUIRE_SITE_LOGIN:
            return

        problems = []
        if (
            settings.DEBUG or not settings.SECURE_SSL_REDIRECT
            or not settings.SESSION_COOKIE_SECURE or not settings.CSRF_COOKIE_SECURE
        ):
            problems.append("Use production HTTPS and secure-cookie settings.")
        if len(settings.SECRET_KEY) < 50:
            problems.append("Use a production secret key of at least 50 characters.")
        if connection.vendor != "postgresql":
            problems.append("Use PostgreSQL for the launch environment.")
        if not settings.CACHE_URL:
            problems.append("Configure the private, shared Redis-compatible CACHE_URL.")
        else:
            try:
                if not _cache_counter_ready():
                    problems.append("Shared cache did not pass the counter readiness check.")
            except (RedisError, ValueError, OSError):
                problems.append("Shared cache is unavailable or not accepting writes.")
        if not settings.ALLAUTH_TRUSTED_PROXY_COUNT:
            problems.append("Confirm and configure the trusted proxy count.")
        if settings.PRIVATE_OPTIONAL_MFA_OWNER:
            problems.append("Remove PRIVATE_OPTIONAL_MFA_OWNER before public launch.")
        try:
            staff = get_user_model().objects.filter(is_active=True, is_staff=True)
            if not staff.filter(is_superuser=True).exists():
                problems.append("No active owner administrator exists.")
            enrolled = Authenticator.objects.filter(type=Authenticator.Type.TOTP).values("user_id")
            if staff.exclude(pk__in=enrolled).exists():
                problems.append("Every active staff account needs authenticator MFA before launch.")
        except (DatabaseError, InterfaceError):
            problems.append("Cannot verify staff readiness. Check database access and migrations.")
        if problems:
            raise CommandError("\n".join(problems))
        self.stdout.write(self.style.SUCCESS(
            "Application prerequisites passed. Confirm edge protections, backups, and capacity "
            "before authorizing public access."
        ))
