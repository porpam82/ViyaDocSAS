# Existing Coolify application — release procedure

2026-12-10. Focused check of the current Dockerfile/Compose against baseline
`340c6c5368208d4a51391511fc5f9f7e2a840326` and the approved existing deployment.
No production setting was changed. Coolify API access currently returns401;
the actual resource configuration, volume name and generated Compose remain
unverified. This procedure does not claim a deployment.

## Verified source contract and changes that matter

| Item | Verified behavior / required action |
|---|---|
| Existing service | Repository Compose service is `viya-reports`; retain existing Coolify application **viyadocsas**. |
| Container listener | `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers`. No host `ports:` publication is introduced; `expose: ["8000"]` serves the existing proxy network. |
| Runtime identity | Both baseline and new Dockerfile use UID/GID `10001:10001`; this is **not a newly introduced UID change**. Actual mount permissions still need inspection. |
| Existing volume | Baseline Compose used a project-managed `viya-reports-data` volume. New Compose deliberately uses `external: true` plus mandatory `DATA_VOLUME_NAME`. Set that to the actual existing volume, including its real generated prefix. Never create a replacement to satisfy the setting. |
| Database startup | `REQUIRE_EXISTING_DATA=true` refuses a missing `/data/reports.sqlite3` or pending migrations. Normal startup does not perform production migration. |
| Proxy default | Baseline default was `FORWARDED_ALLOW_IPS=*`; new fallback is `127.0.0.1`. A separate proxy container will generally not be loopback. Inspect and retain/configure the verified trusted peer chain explicitly; do not silently replace a working value with the new fallback. |
| Cookie setting | Compose defaults `COOKIE_SECURE=true`; retain for external HTTPS even when the Coolify domain is internally HTTP. Origin/CSRF still needs the effective forwarded scheme to be HTTPS. |
| Bootstrap order | Startup runs database initialization/check, then `auth.bootstrap()`, then `Worker.start()`. An existing user is never reset. Initial account creation requires the protected Coolify runtime password. Worker start can recover pending jobs; do not assume startup is a bootstrap-only operation. |
| Health and shutdown | Minimal GET `/health`, internal healthcheck against127.0.0.1:8000,30-second stop grace period. Do not substitute a successful old healthcheck for new-release validation. |
| Build inputs | Runtime dependencies are locked. Docker context allowlist excludes local environments, SQLite, customer cases/reports, acceptance data, tests and documentation. Both Word template binaries remain bundled unchanged. |

The local acceptance Docker engine is now stopped. Production build/runtime use
the existing remote Coolify Docker server; no permanent local Docker is required.

## Exact Coolify UI actions

1. Sign into `https://coolify.porpamtech.com` and open the **existing** project,
   environment and **viyadocsas** application. Record its identifier and latest
   successful deployment commit/image privately before changing anything.
2. In the application's source/general configuration, verify and preserve:
   repository `porpam82/ViyaDocSAS` (private), branch `main`, Docker Compose build
   pack, base directory `/`, Compose location `/compose.yaml`, existing service
   `viya-reports` and internal port8000. Do not create another application/service.
3. In the existing service/domain configuration, preserve the **current HTTP
   domain value inside Coolify exactly**, including any currently working port
   suffix. The public browser URL stays `https://viyadocsas.porpamtech.com`.
   Do not change this field to HTTPS just because public HTTPS is required.
   Do not change global Cloudflare TLS or recreate the old redirect loop.
