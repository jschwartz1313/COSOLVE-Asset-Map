# 3.0 Explorer Preview

The owner-only version switch enables 3.0 without replacing Current or 2.0.
The choice is stored in the browser session; a saved map link does not grant
preview access or require a particular version. No catalog data, roles, state
permissions, database migrations or basemap defaults change.

- Map: state selection, search and resource shortcuts sit above a wider map.
  Full filters open beside the map on wide screens and above it on narrow ones.
  The results breakdown groups loaded records,
  including an area selection, by asset type and can apply a type filter.
- Directory: responsive cards bring each record's description, classification,
  location and existing comparison control together.
- Profiles: a distinct record header provides shortcuts to contact information
  and, when a public point exists, the map search. Existing content is retained.

The 3.0 stylesheet and explorer module load only in the preview. Existing map
layout preferences are untouched; 3.0 uses a fixed-width desktop results panel
and stacks it below the map on phones. Browser tests cover switching, navigation,
filtering, comparison, map tools and print in both the earlier and new layouts.
