"""Request budgets and response protections for the public viewer."""

import logging
import time
from datetime import datetime, timezone
from ipaddress import IPv6Address, ip_address, ip_network

from allauth.account.adapter import get_adapter
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.core.cache import cache, caches
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)
STAFF_MFA_SESSION_KEY = "cosolve_staff_mfa_user"

CONTENT_SECURITY_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' https: data: blob:; font-src 'self'; connect-src 'self'; "
    "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
)
PRIVATE_PREFIXES = (
    "/admin/", "/auth/", "/login/", "/logout/", "/operator-review/", "/saved-views/",
)


def app_path(request):
    path = request.path_info
    if path.startswith("/states/"):
        parts = path.split("/", 3)
        path = "/" + parts[3] if len(parts) == 4 else "/"
    return path


def account_path(path):
    return path.startswith(("/login/", "/logout/", "/auth/", "/admin/login/"))


def write_budget(path):
    if account_path(path):
        return "account"
    if path.startswith("/operator-review/"):
        return "submission"
    if path.endswith(("/suggest-update/", "/inquiry/")) or path.startswith("/saved-views/"):
        return "submission"
    return None


def read_budget(path):
    if path.startswith((
        "/api/", "/compare/", "/assets/", "/saved-views/", "/operator-review/",
    )) or path in {
        "/", "/map/", "/directory/", "/test-sites/", "/manufacturing/",
        "/about/", "/about-data/", "/regions/compare/", "/references/maap/", "/connect/",
        "/select-state/", "/suggest-update/",
    }:
        return "browse"
    return None


def retry_response(path, status, seconds):
    if status == 429:
        code = "rate_limited"
        message = "Too many requests. Wait a moment and try again."
    else:
        code = "temporarily_unavailable"
        message = "This action is temporarily unavailable. Please try again shortly."
    if path.startswith(("/api/", "/compare/options/", "/compare/selection/")):
        response = JsonResponse({"code": code, "retry_after_seconds": seconds}, status=status)
    else:
        response = HttpResponse(message, content_type="text/plain; charset=utf-8", status=status)
    response["Retry-After"] = str(seconds)
    response["Cache-Control"] = "private, no-store"
    return response


class ResponseProtectionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = app_path(request)
        static = request.path_info.startswith(settings.STATIC_URL)
        if not static and (
            settings.REQUIRE_SITE_LOGIN or path.startswith(PRIVATE_PREFIXES)
            or request.method not in {"GET", "HEAD"} or request.COOKIES.get(
                settings.SESSION_COOKIE_NAME
            )
        ):
            if "no-store" not in response.get("Cache-Control", ""):
                response["Cache-Control"] = "private, no-store"
            response["X-Robots-Tag"] = "noindex, nofollow"
        if settings.PROTECT_BROWSER_RESPONSES and not static:
            if response.get("Content-Type", "").startswith("text/html"):
                response["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
            response["Permissions-Policy"] = (
                "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
            )
        return response


class RequestSizeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            len(request.path_info) > settings.MAX_REQUEST_PATH_LENGTH
            or len(request.META.get("QUERY_STRING", "")) > settings.MAX_QUERY_STRING_LENGTH
        ):
            return HttpResponse("The requested address is too long.", status=414)
        size = request.META.get("CONTENT_LENGTH")
        if size:
            if not size.isascii() or not size.isdecimal() or len(size) > 10:
                return HttpResponse("Invalid request size.", status=400)
            path = app_path(request)
            limit = (
                settings.MAX_ADMIN_REQUEST_BYTES
                if path.startswith("/admin/") and not account_path(path)
                else settings.MAX_PUBLIC_FORM_BYTES
            )
            if int(size) > limit:
                return HttpResponse("The form submission is too large.", status=413)
        return self.get_response(request)


def rate_identity(request, group):
    if (
        group == "browse" and not settings.ALLAUTH_TRUSTED_PROXY_COUNT
        and request.user.is_authenticated
    ):
        # Existing private previews may have many distinct users behind one reverse proxy.
        return f"user:{request.user.pk}"
    try:
        address = ip_address(get_adapter(request).get_client_ip(request))
    except (ImproperlyConfigured, PermissionDenied, ValueError):
        return "unknown"
    if isinstance(address, IPv6Address):
        address = address.ipv4_mapped or ip_network((address, 64), strict=False).network_address
    return str(address)


