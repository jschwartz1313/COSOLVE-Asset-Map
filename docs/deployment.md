# Deployment and operations

Deploy with Python 3.12+, PostgreSQL, Gunicorn, and a reverse proxy or managed Django platform. Configure all values from `.env.example`; do not place credentials in the repository.

The checked-in `render.yaml` matches the existing deployment: a paid `0.5c-512mb` Render web service and a paid `basic-256mb` PostgreSQL database. Keep the Blueprint in sync with dashboard plan changes. Creating a new deployment incurs separate charges. Both Blueprints keep the site behind login and prompt for `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, and `DJANGO_SUPERUSER_PASSWORD`. Automated releases create the first administrator only and never reset an existing account or password.

Use the website's password-reset email once delivery is configured, or have another administrator reset the account. For emergency recovery, a trusted operator can run `python manage.py changepassword USERNAME` against the correct database. The `ensure_admin_user` command still supports an explicit recovery when invoked manually with `DJANGO_SUPERUSER_RESET=true`, but automated releases pass `--skip-recovery` and ignore that flag. On a free service without shell access, use a trusted local environment with the database's external connection URL, never a URL committed to GitHub. Remove temporary recovery variables after use.

The paid web service does not sleep after inactivity. Do not downgrade the database to the free plan: free PostgreSQL expires after 30 days and has no managed recovery.

The separate `render.production.yaml` is a template for a paid web service and database, with a daily source-monitor cron job and a dedicated pre-deploy step. It creates separate resources; use it only for a separate environment. Cron jobs are billed separately. Both templates and production settings default to private access. Set `REQUIRE_SITE_LOGIN=false` only for an explicitly approved public launch.

Before publishing, follow the go/no-go checklist in [Security and publication](security_and_publication.md). The production launch gate also requires `PUBLIC_LAUNCH_APPROVED=true`, a private Redis-compatible `CACHE_URL`, and a verified proxy count. The current private preview does not require new paid resources.

## Build and release safety

`build.sh` only installs dependencies and collects static files. It does not migrate, seed, change accounts, or write to the database. A failed build therefore leaves the live database untouched.

In private mode, `PRIVATE_SHARED_VIEWER_USERNAME` (default `Guest`, blank to disable) identifies an existing non-staff demonstration account. Each authenticated session gets the ordinary browsing allowance, with a second cap of 600 reads/minute across the account per cache. These counters do not change login, submission or public limits. This setting grants no permissions. Saved views are still shared by everyone using the same account.

`release_database` runs `release.sh` to perform migrations, conservative catalog updates, staff-role setup, history initialization, and first-administrator creation. It records success in the database against Render's commit SHA, so restarting the same version does not repeat the data updates. A PostgreSQL advisory lock serializes overlapping releases. Failed releases are not recorded and can be retried. The current service uses `bash start.sh`, which runs the release after a successful build and only starts Gunicorn on success. New releases can still take several minutes. The separate `render.production.yaml` runs the release in Render's pre-deploy phase and starts with `bash start.sh --check-only`.

Both `start.sh` modes require production settings. After the database step, a public start must pass `check_public_launch` before Gunicorn listens, even on a restart of a completed revision. A failed launch check blocks serving but does not invalidate a successful database release. Private starts skip the public probes. Run `python manage.py check_public_launch` without flags to test readiness while staging is still private.

For other hosts, inject `APP_RELEASE_SHA` from the immutable revision being deployed in the release job. Render supplies `RENDER_GIT_COMMIT` automatically. Production refuses to run a database release without one of these identifiers. Local settings still permit an unversioned rehearsal. For intentional reapplication use `python manage.py release_database --force`. This clears that revision's success marker before reapplying steps, so a failed rerun must be retried successfully before `--check-only` can pass. Do not run `release.sh` directly against production because that bypasses release locking and completion tracking.

## New-host acceptance checks

1. Keep the new environment private until tested. Use its own secret manager, database and shared cache on private networks, exact hostnames and a least-privilege web database role. Use a separate migration role where supported. Rotate credentials shared during development; public asset records do not make accounts, backups, or submissions public.
2. Terminate TLS at a managed edge, restrict direct origin access, and configure the proxy to **strip and replace** client-provided forwarding headers. Only then set `DJANGO_TRUST_PROXY_HTTPS=true` and the verified `DJANGO_TRUSTED_PROXY_COUNT`. Also restrict Gunicorn's trusted forwarding IPs to the actual proxy. Direct TLS does not need the forwarded-protocol setting. Confirm HTTP redirects to the canonical HTTPS site, HTTPS does not loop, and two separate clients do not share a limit by mistake. See [Django's proxy guidance](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header).
3. Build with production settings, run `python manage.py check --deploy --fail-level WARNING`, rehearse the versioned database release once, and run `python manage.py check_public_launch` against staging. Test named staff sign-in, password recovery, private preview permissions, search and export. Remove any [private owner enrollment deferral](security_and_publication.md) before launch. Enroll an authenticator under Account security (`/auth/2fa/`), store recovery codes securely, then sign out and sign back in with the authenticator before testing admin access and full CSV export.
4. Configure DDoS protection, request/body limits and timeouts at the edge. Alert on sustained 429/5xx rates, database connection pressure, disk space, backup failures and elevated latency. Keep reset and invitation URLs, credentials, and form contents out of edge/access logs. Check alert delivery to an on-call owner.
5. Use `/health/` as a **readiness** check: it returns 503 during database unavailability. Do not use a dependency outage to restart every worker. Rehearse a database interruption and a restore into a separate database, record the actual recovery time and backup age, and test the previous app version before switching DNS. A green health check alone does not establish capacity or recoverability.

Release steps are not a single transaction and code rollback does not undo migrations or data corrections. Keep migrations backward-compatible with the previous running version and export a backup before schema or bulk-data changes. All automated release jobs must use the locking command.

## Statewide release scope

Both Blueprints leave `PUBLIC_REGION_SLUG` empty and set `PUBLIC_SCOPE_NAME=Virginia`. Public map, directory, detail, relationship, export, and API queries can therefore return published records across the Commonwealth. The default map center and zoom frame the complete state.

To create a Hampton Roads-only release:

1. Set `PUBLIC_REGION_SLUG=hampton-roads`.
2. Set `PUBLIC_SCOPE_NAME=Hampton Roads`.
3. Set `DEFAULT_MAP_LAT=36.95`, `DEFAULT_MAP_LON=-76.35`, and `DEFAULT_MAP_ZOOM=9`.
4. Deploy and run the public API and browser smoke tests.

Setting `PUBLIC_REGION_SLUG` to another active region creates a different regional release without copying the application or database. A separate database is needed only when contractual or confidentiality requirements prohibit storing statewide working records in the same environment.

The release adds missing catalog records, applies conservative profile enrichment, applies newly checked-in editorial review decisions once, creates baseline history, and leaves later staff review decisions intact. Production settings refuse wholesale catalog reseeding, pruning, and fictional demo fixtures. Deliver corrections as reviewed, targeted batches. The release job must use a direct or session-pooled PostgreSQL connection (not transaction pooling) so its session-level lock covers the entire release.

Before changing servers, complete the [database transfer acceptance checks](database_transfer.md) against an actual production backup. Loading the seed catalog is not a substitute for restoring the live database.

```bash
export DJANGO_SETTINGS_MODULE=config.settings.production
bash build.sh
python manage.py release_database
# Web service: same APP_RELEASE_SHA and database, runtime credentials only.
bash start.sh --check-only
```

Required production choices include a strong `DJANGO_SECRET_KEY`, explicit `DJANGO_ALLOWED_HOSTS`, PostgreSQL `DATABASE_URL`, HTTPS, a working email provider, and a basemap provider whose terms cover expected traffic. Run migrations as a release step before switching application traffic. Back up the database before schema changes.

## Password-reset delivery

While no sender is configured, the reset page directs users to the approved COSOLVE recovery mailbox, `jake@letscosolve.com`. A request to this mailbox is not proof of ownership. Verify the requester through an existing trusted contact channel before initiating recovery; do not disclose whether another person's account exists or request passwords or verification codes. Changing hosting does not enable email delivery automatically.

Choose an approved sender service and verify a sender/domain with its owner. Configure `DEFAULT_FROM_EMAIL`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `EMAIL_USE_TLS` for SMTP on a supported hosting plan. `EMAIL_TIMEOUT` defaults to ten seconds. `EMAIL_BACKEND` is configurable in production, but a provider-specific backend must be installed and configured before enabling it.

Use `python manage.py sendtestemail jake@letscosolve.com` only after delivery is configured. Provider acceptance is not proof of inbox delivery: confirm receipt, then request a real password-reset email, open its HTTPS link, and verify expiration/single-use behavior. Do not log reset links or send test account secrets. Automated tests cover generating an email, resetting through its link, rejecting reuse, and handling missing configuration for both known and unknown addresses.

## Backups and restore drills

The current database's **Recovery** page was checked on September 21, 2026: point-in-time recovery covers the last **three days**. This is a rolling recovery window, not an indefinite archive. Render retains logical exports for at least seven days. See [Render's backup documentation](https://render.com/docs/postgresql-backups).

Before schema changes or bulk edits, use **Database > Recovery > Create export** and download the completed archive to a private location outside the repository. Keep a dated monthly export and a pre-release export according to VIPC's retention policy; assign an owner to this task. Longer-term off-device archive storage and retention automation are not configured by this repository. Backups contain user records, password hashes, and potentially private submissions: restrict access and never commit or share them as ordinary asset exports.

Test recovery into a **new, empty local database**, never the live database. Use PostgreSQL tools at least as new as the source server (currently PostgreSQL 18). For a Render directory-format export, extract its archive and run:

```bash
createdb -h /PRIVATE/LOCAL/SOCKET -p 55439 cosolve_restore_check
pg_restore --exit-on-error --no-owner --no-acl \
  --host=/PRIVATE/LOCAL/SOCKET --port=55439 \
  --dbname=cosolve_restore_check /PRIVATE/BACKUP/EXTRACTED_DIRECTORY
