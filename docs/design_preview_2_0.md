# Standard 2.0 Layout

2.0 is the standard layout for all users. There is no visitor-facing layout
switch. The owner can access the separate 3.0 preview under **More > Beta version**.
Retired session preferences no longer affect the layout.

The layout uses the same Django views, asset records, queries, filters, map,
comparison selection, sources and permissions. No assets are copied or modified.
Exported and shared data remain the same.

The new presentation adds a desktop navigation rail, a separated map tool strip,
a quieter results column, updated directory hierarchy, and reorganized profile
styling. Tablet and phone layouts retain the compact navigation and filter drawer.
Printing and presentation mode hide the navigation rail.

Layout-specific CSS is in `static/css/experience-v2.css`. The original layout
remains in the code for rollback: set `USE_LEGACY_SITE_LAYOUT=true` to restore it
and disable the beta entry. No schema migration is needed.

## Information Layout Trial, November 24

The first 2.0 version is preserved at Git tag
`design-v2-before-data-layout-20261124`, commit `3137210ce0207a894372bd808393422283dfaa70`.
A source ZIP and before screenshots are also stored on the owner's Desktop in
`COSOLVE Design History/2026-11-24 Before data layout`.

The trial retains the navigation rail and existing controls. Directory rows group
identity and location together, give descriptions a wider column, and keep focus
and portfolio information visible. Map result names lead each record. Profiles
promote contact/location to a horizontal section and use one reading column for
the substantive asset information. No asset fields, sources, permissions or
exports are changed. These changes are now part of the standard 2.0 layout.

To undo the trial, restore only its changed presentation files from the baseline
and remove the two trial-only partials. Do not reset the repository or restore a
database: later asset edits and unrelated work must be preserved.
