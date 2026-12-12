# COSOLVE Unmanned Systems Asset Map Viewer

[![CI](https://github.com/jschwartz1313/COSOLVE-Asset-Map/actions/workflows/ci.yml/badge.svg)](https://github.com/jschwartz1313/COSOLVE-Asset-Map/actions/workflows/ci.yml)

A standalone Django and Leaflet application for maintaining, comparing, and exploring publicly releasable unmanned-systems ecosystem assets. The repository implements the database-backed MVP plus selected Phase 3 and Phase 4 capabilities from the controlling technical specification.

The checked-in catalog contains source-backed, publicly documented Virginia records. Military and federal locations are deliberately generalized and exclude operational detail. A separate demo-seed command remains available only for test and interface development.

## Included

- Normalized assets, taxonomy, sources, regions, and relationships
- Source-backed listing, review, verification, publication, and archive lifecycle
- Field-level revision history and staff rollback for assets, sources, and relationships
- Staff administration with assignments, due dates, internal comments, and guarded bulk actions
- Public-safe JSON and GeoJSON APIs with server-side filtering
- Deployment-level regional scoping that can publish Hampton Roads while retaining statewide staff data
- Synchronized Leaflet map and result directory with URL-backed state
- One standard light interface, without appearance controls or saved theme preferences
- Saved rectangle and polygon analyses that reopen with the same geometry and selected records
- Accessible non-map directory and public asset profiles
- Source-dated current activity, collaboration routes, and economic-development site-readiness fields
- Round-trip CSV review workflow with complete editable fields and multiple sources
- Regional comparison with inventory mix, leading capabilities, and data-confidence measures
- Source-backed relationships connecting organizations, facilities, and programs
- Staff review workspace with coverage gaps, duplicate candidates, source health, and workload
- Consolidated audit log for asset, source, reviewer-comment, and duplicate-decision history
- Filter- and analysis-aware CSV export plus a printable map and asset report
- Coverage metrics by region and asset type, saved views, and relationship explorer
- Optional planning layer for potential Maritime Prosperity Zone census tracts, explicitly
  distinguished from any future federal designations
- Optional FAA-recorded private-use heliport reference layer with access and authorization warnings
- Password recovery, login throttling, required authenticator verification for production admin tools, and optional OIDC organization sign-in
- Public correction and addition submissions routed to an editor-only review queue
- 543 publicly listed Virginia records spanning public-use airports, relevant higher education, research, workforce, companies, infrastructure, programs, and generalized defense assets; pending listings and editorially reviewed records remain distinct
- A dedicated `Manufacturing facilities` strategic category covering 26 documented Virginia production, assembly, fabrication, and component-manufacturing sites
- Backend, frontend state, security-boundary, and import tests

## Local setup

Python 3.12 or newer is required.

```bash
cd ~/Desktop/cosolve-uxs-map
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
python manage.py migrate
python manage.py setup_staff_roles
python manage.py seed_real_data --replace-demo --prune
python manage.py classify_companies --apply
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Staff administration is at `http://127.0.0.1:8000/admin/`, CSV import is at `http://127.0.0.1:8000/admin/imports/preview/`, and the staff data-quality dashboard is at `http://127.0.0.1:8000/admin/imports/data-quality/`.

The role command creates cumulative `COSOLVE Viewer`, `COSOLVE Reviewer`, `COSOLVE Editor`, `COSOLVE Publisher`, and `COSOLVE Administrator` groups. Create staff accounts under **Users and roles**, enable staff status, and assign the narrowest appropriate group. Reviewers can correct and verify existing assets and sources. Editors can additionally maintain the catalog structure, import and export records, and review public update submissions. Publishers can publish and archive records. Administrators inherit all catalog capabilities and can create and maintain staff accounts without receiving Django superuser status. Website roles never grant access to the source repository or hosting account.

The staff **Review workspace** at `/admin/imports/data-quality/` is the operational queue. It shows assigned, overdue, and unassigned reviews; source-link health; documented coverage gaps; and likely duplicate pairs. Asset records hold the reviewer, priority, due date, and internal comment thread. The Assets admin provides bulk assignment and scheduling actions, while the audit log records human changes. Run `python manage.py scan_asset_duplicates` to refresh duplicate candidates and `python manage.py check_source_links --all` to refresh source health manually.

SQLite is the no-setup local default. Set `DATABASE_URL` to a PostgreSQL URL to use PostgreSQL. The current MVP stores WGS84 latitude and longitude in portable decimal columns; Phase 4 introduces PostGIS geometry and spatial indexes.

For Render, `build.sh` installs dependencies and collects static files without changing the database. `release_database` runs `release.sh` once per deployed commit to apply migrations and guarded catalog updates, configure staff roles, and initialize the first administrator. PostgreSQL releases are serialized; repeat wake-ups skip completed updates. Later releases preserve staff changes and ignore stale administrator-reset flags. The Blueprint prompts for the initial administrator username, email, and password. Production startup fails if its database, host, secret key, or initial administrator settings are missing.

Both Render Blueprints are statewide Virginia releases and require sign-in by default, including the viewer and data APIs. A public launch requires explicitly setting `REQUIRE_SITE_LOGIN=false`; `/admin/` remains protected.

For a scheduled outage, follow the [maintenance and recovery checklist](docs/planned_maintenance.md). Leave `PLANNED_MAINTENANCE` off for normal editing and releases; do not interrupt a working site.

The default `render.yaml` matches the current free web service and already-paid PostgreSQL database with automatic recovery. Its `start.sh` runs the release only after a successful build. The separate `render.production.yaml` creates paid web/database services and a daily source-monitoring job, with a dedicated pre-deploy release step. New resources incur charges; do not apply the separate template just to upgrade the existing service. See the deployment guide for backup retention, restore drills, and current hosting limitations.

The statewide deployment leaves `PUBLIC_REGION_SLUG` empty and sets `PUBLIC_SCOPE_NAME=Virginia`. Setting `PUBLIC_REGION_SLUG=hampton-roads` creates a regional release boundary while retaining the complete statewide catalog for staff administration.

Password recovery and email invitations require a configured mail provider. The current free Render web service blocks standard SMTP ports; it needs an HTTPS email backend or an approved hosting upgrade for SMTP. The reset page explains when email is not configured. Organization sign-in is enabled only when all three OIDC settings are present, and it accepts only active users that an administrator has already created. TOTP and recovery codes are available under **Account security**. In **Users and roles**, the **Send password setup or reset email** action provides the normal invitation workflow once email delivery is working.

The production Blueprint intentionally leaves the basemap URL and attribution for deployment-time configuration. Use a tile service whose capacity and terms cover the expected audience; the public OpenStreetMap tile endpoint remains a local-development fallback.

The real-data catalog is generated by `scripts/build_real_asset_catalog.py`. It combines current FAA public-airport data, NCES institution contact data, Virginia airport sponsor contacts, and a curated public-source catalog. `scripts/build_contact_enrichment.py` follows conservative same-host public contact routes from those sources. Rebuild, regenerate contact enrichment, rebuild once more, and review the generated diff before reseeding when source data changes.

Running `seed_real_data --prune` manually updates catalog-managed records from the checked-in file and can overwrite staff edits. Hosted builds use `--add-missing`, which inserts new catalog records without replacing existing staff edits.

For education, catalog the institution and separately documented programs such as
degrees, certificates, and substantial workforce initiatives. Describe individual
classes on the relevant program or institution profile rather than adding a map
record for each class. A catalog listing alone does not establish current
enrollment. Likewise, use a lab or institution's profile for individual research
projects and the airport's profile for a demonstration without a distinct,
continuing facility. The release command `consolidate_catalog_profiles` preserves
archived listing history and redirects old profile links to the retained public
profile.

**Company** identifies private-sector businesses, including publicly traded
companies. The guarded release step uses
`data/company_classification_2026_11_30.json` to match documented business records
by state, name, and city. It changes only Organization records, records the
change in internal history, and leaves visibility and later editorial changes
alone. Facility, airport, university, and program records are not reclassified.
Use `python manage.py classify_companies` to preview changes without applying them.

## Benchmark state previews

Virginia keeps its existing `/map/`, `/directory/` and asset URLs. Staff with the
`assets.view_asset` permission can select the benchmark's 13 competitor states in
the header: Arizona, California, Colorado, Florida, Michigan, New York, North
Carolina, North Dakota, Ohio, Oklahoma, Pennsylvania, Texas and Utah. Peer URLs
use `/states/<state-slug>/`, including their APIs, exports and asset comparisons.
Saved views retain their state; browser comparison selections are separate by state.

The state list was confirmed with the UXS Benchmark chat against the shared
November 10, 2026 workbook. Inventories started with 50 records per competitor
state and have expanded toward 300-500 using the approved mix of core UxS and
relevant supporting assets. They are source-backed research selections, not
measured rankings or exhaustive state inventories. Current combined counts are
in `data/multistate/supporting_federal_2026_11_18_starter_manifest.json`.
Research evidence and
held candidates are recorded in `data/multistate/*_starter.json`.

```sh
python manage.py seed_peer_states          # validate and preview
python manage.py seed_peer_states --apply  # insert internal records only
python manage.py correct_peer_websites --apply  # guarded repairs to known imported links
```

This importer is insert-only. Existing edits, archived records and deleted
identities are preserved. It does not mark assets editorially reviewed or sources
verified. Official source links and claim-level research notes remain available
for review. Source-backed capability descriptions are not flight approval,
facility availability or permission to enter a site.
The release process runs the same guarded importer automatically; repeat releases
preserve staff changes rather than resetting the inventories to the starter files.
It adds only the predefined vocabulary terms needed by the new records when a
Virginia-only database does not already contain them; existing terms are unchanged.
Batch inserts retain initial asset, taxonomy and source history. Invalid batches
roll back rather than leaving a partially imported inventory. Website repairs
require the exact old URL on an untouched internal imported record and preserve
staff-managed records and retired evidence.

The November 18 expansion combines individually researched organizations,
programs and facilities with bounded official datasets:

- FAA/BTS operational public-use airports, from the October 29 NASR snapshot.
  These are supporting aviation infrastructure, not confirmed drone test sites.
  Total airport acreage is not available testing or development land.
- FAA-recognized identification areas (FRIAs), with recognition dates checked
  against the research date. Nearby polygons at the same named flying site are
  consolidated. A pin is derived from a published polygon, not a surveyed entrance.
  Recognition concerns Remote ID; it does not establish public access, commercial
  testing services, aircraft acceptance, BVLOS permission or general flight approval.
- NCES IPEDS technical-education providers with relevant engineering, computing,
  manufacturing or aviation qualifications. Directory vintage is 2024 and program
  completions cover 2023-24, not current UxS-program availability. Online-only,
  unrelated specialist and unresolved closed-school records are excluded.

Virginia and the peer states do not yet have uniform catalog coverage. Raw record
counts must not be used to rank states or infer absent real-world capabilities.

Published entity websites are distinct from evidence links. Where no defensible
direct website or contact was found, that field remains blank. Automated HTTP
screens are not editorial verification; blocked/inconclusive requests do not prove
an organization is absent. Source dates and limits remain in the research notes.
Builders and auditing tools are `scripts/build_peer_fria_catalog.py`,
`scripts/build_peer_supporting_catalog.py`, `scripts/audit_peer_catalog.py` and
`scripts/check_peer_institution_websites.py`. Raw federal downloads are cached
under ignored `tmp/`; checked-in manifests retain their source URLs and hashes.

`MULTISTATE_PUBLIC=false` is the default. Competitor routes require an active
staff account with asset-view permission whose exact username is listed in
`MULTISTATE_PREVIEW_USERS` (currently `jschwartz`). Other staff and
superusers remain Virginia-only in the site, admin, histories, working exports,
review queues and saved views. Their existing Virginia editing permissions remain
in place. The selector appears above map and directory filters, with a More-menu
fallback on pages without a filter column. New peer-state maps default to Street;
saved views retain their explicitly chosen basemap. Separately, starter records have internal
visibility; changing the setting alone does not publish them. Publication requires
an explicit decision on both route availability and individual record visibility.
No private contact data belongs in the committed public-source research files.

State and county outlines come from Census TIGERweb. Where no documented site
coordinate or geocodable public address exists, Census representative locality
points are labeled as locality-only, not precise facility positions. Regional
activities without a single defensible point stay unmapped. Address interpolation
is labeled approximate, never exact. Geometry/source manifests retain provenance.
Virginia-only FAA snapshots, MAAP outlines, MPZ candidates and analytical regions
are not reused as if they describe another state. New state-specific reference
layers and regional definitions require separate evidence before enabling them.

## Quality checks

```bash
python manage.py makemigrations --check
python manage.py check
python manage.py test tests.backend
node --test tests/frontend/*.test.mjs
npm run test:browser
ruff check apps config scripts tests manage.py
python manage.py collectstatic --noinput
```

## Public API

- `GET /api/assets/`
- `GET /api/assets.geojson`
- `GET /api/assets/{slug}/`
- `GET /api/filters/`
- `GET /api/regions/{slug}/summary/`
- `GET /health/`

Asset endpoints accept `record_type`, `category`, `domain`, `capability`, `mission`, `region`, and `q`. Repeat values within one facet for OR matching; separate facets are combined with AND logic.

Example:

```text
/api/assets.geojson?category=test-and-operational-environments&domain=maritime-surface-systems&region=hampton-roads&q=test
```

## Documentation

- [Data dictionary](docs/data_dictionary.md)
- [Real-data sources and methodology](docs/data_sources.md)
- [September 4 research, location, source, and application audit](docs/audit_2026_09_04.md)
- [October 6 asset and functionality review](docs/audit_2026_10_06.md)
- [October 9 maintenance evidence and hosted verification blockers](docs/maintenance_2026_10_09.md)
- [CSV import guide](docs/import_guide.md)
- [Security and publication](docs/security_and_publication.md)
- [Deployment and operations](docs/deployment.md)
- [Browser smoke-test checklist](docs/smoke_test.md)

## Decisions required before production

- Public versus partner-only dataset boundaries
- Production basemap provider and usage terms
- Hosting platform, domain, and managed database
- Sensitive-location generalization policy
- Partner roles and access rules
- Final taxonomy ownership and change control
- External geocoding provider, if any
- Contact and personal-information retention policy

The public OpenStreetMap tile URL is suitable only for development. Configure a production tile provider before launch.
