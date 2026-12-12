from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.assets.consolidations import PROJECT_BATCH, catalog_consolidations
from apps.assets.models import Asset


@override_settings(REQUIRE_SITE_LOGIN=False, PUBLIC_REGION_SLUG="")
class CatalogProfileConsolidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.entries = [
            entry for entry in catalog_consolidations().values() if entry["batch"] == PROJECT_BATCH
        ]
        shared = {
            "status": Asset.Status.SOURCE_BACKED,
            "visibility": Asset.Visibility.PUBLIC,
            "short_description": "Catalog fixture.",
            "unmanned_systems_relevance": "Catalog fixture.",
        }
        for entry in cls.entries:
            Asset.objects.create(
                slug=entry["slug"],
                name=entry["name"],
                record_type=entry["type"],
                internal_notes="Catalog provenance: curated-public-source.",
                **shared,
            )
            Asset.objects.create(
                slug=entry["parent"],
                name=entry["parent"].replace("-", " ").title(),
                record_type=entry["parent_type"],
                overview="Original profile information.",
                **shared,
            )

    def consolidate(self):
        out = StringIO()
        call_command("consolidate_catalog_profiles", stdout=out)
        return out.getvalue()

    def test_all_projects_resolve_to_their_retained_profiles(self):
        self.assertEqual(len(self.entries), 9)
        self.assertIn("Consolidated 9 catalog records; preserved 0.", self.consolidate())
        self.assertEqual(Asset.objects.count(), 18)
        self.assertEqual(Asset.public.count(), 9)
        for entry in self.entries:
            with self.subTest(slug=entry["slug"]):
                child = Asset.objects.get(slug=entry["slug"])
                parent = Asset.public.get(slug=entry["parent"])
                self.assertEqual(child.status, Asset.Status.ARCHIVED)
                self.assertEqual(parent.record_type, entry["parent_type"])
                self.assertEqual(
                    parent.overview, "Original profile information.\n\n" + entry["summary"]
                )
                self.assertEqual(parent.search_aliases, entry["name"])
                self.assertEqual(
                    set(parent.sources.values_list("url", flat=True)),
                    {source["url"] for source in entry["sources"]},
                )
                self.assertRedirects(
                    self.client.get(child.get_absolute_url()), parent.get_absolute_url()
                )
                self.assertEqual(
                    self.client.get(reverse("api:asset-detail", args=[child.slug])).status_code,
                    404,
                )

        self.assertIn("Consolidated 0 catalog records; preserved 0.", self.consolidate())

    def test_old_aviation_project_names_find_the_airport_without_a_second_listing(self):
        self.consolidate()
        for entry in self.entries:
            if entry["parent_type"] != Asset.RecordType.INFRASTRUCTURE:
                continue
            with self.subTest(slug=entry["slug"]):
                query = {"q": entry["name"]}
                response = self.client.get(reverse("api:asset-geojson"), query)
                data = response.json()
                self.assertEqual(data["result_count"], 1)
                self.assertEqual(data["features"][0]["properties"]["slug"], entry["parent"])
                self.assertEqual(data["features"][0]["properties"]["record_type"], "infrastructure")


@override_settings(REQUIRE_SITE_LOGIN=False, PUBLIC_REGION_SLUG="")
class PostCorrectionConsolidationTests(TestCase):
    def test_equipment_legacy_permalink_still_requires_one_matching_child(self):
        entry = catalog_consolidations()["vcu-arvl-robotic-drone-system"]
        shared = {
            "record_type": "facility",
            "short_description": "University laboratory fixture.",
            "unmanned_systems_relevance": "Indoor robotics research.",
            "status": Asset.Status.SOURCE_BACKED,
            "visibility": Asset.Visibility.PUBLIC,
            "internal_notes": "Catalog provenance: curated-public-source.",
        }
        parent = Asset.objects.create(slug=entry["parent"], name="VCU ARVL", **shared)
        child = Asset.objects.create(slug=entry["legacy_slug"], name=entry["name"], **shared)
        other = Asset.objects.create(slug=entry["slug"], name="Different asset", **shared)
        call_command("consolidate_catalog_profiles", stdout=StringIO(), stderr=StringIO())
        self.assertEqual(Asset.public.count(), 3)
        other.slug = "separate-facility"
        other.save()
        for _ in range(2):
            call_command("consolidate_catalog_profiles", stdout=StringIO())
        parent.refresh_from_db()
        self.assertEqual(parent.overview.count(entry["summary"]), 1)
        self.assertRedirects(self.client.get(child.get_absolute_url()), parent.get_absolute_url())
        self.assertTrue(Asset.public.filter(pk=other.pk).exists())

    def test_historical_lab_is_archived_only_after_catalog_corrections(self):
        entry = catalog_consolidations()["virginia-tech-autonomous-systems-and-control-laboratory"]
        shared = {
            "status": Asset.Status.SOURCE_BACKED,
            "visibility": Asset.Visibility.PUBLIC,
            "short_description": "Catalog fixture.",
            "unmanned_systems_relevance": "Catalog fixture.",
        }
        child = Asset.objects.create(
            slug=entry["slug"],
            name=entry["name"],
            record_type=Asset.RecordType.FACILITY,
            internal_notes="Catalog provenance: curated-public-source.",
            **shared,
        )
        parent = Asset.objects.create(
            slug=entry["parent"],
            name="Virginia Tech",
            record_type=Asset.RecordType.UNIVERSITY,
            overview="Original university overview.",
            **shared,
        )

        call_command("consolidate_catalog_profiles", stdout=StringIO())
        self.assertTrue(Asset.public.filter(pk=child.pk).exists())
        child.record_type = Asset.RecordType.ORGANIZATION
        child.save(update_fields=["record_type"])

        for _ in range(2):
            call_command("consolidate_catalog_profiles", "--after-corrections", stdout=StringIO())
        child.refresh_from_db()
        parent.refresh_from_db()
        self.assertEqual(child.status, Asset.Status.ARCHIVED)
        self.assertEqual(parent.overview, "Original university overview.\n\n" + entry["summary"])
        self.assertEqual(parent.search_aliases, entry["name"])
        self.assertTrue(parent.sources.filter(url=entry["sources"][0]["url"]).exists())
        self.assertRedirects(self.client.get(child.get_absolute_url()), parent.get_absolute_url())
