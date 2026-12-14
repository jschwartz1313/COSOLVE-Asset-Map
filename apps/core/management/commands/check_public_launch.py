from uuid import uuid4

from allauth.mfa.models import Authenticator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import BaseCommand, CommandError
from django.db import connection
from redis.exceptions import RedisError


class Command(BaseCommand):
    help = "Check launch prerequisites from a private staging or production environment."

    def handle(self, *args, **options):
        problems = []
        if settings.DEBUG or not settings.SECURE_SSL_REDIRECT or not settings.SESSION_COOKIE_SECURE:
            problems.append("Use production HTTPS and secure-cookie settings.")
        if connection.vendor != "postgresql":
            problems.append("Use PostgreSQL for the launch environment.")
        if not settings.CACHE_URL:
            problems.append("Configure the private, shared Redis-compatible CACHE_URL.")
        else:
            key = "launch-check:" + uuid4().hex
            try:
                if not cache.add(key, 1, timeout=30) or cache.incr(key) != 2:
                    problems.append("Shared cache did not pass the counter readiness check.")
                cache.delete(key)
            except (RedisError, ValueError):
                problems.append("Shared cache is unavailable or not accepting writes.")
        if not settings.ALLAUTH_TRUSTED_PROXY_COUNT:
            problems.append("Confirm and configure the trusted proxy count.")
        if settings.PRIVATE_OPTIONAL_MFA_OWNER:
            problems.append("Remove PRIVATE_OPTIONAL_MFA_OWNER before public launch.")
        staff = get_user_model().objects.filter(is_active=True, is_staff=True)
        if not staff.filter(is_superuser=True).exists():
            problems.append("No active owner administrator exists.")
        enrolled = Authenticator.objects.filter(type=Authenticator.Type.TOTP).values("user_id")
        if staff.exclude(pk__in=enrolled).exists():
            problems.append("Every active staff account needs authenticator MFA before launch.")
        if problems:
            raise CommandError("\n".join(problems))
        self.stdout.write(self.style.SUCCESS(
            "Application prerequisites passed. Confirm edge protections, backups, and capacity "
            "before authorizing public access."
        ))
