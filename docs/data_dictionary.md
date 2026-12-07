# Data dictionary

## Asset

The public-facing ecosystem record. `record_type` distinguishes universities, organizations, companies, facilities, programs, infrastructure, and operating environments. `short_description` supports compact directory and map displays, `overview` explains what the asset is, and `unmanned_systems_relevance` separately explains why the record belongs in the system.

Public contact data is structured as `contact_text`, `contact_phone`, `contact_email`, and `contact_url`. `contact_text` identifies the scope of the contact, such as an airport manager, institution-level inquiries, or a parent organization. Phone and email remain blank when an official source does not publish a reliable value; `contact_url` provides the source-backed public route instead.

Current work and collaboration use `activity_status`, `current_activity`, `partnership_opportunities`, `activity_source_url`, and `activity_last_verified_at`. These fields are optional, but a public source and review date are required whenever an activity or partnership claim is populated. They describe publicly documented activity and a contact route, not an open solicitation or guaranteed opportunity.

Economic-development and site-readiness data use `owner_operator`, `available_acreage`, `development_status`, `development_notes`, `infrastructure_access`, `development_source_url`, and `development_last_verified_at`. Published acreage is contextual site information and does not guarantee that land or space is currently available. Populated development claims also require a public source and review date.

Lifecycle values are `draft`, `needs-review`, `source-backed`, `verified`, `published`, and `archived`. Visibility values are `public`, `partner`, and `internal`. Public-facing queries include `source-backed` and `published` records with `public` visibility, subject to the configured regional scope and specialized-institution exclusions. Hosted access can still require sign-in. A source-backed listing remains pending editorial review; a listed-asset total does not mean every included record is editorially reviewed.

Location uses WGS84 decimal latitude and longitude. `location_precision` is `exact`, `site`, `approximate`, `locality`, `regional`, or `hidden`. The public API suppresses geometry when coordinates are absent. Regional records identify a service area without asserting a point; hidden locations cannot be public.

`city` is the city, town, or community documented on the record. The Map and Directory `locality` filter matches that field without regard to case; it does not assign administrative membership by map position or ZIP code. Leave the field blank when a locality is not documented. This is independent of the Virginia Locality boundaries overlay, which depicts Census incorporated places and Census-designated places, not postal service areas.

Internal-only fields such as `internal_notes` and source notes are never emitted by public serializers.

Catalog-loaded records include an internal provenance marker. The public source list provides the evidence URL and original publication date when available; it does not expose internal curation notes or verification metadata.

### Internal review tracking

Asset and source verification dates, editorial status, field-specific review dates,
review assignments, and review due dates remain in the database and staff tools.
The staff-only Map and Directory verification filter distinguishes listings published
after dated editorial verification from listings that have not reached that state.
The staff data-quality queue still uses `STALE_VERIFICATION_DAYS` and explicit due
dates to identify records for another check. Public profiles, map layers and
summaries, API responses, and public planning downloads omit this maintenance
metadata in both Current and 2.0. Staff-only catalog exports retain it. Original
source publication dates and reference-layer snapshot dates remain public because
they describe the underlying evidence, not an internal verification decision.

## Taxonomy

`StrategicCategory`, `PlatformDomain`, `Capability`, and `MissionArea` are independent many-to-many dimensions. Each has a stable slug, display order, active flag, and optional description. `Region` is a geographic grouping and a direct asset relationship for the MVP.

Every catalog record has exactly one ecosystem-role strategic category. `Core unmanned-systems asset` means the named record has direct, publicly documented unmanned-systems research, products, operations, training, testing, or program activity. `Supporting ecosystem asset` means the record provides broader enabling capacity, such as an institution-level university, public-use airport, general installation, port, economic-development organization, or development site. The role is a scope classification, not a quality score, verification status, funding priority, or judgment about an organization's importance. A university may therefore be supporting at the institution level while a separately documented autonomy laboratory at that university is core.

`Advanced Air Mobility` is a platform domain applied only where a public source documents AAM, eVTOL, enabling airspace integration, or an AAM-specific program. It is not applied automatically to every airport or UAS record.

## Source

A source belongs to one asset and records title, URL, source date, verification date, verification status, notes, and public visibility. Bulk publication in the admin skips records without at least one public source.

## Relationship

A directed typed connection between two assets. Supported types are operates, located at, partners with, funds, supports, participates in, hosts, and manufactures for. Only public relationships between public records appear in the public API and profile. The `hosts` and `manufactures-for` codes preserve existing catalog directions and historical records; their readable labels do not remap edges.

The checked-in real-data catalog also contains a reviewed set of public relationships. The seed command creates or updates these links without deleting relationships maintained manually in the admin.
