import gzip
import json
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset, Relationship
from apps.catalog.models import MissionArea, PlatformDomain, Region, StrategicCategory
from apps.sources.models import Source


class PublicApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.region = Region.objects.create(name="Hampton Roads")
        cls.other_region = Region.objects.create(name="Greater Richmond")
        cls.test_category = StrategicCategory.objects.create(name="Test environments")
        cls.research_category = StrategicCategory.objects.create(name="Research depth")
        cls.maritime = PlatformDomain.objects.create(name="Maritime")
        cls.survey = MissionArea.objects.create(name="Surveying and mapping")
        cls.public = Asset.objects.create(
            name="Demo Public Range",
            record_type=Asset.RecordType.OPERATING_ENVIRONMENT,
            short_description="A representative public range.",
            overview="A fuller public profile of the representative range.",
            unmanned_systems_relevance="Supports maritime test activity.",
            contact_text="Site operator public information",
            contact_phone="757-555-0100",
            contact_email="range@example.org",
            contact_url="https://example.org/range/contact",
            activity_status=Asset.ActivityStatus.ACTIVE,
            current_activity="Current source-backed testing is underway.",
            partnership_opportunities="Public test inquiries are accepted.",
            activity_source_url="https://example.org/activity",
            activity_last_verified_at=date(2026, 7, 1),
            owner_operator="Example range operator",
            available_acreage="20.00",
            development_status=Asset.DevelopmentStatus.OPERATIONAL,
            development_notes="The documented test site is operational.",
            infrastructure_access="Road, power, and test-area access.",
            development_source_url="https://example.org/development",
            development_last_verified_at=date(2026, 7, 1),
            city="Norfolk",
            address_line="100 Range Road",
            postal_code="23510",
            latitude=36.850000,
            longitude=-76.280000,
            location_precision=Asset.LocationPrecision.SITE,
            region=cls.region,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
            last_verified_at=date(2026, 7, 1),
            internal_notes="Never serialize this value.",
        )
        cls.public.strategic_categories.add(cls.test_category)
        cls.public.platform_domains.add(cls.maritime)
        cls.public.missions.add(cls.survey)
        Source.objects.create(
            asset=cls.public,
            title="Fixture source",
            url="https://example.org/source",
            notes="Private source note",
        )
        cls.internal = Asset.objects.create(
            name="Restricted Asset",
            record_type=Asset.RecordType.FACILITY,
            short_description="Not public.",
            unmanned_systems_relevance="Internal only.",
            city="Norfolk",
            status=Asset.Status.VERIFIED,
            visibility=Asset.Visibility.INTERNAL,
        )
        cls.partner = Asset.objects.create(
            name="Demo Partner Organization",
            record_type=Asset.RecordType.ORGANIZATION,
            short_description="A public partner.",
            unmanned_systems_relevance="Supports test activity.",
            city="Norfolk",
            latitude=36.860000,
            longitude=-76.290000,
            location_precision=Asset.LocationPrecision.APPROXIMATE,
            region=cls.region,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )
        Relationship.objects.create(
            from_asset=cls.partner,
            to_asset=cls.public,
            relationship_type=Relationship.RelationshipType.SUPPORTS,
        )

    @override_settings(REQUIRE_SITE_LOGIN=True)
    def test_private_listings_negotiate_compression_without_allowing_cache_reuse(self):
        self.client.force_login(get_user_model().objects.create_user("viewer"))
        for endpoint in ("api:asset-geojson", "api:asset-list"):
            with self.subTest(endpoint=endpoint):
                plain = self.client.get(reverse(endpoint))
                zipped = self.client.get(reverse(endpoint), HTTP_ACCEPT_ENCODING="gzip")
                self.assertNotIn("Content-Encoding", plain)
                self.assertEqual(zipped["Content-Encoding"], "gzip")
                self.assertIn("Accept-Encoding", zipped["Vary"])
                self.assertIn("no-store", zipped["Cache-Control"])
                self.assertEqual(json.loads(gzip.decompress(zipped.content)), plain.json())

    def test_geojson_returns_only_public_records(self):
        response = self.client.get(reverse("api:asset-geojson"))
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["result_count"], 2)
        public_feature = next(
            feature
            for feature in body["features"]
            if feature["properties"]["name"] == self.public.name
        )
        self.assertEqual(public_feature["geometry"]["type"], "Point")
        self.assertEqual(
            public_feature["properties"]["location"]["address_line"],
            "100 Range Road",
        )
        self.assertEqual(
            public_feature["properties"]["location"]["precision_label"],
            "Site or campus",
        )
        self.assertNotIn("verification_state", public_feature["properties"])
        self.assertEqual(
            public_feature["properties"]["capabilities"],
            [],
        )
        self.assertFalse(body["truncated"])
        self.assertEqual(body["returned_count"], 2)

    def test_relationship_layer_endpoint_is_not_public(self):
        self.assertEqual(self.client.get("/api/relationships.geojson").status_code, 404)

    def test_unmapped_site_is_not_labeled_as_a_map_point(self):
        self.public.latitude = None
        self.public.longitude = None
        self.public.save()
        detail = self.client.get(reverse("api:asset-detail", args=[self.public.slug])).json()
        self.assertEqual(detail["location"]["precision"], "site")
        self.assertEqual(detail["location"]["precision_label"], "Not mapped")
        features = self.client.get(reverse("api:asset-geojson")).json()["features"]
        feature = next(f for f in features if f["properties"]["slug"] == self.public.slug)
        self.assertIsNone(feature["geometry"])
        self.assertEqual(feature["properties"]["location"]["precision_label"], "Not mapped")
        page = self.client.get(self.public.get_absolute_url())
        self.assertContains(page, "No map point has been established")
        self.assertNotContains(page, "The pin identifies")

    def test_related_entities_exclude_specially_excluded_universities(self):
        excluded = Asset.objects.create(
            name="Edward Via College of Osteopathic Medicine",
            record_type=Asset.RecordType.UNIVERSITY,
            short_description="Excluded specialized school",
            unmanned_systems_relevance="No established relevance",
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
            region=self.region,
        )
        for from_asset, to_asset in ((excluded, self.public), (self.public, excluded)):
            Relationship.objects.create(
                from_asset=from_asset, to_asset=to_asset,
                relationship_type=Relationship.RelationshipType.SUPPORTS,
            )
        body = self.client.get(reverse("api:asset-detail", args=[self.public.slug])).json()
        self.assertEqual([r["name"] for r in body["related_entities"]], [self.partner.name])
        self.assertEqual(self.client.get(excluded.get_absolute_url()).status_code, 404)

    def test_geojson_reports_when_limit_truncates_results(self):
        body = self.client.get(reverse("api:asset-geojson"), {"limit": 1}).json()
        self.assertEqual(body["result_count"], 2)
        self.assertEqual(body["returned_count"], 1)
        self.assertTrue(body["truncated"])

    def test_detail_excludes_internal_fields(self):
        response = self.client.get(reverse("api:asset-detail", args=[self.public.slug]))
        text = response.content.decode()
        self.assertNotIn("internal_notes", text)
        self.assertNotIn("Never serialize", text)
        self.assertNotIn("Private source note", text)
        body = response.json()
        self.assertEqual(body["overview"], self.public.overview)
        self.assertEqual(body["contact_phone"], "757-555-0100")
        self.assertEqual(body["contact_email"], "range@example.org")
        self.assertEqual(body["contact_url"], "https://example.org/range/contact")
        self.assertEqual(body["activity"]["status"], "active")
        self.assertEqual(
            body["activity"]["current_activity"],
            "Current source-backed testing is underway.",
        )
        self.assertEqual(body["development_readiness"]["available_acreage"], 20.0)
        self.assertEqual(body["development_readiness"]["status"], "operational")

    def test_detail_includes_public_incoming_relationships(self):
        response = self.client.get(reverse("api:asset-detail", args=[self.public.slug]))
        related = response.json()["related_entities"]
        self.assertIn(self.partner.name, [item["name"] for item in related])
        self.assertEqual(related[0]["direction"], "incoming")

    def test_review_metadata_is_internal_without_losing_staff_recheck_tracking(self):
        old_date = date(2000, 1, 2)
        Asset.objects.filter(pk=self.public.pk).update(
            last_verified_at=old_date, reviewed_at=timezone.now(),
            review_due_at=old_date, location_last_verified_at=old_date,
            test_source_url="https://example.org/source", test_last_verified_at=old_date,
            test_aircraft="Unmanned aircraft", test_max_weight_lb=55,
            test_suitability_source_url="https://example.org/source",
            test_suitability_reviewed_at=old_date,
        )
        source = self.public.sources.get()
        source.verification_status = "verified"
        source.last_verified_at = old_date
        source.save()
        private_keys = {
            "last_verified_at", "reviewed_at", "review_due_at", "verification_status",
            "verification_state", "verification_state_label", "review_status",
            "review_status_label", "test_last_verified_at", "test_suitability_reviewed_at",
        }

        def check_keys(value):
            if isinstance(value, dict):
                self.assertFalse(private_keys & value.keys())
                for child in value.values():
                    check_keys(child)
            elif isinstance(value, list):
                for child in value:
                    check_keys(child)

        for name, args in (
            ("api:asset-list", []), ("api:asset-geojson", []),
            ("api:asset-detail", [self.public.slug]),
        ):
            response = self.client.get(reverse(name, args=args))
            self.assertEqual(response.status_code, 200)
            check_keys(response.json())
        page = self.client.get(self.public.get_absolute_url())
        self.assertNotContains(page, "Last verified")
        self.assertNotContains(page, "Verified")
        self.assertContains(page, "https://example.org/source")
        self.public.refresh_from_db()
        source.refresh_from_db()
        self.assertEqual(self.public.last_verified_at, old_date)
        self.assertEqual(self.public.review_due_at, old_date)
        self.assertEqual(source.last_verified_at, old_date)
        self.assertEqual(source.verification_status, "verified")
        self.client.force_login(get_user_model().objects.create_superuser(
            "review-owner", "owner@example.org", "TestOnlyPassword19!",
        ))
        queue = self.client.get(reverse("imports:data-quality"))
        self.assertContains(queue, "Last verified")
        self.assertContains(queue, "Jan 2, 2000")
        self.assertIn(self.public, queue.context["stale"])

    def test_repeated_values_within_facet_use_or_logic(self):
        response = self.client.get(
            reverse("api:asset-geojson"),
            {"category": [self.test_category.slug, self.research_category.slug]},
        )
        self.assertEqual(response.json()["result_count"], 1)

    def test_different_facets_use_and_logic(self):
        response = self.client.get(
            reverse("api:asset-geojson"),
            {"category": self.test_category.slug, "region": self.other_region.slug},
        )
        self.assertEqual(response.json()["result_count"], 0)

    def test_keyword_search(self):
        self.assertEqual(
            self.client.get(reverse("api:asset-list"), {"q": "maritime"}).json()["result_count"], 1
        )
        self.assertEqual(
            self.client.get(reverse("api:asset-list"), {"q": "aviation"}).json()["result_count"], 0
        )

    def test_keyword_search_includes_taxonomy_and_related_organizations(self):
        self.assertEqual(
            self.client.get(reverse("api:asset-list"), {"q": "Surveying"}).json()["result_count"],
            1,
        )
        relationship_search = self.client.get(
            reverse("api:asset-list"), {"q": "Partner Organization"}
        ).json()
        self.assertIn(self.public.name, [item["name"] for item in relationship_search["results"]])

    def test_keyword_search_does_not_match_private_evidence_or_relationships(self):
        Source.objects.create(
            asset=self.public,
            title="Confidential evidence phrase",
            url="https://example.org/private",
            is_public=False,
        )
        Relationship.objects.create(
            from_asset=self.public,
            to_asset=self.internal,
            relationship_type=Relationship.RelationshipType.SUPPORTS,
        )
        self.assertEqual(
            self.client.get(reverse("api:asset-list"), {"q": "Confidential evidence"}).json()[
                "result_count"
            ],
            0,
        )
        self.assertEqual(
            self.client.get(reverse("api:asset-list"), {"q": "Restricted Asset"}).json()[
                "result_count"
            ],
            0,
        )
        Relationship.objects.filter(from_asset=self.partner).update(is_public=False)
        response = self.client.get(
            reverse("api:asset-list"),
            {"q": "Partner Organization"},
        ).json()
        self.assertEqual([item["name"] for item in response["results"]], [self.partner.name])

    def test_region_summary_groups_memberships_without_multiplying_asset_counts(self):
        self.public.strategic_categories.add(self.research_category)
        other = StrategicCategory.objects.create(name="Unused")
        path = reverse("api:region-summary", args=[self.region.slug])
        # Region lookup and two grouped queries, independent of the number of categories.
        with self.assertNumQueries(3):
            body = self.client.get(path, {"category": "research-depth,test-environments"}).json()
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["by_type"]["operating-environment"], 1)
        self.assertEqual(body["by_type"]["organization"], 0)
        self.assertEqual(body["by_category"][other.slug], 0)
        body = self.client.get(path, {"category": self.test_category.slug}).json()
        self.assertEqual(body["by_category"][self.research_category.slug], 1)
        self.assertEqual(body["by_category"][self.test_category.slug], 1)

    def test_region_summary_honors_active_filters(self):
        response = self.client.get(
            reverse("api:region-summary", args=[self.region.slug]),
            {"record_type": Asset.RecordType.OPERATING_ENVIRONMENT},
        )
        self.assertEqual(response.json()["total"], 1)
        self.assertEqual(
            response.json()["active_filters"]["record_type"],
            [Asset.RecordType.OPERATING_ENVIRONMENT],
        )

    def test_internal_detail_is_not_found(self):
        response = self.client.get(reverse("api:asset-detail", args=[self.internal.slug]))
        self.assertEqual(response.status_code, 404)


