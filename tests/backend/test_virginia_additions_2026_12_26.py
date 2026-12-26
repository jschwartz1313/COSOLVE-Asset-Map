import json
from datetime import date
from io import StringIO

from django.conf import settings
from django.contrib.gis.geos import GEOSGeometry, Point
from django.core.management import call_command
from django.test import TestCase

from apps.assets.manufacturing import compare_manufacturing, manufacturing_candidates
from apps.assets.models import Asset
from apps.assets.testing import compare_site, filter_access, testing_candidates
from apps.catalog.models import PlatformDomain, StrategicCategory

CATALOG = settings.BASE_DIR / "data/asset_expansion_2026_12_26.json"
MANUFACTURING = settings.BASE_DIR / "data/manufacturing_fit_2026_12_26.json"
LONGBOW = settings.BASE_DIR / "data/virginia_longbow_website_2026_12_26.json"


def load_additions():
    call_command("seed_real_data", catalog=CATALOG, add_missing=True, stdout=StringIO())
    call_command("seed_manufacturing_fit", seed=MANUFACTURING, apply=True, stdout=StringIO())


class VirginiaAdditionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.catalog = json.loads(CATALOG.read_text())
        load_additions()

    def test_public_entries_have_evidence_and_pins_in_their_regions(self):
        features = json.loads(
            (settings.BASE_DIR / "static/data/virginia-regions.geojson").read_text()
        )["features"]
        regions = {
            f["properties"]["region_slug"]: GEOSGeometry(json.dumps(f["geometry"]))
            for f in features
        }
        records = self.catalog["records"]
        self.assertEqual(len(records), self.catalog["record_count"])
        self.assertEqual(Asset.public.count(), len(records))
        for row in records:
            with self.subTest(name=row["name"]):
                self.assertTrue(row["identity_guard_terms"])
                asset = Asset.public.get(name=row["name"], state="VA")
                asset.full_clean()
                sources = set(asset.sources.filter(is_public=True).values_list("url", flat=True))
                self.assertEqual(sources, {s["url"] for s in row["sources"]})
                self.assertIn(asset.website_url, sources)
                self.assertIn(asset.contact_url, sources)
                self.assertIn(asset.activity_source_url, sources)
                self.assertTrue(asset.current_activity and asset.unmanned_systems_relevance)
                self.assertTrue(asset.contact_text and asset.location_notes)
                self.assertTrue(asset.location_source_url)
                if asset.location_method == Asset.LocationMethod.UNMAPPED:
                    self.assertIsNone(asset.latitude)
                    self.assertIsNone(asset.longitude)
                else:
                    self.assertTrue(asset.has_public_coordinates)
                    point = Point(float(asset.longitude), float(asset.latitude), srid=4326)
                    self.assertTrue(regions[asset.region.slug].covers(point))
                self.assertContains(self.client.get(asset.get_absolute_url()), asset.website_url)

    def test_practice_and_wind_tunnel_listings_are_not_commercial_flight_ranges(self):
        sites = testing_candidates(Asset.public.all())
        self.assertEqual(sites.count(), 6)
        for name in ("Virginia Tech Towing Tank", "Element Rustburg Underwater Test Facility"):
            tank = Asset.public.get(name=name)
            self.assertTrue(tank.platform_domains.filter(name="Undersea systems").exists())
            self.assertFalse(sites.filter(pk=tank.pk).exists())
        research = filter_access(sites, "research")
        self.assertEqual(research.count(), 4)
        langley = research.filter(name__startswith="NASA Langley")
        self.assertEqual(langley.count(), 2)
        self.assertEqual({a.location_role for a in langley}, {Asset.LocationRole.CAMPUS})
        self.assertEqual(len({(a.latitude, a.longitude) for a in langley}), 1)
        robots = research.get(city="Charlottesville")
        tunnel = research.get(city="Norfolk")
        self.assertEqual(compare_site(robots, {"activity": "autonomy"})["state"], "match")
        self.assertEqual(compare_site(tunnel, {"activity": "autonomy"})["state"], "unknown")
        self.assertEqual(filter_access(sites, "restricted").count(), 2)
        self.assertFalse(filter_access(sites, "commercial").exists())
        for site in sites:
            self.assertTrue(site.test_access)
            result = compare_site(site, {"activity": "flight"})
            self.assertTrue(result["evidence_usable"])
            self.assertEqual(result["state"], "unknown")

    def test_longbow_link_restored_once_without_reactivating_the_range(self):
        asset = Asset.objects.create(
            name="Longbow Unmanned Systems Research and Test Center",
            state="VA",
            record_type=Asset.RecordType.OPERATING_ENVIRONMENT,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
            activity_status=Asset.ActivityStatus.HISTORICAL,
            activity_last_verified_at=date(2026, 12, 12),
            activity_source_url=(
                "https://www.nasa.gov/news-release/nasa-enters-space-act-agreement-with-"
                "longbow-to-develop-drone-flight-research-corridors/"
            ),
            internal_notes="Catalog provenance: curated-public-source.",
            short_description="Historic test center at Fort Monroe.",
            unmanned_systems_relevance="Historical flight test activity.",
        )
        asset.platform_domains.add(PlatformDomain.objects.get(slug="unmanned-aircraft-systems"))
        asset.strategic_categories.add(
            StrategicCategory.objects.get(slug="test-and-operational-environments")
        )
        for _ in range(2):
            call_command("apply_catalog_corrections", corrections=LONGBOW, stdout=StringIO())
        asset.refresh_from_db()
        self.assertEqual(asset.website_url, "https://www.usrtc.org/")
        self.assertIn("USRTC", asset.search_aliases.splitlines())
        self.assertEqual(asset.sources.filter(url=asset.website_url, is_public=True).count(), 1)
        self.assertEqual(asset.activity_status, Asset.ActivityStatus.HISTORICAL)
        self.assertFalse(testing_candidates(Asset.public.all()).filter(pk=asset.pk).exists())

    def test_manufacturing_matches_need_evidence_not_just_a_company_address(self):
        makers = manufacturing_candidates(Asset.public.all())
        self.assertEqual(makers.count(), 4)
        shop = makers.get(city="Newport News")
        supplier = makers.get(city="Virginia Beach")
        self.assertEqual(shop.location_role, Asset.LocationRole.MANUFACTURING)
        self.assertEqual(supplier.location_role, Asset.LocationRole.OFFICE)
        for item in (shop, supplier):
            self.assertEqual(compare_manufacturing(item, {"mode": "prototyping"})["state"], "match")
        request = {"process": "composite-fabrication", "access": "commercial"}
        self.assertEqual(compare_manufacturing(shop, request)["state"], "match")
        self.assertEqual(compare_manufacturing(supplier, request)["state"], "unknown")
        self.assertFalse(Asset.public.get(name="HALO Aeronautics, LLC").has_public_coordinates)

    def test_components_and_offices_do_not_imply_a_working_factory(self):
        makers = manufacturing_candidates(Asset.public.all())
        motor = makers.get(city="Radford")
        electronics = makers.get(city="Amherst")
        requested = {"process": "motor-manufacturing", "access": "commercial"}
        self.assertEqual(compare_manufacturing(motor, requested)["state"], "match")
        self.assertEqual(compare_manufacturing(electronics, requested)["state"], "unknown")
        requested = {"process": "electronics-assembly", "mode": "contract-manufacturing"}
        self.assertEqual(compare_manufacturing(electronics, requested)["state"], "match")
        developer = Asset.public.get(name="Gwaihir Robotics")
        self.assertEqual(developer.activity_status, Asset.ActivityStatus.DEVELOPING)
        self.assertFalse(developer.has_public_coordinates)
        self.assertFalse(makers.filter(pk=developer.pk).exists())
        for name in ("Silent Falcon UAS Technologies", "Highlands Aero Flight Center"):
            office = Asset.public.get(name=name)
            self.assertEqual(office.location_role, Asset.LocationRole.OFFICE)
            self.assertFalse(makers.filter(pk=office.pk).exists())
            self.assertFalse(testing_candidates(Asset.public.all()).filter(pk=office.pk).exists())

    def test_replay_preserves_edits_and_does_not_recreate_old_identities(self):
        company = Asset.objects.get(name="Lincoln Surveying")
        company.name = "Renamed survey practice"
        company.save()
        Asset.objects.get(name="Racey Engineering, PLLC").delete()
        shop = Asset.objects.get(city="Newport News")
        shop.contact_text = "Updated by staff"
        shop.save()
        fit = shop.manufacturing_profile
        fit.notes = "Staff-reviewed capabilities"
        fit.save()
        load_additions()
        self.assertFalse(Asset.objects.filter(name="Lincoln Surveying").exists())
        self.assertFalse(Asset.objects.filter(name="Racey Engineering, PLLC").exists())
        shop.refresh_from_db()
        self.assertEqual(shop.contact_text, "Updated by staff")
        self.assertEqual(shop.manufacturing_profile.notes, "Staff-reviewed capabilities")
