# Peer-State Preview Access

The current private preview is limited to the exact COSOLVE username `jschwartz`.
Ale and Chelsea retain Virginia access only. No passwords belong in this configuration. Accounts must also
be active staff with the existing asset-view permission; listing a username does
not grant any editing or administrator permissions.

`MULTISTATE_PUBLIC=false` keeps other-state routes unavailable to other accounts.
`MULTISTATE_PREVIEW_USERS` is the comma-separated account allowlist. It applies to
superusers as well as ordinary staff. The Render Blueprint explicitly configures
both values. Existing Virginia roles and editing remain available.

The same boundary covers state switching, APIs, directory/profile links, comparison,
saved views, admin lists and objects, related choices, history/version pages,
exports, imports, review/audit tools and duplicate scans. Cross-state deletion
dependencies cannot be disclosed or deleted by a Virginia-only administrator.
Recent-action summaries are withheld from those accounts because old log entries
may contain peer record names. Hosting/database administrators remain trusted
operators of the system.

The selector is above the map and directory filters. Other pages keep it in More.
All new maps, including Virginia, start on Street. Explicitly saved basemap
choices still win; Grey, Topographic and Aerial remain available.

`VIRGINIA_PRESENTATION_MODE=true` temporarily hides the state selector and
peer-state saved views, and disables peer-state viewer URLs even for the owner.
Current, 2.0, and 3.0 still work. No records, saved views, or admin permissions
are changed. Set it to `false` on Render (and in the local `.env` if used there)
to restore the owner-only preview after the presentation.

Website permissions do not make source files in a public GitHub repository private.
Repository visibility must be managed separately before calling the research files
confidential or unpublished.