4. Open **Environment Variables** for the production application. Use the exact
   table and non-sensitive block in [production-data-auth.md](production-data-auth.md#exact-environment-variables).
   Settings that reach the application belong to runtime, not build arguments.
   Leave any build-time checkbox disabled for credentials. Actual UI labels can
   vary by Coolify version; the required semantics are runtime transmission.
5. Set the actual `DATA_VOLUME_NAME` from server inspection, reviewed
   `FORWARDED_ALLOW_IPS`, `COOKIE_SECURE=true`, and the effective upload setting.
   Add `AUTH_BOOTSTRAP_USERNAME=sas` and the agreed initial password **only** in
   the protected `AUTH_BOOTSTRAP_PASSWORD` runtime field. Do not display/copy a
   resolved environment or Compose dump into logs, Git or screenshots.
6. `DATA_DIR=/data` and `REQUIRE_EXISTING_DATA=true` are already literals in the
   repository Compose. An extra UI value does not override those literals.
   `SERVICE_URL_VIYA_REPORTS` and `SERVICE_FQDN_VIYA_REPORTS` are not consumed by
   application code or repository Compose: retain the actual Coolify-generated
   routing values rather than creating different values for authentication.
7. Save reviewed settings **without deploying** until the release gates below
   pass. Where automatic Git deployments are enabled, keep main unpublished and
   suspend that existing application's automatic trigger during the maintenance
   procedure if necessary. Do not assume a save/deploy action is read-only.

No `SESSION_SECRET` should be added. Per-session opaque secrets and SQLite hash
storage are the implemented design. Remove the bootstrap password after account
creation/the user's first change; retain storage, cookie and proxy settings.

## Deployment sequence — gated, no invented Coolify hooks

Follow [the concrete data procedure](production-data-auth.md), not an assumed
pre-deployment hook. The semantics/availability of Coolify hooks for this actual
Compose resource have not been verified.

1. Complete final regression, release secret scan and independent review.
   Identify the actual production mount, database/schema, records, image,
   permissions, trusted network peers and upload limit. Obtain the concrete
   ownership mapping and maintenance-window approval.
2. Transfer a verified source archive of the final local commit to the existing
   server and build its maintenance image **without publishing main**. This
   supplies the implemented migration CLI before automatic deployment can run.
   Preserve the previous image/configuration for rollback.
3. In the approved window, stop every writer sharing the existing mount. Create
   and validate the complete SQLite+file backup outside that mount; restore and
   rehearse on an isolated copy. Apply the versioned migration only after the
   real production backup has passed. Preserve IDs/history and the volume.
4. Bootstrap from the protected **actual Coolify runtime configuration**. If its
   generated environment/configuration is available for a verified offline
   one-shot command, use that without printing or inventing its path. If it is
   not available before deployment, the data guide describes the alternative
   first-start bootstrap sequence. That alternative is conditional on the
   inventory of pending/recoverable jobs and maintenance behavior because
   startup also starts a worker. Do not start unknown queued work merely to
   create the account. Do not introduce a temporary hardcoded secret or reset
   an existing account.
5. Apply only the approved workspace manifest after user creation, with every
   worker stopped and the migration/worker locks available. If startup performed
   bootstrap, stop that new instance before offline association and restart it
   afterward. The approved mapping must exist before publication even if its
   transactional application follows account creation. Unknown owners remain
   restricted; never assign them silently.
6. Only when prerequisites are confirmed, publish the final source to `main`
   without force-push and let the **existing** Coolify application deploy (or use
   its existing Deploy control if its auto-trigger is disabled). Monitor that
   concrete deployment's build/runtime logs and image/commit identity. Do not
   run an old-schema image against a partially migrated database.
7. Confirm the same original `/data` mount, SQLite integrity, installation and
   version inventory, original/report hashes, answers/notes/provenance, user
   `must_change_password=1`, and no successful session created by validation.
   Observe startup and minimal health. Verify external HTTPS, unauthenticated
   redirects/API/download rejection and non-caching without logging in as `sas`.
8. Leave the first successful login and mandatory change to the user. Do not
   populate production with the synthetic examples. Resume normal operation only
   after the agreed non-destructive checks and ownership validation pass.

The precise ordering of step6 versus the first-start option in step4 must be
fixed from actual server access before the main push. This is an explicit
dependency, not a claim that unavailable Coolify credentials or production data
have been verified. The preferred path completes offline bootstrap/association
before public startup using the confirmed protected runtime configuration.

## Networking and upload handoff

- External TLS/one HTTP→HTTPS health redirect were observed by the coordinator.
  Origin TLS, any tunnel, proxy peer trust and Cloudflare account settings are
  still unknown. Internal HTTP on a protected same-host/private/tunnel route has
  a different threat model from unencrypted traffic across the public Internet;
  inspect the real path before proposing a change. Do not mandate new services.
- The application's complete request cap is `(MAX_UPLOAD_MB + 55) * 1024**2`
  bytes, not just the primary collection limit. Default250 means305MiB. Do not
  advertise250MiB through an edge limit that cannot accept it. For a **verified**
 100,000,000-byte edge cap, `MAX_UPLOAD_MB=40` gives95MiB total and is a practical
  configuration-only option; the actual limit has not been established here.
  Retain archive expansion/security bounds. No chunking/object storage is added.
- The app uses Uvicorn's effective client/scheme, not a custom trust of
  `CF-Connecting-IP`. Verify the immediate proxy peer and its trustworthy
  `X-Forwarded-*` behavior. Retain `Cache-Control: no-store` through the edge.
- If rollback is needed, stop writers, preserve new work and failed state, then
  restore the matching old SQLite+file generation and compatible old image.
  An older unauthenticated application must remain restricted; never delete the
  production volume or reopen confidential unauthenticated routes as a shortcut.

**Assessment:** source Docker/Compose is compatible with the intended existing
architecture, subject to real mount/env/proxy and migration checks. Missing
production access, inventory, approved ownership/window and validated production
backup remain push/deployment blockers; no new application feature is required.
