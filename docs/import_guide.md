# CSV import guide

Staff users can validate a CSV at `/admin/imports/preview/`. No database writes occur during preview. A valid preview may then be committed atomically; new records are always created as internal drafts and updated records return to review.

Each file must be UTF-8 and no larger than 2 MB or 1,000 records. Every row must have the same number of columns as its header. Required columns are:

- `name`
- `record_type`
- `short_description`
- `unmanned_systems_relevance`

Use the **Export complete working CSV** command as the preferred template. It includes:

- Identity and description fields
- Website, public contact scope, phone, email, contact link, and full address fields
- Current activity, collaboration route, public source, and activity review date
- Owner/operator, published acreage, development status, infrastructure notes, public source, and development review date
- Coordinates, location precision, and region
- Every taxonomy facet
- Pipe-aligned source titles, URLs, and dates
- Current workflow metadata and internal notes

The complete columns are defined in `apps/imports/services.py`. Legacy `source_title` and `source_url` columns remain accepted for a single source.

Staff exports mark spreadsheet-sensitive text as literal text. Keep the `text_format`
column for a lossless round trip of phone numbers, apostrophes and other prefixed values.

Use taxonomy slugs, not display names. Separate multiple slugs with `|`. Source titles, URLs, and dates must have matching positions in their respective pipe-separated columns. Dates use `YYYY-MM-DD`. Latitude and longitude must be provided together.

Any populated activity or partnership field requires `activity_source_url` and `activity_last_verified_at`. Any populated site-readiness field requires `development_source_url` and `development_last_verified_at`. The preview rejects unsourced dynamic claims before a database write.

Use the existing asset's exact slug for an update. With no slug, a unique case-insensitive name, city and state match is accepted. Ambiguous identities are rejected. Matches are skipped unless a staff member explicitly requests updates. If the asset changes after preview, the entire batch is cancelled: export the latest record, reconcile the differences and preview again. This guard cannot identify an old spreadsheet uploaded for the first time.

CSV cannot publish assets or set workflow status. Updated assets become internal and return to review. Existing evidence URLs keep their source record and editorial decisions; use the source editor to correct them. New URLs are added as unreviewed evidence. A new URL with the same title as a private source stays private.

Use [sample_assets.csv](../data/sample_assets.csv) as a column template. Review every imported draft, confirm its evidence, set its verification date, then publish through the guarded admin action.
