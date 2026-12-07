# Virginia AIMS delivery checklist

Use this checklist to review the map and its companion site separately. A working preview is not a public launch or a hosting handoff.

| Deliverable | Verification |
| --- | --- |
| Interactive Commonwealth map | Open Map, check all Virginia regions are available, select an asset, and inspect its profile. In signed-out launch testing, Virginia should be the only inventory. |
| Searchable directory and profiles | Search the directory, apply type, capability and locality filters, and compare the results with Map and CSV. |
| Verification filter and record dates | Staff can filter Assets by status and last verification, and Sources by verification status. Record and source review dates stay staff-only. Public profiles contain public citations and original publication dates where recorded. An external verification filter would require an explicit change to the public-data policy. |
| Geographic reference layers | Toggle state, county, locality, and ecosystem regional layers separately. Census county equivalents include independent cities; the locality overlay also includes towns and Census-designated places. |
| Mobile and desktop | Check map controls, filters, search, profile links, layers, and keyboard focus on both layouts. |
| Private administration and data exchange | Verify a named staff login, use CSV Preview before Import, review a record and its evidence, and verify that the correct role can publish. Check public filtered CSV and separately permissioned working CSV. |
| Documentation and coverage | Use the [data dictionary](data_dictionary.md), [CSV import guide](import_guide.md), and [staff orientation](staff_orientation.md). In Admin, use **Data quality and review > Download coverage assessment** for dated acceptance evidence. |
| Production deployment | The Render review service is distinct from launch. Follow the [go/no-go checks](security_and_publication.md#go-or-no-go) for an approved, staffed, always-on production deployment. |
| Public domain and annual hosting | Confirm the owner, term, budget, and renewal contacts. Confirm the relationship between the requested domain and any existing redirect before changing DNS. No domain cutover, purchase, or renewal is performed by the application. |
| Branded landing and public materials | Review the integrated preview at `/virginia-aims/`. Set approved public materials and calendar links before launch. Keep drafts and interview material out of public hosting and version control. |

## Coverage assessment

Run the assessment from **Admin > Data quality and review**. The dashboard compares documented coverage by region and record type, and flags missing evidence, approximate locations, and duplicate candidates. The downloadable CSV groups the permitted active working inventory by state and then by region, asset type, and recorded locality. It includes drafts and other non-archived working records within the user's access; it is not the public asset count. Percentages on the dashboard are based on records in each group, not all possible real-world assets. Record the date of the export and retain it in an approved private location.

**Acceptance:** For each sparse or missing regional cell, check whether it represents a real coverage gap, an intentional scope exclusion, or missing research. Prioritize source-backed records with a practical use, a direct contact, and appropriate location precision. Do not assign addresses or mark assets reviewed just to improve the counts.

## Landing and hosting

The preview only links to public destinations. Set `AIMS_OPPORTUNITY_BRIEF_URL`, `AIMS_PRESS_RELEASE_URL`, `AIMS_ADVISORY_COUNCIL_URL`, `AIMS_EVENTS_URL`, and `AIMS_EVENTS_FEED_URL` to final approved HTTPS URLs. The events directory and calendar subscription are distinct links; the site does not mirror or invent event entries. Unconfigured links are not displayed. Supply the approved Virginia AIMS and VIPC brand assets and copy for final design sign-off.

In the approved Virginia production deployment, `VIRGINIA_AIMS_LANDING=true` switches the homepage and the Virginia map's header to the Virginia AIMS identity; `/map/` remains the direct map link. It does not disable sign-in or alter any asset's visibility. Keep `MULTISTATE_PUBLIC=false`. Only disable site-wide sign-in after launch approval, capacity and recovery checks, and anonymous/staff smoke testing. Check the production hostname, valid HTTPS, canonical URL, login and password recovery, asset export, and peer-state denial before making the domain public.
