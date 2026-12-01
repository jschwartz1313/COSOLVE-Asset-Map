# Planned maintenance: COSOLVE Asset Map

**Default: off.** This switch affects requests reaching the running Django web
service, not a developer's separate checkout. It is not an outage detector, a
database lock, or a stop switch for cron jobs, release commands or in-flight work.

## Before a window

Jake chooses the target web service and window. Confirm the intended build
already includes this middleware, with the flag unset. Do not enable it for
ordinary edits or simply because a deploy is underway. Leave both blueprints
and their existing health check path unchanged; the flag belongs on the chosen
web service only, not a shared environment group.

Review release side effects **before both activation and recovery**:
`render.yaml` declares a Free web service whose start script runs
`release_database` before Gunicorn. `render.production.yaml` declares a
Starter web service with the same command in pre-deploy. An environment deploy
is not a data-neutral toggle. Confirm the release steps are acceptable and the
database will be available; otherwise do not use this procedure.

## Activate and recover

1. During an approved window, set `PLANNED_MAINTENANCE=true` in the chosen
   service's Environment settings. Use **Save and deploy** for the existing
   build; **Save only** has no effect on running workers until a deploy.
   Wait for the rollout. Do not assume traffic has switched just because the
   value is saved. See [Render environment settings](https://render.com/docs/configure-environment-variables).
2. Verify with anonymous HTTPS GETs to the intended host, without following
   redirects. Use `curl -i "https://<host>/map/"`, then repeat for
   `/api/assets.geojson` and `/health/`. Expect HTML 503 on the map, JSON
   503 on the API, and the usual 200 JSON health result when the DB is healthy.
   Both 503s carry `Retry-After: 300` (seconds, not a recovery promise) and
   `Cache-Control: no-store`. Only the exact `/health/` path passes through.
3. After the work, remove the variable or set it to `false` and apply it with
   **Save and deploy**. Repeat all three checks. On the private service the map
   and API normally redirect anonymous users to login; the maintenance code
   and retry header should be gone. Confirm `/login/` loads and health is 200.
   If checks disagree, verify the target service, active deploy and release
   logs before declaring recovery. Do not weaken login or fake health success.

## Already-open map

For API requests (including state-scoped APIs), the planned signal is **HTTP
503** with JSON `{"code":"maintenance","retry_after_seconds":300}`. Check the
status, JSON content type and exact code. A timeout, network failure, non-JSON
body, or other 5xx without the code means availability is unknown, not planned
maintenance. Never automatically resubmit writes.

## When Django cannot answer

- **Automatic recovery, not a branded fallback:** Render uses the existing
  [health checks](https://render.com/docs/health-checks) to gate new instances,
  route to healthy instances when available, and restart unhealthy ones. Our
  probe still runs `SELECT 1`; if it fails, do not count on Render routing to
  Django. A failed new rollout can leave the prior build serving requests.
- **Free service:** [idle spin-up](https://render.com/docs/free) may show
  Render's own loading page. A platform error, DNS/TLS failure or unreachable
  origin cannot return Django's HTML or JSON. No automatic custom outage-page
  setting was identified for these blueprints.
- **Paid web service:** [Render maintenance mode](https://render.com/docs/maintenance-mode)
  can deliberately serve a platform-level 503 page without relying on Django.
  It is manual, applies to API paths too, and does not provide our JSON
  contract. A custom page must be hosted elsewhere. Leave this off unless
  Jake explicitly chooses it for a planned window.
- **Unplanned all-instance outage:** keep the already-open map's generic
  unreachable state. An independently hosted status page can be shared
  separately; automatically serving one on the original hostname requires an
  independent front door and a separate routing decision. Neither is configured
  by this change.
