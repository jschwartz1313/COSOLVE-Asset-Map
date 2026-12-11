# Database transfer acceptance checks

Do not switch traffic on the strength of a successful import or a matching asset count.
The code and seed files do not contain live staff edits, private submissions, users,
permissions, saved views, or all review history.

1. Rehearse using a trusted, recent production backup in an isolated destination.
   Restore the same application release first. Confirm PostgreSQL version compatibility,
   extensions, encoding and collation. Provision roles and least-privilege grants
   separately; do not grant the web service database-superuser access. Inventory any
   external media, static files, object storage, secrets and scheduled jobs separately.
   On a host with a separate release job, run migrations as the schema owner, then
   start the web workers with `bash start.sh --check-only` and the same immutable
   `APP_RELEASE_SHA` using a non-owner role. Workers refuse to start against a database
   missing that release and never run migrations or seed jobs in this mode. Grant the web
   role schema usage, sequence usage and only the table operations needed at runtime.
   Grant SELECT but not writes on `core_completedrelease`; release tracking and
   `django_migrations` belong to the release role. Review grants after migrations,
   including default privileges on new tables. Test effective permissions rather than copying
   credentials or granting CREATE, CREATEDB, CREATEROLE or superuser to the web role.
2. For the final transfer, take a rollback backup and stop **all writers**, including
   web sessions, staff imports, release tasks, link checks and maintenance jobs.
   Keep the original database intact. Do not run startup migrations on the destination yet.
3. On a trusted workstation, use PostgreSQL service aliases and a protected password
   file or secret manager. Enable verified TLS for remote servers. Store all artifacts,
   including the manifests, on encrypted, access-controlled storage outside Git.
   The custom dump is **not encrypted by PostgreSQL**. Never restore an untrusted dump.

   ```sh
   set -eu
   umask 077
   psql -XqAt -d 'service=source' -f scripts/transfer_manifest.sql -o source.manifest
   pg_dump -Fc --no-owner --no-acl -d 'service=source' -f catalog.dump
   # Destination must be a new, empty, dedicated database.
   pg_restore --exit-on-error --single-transaction --no-owner --no-acl \
     -d 'service=destination' catalog.dump
   psql -XqAt -d 'service=destination' -f scripts/transfer_manifest.sql -o target.manifest
   cmp source.manifest target.manifest
   ```

4. Stop on any error, empty manifest, or difference. The manifest fingerprints row
   contents with SHA-256 and compares counts and sequence positions for the application's
   public schema. It does not verify roles, grants, external files, or infrastructure.
   Verify the archive checksum over a separate trusted channel when moving it between
   machines. Keep writers stopped until both manifests have been captured. For an
   older backup, compare against a manifest captured at the same snapshot, not today's
   live database. Without one, record the drill as a restore and functional check,
   not proof that every production row transferred.
5. Start the destination in private mode. Check migrations, health, login, Virginia
   versus restricted-state visibility, search, map layers, saved views, and an authorized
   staff edit in staging. Verify backups, a restore, monitoring, and scheduled jobs under
   the new credentials. Enable jobs on only one host. Record the evidence before cutover.
6. Define who can abort or approve cutover and when. Before writes open, rollback can
   point traffic back at the frozen original. After writes open, reconcile destination
   changes first; blindly pointing back would lose them. Follow the agreed retention
   policy for dumps, staging copies, manifests, and superseded credentials.

## Job isolation

The web release reads versioned catalog and layer files; it should not need live access
to source websites. Run research downloaders and GIS refresh tools on a separate,
unprivileged machine with no production database or cloud credentials. Review and test
the proposed files before promoting them. Do not copy temporary downloads or local
research caches into the web service.

The source-link checker is a separate maintenance job. Give it bounded concurrency
and an overall job timeout. It connects directly to validated public destinations
on ports 80/443, checks each redirect, and does not use environment HTTP proxies.
If the new network requires an outbound proxy, arrange approved egress for this job
or leave it disabled; the web application does not depend on it. Enforce private
network and cloud metadata blocking at the network boundary as well.
