import json
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.http import QueryDict
from django.test import RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.api.query import filter_public_assets
from apps.api.serializers import asset_feature
from apps.api.views import asset_geojson, asset_list, limited_assets
from apps.assets.models import Asset, Relationship
from apps.catalog.models import Capability, MissionArea, PlatformDomain, StrategicCategory
from apps.sources.models import Source


@override_settings(PUBLIC_REGION_SLUG="", REQUIRE_SITE_LOGIN=False)
class SearchPerformanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.asset = Asset.objects.create(
            name="Alpha Airport",
            record_type="infrastructure",
            short_description="A public facility",
            unmanned_systems_relevance="Aviation research",
            status="source-backed",
            visibility="public",
        )
        cls.partner = Asset.objects.create(
            name="Beta Partner",
            record_type="organization",
            short_description="An operator",
            unmanned_systems_relevance="Aviation research",
            status="source-backed",
            visibility="public",
        )

    def results(self, query, **filters):
        params = QueryDict(mutable=True)
        params.update({"q": query, **filters})
        return list(filter_public_assets(params).values_list("pk", flat=True))

    def public_request(self, **params):
        request = RequestFactory().get("/", params)
        request.user = AnonymousUser()
        return request

    def test_terms_can_match_different_rows_in_each_taxonomy(self):
        for relation, model in (
            ("strategic_categories", StrategicCategory),
            ("platform_domains", PlatformDomain),
            ("capabilities", Capability),
            ("missions", MissionArea),
        ):
            with self.subTest(relation=relation):
                first = model.objects.create(name=f"{relation} firstword")
                second = model.objects.create(name=f"{relation} secondword")
                getattr(self.asset, relation).add(first, second)
                self.assertEqual(self.results(f"{relation} firstword secondword"), [self.asset.pk])
                self.assertEqual(self.results('"firstword secondword"'), [])

    def test_synonyms_apply_to_sources_tags_and_both_relationship_directions(self):
        self.asset.capabilities.add(Capability.objects.create(name="UAV operations"))
        Source.objects.create(
            asset=self.partner, title="UAS program", url="https://example.org/program"
        )
        self.assertEqual(set(self.results("drone")), {self.asset.pk, self.partner.pk})
        self.assertEqual(self.results('"drone"'), [])

        self.partner.display_name = "Uncrewed center"
        self.partner.save()
        self.asset.capabilities.clear()
        self.partner.sources.all().delete()
        for origin, target in ((self.asset, self.partner), (self.partner, self.asset)):
            with self.subTest(direction=origin.name):
                relationship = Relationship.objects.create(
                    from_asset=origin, to_asset=target, relationship_type="supports"
                )
                self.assertEqual(set(self.results("drone")), {self.asset.pk, self.partner.pk})
                relationship.is_public = False
                relationship.save()
                self.assertEqual(self.results("drone"), [self.partner.pk])
                relationship.delete()

    def test_facet_filters_do_not_restrict_which_related_rows_search_can_match(self):
        chosen = Capability.objects.create(name="Selected category")
        other = Capability.objects.create(name="Separate searchable term")
        self.asset.capabilities.add(chosen, other)
        self.assertEqual(
            self.results("searchable", capability=chosen.slug), [self.asset.pk]
        )
        self.assertEqual(self.results("searchable", capability="nonexistent"), [])

    def test_limit_below_equal_and_above_total(self):
        for limit, expected_queries in ((1, 2), (2, 1), (3, 1)):
            with self.subTest(limit=limit), self.assertNumQueries(expected_queries):
                assets, count = limited_assets(Asset.public.order_by("name"), limit)
                self.assertEqual(count, 2)
                self.assertEqual(len(assets), min(limit, 2))

    def test_empty_results_need_only_one_query(self):
        with self.assertNumQueries(1):
            assets, count = limited_assets(Asset.public.filter(name="Missing"), 100)
        self.assertEqual(assets, [])
        self.assertEqual(count, 0)

    def test_api_does_not_recount_complete_search_results(self):
        for view in (asset_list, asset_geojson):
            for query in ("", "airport", "Missing"):
                with self.subTest(view=view.__name__, query=query), patch(
                    "django.db.models.query.QuerySet.count",
                    side_effect=AssertionError("Complete results must not be counted twice"),
                ):
                    response = view(self.public_request(q=query, limit=2))
                    self.assertEqual(response.status_code, 200)

    def test_api_keeps_exact_total_when_results_are_truncated(self):
        for view in (asset_list, asset_geojson):
            with self.subTest(view=view.__name__):
                body = json.loads(view(self.public_request(limit=1)).content)
                self.assertEqual(body["result_count"], 2)
                self.assertEqual(body["returned_count"], 1)
                self.assertTrue(body["truncated"])

    def test_listing_apis_search_citations_without_prefetching_them(self):
        Source.objects.create(
            asset=self.asset, title="Hangar beacon", url="https://example.org/beacon"
        )
        for view in (asset_list, asset_geojson):
            with self.subTest(view=view.__name__), CaptureQueriesContext(connection) as queries:
                response = view(self.public_request(q="beacon"))
                self.assertEqual(json.loads(response.content)["result_count"], 1)
            self.assertFalse(any(
                query["sql"].startswith('SELECT "sources_source".') for query in queries
            ))

    def test_map_projection_matches_full_records_and_has_bounded_queries(self):
        self.asset.capabilities.add(Capability.objects.create(name="Aerial survey"))
        expected = [asset_feature(asset) for asset in Asset.public.order_by("name")]
        with self.assertNumQueries(5):
            result = json.loads(asset_geojson(self.public_request()).content)
        self.assertEqual(result["features"], expected)

    def test_profile_reads_each_connection_direction_once(self):
        Relationship.objects.create(from_asset=self.asset, to_asset=self.partner,
                                    relationship_type="hosts")
        Relationship.objects.create(from_asset=self.partner, to_asset=self.asset,
                                    relationship_type="supports")
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.asset.get_absolute_url())
        self.assertContains(response, self.partner.public_name, count=2)
        self.assertEqual(response.context["relationship_count"], 1)
        self.assertEqual(response.context["incoming_relationship_count"], 1)
        self.assertEqual(sum('FROM "assets_relationship"' in q["sql"] for q in queries), 2)

    def test_directory_only_counts_matching_assets_once(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(reverse("core:directory"), {"q": "airport"})
        self.assertEqual(response.context["result_count"], 1)
        asset_counts = [
            query["sql"] for query in queries
            if query["sql"].startswith("SELECT COUNT(") and '"assets_asset"' in query["sql"]
        ]
        self.assertEqual(len(asset_counts), 1)
