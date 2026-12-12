import re
from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.template.loader import render_to_string

API_PATH = re.compile(r"^/(?:states/[^/]+/)?api(?:/|$)")


def unavailable_response(request, *, planned=False):
    # No request context: availability pages must not depend on sessions or the database.
    seconds = 300 if planned else 30
    if API_PATH.match(request.path_info):
        response = JsonResponse(
            {"code": "maintenance" if planned else "temporarily_unavailable",
             "retry_after_seconds": seconds},
            status=503,
        )
    else:
        template = "maintenance.html" if planned else "unavailable.html"
        response = HttpResponse(render_to_string(template), status=503)
    response["Retry-After"] = str(seconds)
    response["Cache-Control"] = "no-store"
    return response


class PlannedMaintenanceMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.PLANNED_MAINTENANCE or request.path_info == "/health/":
            return self.get_response(request)

        request.get_host()  # Preserve host validation before bypassing CommonMiddleware.
        return unavailable_response(request, planned=True)


class OptionalSiteLoginMiddleware:
    public_prefixes = (
        "/login/",
        "/logout/",
        "/auth/",
        "/admin/login/",
        "/static/",
        "/health/",
        "/operator-review/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            settings.REQUIRE_SITE_LOGIN
            and not request.path.startswith(self.public_prefixes)
            and not request.user.is_authenticated
        ):
            return redirect(f"{settings.LOGIN_URL}?{urlencode({'next': request.get_full_path()})}")
        return self.get_response(request)
