import os
from urllib.parse import urlsplit
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "local-development-only")
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [
    host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.openid_connect",
    "simple_history",
    "apps.core",
    "apps.catalog",
    "apps.assets",
    "apps.sources",
    "apps.api",
    "apps.imports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.request_security.ResponseProtectionMiddleware",
    "apps.core.middleware.PlannedMaintenanceMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.request_security.RequestSizeMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.core.state_scope.StateScopeMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    "apps.core.middleware.OptionalSiteLoginMiddleware",
    "apps.core.request_security.RequestBudgetMiddleware",
    "apps.core.request_security.StaffMFAMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.map_settings",
                "apps.core.context_processors.account_settings",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
        conn_health_checks=True,
    )
}

CACHE_URL = os.getenv("CACHE_URL", "").strip()
if CACHE_URL and urlsplit(CACHE_URL).scheme not in {"redis", "rediss"}:
    raise ImproperlyConfigured("CACHE_URL must use redis:// or rediss://.")
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "request_budget_fallback": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "request-budget-fallback",
    },
}
if CACHE_URL:
    from redis.backoff import NoBackoff
    from redis.retry import Retry

    CACHES["default"] = {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": CACHE_URL,
        "KEY_PREFIX": os.getenv("CACHE_KEY_PREFIX", "cosolve-asset-map"),
        "OPTIONS": {
            "socket_connect_timeout": 0.5,
            "socket_timeout": 0.5,
            "retry": Retry(NoBackoff(), 0),
        },
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/New_York"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

BASEMAP_TILE_URL = os.getenv(
    "BASEMAP_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
)
BASEMAP_ATTRIBUTION = os.getenv(
    "BASEMAP_ATTRIBUTION",
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
)
CARTO_BASEMAP_API_KEY = os.getenv("CARTO_BASEMAP_API_KEY", "").strip()
_carto_light_url = "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
if CARTO_BASEMAP_API_KEY:
    _carto_light_url += "?" + urlencode({"key": CARTO_BASEMAP_API_KEY})
# A custom provider overrides CARTO; never send the CARTO key to that provider.
LIGHT_BASEMAP_TILE_URL = os.getenv("LIGHT_BASEMAP_TILE_URL") or _carto_light_url
DEFAULT_BASEMAP = "street"
LIGHT_BASEMAP_ATTRIBUTION = os.getenv(
    "LIGHT_BASEMAP_ATTRIBUTION",
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, '
    '&copy; <a href="https://carto.com/attributions">CARTO</a>',
)
IMAGERY_BASEMAP_TILE_URL = os.getenv(
    "IMAGERY_BASEMAP_TILE_URL",
    "https://basemap.nationalmap.gov/arcgis/rest/services/"
    "USGSImageryOnly/MapServer/tile/{z}/{y}/{x}",
)
IMAGERY_BASEMAP_ATTRIBUTION = os.getenv(
    "IMAGERY_BASEMAP_ATTRIBUTION",
    "USDA, USGS The National Map: Orthoimagery",
)
TOPO_BASEMAP_TILE_URL = os.getenv("TOPO_BASEMAP_TILE_URL") or (
    "https://basemap.nationalmap.gov/arcgis/rest/services/"
    "USGSTopo/MapServer/tile/{z}/{y}/{x}"
)
TOPO_BASEMAP_ATTRIBUTION = os.getenv(
    "TOPO_BASEMAP_ATTRIBUTION",
    '<a href="https://www.usgs.gov/programs/national-geospatial-program/the-national-map">'
    "USGS The National Map</a>",
)
DEFAULT_MAP_LAT = float(os.getenv("DEFAULT_MAP_LAT", "37.5"))
DEFAULT_MAP_LON = float(os.getenv("DEFAULT_MAP_LON", "-78.7"))
DEFAULT_MAP_ZOOM = int(os.getenv("DEFAULT_MAP_ZOOM", "7"))
MULTISTATE_PUBLIC = os.getenv("MULTISTATE_PUBLIC", "false").lower() == "true"
VIRGINIA_PRESENTATION_MODE = os.getenv("VIRGINIA_PRESENTATION_MODE", "false").lower() == "true"
USE_LEGACY_SITE_LAYOUT = os.getenv("USE_LEGACY_SITE_LAYOUT", "false").lower() == "true"
MULTISTATE_PREVIEW_USERS = tuple(
    name.strip()
    for name in os.getenv("MULTISTATE_PREVIEW_USERS", "jschwartz").split(",")
    if name.strip()
)
PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "http://127.0.0.1:8000")
VIRGINIA_AIMS_LANDING = os.getenv("VIRGINIA_AIMS_LANDING", "false").lower() == "true"