```

Point an isolated local test process at that database; disable outgoing email and external integrations. Check migration state, asset/source/user counts, foreign-key restoration, private-page redirects, an authenticated search, and a representative asset page. Record the archive date, checksum, results, and any limitations. Stop the isolated database when finished. A restore drill does not prove that a future backup is valid, so repeat it quarterly and before handover.

September 21 verification: a complete hosted logical export was created at 14:57 UTC. Both the automated link and Chrome's native Save Link As workflow were tried; Chrome rejected the download with **Blocked by your organization**. An approved download route is needed before restoring that **hosted** export. Separately, a local PostgreSQL 18 backup was restored into a fresh test database: 527 assets, 1,711 sources, and one test administrator were present; the anonymous map redirected to login, and authenticated map/search/detail requests succeeded. This validates the local restore procedure, not the untested hosted archive. No live database was overwritten.

Set `OIDC_SERVER_URL`, `OIDC_CLIENT_ID`, and `OIDC_CLIENT_SECRET` together to enable organization sign-in. The provider must send a verified email that matches an active user created by an administrator. Leave all three unset to use password and TOTP authentication only.

Render's `RENDER_EXTERNAL_HOSTNAME` and Railway's `RAILWAY_PUBLIC_DOMAIN` are accepted automatically in production. A custom domain can be added through `DJANGO_ALLOWED_HOSTS`. The included `Procfile` supplies a portable Gunicorn start command for hosts that recognize it.

Rollback procedure:

1. Remove the failing release from traffic.
2. Restore the preceding application image or checkout.
3. Reverse only migrations documented as reversible. Otherwise restore the pre-release database backup into a separate database, check it, and deliberately switch the application connection. Identify and preserve any staff edits made since the backup before switching; do not overwrite the live database blindly.
4. Run `/health/`, a public API request, and the browser smoke test before restoring traffic.

Operational checks should cover database backups and restore drills, stale-record review, dependency updates, failed login monitoring, static-file availability, API errors, and staff account offboarding.

`STALE_VERIFICATION_DAYS` controls the review interval used by the staff data-quality dashboard. It defaults to 180 days.
