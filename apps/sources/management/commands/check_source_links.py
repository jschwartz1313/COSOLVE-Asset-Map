import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta
from urllib.parse import urljoin, urlsplit

import urllib3
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.sources.models import Source


class UnsafeSourceURL(ValueError):
    pass


def public_target(url):
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeSourceURL("Only public HTTP and HTTPS URLs can be checked.")
    if parsed.username is not None or parsed.password is not None:
        raise UnsafeSourceURL("URLs containing credentials cannot be checked.")
    try:
        default_port = 443 if parsed.scheme == "https" else 80
        port = parsed.port if parsed.port is not None else default_port
    except ValueError as error:
        raise UnsafeSourceURL("The URL contains an invalid port.") from error
    if port not in {80, 443}:
        raise UnsafeSourceURL("Only standard HTTP and HTTPS ports can be checked.")
    hostname = parsed.hostname.encode("idna").decode("ascii")
    if "%" in hostname or "\\" in hostname:
        raise UnsafeSourceURL("Invalid source hostname.")
    try:
        addresses = list(dict.fromkeys(
            ipaddress.ip_address(item[4][0])
            for item in socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        ))
    except socket.gaierror as error:
        raise UnsafeSourceURL("The source hostname could not be resolved.") from error
    if not addresses or any(not addr.is_global or addr.is_multicast for addr in addresses):
        raise UnsafeSourceURL("Private, local, or reserved source addresses are blocked.")
    authority = f"[{hostname}]" if ":" in hostname else hostname
    if port != default_port:
        authority += f":{port}"
    path = (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
    return parsed.scheme, hostname, authority, port, path, addresses


def request_status(url, method):
    for _ in range(6):
        scheme, hostname, authority, port, path, addresses = public_target(url)
        headers = {"Host": authority, "User-Agent": "COSOLVE-Asset-Map/1.0 source-maintenance"}
        if method == "GET":
            headers["Range"] = "bytes=0-0"
        # Connect only to a validated IP. Host, SNI and certificate verification
        # still use the original hostname; no environment proxy or DNS re-lookup.
        for index, address in enumerate(addresses[:2]):
            pool = (
                urllib3.HTTPSConnectionPool(str(address), port, server_hostname=hostname,
                                            assert_hostname=hostname, cert_reqs="CERT_REQUIRED")
                if scheme == "https" else urllib3.HTTPConnectionPool(str(address), port)
            )
            try:
                with pool.urlopen(method, path, headers=headers, retries=False, redirect=False,
                                  timeout=urllib3.Timeout(connect=4, read=8),
                                  preload_content=False) as response:
                    location = response.get_redirect_location()
                    status = response.status
                break
            except urllib3.exceptions.NewConnectionError:
                if index + 1 == min(len(addresses), 2):
                    raise
            finally:
                pool.close()
        if not location:
            return status
        url = urljoin(url, location)
    raise UnsafeSourceURL("Too many source redirects.")


def check_url(url):
    try:
        status = request_status(url, "HEAD")
        return (request_status(url, "GET") if status >= 400 else status), ""
    except (ValueError, OSError, urllib3.exceptions.HTTPError) as error:
        return None, str(error)[:240]


@transaction.atomic
def store_observation(pk, url, checked_at, result):
    source = Source.objects.select_for_update().filter(pk=pk, url=url, is_public=True).first()
    if source is None or (source.last_checked_at and source.last_checked_at >= checked_at):
        return None
    source.http_status, source.check_error = result
    source.last_checked_at = checked_at
    source.save(update_fields=("http_status", "check_error", "last_checked_at"))
    return source.has_link_issue


class Command(BaseCommand):
    help = "Check public source URLs and store their latest HTTP status."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Recheck every public source.")
        parser.add_argument("--limit", type=int)
        parser.add_argument("--workers", type=int, default=8)

    def handle(self, *args, **options):
        if not 1 <= options["workers"] <= 32:
            raise CommandError("--workers must be between 1 and 32.")
        if options["limit"] is not None and options["limit"] < 0:
            raise CommandError("--limit must not be negative.")
        cutoff = timezone.now() - timedelta(days=7)
        queryset = Source.objects.filter(is_public=True).exclude(url="")
        if not options["all"]:
            queryset = queryset.filter(
                Q(last_checked_at__isnull=True) | Q(last_checked_at__lt=cutoff)
            )
        queryset = queryset.order_by(F("last_checked_at").asc(nulls_first=True), "pk")
        limit = (
            options["limit"] if options["limit"] is not None else (None if options["all"] else 100)
        )
        checked_at = timezone.now()
        queryset = queryset.values_list("pk", "url")
        sources = list(queryset[:limit] if limit is not None else queryset)
        urls = {url for _, url in sources}
        results = {}
        with ThreadPoolExecutor(max_workers=options["workers"]) as executor:
            futures = {executor.submit(check_url, url): url for url in urls}
            for future in as_completed(futures):
                url = futures[future]
                try:
                    results[url] = future.result()
                except Exception as error:  # Keep one unusual server from aborting the batch.
                    results[url] = (None, f"Unexpected check failure: {error}"[:240])

        failures = 0
        skipped = 0
        for pk, url in sources:
            issue = store_observation(pk, url, checked_at, results[url])
            skipped += int(issue is None)
            failures += int(bool(issue))
        self.stdout.write(
            f"Checked {len(sources) - skipped} source record(s) across {len(urls)} URL(s); "
            f"{failures} need attention; {skipped} changed or disappeared during this check."
        )