@override_settings(PUBLIC_REGION_SLUG="hampton-roads", PUBLIC_SCOPE_NAME="Hampton Roads")
class ScopedPublicApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hampton_roads = Region.objects.create(name="Hampton Roads")
        cls.greater_richmond = Region.objects.create(name="Greater Richmond")
        cls.center = Asset.objects.create(
            name="Scoped Center",
            record_type=Asset.RecordType.ORGANIZATION,
            short_description="A scoped public center.",
            unmanned_systems_relevance="Supports autonomous systems.",
            region=cls.hampton_roads,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )
        cls.regional_partner = Asset.objects.create(
            name="Scoped Regional Partner",
            record_type=Asset.RecordType.UNIVERSITY,
            short_description="A scoped public partner.",
            unmanned_systems_relevance="Supports autonomous systems.",
            region=cls.hampton_roads,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )
        cls.outside = Asset.objects.create(
            name="Outside Regional Partner",
            record_type=Asset.RecordType.ORGANIZATION,
            short_description="An out-of-scope public partner.",
            unmanned_systems_relevance="Supports autonomous systems.",
            region=cls.greater_richmond,
            status=Asset.Status.SOURCE_BACKED,
            visibility=Asset.Visibility.PUBLIC,
        )
        Relationship.objects.create(
            from_asset=cls.regional_partner,
            to_asset=cls.center,
            relationship_type=Relationship.RelationshipType.SUPPORTS,
        )
        Relationship.objects.create(
            from_asset=cls.center,
            to_asset=cls.outside,
            relationship_type=Relationship.RelationshipType.PARTNERS_WITH,
        )

    def test_region_query_cannot_override_deployment_scope(self):
        response = self.client.get(
            reverse("api:asset-geojson"),
            {"region": self.greater_richmond.slug},
        )

        body = response.json()
        self.assertEqual(body["result_count"], 2)
        self.assertNotIn("region", body["active_filters"])
        self.assertNotIn(
            self.outside.name,
            [feature["properties"]["name"] for feature in body["features"]],
        )

    def test_out_of_scope_detail_and_region_summary_are_not_found(self):
        self.assertEqual(
            self.client.get(reverse("api:asset-detail", args=[self.outside.slug])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("api:region-summary", args=[self.greater_richmond.slug])
            ).status_code,
            404,
        )

    def test_detail_relationships_exclude_out_of_scope_assets(self):
        related = self.client.get(reverse("api:asset-detail", args=[self.center.slug])).json()[
            "related_entities"
        ]
        names = [item["name"] for item in related]
        self.assertIn(self.regional_partner.name, names)
        self.assertNotIn(self.outside.name, names)

    def test_filter_metadata_only_advertises_active_region(self):
        regions = self.client.get(reverse("api:filter-values")).json()["regions"]
        self.assertEqual(regions, [{"name": "Hampton Roads", "slug": "hampton-roads"}])
