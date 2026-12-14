# Security and publication

The public surface is deny-by-default. Public querysets require either `source-backed` or `published` status plus `public` visibility. Map/report labels, API fields and CSV status distinguish source-backed listings awaiting editorial review. Public profiles intentionally omit the review-status footer; backend review records and source labels remain available. `Published` is reserved for records with completed editorial review dates. Dedicated public serializers omit internal notes, source notes, draft records, restricted records, and staff workflow fields. Admin, import, and export routes require a staff account and Django CSRF protection.

Publication workflow:

1. Create or import a draft.
2. Add at least one public source with a valid HTTP or HTTPS URL.
3. Review location precision and all public text.
4. Verify the source and record its verification date.
5. Mark the asset verified; this records the reviewer and review date.
6. Use the guarded publish action. Records without a dated, verified public source are skipped.
7. Archive stale or withdrawn records rather than deleting their history.

Assets, sources, relationships, saved views, and update submissions retain field-level revisions. The admin **History** view identifies the editor, timestamp, and reason and supports rollback. Automated link checks also retain source revisions.

Source monitoring rejects local, private, reserved, credential-bearing, non-HTTP, and nonstandard-port URLs before making a request. Redirect destinations are validated again. Automated failures can be marked accepted only with a staff explanation, or marked as requiring a replacement.

Direct login is rate-limited. Password recovery uses email, TOTP supplies a second factor and recovery codes, and optional OpenID Connect can connect an organization identity only to an active account that an administrator created in advance. Public account signup remains closed. Production requires an enrolled authenticator and a sign-in that completed MFA for admin tools and full CSV exports by default. The export permission is still required. Set `REQUIRE_STAFF_MFA=true` to enforce this in development as well.

For a private preview only, the operator may defer enrollment for the active owner superuser by setting `PRIVATE_OPTIONAL_MFA_OWNER` on that service to the exact `DJANGO_SUPERUSER_USERNAME`. This allows password-only owner access until enrollment or removal of the setting. Never put the account name in a shared deployment template. This requires explicit `REQUIRE_SITE_LOGIN=true` and has no effect with `REQUIRE_STAFF_MFA=true`, public launch approval, or an existing authenticator. Remove the setting and redeploy before handoff or public launch.

The configured sign-in allowance is 40 attempts per five minutes per detected client IP.
Failed-password protection is five failed attempts per five minutes per IP and account key. Password reset is limited by IP and destination. Multiple people
can keep independent sessions on the same account; signing out closes only that browser's
session. These are sign-in rate limits, not a limit on concurrent authenticated viewers.

Never store or publish classified information, CUI, export-controlled technical data, live operational data, vulnerabilities, security procedures, or precise details that increase physical-security risk. The public viewer is an ecosystem-navigation product, not an operational map.

## Public launch controls

- Production enables browser security headers and no-store responses on private routes. Public images and map tiles may come from HTTPS providers, but scripts must come from the app. Preserve the separation between public and staff-only data when configuring any CDN.
- The app caps URL and public form size, bounds advanced-filter inputs, and budgets repeated requests to database-heavy pages, APIs, and forms. Limits are shared with allauth across workers when `CACHE_URL` points to a private Redis-compatible store. An unavailable shared store pauses guarded writes and uses a smaller per-worker read budget; do not use this fallback as the public launch configuration. The health check is not throttled.
- Trust no forwarded client address by default. On a managed reverse proxy, verify the real client address and proxy hop count using ordinary requests from two independent networks, then set `DJANGO_TRUSTED_PROXY_COUNT`. Use only the hosting provider's documented, controlled proxy chain. Never trust an arbitrary client-provided forwarding header.
- No hosting or billing change is required to test the current private preview. For public traffic, use a sized, always-on instance, a private shared cache, and provider-side abuse limits. A Django limit is not a substitute for a WAF or load testing.

### Go or no-go

On a new host, bound the **actual** body size at the proxy, including streamed or chunked uploads, before they reach the app. Django checks declared lengths early (64 KiB for public forms and sign-in, 3 MiB for admin requests including multipart overhead); the CSV file itself is limited to 2 MiB. Apply request timeouts there too. The app's checks cannot protect the upstream connection or buffer.

1. Keep `REQUIRE_SITE_LOGIN=true` on staging. Configure the final domain, private cache, exact allowed hosts, and trusted proxy chain there. Run `python manage.py check --deploy` and `python manage.py check_public_launch`.
2. Require staff MFA on staging, rotate any passwords or secrets previously shared in messages or screenshots, retire the shared guest credential, and test sign-in and recovery with at least two named administrators. Review the repository separately: a website login does not hide files already in a public repository.
3. Configure edge safeguards with the hosting owner. Render provides [baseline DDoS protection](https://render.com/docs/ddos-protection); apply stricter provider-side controls to auth, submissions and expensive API reads. Restrict admin access to approved staff networks or identity access where feasible. If using a custom edge proxy, prevent direct requests from bypassing it; on Render [disable the default subdomain](https://render.com/docs/custom-domains#disabling-your-onrendercom-subdomain) after validating the custom domain and origin configuration.
4. Enable alerts for 429s, 5xx errors, slow requests and exhausted resources. Test a recent production backup restore into a separate database. Confirm the approved map-tile provider can serve the launch traffic and run a controlled capacity exercise against staging, including cold and warm search, map loading, and admin sign-in.
5. Confirm publication approval for the selected inventory. Only after the readiness checks are signed off should the hosting owner set `PUBLIC_LAUNCH_APPROVED=true` and `REQUIRE_SITE_LOGIN=false`. Repeat anonymous, viewer and staff smoke checks and verify the health endpoint. Keep the previous release and database backup available, and use the planned maintenance page if traffic must be paused. Restore `REQUIRE_SITE_LOGIN=true` to return to a private preview.