def take_request_budget(backend, key, window):
    # The key itself changes at the boundary. Extra expiry time avoids an
    # add/increment race at rollover and keeps counters short-lived.
    if backend.add(key, 1, timeout=2 * window):
        return 1
    try:
        return backend.incr(key)
    except ValueError:
        # A bounded cache can evict a key between add and increment.
        if backend.add(key, 1, timeout=2 * window):
            return 1
        return backend.incr(key)


class RequestBudgetMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.ENABLE_REQUEST_BUDGETS:
            return self.get_response(request)
        path = app_path(request)
        group = (
            write_budget(path) if request.method == "POST"
            else read_budget(path) if request.method in {"GET", "HEAD"}
            else None
        )
        if not group:
            return self.get_response(request)
        if path in {"/logout/", "/auth/logout/"}:
            return self.get_response(request)
        limit, window = settings.REQUEST_BUDGETS[group]
        bucket, elapsed = divmod(int(time.time()), window)
        identity = rate_identity(request, group)
        if identity == "unknown" and group == "account":
            return retry_response(path, 503, 30)
        digest = salted_hmac("cosolve-request-budget", identity).hexdigest()
        key = f"request-budget:{group}:{bucket}:{digest}"
        fallback = caches["request_budget_fallback"]
        try:
            count = take_request_budget(cache, key, window)
        except (RedisError, ValueError):
            if fallback.add("request-budget:degraded", True, timeout=60):
                logger.error("Shared request budget store unavailable")
            if group != "browse":
                return retry_response(path, 503, 30)
            # Keep read access available with a smaller per-worker allowance.
            limit = max(1, limit // 2)
            count = take_request_budget(fallback, key, window)
        if count > limit:
            return retry_response(path, 429, window - elapsed)
        return self.get_response(request)


def staff_mfa_ready(request):
    return not settings.REQUIRE_STAFF_MFA or (
        request.session.get(STAFF_MFA_SESSION_KEY) == str(request.user.pk)
        and is_mfa_enabled(request.user, types=["totp"])
    )


def mic_review_editor(request):
    """Temporary pre-enrollment policy for the private owner's single pending edit."""
    owner = getattr(settings, "MIC_REVIEW_OWNER", "")
    user = request.user
    if not (
        owner and settings.REQUIRE_SITE_LOGIN
        and datetime(2026, 12, 14, 2, 15, tzinfo=timezone.utc) <= datetime.now(timezone.utc)
        < datetime(2026, 12, 14, 2, 40, tzinfo=timezone.utc)
        and user.is_authenticated and user.is_active and user.is_staff and user.is_superuser
        and user.get_username() == owner and user.has_usable_password()
        and not is_mfa_enabled(user)
    ):
        return None

    from apps.assets.models import Asset

    # End the window at the first successful reclassification, even before the deadline.
    return Asset.public.filter(
        slug="hampton-roads-mobility-innovation-center", state="VA", city="Newport News",
        record_type=Asset.RecordType.OPERATING_ENVIRONMENT,
    ).values_list("pk", flat=True).first()


class StaffMFAMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = app_path(request)
        if (
            path.startswith("/admin/") and request.user.is_staff
            and not staff_mfa_ready(request)
        ):
            asset_id = mic_review_editor(request)
            if asset_id:
                editor = reverse("admin:assets_asset_change", args=[asset_id])
                if request.method == "GET" and request.path_info == reverse("admin:index"):
                    return redirect(editor)
                if (
                    request.method == "GET" and request.path_info in {
                        reverse("admin:assets_asset_history", args=[asset_id]),
                        reverse("admin:jsi18n"),
                    }
                ) or (
                    request.path_info == editor and request.method in {"GET", "POST"}
                    and "_saveasnew" not in request.POST
                ):
                    logger.info(
                        "Private MIC staff review: %s by owner %s", request.method, request.user.pk,
                    )
                    return self.get_response(request)
            return render(request, "staff_mfa_required.html", status=403)
        return self.get_response(request)
