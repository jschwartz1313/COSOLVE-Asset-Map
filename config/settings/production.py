import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

# Discard wildcard values from older hosting configurations before adding exact platform hosts.
ALLOWED_HOSTS = [host for host in ALLOWED_HOSTS if host and not host.startswith(("*", "."))]  # noqa: F405
for platform_host_variable in ("RENDER_EXTERNAL_HOSTNAME", "RAILWAY_PUBLIC_DOMAIN"):
    platform_host = os.getenv(platform_host_variable, "").strip()
    if platform_host and platform_host not in ALLOWED_HOSTS:  # noqa: F405
        ALLOWED_HOSTS.append(platform_host)  # noqa: F405

if not SECRET_KEY or SECRET_KEY in {"change-me-in-production", "local-development-only"}:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set in production.")
if not os.getenv("DATABASE_URL"):
    raise ImproperlyConfigured("DATABASE_URL must be set in production.")
if not ALLOWED_HOSTS or set(ALLOWED_HOSTS) <= {"localhost", "127.0.0.1"}:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must name the production host.")

DEBUG = False
REQUIRE_RELEASE_REVISION = True
if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":  # noqa: F405
    raise ImproperlyConfigured("Production requires PostgreSQL, even for a private deployment.")
DATABASES["default"].setdefault("OPTIONS", {}).setdefault("connect_timeout", 5)  # noqa: F405
# Missing configuration must not silently publish a private working inventory.
REQUIRE_SITE_LOGIN = os.getenv("REQUIRE_SITE_LOGIN", "true").lower() != "false"
ENABLE_REQUEST_BUDGETS = True
PROTECT_BROWSER_RESPONSES = True
# Require MFA by default, including on private deployments. Only an explicitly
# named preview owner can defer enrollment; never carry this into public launch.
REQUIRE_STAFF_MFA = True
_owner = os.getenv("DJANGO_SUPERUSER_USERNAME", "").strip()
if (
    _owner and os.getenv("PRIVATE_OPTIONAL_MFA_OWNER") == _owner
    and os.getenv("REQUIRE_SITE_LOGIN", "").lower() == "true"
    and os.getenv("PUBLIC_LAUNCH_APPROVED", "false").lower() == "false"
    and os.getenv("REQUIRE_STAFF_MFA", "false").lower() == "false"
):
    PRIVATE_OPTIONAL_MFA_OWNER = _owner
if not REQUIRE_SITE_LOGIN:
    if (
        os.getenv("PUBLIC_LAUNCH_APPROVED", "").lower() != "true"
        or not CACHE_URL  # noqa: F405
        or not ALLAUTH_TRUSTED_PROXY_COUNT  # noqa: F405
        or len(SECRET_KEY) < 50  # noqa: F405
    ):
        raise ImproperlyConfigured(
            "Public launch requires explicit approval, PostgreSQL, shared CACHE_URL, "
            "a confirmed proxy count, and a strong secret key."
        )
STORAGES["staticfiles"] = {  # noqa: F405
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
}
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
# Other hosts must explicitly opt in after configuring a trusted TLS terminator.
_managed_proxy = bool(os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("RAILWAY_PUBLIC_DOMAIN"))
_trust_proxy = os.getenv("DJANGO_TRUST_PROXY_HTTPS", str(_managed_proxy)).strip().lower()
if _trust_proxy not in {"true", "false"}:
    raise ImproperlyConfigured("DJANGO_TRUST_PROXY_HTTPS must be true or false.")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if _trust_proxy == "true" else None

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
}

if os.getenv("SENTRY_DSN"):
    import sentry_sdk

    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], traces_sample_rate=0.05, send_default_pii=False)
