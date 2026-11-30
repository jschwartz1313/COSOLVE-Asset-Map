from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.assets.management.commands.classify_companies import CHANGE_REASON
from apps.assets.models import Asset
from apps.catalog.models import StrategicCategory


@override_settings(REQUIRE_SITE_LOGIN=False, PUBLIC_REGION_SLUG="")
class CompanyClassificationTests(TestCase):
    def make_asset(self, name, *, city="Hampton", record_type=Asset.RecordType.ORGANIZATION):
        return Asset.objects.create(
            name=name, city=city, state="VA", record_type=record_type,
            short_description="Documented fixture asset.",
            unmanned_systems_relevance="Documented technology provider.",
            visibility=Asset.Visibility.PUBLIC, status=Asset.Status.SOURCE_BACKED,
        )

    def test_preview_then_classify_only_matching_business_identities(self):
        company = self.make_asset("Adaptive Aerospace Group")
        organization = self.make_asset("757 Collab", city="Norfolk")
        other_city = self.make_asset("Adaptive Aerospace Group", city="Richmond")
        facility = self.make_asset(
            "Advanced Aircraft Company", record_type=Asset.RecordType.FACILITY,
        )
        category = StrategicCategory.objects.create(name="Companies and solution providers")
        company.strategic_categories.add(category)
        original = Asset.objects.filter(pk=company.pk).values().get()

        output = StringIO()
        call_command("classify_companies", stdout=output)
        self.assertIn("Would update 1 existing record(s).", output.getvalue())
        self.assertEqual(Asset.objects.filter(pk=company.pk).values().get(), original)

        call_command("classify_companies", "--apply", stdout=StringIO())
        original["record_type"] = Asset.RecordType.COMPANY
        self.assertEqual(Asset.objects.filter(pk=company.pk).values().get(), original)
        history = company.history.first()
        self.assertEqual(history.history_change_reason, CHANGE_REASON)
        self.assertEqual(history.strategic_categories.get().strategiccategory_id, category.pk)
        for asset in (organization, other_city, facility):
            record_type = asset.record_type
            asset.refresh_from_db()
            self.assertEqual(asset.record_type, record_type)

        companies = self.client.get(reverse("core:directory"), {"record_type": "company"})
        self.assertContains(companies, "Adaptive Aerospace Group")
        self.assertContains(companies, "type-company")
        self.assertNotContains(companies, "757 Collab")
        self.assertNotContains(companies, "Advanced Aircraft Company")
        filters = self.client.get(reverse("api:filter-values")).json()
        self.assertIn({"slug": "company", "name": "Company"}, filters["record_types"])
        feature = self.client.get(reverse("api:asset-detail", args=[company.slug])).json()
        self.assertEqual(feature["record_type"], "company")
        self.assertEqual(feature["record_type_label"], "Company")

        company.refresh_from_db()
        original_history_count = company.history.count()
        call_command("classify_companies", "--apply", stdout=StringIO())
        self.assertEqual(company.history.count(), original_history_count)
        company.record_type = Asset.RecordType.ORGANIZATION
        company.save(update_fields=["record_type"])
        call_command("classify_companies", "--apply", stdout=StringIO())
        company.refresh_from_db()
        self.assertEqual(company.record_type, Asset.RecordType.ORGANIZATION)
