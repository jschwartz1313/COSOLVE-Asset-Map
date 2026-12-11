import csv
import io

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset
from apps.catalog.models import Region, StrategicCategory
from apps.sources.models import Source


class ImportWorkflowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            "staff", email="staff@example.test", password="test"
        )
        self.client.force_login(self.user)
        self.region = Region.objects.create(name="Hampton Roads")
        self.category = StrategicCategory.objects.create(name="Test environments")

    def upload(self, content):
        file = SimpleUploadedFile("assets.csv", content.encode(), content_type="text/csv")
        return self.client.post(reverse("imports:preview"), {"file": file})

    def test_import_requires_staff(self):
        self.client.logout()
        response = self.client.get(reverse("imports:preview"))
        self.assertEqual(response.status_code, 302)

    def test_preview_and_commit_create_internal_draft(self):
        content = (
            "name,record_type,short_description,unmanned_systems_relevance,city,region,strategic_categories\n"
            "Demo Import,facility,Fixture,Supports testing,Norfolk,"
            f"{self.region.slug},{self.category.slug}\n"
        )
        response = self.upload(content)
        self.assertContains(response, "Ready")
        response = self.client.post(reverse("imports:commit"), follow=True)
        self.assertEqual(response.status_code, 200)
        asset = Asset.objects.get(name="Demo Import")
        self.assertEqual(asset.status, Asset.Status.DRAFT)
        self.assertEqual(asset.visibility, Asset.Visibility.INTERNAL)
        self.assertEqual(list(asset.strategic_categories.all()), [self.category])

    def test_invalid_taxonomy_blocks_commit(self):
        content = (
            "name,record_type,short_description,unmanned_systems_relevance,strategic_categories\n"
            "Demo Import,facility,Fixture,Supports testing,unknown-category\n"
        )
        response = self.upload(content)
        self.assertContains(response, "Unknown strategic_categories")
        self.client.post(reverse("imports:commit"))
        self.assertFalse(Asset.objects.exists())

    def test_preview_rejects_unsourced_current_activity(self):
        content = (
            "name,record_type,short_description,unmanned_systems_relevance,"
            "activity_status,current_activity\n"
            "Demo Import,facility,Fixture,Supports testing,active,Current flight testing\n"
        )
        response = self.upload(content)
        self.assertContains(
            response, "Current activity and partnership claims require a public source"
        )
        self.assertContains(
            response, "Current activity and partnership claims require a review date"
        )

    def test_partial_update_preserves_omitted_details_and_taxonomy(self):
        asset = Asset.objects.create(
            name="Partial update",
            record_type=Asset.RecordType.FACILITY,
            short_description="Before",
            unmanned_systems_relevance="Testing",
            city="Norfolk",
            latitude="36.850000",
            longitude="-76.280000",
            location_precision=Asset.LocationPrecision.EXACT,
            overview="Keep the profile",
            contact_url="https://example.org/contact",
            region=self.region,
            activity_status=Asset.ActivityStatus.ACTIVE,
            current_activity="Testing",
            activity_source_url="https://example.org/activity",
            activity_last_verified_at=timezone.localdate(),
        )
        asset.strategic_categories.add(self.category)
        response = self.upload(
            "slug,name,record_type,short_description,unmanned_systems_relevance,current_activity\n"
            f"{asset.slug},Renamed asset,facility,After,Testing,Updated testing\n"
        )
        self.assertContains(response, "Ready")
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        asset.refresh_from_db()
        self.assertEqual(asset.name, "Renamed asset")
        self.assertEqual(asset.city, "Norfolk")
        self.assertEqual(str(asset.latitude), "36.850000")
        self.assertEqual(asset.location_precision, Asset.LocationPrecision.EXACT)
        self.assertEqual(asset.overview, "Keep the profile")
        self.assertEqual(asset.contact_url, "https://example.org/contact")
        self.assertEqual(asset.current_activity, "Updated testing")
        self.assertEqual(asset.region, self.region)
        self.assertEqual(list(asset.strategic_categories.all()), [self.category])

    def test_invalid_coordinates_and_field_lengths_block_preview(self):
        for latitude in ("91", "NaN", "Infinity", "36.1234567"):
            with self.subTest(latitude=latitude):
                response = self.upload(
                    "name,record_type,short_description,unmanned_systems_relevance,latitude,longitude\n"
                    f"Invalid asset,facility,Fixture,Testing,{latitude},-76.2\n"
                )
                self.assertFalse(response.context["can_commit"])
                self.client.post(reverse("imports:commit"))
                self.assertFalse(Asset.objects.exists())
        response = self.upload(
            "name,record_type,short_description,unmanned_systems_relevance\n"
            f"{'A' * 221},facility,Fixture,Testing\n"
        )
        self.assertFalse(response.context["can_commit"])

    def test_invalid_second_upload_cannot_commit_previous_preview(self):
        self.upload(
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "Stale preview,facility,Fixture,Testing\n"
        )
        self.upload("wrong,headers\ninvalid,data\n")
        self.client.post(reverse("imports:commit"))
        self.assertFalse(Asset.objects.exists())

    def test_repeated_assets_in_file_block_commit(self):
        response = self.upload(
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "Repeated asset,facility,Fixture,Testing\n"
            "Repeated asset,facility,Other fixture,Testing\n"
        )
        self.assertContains(response, "This asset occurs more than once")
        self.client.post(reverse("imports:commit"))
        self.assertFalse(Asset.objects.exists())

    def test_add_permission_does_not_allow_updating_existing_assets(self):
        user = get_user_model().objects.create_user("importer", password="test", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="add_asset"))
        asset = Asset.objects.create(
            name="Protected",
            record_type=Asset.RecordType.FACILITY,
            short_description="Original",
            unmanned_systems_relevance="Testing",
        )
        self.client.force_login(user)
        self.upload(
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "Protected,facility,Changed,Testing\n"
        )
        response = self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        self.assertEqual(response.status_code, 403)
        asset.refresh_from_db()
        self.assertEqual(asset.short_description, "Original")

    def test_round_trip_preserves_private_and_same_title_sources(self):
        asset = Asset.objects.create(
            name="Source round trip",
            record_type=Asset.RecordType.FACILITY,
            short_description="Fixture",
            unmanned_systems_relevance="Testing",
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )
        private = Source.objects.create(
            asset=asset,
            title="Shared source title",
            url="https://example.org/private",
            is_public=False,
        )
        public = Source.objects.create(
            asset=asset,
            title="Shared source title",
            url="https://example.org/public",
            http_status=403,
            last_checked_at=timezone.now(),
            link_review_status=Source.LinkReviewStatus.ACCEPTED,
            link_review_notes="Official evidence confirmed in a browser",
        )
        exported = self.client.get(reverse("imports:export"))
        self.assertNotContains(exported, private.url)
        exported = self.client.get(reverse("imports:export"), {"scope": "all"})
        response = self.upload(exported.content.decode())
        self.assertContains(response, "Ready")
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        private.refresh_from_db()
        public.refresh_from_db()
        self.assertFalse(private.is_public)
        self.assertEqual(asset.sources.count(), 2)
        self.assertEqual(public.link_review_status, Source.LinkReviewStatus.ACCEPTED)

    def test_malformed_csv_blocks_commit(self):
        for content in (
            "name,record_type,short_description,unmanned_systems_relevance,city\n"
            "Short row,facility,Fixture,Testing\n",
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "Bad text,facility,Fixture,Test\x00ing\n",
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "Unquoted,facility,Fixture,Testing,Extra\n",
            "name,name,record_type,short_description,unmanned_systems_relevance\n"
            "First,Second,facility,Fixture,Testing\n",
            'name,record_type,short_description,unmanned_systems_relevance\n"Unclosed',
        ):
            with self.subTest(content=content):
                response = self.upload(content)
                self.assertFalse(response.context.get("can_commit", False))
                self.client.post(reverse("imports:commit"))
                self.assertFalse(Asset.objects.exists())

    def test_working_export_literal_values_survive_reimport(self):
        asset = Asset.objects.create(
            name="Literal values", record_type="facility", short_description="'Quoted name",
            unmanned_systems_relevance="Testing", contact_phone="+1 555 0100",
        )
        exported = self.client.get(reverse("imports:export"), {"scope": "all"}).content.decode()
        row = next(csv.DictReader(io.StringIO(exported)))
        self.assertEqual(row["contact_phone"], "'+1 555 0100")
        self.assertEqual(row["short_description"], "''Quoted name")
        self.assertTrue(self.upload(exported).context["can_commit"])
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        asset.refresh_from_db()
        self.assertEqual(asset.contact_phone, "+1 555 0100")
        self.assertEqual(asset.short_description, "'Quoted name")

    def test_stale_preview_rolls_back_earlier_rows_and_keeps_newer_edit(self):
        existing = Asset.objects.create(
            name="Edited asset",
            record_type="facility",
            short_description="Before",
            unmanned_systems_relevance="Testing",
        )
        response = self.upload(
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "First draft,facility,New,Testing\nEdited asset,facility,CSV,Testing\n"
        )
        self.assertTrue(response.context["can_commit"])
        existing.short_description = "Newer staff edit"
        existing.save()
        response = self.client.post(
            reverse("imports:commit"), {"update_existing": "1"}, follow=True
        )
        self.assertContains(response, "changed since preview")
        existing.refresh_from_db()
        self.assertEqual(existing.short_description, "Newer staff edit")
        self.assertFalse(Asset.objects.filter(name="First draft").exists())

    def test_classification_change_after_preview_is_preserved(self):
        asset = Asset.objects.create(
            name="Retagged", record_type="facility", short_description="Before",
            unmanned_systems_relevance="Testing",
        )
        response = self.upload(
            "name,record_type,short_description,unmanned_systems_relevance,strategic_categories\n"
            "Retagged,facility,CSV,Testing,\n"
        )
        self.assertTrue(response.context["can_commit"])
        asset.strategic_categories.add(self.category)
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        asset.refresh_from_db()
        self.assertEqual(asset.short_description, "Before")
        self.assertEqual(list(asset.strategic_categories.all()), [self.category])

    def test_mistyped_slug_cannot_update_by_name(self):
        Asset.objects.create(name="Name match", record_type="facility", short_description="Before",
                             unmanned_systems_relevance="Testing")
        response = self.upload(
            "slug,name,record_type,short_description,unmanned_systems_relevance\n"
            "different-record,Name match,facility,Changed,Testing\n"
        )
        self.assertContains(response, "exact slug")
        self.assertNotIn("asset_import_rows", self.client.session)

    def test_import_adds_distinct_evidence_without_replacing_private_source(self):
        existing = Asset.objects.create(
            name="Evidence asset",
            record_type="facility",
            short_description="Before",
            unmanned_systems_relevance="Testing",
        )
        original = Source.objects.create(asset=existing, title="Operator", url="https://example.org/1",
                                         is_public=False)
        self.upload("name,record_type,short_description,unmanned_systems_relevance,source_title,source_url\n"
                    "Evidence asset,facility,CSV,Testing,Operator,https://example.org/2\n")
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        original.refresh_from_db()
        self.assertEqual(original.url, "https://example.org/1")
        self.assertFalse(existing.sources.get(url="https://example.org/2").is_public)

    def test_changed_database_constraint_cancels_entire_import(self):
        self.upload(
            "name,record_type,short_description,unmanned_systems_relevance\n"
            "First new asset,facility,Fixture,Testing\n"
            "Created since preview,facility,Fixture,Testing\n"
        )
        existing = Asset.objects.create(
            name="Created since preview",
            record_type=Asset.RecordType.FACILITY,
            short_description="Keep original",
            unmanned_systems_relevance="Testing",
        )
        response = self.client.post(reverse("imports:commit"), follow=True)
        self.assertContains(response, "Import cancelled")
        self.assertEqual(list(Asset.objects.all()), [existing])

    def test_duplicate_can_be_updated_and_returned_to_review(self):
        existing = Asset.objects.create(
            name="Demo Import",
            city="Norfolk",
            record_type=Asset.RecordType.FACILITY,
            short_description="Old description",
            unmanned_systems_relevance="Old relevance",
            status=Asset.Status.PUBLISHED,
            visibility=Asset.Visibility.PUBLIC,
            reviewed_at=timezone.now(),
            last_verified_at=timezone.localdate(),
        )
        content = (
            "name,record_type,short_description,unmanned_systems_relevance,city\n"
            "Demo Import,facility,Updated description,Updated relevance,Norfolk\n"
        )
        response = self.upload(content)
        self.assertContains(response, "Existing record")
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})
        existing.refresh_from_db()
        self.assertEqual(existing.short_description, "Updated description")
        self.assertEqual(existing.status, Asset.Status.NEEDS_REVIEW)
        self.assertEqual(existing.visibility, Asset.Visibility.INTERNAL)
        self.assertIsNone(existing.reviewed_at)

    def test_data_quality_dashboard_requires_staff(self):
        self.client.logout()
        response = self.client.get(reverse("imports:data-quality"))
        self.assertEqual(response.status_code, 302)

    def test_data_quality_dashboard_reports_missing_fields(self):
        asset = Asset.objects.create(
            name="Needs Review",
            record_type=Asset.RecordType.FACILITY,
            short_description="Fixture",
            unmanned_systems_relevance="Supports testing",
            status=Asset.Status.NEEDS_REVIEW,
        )
        Source.objects.create(
            asset=asset,
            title="Unreviewed source",
            url="https://example.org/unreviewed",
        )
        response = self.client.get(reverse("imports:data-quality"))
        self.assertContains(response, "Needs Review")
        self.assertContains(response, "missing public sources")
        self.assertContains(response, "Unreviewed source")
        self.assertContains(response, "Repeated relevance copy")
        self.assertContains(response, "Incomplete profiles or contacts")

    def test_data_quality_taxonomy_queue_allows_broad_university_records(self):
        university = Asset.objects.create(
            name="Broad University",
            record_type=Asset.RecordType.UNIVERSITY,
            short_description="Statewide higher-education capacity.",
            unmanned_systems_relevance="Supporting workforce infrastructure.",
            status=Asset.Status.SOURCE_BACKED,
        )
        university.strategic_categories.add(self.category)
        Asset.objects.create(
            name="Unclassified Facility",
            record_type=Asset.RecordType.FACILITY,
            short_description="Facility requiring classification.",
            unmanned_systems_relevance="Potential test infrastructure.",
            status=Asset.Status.SOURCE_BACKED,
        )

        response = self.client.get(reverse("imports:data-quality"))

        self.assertEqual(response.context["missing_taxonomy_count"], 1)
        self.assertContains(response, "Unclassified Facility")

    def test_export_requires_staff(self):
        self.client.logout()
        response = self.client.get(reverse("imports:export"))
        self.assertEqual(response.status_code, 302)

    def test_export_requires_export_permission(self):
        user = get_user_model().objects.create_user("viewer", password="test", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="view_asset"))
        self.client.force_login(user)
        response = self.client.get(reverse("imports:export"))
        self.assertEqual(response.status_code, 403)

    def test_export_honors_active_asset_filters(self):
        matching = Asset.objects.create(
            name="Matching Facility",
            record_type=Asset.RecordType.FACILITY,
            short_description="Matching export fixture.",
            unmanned_systems_relevance="Supports filtered export testing.",
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )
        excluded = Asset.objects.create(
            name="Excluded University",
            record_type=Asset.RecordType.UNIVERSITY,
            short_description="Excluded export fixture.",
            unmanned_systems_relevance="Supports filtered export testing.",
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )

        response = self.client.get(
            reverse("imports:export"),
            {"record_type": Asset.RecordType.FACILITY},
        )

        content = response.content.decode()
        self.assertContains(response, matching.name)
        self.assertNotIn(excluded.name, content)

    def test_complete_export_can_be_imported_without_losing_data(self):
        asset = Asset.objects.create(
            name="Round Trip Asset",
            record_type=Asset.RecordType.FACILITY,
            short_description="Complete working export fixture.",
            overview="A full profile that should survive the spreadsheet round trip.",
            unmanned_systems_relevance="Supports round-trip spreadsheet review.",
            website_url="https://example.org/asset",
            contact_text="Facility public information",
            contact_phone="757-555-0123",
            contact_email="asset@example.org",
            contact_url="https://example.org/asset/contact",
            activity_status=Asset.ActivityStatus.ACTIVE,
            current_activity="Current source-backed flight testing.",
            partnership_opportunities="Public test participation inquiries are accepted.",
            activity_source_url="https://example.org/activity",
            activity_last_verified_at=timezone.localdate(),
            owner_operator="Example operator",
            available_acreage="12.50",
            development_status=Asset.DevelopmentStatus.IN_DEVELOPMENT,
            development_notes="A second test pad is planned.",
            infrastructure_access="Road, power, and controlled airspace access.",
            development_source_url="https://example.org/development",
            development_last_verified_at=timezone.localdate(),
            address_line="100 Test Way",
            city="Norfolk",
            state="VA",
            postal_code="23510",
            latitude="36.850000",
            longitude="-76.280000",
            region=self.region,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
            internal_notes="Preserve this staff note.",
        )
        asset.strategic_categories.add(self.category)
        Source.objects.create(
            asset=asset,
            title="Round trip source",
            url="https://example.org/source",
        )
        exported = self.client.get(reverse("imports:export"), {"scope": "all"})
        upload = SimpleUploadedFile("round-trip.csv", exported.content, content_type="text/csv")
        preview = self.client.post(reverse("imports:preview"), {"file": upload})
        self.assertContains(preview, "Ready")
        self.client.post(reverse("imports:commit"), {"update_existing": "1"})

        asset.refresh_from_db()
        self.assertEqual(asset.status, Asset.Status.NEEDS_REVIEW)
        self.assertEqual(asset.internal_notes, "Preserve this staff note.")
        self.assertEqual(
            asset.overview,
            "A full profile that should survive the spreadsheet round trip.",
        )
        self.assertEqual(asset.contact_phone, "757-555-0123")
        self.assertEqual(asset.contact_email, "asset@example.org")
        self.assertEqual(asset.contact_url, "https://example.org/asset/contact")
        self.assertEqual(asset.activity_status, Asset.ActivityStatus.ACTIVE)
        self.assertEqual(asset.current_activity, "Current source-backed flight testing.")
        self.assertEqual(asset.owner_operator, "Example operator")
        self.assertEqual(str(asset.available_acreage), "12.50")
        self.assertEqual(
            asset.development_status,
            Asset.DevelopmentStatus.IN_DEVELOPMENT,
        )
        self.assertEqual(list(asset.strategic_categories.all()), [self.category])
        self.assertEqual(asset.sources.get().url, "https://example.org/source")
