# Reference layer maintenance

## Cadence and ownership

The site maintainer reviews FAA airspace snapshots weekly, heliports at least every
28 days, and the three curated test-facility profiles every 90 days. The weekly
GitHub Actions **Reference layer refresh review** workflow downloads and validates
candidate FAA airspace and heliport files each Monday. It can also be run manually.
Candidates are uploaded as a 30-day artifact; they are not automatically deployed.
The maintainer must review, commit, and push accepted changes. A failed run leaves
the published files untouched; check Actions for failure notifications.

The interface reads `metadata.generated_at` from the shipped GeoJSON and shows
**Snapshot** beside each reference layer. Review deadlines are maintainer
information and are not shown in the viewer. Rebuilding the application cannot make an old
snapshot appear new. Missing, malformed, and future dates are shown as unavailable.
The cache version comes from the same date. A retrieval date does not establish
that FAA records changed, that a facility is available, or that flight is permitted.

## Review and publish

Run from the repository root with its Python environment activated:

```sh
python scripts/build_drone_airspace_layers.py --faa-only --output-dir tmp/reference-refresh
python scripts/build_heliport_layer.py --output-dir tmp/reference-refresh
python scripts/review_reference_refresh.py tmp/reference-refresh
```

Inspect source identity, feature counts, geometry, key popup fields, and differences
from the previous snapshot. The validator rejects empty/incomplete datasets,
duplicate identifiers, invalid geometry, changed sources, missing fields, and
feature-count changes over 25%. Investigate rejected data rather than bypassing a
check simply to obtain a newer date. An old downloaded artifact should be fetched
again before publishing; publication validation requires a same-day retrieval.

After reviewing the differences:

```sh
python scripts/review_reference_refresh.py tmp/reference-refresh --publish
python manage.py test tests.backend.test_drone_airspace_layers tests.backend.test_layer_freshness
```

Smoke-test all four FAA overlays, then commit and push the four changed GeoJSON
files through the normal deployment process. No database migration is required.
If necessary, restore the previous snapshot files with a new reviewed commit.

## Curated facilities and other geography

The test-site builder deliberately retains `TEST_SITES_REVIEWED_AT`. Review each
operator source and specification before updating that date and regenerating the
test-site file. A network refresh must never imply those descriptions were vetted.
County/state boundaries remain labeled by their source vintage (currently Census
2025); regional groupings and potential MPZ tracts are analytical reference data,
not operational airspace layers. Revisit them when the source or definition changes.

## September 15, 2026

Refetched 7,002 UAS Facility Map cells, 33 surface controlled-airspace features,
139 flight-constraint features, and 128 heliports. Test-site specifications retain
their August 12 snapshot date. These reference layers do not include live NOTAMs,
TFRs, authorizations, or site-access permissions.

The earlier downloader rounded polygons to six decimal places. Validation found
that this collapsed a small ring at Dulles Discovery 2 and introduced a
self-intersection at MCB Quantico. The downloader now retains the FAA's full
coordinate precision; both polygons pass validation without modifying the source
boundaries or dropping features.

## October 6, 2026

Refetched and validated 7,002 UAS Facility Map cells, 33 surface controlled-airspace
features, 139 flight constraints and 128 heliports. All geometries are valid and
required popup fields are retained. The FAA snapshot date is October 6; individual
FAA records retain their own effective/edit dates. MAAP outlines and curated
test-site specifications were not re-dated. These are reference snapshots, not
live flight permissions.

## December 14, 2026

The four FAA layers were downloaded and validated again. Compared with November 2,
all 7,002 UAS Facility Map cell footprints matched, with 134 lower and 223 higher
values in the November 26 effective edition. The other three layers retained the
same geometries and popup values (33 controlled-airspace features, 139 constraints
and 128 heliports). No curated facility or MAAP review date was changed.

Weekly workflow summaries now compare grid footprints, not unstable object IDs.
Review changed values and new or removed footprints even if totals are unchanged.
The validator stops publication on duplicate footprints or unexpected grid values.

## December 25, 2026

Validated the December 24 FAA grid edition: 7,002 unchanged footprints and
ceilings, one additional 100-foot grid cell associated with Mercer County (BLF),
and no removals. Controlled airspace (33) and constraints (139) retained their
geometries and popup values. Of 128 heliports, only the coordinates of 35VA and
VG45 changed, each by less than 10 meters. The facility and MAAP snapshots were
not re-dated.

## Basemap requests

Leaflet tile images use `strict-origin` as their referrer policy: providers receive
the site's origin, not page paths, searches, or account details. This fixes a
conflict with Django's default `same-origin` policy, which suppressed the referrer
required by the [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/).
The site's policy for other requests is unchanged. Previously blocked tiles can
remain in the browser cache until they expire. Do not bypass provider caches or
bulk-download tiles. For sustained production use, configure an appropriately
licensed provider using the existing basemap environment variables.

The CARTO Light basemap requires a provider-issued key. Set
`CARTO_BASEMAP_API_KEY` in the local `.env` and in the hosted service's environment;
restart or redeploy that service after changing it. Do not commit the value.
The setting adds the key only to CARTO's Light tile requests. A non-empty
`LIGHT_BASEMAP_TILE_URL` overrides this configuration completely; configure its
matching attribution when using another provider.

The browser needs the tile key, so it is visible in map requests even though it is
not in GitHub. Restrict it in the CARTO dashboard to the site's actual hosts,
including `cosolve-asset-map.onrender.com`, `127.0.0.1`, and `localhost` while local
development is needed. Do not use wildcard access to unrelated Render sites.
Add the eventual VIPC hostname before switching domains. Keep CARTO and
OpenStreetMap attribution visible, including in exported maps.

Provider references: [key setup](https://carto.com/basemaps/apikey/) and
[basemap documentation](https://docs.carto.com/faqs/carto-basemaps).
The raster tiles used by Leaflet remain available but are being retired; plan a
separately tested vector-basemap migration rather than replacing the map engine
as part of a credential change.