def public_material_url(variable, fallback=""):
    value = os.getenv(variable, fallback).strip()
    if not value or any(char.isspace() or char == "\\" for char in value):
        return ""
    try:
        url = urlsplit(value)
    except ValueError:
        return ""
    return value if url.scheme == "https" and url.hostname and not url.username and not url.password else ""


VIRGINIA_AIMS_RESOURCES = (
    ("Opportunity Brief", public_material_url("AIMS_OPPORTUNITY_BRIEF_URL")),
    ("Press release", public_material_url("AIMS_PRESS_RELEASE_URL")),
    ("Strategic Advisory Council materials", public_material_url("AIMS_ADVISORY_COUNCIL_URL")),
    ("Events", public_material_url("AIMS_EVENTS_URL", "https://vipc.org/events/")),
    ("Subscribe to the calendar", public_material_url("AIMS_EVENTS_FEED_URL")),
)
STALE_VERIFICATION_DAYS = int(os.getenv("STALE_VERIFICATION_DAYS", "180"))
REQUIRE_SITE_LOGIN = os.getenv("REQUIRE_SITE_LOGIN", "false").lower() == "true"
REQUIRE_STAFF_MFA = os.getenv("REQUIRE_STAFF_MFA", "false").lower() == "true"
ENABLE_REQUEST_BUDGETS = os.getenv("ENABLE_REQUEST_BUDGETS", "false").lower() == "true"
PROTECT_BROWSER_RESPONSES = os.getenv("PROTECT_BROWSER_RESPONSES", "false").lower() == "true"
MAX_REQUEST_PATH_LENGTH = 2048
MAX_QUERY_STRING_LENGTH = 8192
MAX_PUBLIC_FORM_BYTES = 64 * 1024
REQUEST_BUDGETS = {
    "browse": (120, 60),
    "submission": (12, 600),
    "account": (60, 300),
}
PLANNED_MAINTENANCE = os.getenv("PLANNED_MAINTENANCE", "").strip().lower() == "true"
PUBLIC_REGION_SLUG = os.getenv("PUBLIC_REGION_SLUG", "").strip()
PUBLIC_SCOPE_NAME = os.getenv("PUBLIC_SCOPE_NAME", "").strip() or (
    PUBLIC_REGION_SLUG.replace("-", " ").title() if PUBLIC_REGION_SLUG else "Virginia"
)
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/map/"
LOGOUT_REDIRECT_URL = "/login/"

AUTHENTICATION_BACKENDS = (
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
)
ACCOUNT_ADAPTER = "apps.core.adapters.ClosedAccountAdapter"
ACCOUNT_FORMS = {"reset_password": "apps.core.forms.SiteResetPasswordForm"}
SOCIALACCOUNT_ADAPTER = "apps.core.adapters.InvitedUserSocialAccountAdapter"
ACCOUNT_LOGIN_METHODS = {"username", "email"}
ACCOUNT_SIGNUP_FIELDS = ["username*", "email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = "optional"
ACCOUNT_LOGIN_ON_PASSWORD_RESET = True
ACCOUNT_SESSION_REMEMBER = True
ALLAUTH_TRUSTED_PROXY_COUNT = int(os.getenv("DJANGO_TRUSTED_PROXY_COUNT", "0"))
if not 0 <= ALLAUTH_TRUSTED_PROXY_COUNT <= 8:
    raise ImproperlyConfigured("DJANGO_TRUSTED_PROXY_COUNT must be between 0 and 8.")
ACCOUNT_RATE_LIMITS = {
    "login_failed": "5/5m/ip,5/5m/key",
    "login": "40/5m",
    "reset_password": "5/h/ip,5/h/key",
}
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
MFA_ALLOW_UNVERIFIED_EMAIL = True

DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "COSOLVE Asset Map <noreply@localhost>")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))

OIDC_SERVER_URL = os.getenv("OIDC_SERVER_URL", "").strip()
OIDC_CLIENT_ID = os.getenv("OIDC_CLIENT_ID", "").strip()
OIDC_CLIENT_SECRET = os.getenv("OIDC_CLIENT_SECRET", "").strip()
OIDC_ENABLED = bool(OIDC_SERVER_URL and OIDC_CLIENT_ID and OIDC_CLIENT_SECRET)
if OIDC_ENABLED:
    SOCIALACCOUNT_PROVIDERS = {
        "openid_connect": {
            "APPS": [
                {
                    "provider_id": "cosolve-sso",
                    "name": os.getenv("OIDC_PROVIDER_NAME", "Organization sign in"),
                    "client_id": OIDC_CLIENT_ID,
                    "secret": OIDC_CLIENT_SECRET,
                    "settings": {"server_url": OIDC_SERVER_URL},
                }
            ]
        }
    }

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_HTTPONLY = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
