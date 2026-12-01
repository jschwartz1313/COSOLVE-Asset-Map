import json
from datetime import date
from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.assets.education import course_consolidations
from apps.assets.models import Asset

COURSE = "emory-henry-drone-pilot-test-preparation"
ENTRY = course_consolidations()[COURSE]


@override_settings(REQUIRE_SITE_LOGIN=False, PUBLIC_REGION_SLUG="")
class CollegeCourseConsolidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.parent = Asset.objects.create(
            name="Emory & Henry University",
            slug=ENTRY["parent"],
            record_type=Asset.RecordType.UNIVERSITY,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
            overview="Existing institutional overview.",
            short_description="Virginia university.",
            unmanned_systems_relevance="Existing education entry.",
        )
        cls.course = Asset.objects.create(
            name=ENTRY["course_name"],
            slug=COURSE,
            record_type=Asset.RecordType.PROGRAM,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
            short_description="One-credit class.",
            unmanned_systems_relevance="Remote-pilot preparation.",
            internal_notes="Catalog provenance: curated-public-source.",
        )

    def apply(self):
        call_command("consolidate_college_courses", stdout=StringIO(), stderr=StringIO())

    def test_archives_the_course_and_keeps_it_searchable_on_the_parent(self):
        self.apply()
        self.parent.refresh_from_db()
        self.course.refresh_from_db()
        self.assertEqual(self.course.status, Asset.Status.ARCHIVED)
        self.assertEqual(self.parent.status, Asset.Status.SOURCE_BACKED)
        self.assertFalse(self.parent.is_editorially_reviewed)
        self.assertTrue(self.parent.overview.startswith("Existing institutional overview.\n\n"))
        self.assertIn(ENTRY["summary"], self.parent.overview)
        self.assertEqual(self.parent.sources.get().url, ENTRY["sources"][0]["url"])
        self.assertRedirects(
            self.client.get(self.course.get_absolute_url()), self.parent.get_absolute_url()
        )
        directory = self.client.get(reverse("core:directory"), {"q": ENTRY["course_name"]})
        self.assertContains(directory, self.parent.get_absolute_url())
        self.assertNotContains(directory, self.course.get_absolute_url())
        results = self.client.get(reverse("api:asset-geojson"), {"q": "ENVS 330"}).json()
        self.assertEqual([item["properties"]["slug"] for item in results["features"]],
                         [self.parent.slug])

        self.apply()
        self.parent.refresh_from_db()
        self.assertEqual(self.parent.overview.count(ENTRY["summary"]), 1)
        self.assertEqual(self.parent.sources.count(), 1)
        self.assertEqual(self.course.review_comments.count(), 1)

    def test_private_parent_does_not_get_unpublished_or_redirected(self):
        self.parent.visibility = Asset.Visibility.INTERNAL
        self.parent.save()
        self.apply()
        self.course.refresh_from_db()
        self.assertEqual(self.course.status, Asset.Status.SOURCE_BACKED)
        self.assertFalse(self.parent.sources.exists())
        self.parent.visibility = Asset.Visibility.PUBLIC
        self.parent.save()
        self.apply()
        self.parent.visibility = Asset.Visibility.INTERNAL
        self.parent.save()
        self.assertEqual(self.client.get(self.course.get_absolute_url()).status_code, 404)

    def test_preserves_a_staff_edited_course_and_rejected_source(self):
        source = self.parent.sources.create(**ENTRY["sources"][0], verification_status="rejected")
        self.apply()
        self.course.refresh_from_db()
        self.assertEqual(self.course.status, Asset.Status.SOURCE_BACKED)
        source.verification_status = "unreviewed"
        source.save()
        self.course._history_user = get_user_model().objects.create_user("course-editor")
        self.course.overview = "Staff maintained course details."
        self.course.save()
        self.apply()
        self.course.refresh_from_db()
        self.assertEqual(self.course.status, Asset.Status.SOURCE_BACKED)
        self.assertEqual(self.course.overview, "Staff maintained course details.")

    def test_does_not_rearchive_an_explicitly_restored_course(self):
        self.apply()
        self.course.refresh_from_db()
        self.course.status = Asset.Status.SOURCE_BACKED
        self.course.save()
        self.apply()
        self.course.refresh_from_db()
        self.assertEqual(self.course.status, Asset.Status.SOURCE_BACKED)
        self.assertEqual(self.client.get(self.course.get_absolute_url()).status_code, 200)

    def test_program_profiles_keep_the_old_urls_but_do_not_inherit_course_reviews(self):
        path = settings.BASE_DIR / "data/education_program_corrections_2026_12_01.json"
        items = json.loads(path.read_text())["corrections"]
        for item in items:
            asset = Asset.objects.create(
                name=item["name"],
                record_type=Asset.RecordType.PROGRAM,
                status=Asset.Status.PUBLISHED,
                visibility=Asset.Visibility.PUBLIC,
                last_verified_at=date(2026, 8, 24),
                reviewed_at=timezone.now(),
                internal_notes="Catalog provenance: curated-public-source.",
                **item["before"],
            )
            url = asset.get_absolute_url()
            call_command("apply_catalog_corrections", corrections=path, stdout=StringIO())
            asset.refresh_from_db()
            self.assertEqual(asset.get_absolute_url(), url)
            self.assertEqual(asset.public_name, item["after"]["display_name"])
            self.assertIsNone(asset.last_verified_at)
            self.assertIsNone(asset.reviewed_at)
            self.assertEqual(asset.status, Asset.Status.SOURCE_BACKED)
            self.assertContains(self.client.get(url), item["after"]["short_description"])
