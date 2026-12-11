from django.test import SimpleTestCase

from apps.assets.models import Asset
from apps.assets.public_details import public_contact_details


class ContactRouteTests(SimpleTestCase):
    def test_only_duplicate_route_is_suppressed(self):
        asset = Asset(website_url="https://example.org/site/")
        for url, separate in (
            ("", False),
            ("https://example.org/site", False),
            ("https://example.org/site/#contact", True),
            ("https://example.org/site/?form=contact", True),
            ("https://example.org/contact", True),
        ):
            with self.subTest(url=url):
                asset.contact_url = url
                contact = public_contact_details(asset, {})
                self.assertEqual(contact["url"], url)
                self.assertEqual(contact["separate_url"], separate)

    def test_operator_route_not_replaced_by_catalog_link(self):
        asset = Asset(website_url="", contact_url="https://example.org/old")
        details = public_contact_details(asset, {"contact_url": "https://example.org/operator"})
        self.assertTrue(details["separate_url"])
        self.assertEqual(details["url"], "https://example.org/operator")
