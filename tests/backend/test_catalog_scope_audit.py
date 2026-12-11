import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase

from apps.assets.models import Asset
from apps.catalog.models import PlatformDomain

MANIFEST = settings.BASE_DIR / "data/virginia_catalog_scope_2026_12_10.json"


class CatalogScopeAuditTests(TestCase):
    def setUp(self):
        self.manifest = json.loads(MANIFEST.read_text())
        self.changes = {item["name"]: item for item in self.manifest["corrections"]}

    def make_asset(self, change, **overrides):
        values = {
            "name": change["name"],
            "record_type": "university",
            "state": "VA",
            "status": Asset.Status.SOURCE_BACKED,
            "visibility": Asset.Visibility.PUBLIC,
            "internal_notes": f"Catalog provenance: {change['provenance']}.",
            "short_description": "Baseline description",
            "unmanned_systems_relevance": "Baseline relevance",
            **{key: value for key, value in change["before"].items()
               if key not in {"platform_domains", "capabilities"}},
            **overrides,
        }
        return Asset.objects.create(**values)

    def run_batch(self, items):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "corrections.json"
            path.write_text(json.dumps({**self.manifest, "corrections": items}))
            output = StringIO()
            call_command("apply_catalog_corrections", corrections=path, stdout=output)
            return output.getvalue()

    def test_out_of_scope_archive_is_reversible_and_idempotent(self):
        change = self.changes["Agora University"]
        asset = self.make_asset(change)
        self.assertIn("Applied 1", self.run_batch([change]))
        asset.refresh_from_db()
        self.assertEqual(asset.status, Asset.Status.ARCHIVED)
        self.assertFalse(Asset.public.filter(pk=asset.pk).exists())
        self.assertTrue(asset.sources.exists())
        self.assertTrue(asset.history.filter(status=Asset.Status.SOURCE_BACKED).exists())
        history_count = asset.history.count()
        self.assertIn("Applied 0", self.run_batch([change]))
        self.assertEqual(asset.history.count(), history_count)

    def test_scope_decision_preserves_divergent_or_portfolio_record(self):
        change = self.changes["Appalachian School of Law"]
        asset = self.make_asset(change, website_url="https://example.org/new-evidence")
        self.assertIn("Applied 0", self.run_batch([change]))
        self.assertTrue(Asset.public.filter(pk=asset.pk).exists())
        asset.website_url = change["before"]["website_url"]
        asset.vipc_portfolio_sector = Asset.VipcPortfolioSector.AEROSPACE
        asset.save()
        self.assertIn("Applied 0", self.run_batch([change]))
        self.assertTrue(Asset.public.filter(pk=asset.pk).exists())

    def test_role_reclassification_preserves_asset_but_removes_unsupported_fields(self):
        change = self.changes["Virginia Inland Port"]
        # The integration path requires exactly the prior taxonomy and scalar values.
        fixture = {
            **change, "before": {k: v for k, v in change["before"].items() if k != "capabilities"},
            "after": {k: v for k, v in change["after"].items() if k != "capabilities"},
        }
        asset = self.make_asset(fixture, record_type="infrastructure")
        asset.platform_domains.set([
            PlatformDomain.objects.create(name=name)
            for name in change["before"]["platform_domains"]
        ])
        self.assertIn("Applied 1", self.run_batch([fixture]))
        asset.refresh_from_db()
        self.assertTrue(Asset.public.filter(pk=asset.pk).exists())
        self.assertFalse(asset.platform_domains.exists())
        self.assertEqual(asset.website_url, change["after"]["website_url"])
