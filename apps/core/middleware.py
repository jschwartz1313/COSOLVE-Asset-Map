import re
from urllib.parse import urlencode

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.template.loader import render_to_string


class PlannedMaintenanceMiddleware:
    api_path = re.compile(r"^/(?:states/[^/]+/)?api(?:/|$)")
    retry_seconds = 300

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.PLANNED_MAINTENANCE or request.path_info == "/health/":
            return self.get_response(request)

        request.get_host()  # Preserve host validation before bypassing CommonMiddleware.
        if self.api_path.match(request.path_info):
            response = JsonResponse(
                {"code": "maintenance", "retry_after_seconds": self.retry_seconds},
                status=503,
            )
        else:
            # No request context: this page must not depend on sessions or the database.
            response = HttpResponse(render_to_string("maintenance.html"), status=503)
        response["Retry-After"] = str(self.retry_seconds)
        response["Cache-Control"] = "no-store"
        return response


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
