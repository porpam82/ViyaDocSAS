# Production authentication, storage and migration

Prepared 2026-12-10 for the existing **viyadocsas** Coolify application. This is
the current operational contract, verified against `app/config.py`, `auth.py`,
`migrations.py`, `web/security.py`, `jobs.py`, `job_runner.py` and `compose.yaml`.
It supersedes earlier generic deployment advice where the user's actual HTTP
domain inside Coolify differs. No production inventory, backup, migration,
ownership assignment or successful login is claimed by this document.

## What must be confirmed before push

| Prerequisite | Current status |
|---|---|
| Existing `/data` source/name/type, SQLite, IDs/workspaces/history | Not yet verified remotely; use the inspector below. |
| Existing file UID/GID/modes and free space | Not yet verified; new image runs as `10001:10001`. |
| Current schema and initial-user state | Not yet verified; read-only inventory excludes password/session hashes. |
| Ownership mapping | No production assignment made. Actual inventory and user's confirmation are required. |
| Full consistent production backup and restored-copy rehearsal | Pending; the successful local 196-file test is procedural evidence only. |
| Maintenance/migration window | Requires the user's concrete approval. |
| Production environment values in Coolify | Unknown until interface/API/server inventory is supplied. |

**Do not push first and hope startup migrates.** With
`REQUIRE_EXISTING_DATA=true`, the service refuses a missing database or pending
schema migrations. The new maintenance code/image must reach the existing remote
server independently of an automatic main-branch deployment. Use a source archive
of the final local commit, copied securely and built there, before migration.
No permanent local Docker installation, extra application or database is needed.

## Exact environment variables

All app settings are **runtime**, never build-time secrets. `DATA_VOLUME_NAME`
is Compose interpolation for the existing mount, not an app environment setting.
Current existence/values in Coolify are **unverified for every row** until remote
inspection; an application's development defaults are not production evidence.

| Name | Value / purpose | Required? | Sensitive? | Runtime mapping and persistence |
|---|---|---|---|---|
| `DATA_VOLUME_NAME` | Exact existing named volume from inspection | Yes, for supplied Compose | No credential | Compose only. Preserve permanently; never substitute a new name. If actual mount is a bind, retain that bind and adapt only the reviewed mount definition. |
| `DATA_DIR` | `/data` | Yes | No | Literal in Compose/image. Preserve. |
| `REQUIRE_EXISTING_DATA` | `true`; refuse missing/pending database | Yes | No | Literal in Compose. Preserve; never disable as a migration workaround. |
| `AUTH_BOOTSTRAP_USERNAME` | `sas` | At initial creation | No | Compose mapped. May remain. |
| `AUTH_BOOTSTRAP_PASSWORD` | Previously agreed temporary password, entered only in protected runtime configuration | Only if users table is empty | **Yes** | Compose mapped. Remove after account creation/first change. It never resets an existing user. |
| `COOKIE_SECURE` | `true` for external HTTPS | Yes | No | Compose mapped. Preserve even when Coolify internally routes HTTP. |
| `FORWARDED_ALLOW_IPS` | Verified immediate proxy peers/IP ranges | Yes | No credential | Compose mapped. Preserve/review if network changes. Default `127.0.0.1` may exclude a separate proxy; `*` is acceptable only on a verified proxy-only network. Do not infer peers from public Cloudflare IPs. |
| `MAX_UPLOAD_MB` | Confirm against effective edge/body limit; app default `250` MiB of primary collections | Review required | No | Compose mapped. Preserve approved value. Entire HTTP request ceiling is this value **plus 55 MiB**, including supplements. |
| `MAX_EXPANDED_MB` | `2048`; archive expansion bound | Default sufficient unless existing approved value differs | No | Compose mapped. Preserve. |
| `JOB_TIMEOUT_SECONDS` | `1800`; per-job bound | Default sufficient after capacity review | No | Compose mapped. Preserve approved value. |
| `MAX_QUEUED_JOBS` | `20`; admission queue bound | Default sufficient | No | Compose mapped. Preserve approved value. |
| `MIN_FREE_SPACE_MB` | `256`; free-space reserve | Default sufficient after capacity review | No | Compose mapped. Preserve approved value. |
| `MAX_STORAGE_MB` | `20480`; storage admission bound, not disk provisioning | Review available disk | No | Compose mapped. Preserve approved value. |
| `MAX_JOB_DISK_MB` | `512`; job-attempt storage bound | Default sufficient after capacity review | No | Compose mapped. Preserve approved value. |
| `JOB_MEMORY_MB` | `2048`; worker child address-space bound | Review available memory | No | Compose mapped; not a whole-container reservation. Preserve approved value. |
| `AUTH_SESSION_IDLE_SECONDS` | `1800` | Optional | No | App supports; **not mapped by supplied Compose**. Default sufficient. Custom override must be explicitly passed at runtime and retained. |
| `AUTH_SESSION_ABSOLUTE_SECONDS` | `28800` | Optional | No | Same app-only mapping condition; retain custom override. |
| `AUTH_LOGIN_MAX_ATTEMPTS` | `5` | Optional | No | Same app-only mapping condition; retain custom override. |
| `AUTH_LOGIN_WINDOW_SECONDS` | `900` | Optional | No | Same app-only mapping condition; retain custom override. |
| `AUTH_LOGIN_BLOCK_SECONDS` | `900` | Optional | No | Same app-only mapping condition; retain custom override. |
| `AUTH_PASSWORD_MIN_LENGTH` | `12` for personal/recovery passwords | Optional | No | Same app-only mapping condition; retain custom override. Bootstrap has its separate minimum. |
| `MAX_UPLOAD_FILES` | `64` per form request; not a server-count limit | Optional | No | App supports, Compose does not map; default sufficient. |
| `MAX_FORM_FIELDS` | `10000` | Optional | No | App supports, Compose does not map; default sufficient. |
| `REPORT_TEMPLATE` | Optional approved Viya template path | Optional | No credential | App supports, Compose does not map. Omit to use bundled template; preserve an existing authorized override. |
| `AUTH_RECOVERY_PASSWORD` | Authorized offline administrator recovery only | Only during recovery | **Yes** | Not mapped by Compose. Inject into one recovery process; remove immediately. Never use to test/reset the user's first login. |
| `SERVICE_URL_VIYA_REPORTS` | Preserve existing Coolify-generated service URL | Routing-dependent | No credential | Not read by application or repository Compose. Do not create/rename merely for authentication. Preserve actual Coolify routing contract. |
| `SERVICE_FQDN_VIYA_REPORTS` | Preserve existing Coolify-generated domain value | Routing-dependent | No credential | Same routing qualification; HTTP inside Coolify must not be automatically changed to HTTPS. |

Safe constant block for **runtime** configuration (the first two are already
literal in Compose; UI duplicates do not override a Compose literal):

```dotenv
DATA_DIR=/data
REQUIRE_EXISTING_DATA=true
AUTH_BOOTSTRAP_USERNAME=sas
COOKIE_SECURE=true
MAX_EXPANDED_MB=2048
JOB_TIMEOUT_SECONDS=1800
MAX_QUEUED_JOBS=20
MIN_FREE_SPACE_MB=256
MAX_STORAGE_MB=20480
MAX_JOB_DISK_MB=512
JOB_MEMORY_MB=2048
```

Additionally set `DATA_VOLUME_NAME`, `FORWARDED_ALLOW_IPS` and `MAX_UPLOAD_MB`
from the verified inventory/routing limits. Their unknown production values
cannot safely be invented in a ready-to-paste block. Do not paste placeholders.
For a **confirmed 100,000,000-byte request limit**, a conservative configuration
is `MAX_UPLOAD_MB=40`: the app's complete request ceiling becomes 95 MiB
(99,614,720 bytes). `90` alone does not ensure a collection plus ARK/project
supplements fits that edge limit. Supplements may be saved in separate revisions;
no chunking or new storage is required. This is conditional, not a claim about
the actual Cloudflare plan or a change already performed.

### Where to configure in Coolify

1. Open `https://coolify.porpamtech.com`, select the existing project/environment,
   then application **viyadocsas**; do not create a new application.
2. Open its **Environment Variables** section. Review existing production values
   first. Configure the reviewed non-sensitive values as runtime variables,
   not build arguments. Leave generated `SERVICE_*` values/routing intact.
3. Add `AUTH_BOOTSTRAP_PASSWORD` with the already agreed value through Coolify's
   protected runtime-value field. Never paste it into Git, Compose, screenshots,
   terminal commands or a displayed environment dump. Set username `sas`.
4. Save without triggering deployment until storage/backup/migration gates pass.
   Keep Docker Compose, `/compose.yaml`, base directory `/`, service
   `viya-reports`, internal 8000, existing GitHub/main connection and domain.
5. After account creation and the user's first change, remove the bootstrap
   password variable. Retain storage/security/proxy settings. If the UI uses
   different labels, retain the equivalent runtime scope; do not guess a
   version-specific hidden toggle or apply variables only at build time.

There is **no global `SESSION_SECRET`** to generate. Login creates a 256-bit
opaque random token; SQLite stores its SHA-256 digest, user/epoch and expiry.
Sessions survive normal restarts with the same database until expiry/revocation.
Passwords use Argon2id (64 MiB, three iterations, parallelism two), with a bounded
online KDF pool. Cookies are HttpOnly/SameSite=Lax/Secure under production
configuration. CSRF and ownership checks protect forms, pages, APIs and downloads.
The bootstrap returns without changing any password if any user already exists.

## Remote read-only inventory — first operator step

Use **Coolify → Servers → the existing Docker server → Terminal**, or authorized
SSH to that same server. This is the server terminal, not the application
container terminal. Python 3 and Docker must already exist; do not install a
local engine or use the developer preview daemon.

Transfer `scripts/release/inspect_remote.py` from this reviewed working tree to
a private server directory, for example `/root/viyadocsas-release/`. The directory
name is an operator choice, not an assertion that it exists. On the server:

```sh
umask 077
command -v python3
command -v docker
python3 /root/viyadocsas-release/inspect_remote.py --list
```

The list shows only containers labelled with the existing `viya-reports` Compose
service. Identify the one belonging to the existing **viyadocsas** application;
do not automatically choose the first result. Then:

```sh
read -r -p 'Existing viyadocsas container ID: ' VD_CONTAINER
VD_RECORDS="/root/viyadocsas-release/inventory-$(date -u +%Y%m%dT%H%M%SZ)"
python3 /root/viyadocsas-release/inspect_remote.py --container "$VD_CONTAINER" --output "$VD_RECORDS"
```

The helper selects the actual `/data` mount and existing image; it runs a
network-disabled, read-only inspection process with that mount read-only. It
does not invoke app startup, create a database, bootstrap, stop services or
change ownership. If SQLite cannot read the current WAL/shared-memory state
through a read-only mount, it stops; do not ignore WAL or switch to `immutable=1`
against a live WAL database. Resolve through the approved quiesced procedure.

Protected outputs (0700 directory / 0600 files):

- `runtime.json`: actual container/image/mount, runtime user, Compose paths and
  whitelisted non-sensitive environment values. Secret variables are presence
  booleans only, not values. Coolify UI-only variables may not exist in the
  container; absence there does not prove absence in Coolify.
- `inventory.json`: real IDs/workspaces, versions, preservation hashes,
  current schema, non-credential account metadata, file ownership/modes and
  free space. Names/paths are operationally private; keep outside Git/public logs.
- `ownership-draft.json`: `approved:false`, proposing `sas` per existing workspace
  for review. It does **not** establish the user's ownership or perform assignment.

This live SQLite transaction is an inventory snapshot, **not a complete backup**;
file metadata can change while the app runs. Repeat a quiesced inventory before
backup/migration. If installations count is zero, prove that from the result;
there is then no ownership association to execute. Otherwise present the actual
workspace/installation list to the user. Confirmed solely owned workspaces can all
map to `sas`; unknown/different ownership stays preserved and restricted.

## Approved-window backup, migration and restore

The existing operational snippets in
[the detailed backup/restore procedure](../acceptance/auth-migration-coolify.md#offline-production-procedure--documented-not-executed)
are reused; they were locally exercised, not executed on production. The command
sequence below makes the remote mount/image dependency explicit.

1. Record the old production commit (from actual Coolify deployment metadata),
   image digest, resolved Compose/config references, `/data` mount, UID/GID/modes,
   schema and protected environment configuration. Do not print secrets or assume
   GitHub main's current SHA proves the running image's commit.
2. Copy an archive of the final committed source and its SHA-256 to a protected
   server working directory, verify its hash and unpack it outside `/data`.
   Build on the existing remote Docker server, e.g.
   `docker build -t viyadocsas-maintenance:REVIEWED_COMMIT .` from that extracted
   source. Replace `REVIEWED_COMMIT` with the actual released commit. Record the
   resulting image ID. This neither deploys nor publishes source to main.
3. Approve the exact ownership mapping and maintenance window. Restrict the
   existing route/stop the application using the existing operator controls;
   suspend automatic deployments for the window. Stop **every writer** sharing
   the mount, including all app/worker/retention instances. Old writers do not
   honor the new `.worker.lock`; the CLI flag cannot stop them automatically.
4. Set shell variables only from the inspected actual inventory, never guessed
   Coolify-generated names. Named-volume example, **only after its type is
   confirmed**:

```sh
read -r -p 'Verified new maintenance image ID: ' VD_NEW_IMAGE
read -r -p 'Exact existing named volume: ' VD_VOLUME
VD_RELEASE_ROOT=/root/viyadocsas-release
VD_MOUNT="type=volume,src=$VD_VOLUME,dst=/data"
VD_BACKUP_ROOT="$VD_RELEASE_ROOT/backups"
VD_OPERATOR_ROOT="$VD_RELEASE_ROOT/operator"
```

For an inspected bind mount, preserve it and instead set
`VD_MOUNT="type=bind,src=THE_ACTUAL_EXISTING_SOURCE,dst=/data"`. Do not create an
unrelated replacement. Verify mount/source/free space before any write command.
Protected backup/operator directories must be outside the source volume.

5. Check compatibility with UID/GID `10001:10001` on the restored test copy first.
   Retain the original permission inventory for rollback. The maintenance steps
   can run as the existing compatible owner; the examples below assume the image
   user already has the required access. If legacy ownership differs, stop this
   generic sequence, make the quiesced backup with an authorized read-capable
   maintenance identity, and review a scoped permission conversion **after** the
   backup/rehearsal. Do not blindly `chmod -R`/`chown -R` the unknown live volume.
   Root-created restored files must not be left unreadable/unwritable by 10001.
6. Create the protected backup/operator directories with permissions compatible
   with the chosen maintenance UID. Copy the reviewed approved manifest there
   readably for that UID, mode 0600. Do not set `approved:true` until the actual
   mapping was approved. The full inventory must account for workspaces omitted
   from a manifest: the associator validates completeness only within listed ones.
7. Run the existing locked `backup_data`/`validate_backup` wrapper from the linked
   procedure inside the new image, with the real data and separate backup mounts.
   SQLite backup includes committed WAL state in its canonical database snapshot;
   the accompanying full file tree includes originals/history/answers/metadata.
   Raw WAL/SHM/lock files are deliberately excluded from the validated payload.
   Check hashes, inventory, integrity, foreign keys and referenced uploads/Word.
8. Restore that complete validated payload into a separate empty, isolated test
   location on the same server; verify **all** hashes and permissions, rehearse
   migration/association there and ensure original IDs/history survive. Keep it
   offline; do not expose a restored old unauthenticated app. Do not use the
   production original as the restore-test destination.
9. Only with actual backup and restore evidence confirmed, migrate offline. Use
   a unique backup destination; the migration creates and validates another
   complete backup before applying numbered/checksummed schema versions 1–4:

```sh
docker run --rm --network none --mount "$VD_MOUNT" \
  --mount "type=bind,src=$VD_BACKUP_ROOT,dst=/backup" \
  --env DATA_DIR=/data --env REQUIRE_EXISTING_DATA=true \
  "$VD_NEW_IMAGE" python -m app.migrations --data-dir /data migrate \
  --backup-dir /backup/pre-migration-UNIQUE --writers-stopped
docker run --rm --network none \
  --mount "type=bind,src=$VD_BACKUP_ROOT,dst=/backup,readonly" \
  "$VD_NEW_IMAGE" python -m app.migrations verify-backup /backup/pre-migration-UNIQUE
```

Replace `UNIQUE` with the approved operation's fresh timestamp/reference; never
reuse/overwrite an earlier snapshot. A missing/mismatched/newer database stops
the process. Do not continue after a failed integrity/migration command.

10. The actual mapping must be approved **before push**, but the association can
    only be applied after user `sas` exists. Prefer the configured Coolify runtime
    secret rather than inventing a server `.env` path. Keep public maintenance in
    place. Verify the inventory has no pending/recoverable jobs that would resume
    during a brief bootstrap startup; `Worker.start()` follows bootstrap
    immediately. If such work exists, coordinate its preservation before this
    route, or use the confirmed offline-secret route below.
11. With backup, migration, mapping approval and runtime settings confirmed,
    publish the approved main commit and deploy the existing Coolify service.
    Its startup creates `sas` from the protected Coolify environment, without a
    login or password reset. Keep the public route restricted. Verify account
    creation through non-credential metadata, then stop the new service/worker
    again before association. All unclaimed installations remain inaccessible;
    this does not authorize automatically claiming unknown records.
12. For the nonempty approved inventory, associate while every writer is stopped:

```sh
docker run --rm --network none --mount "$VD_MOUNT" \
  --mount "type=bind,src=$VD_OPERATOR_ROOT,dst=/protected,readonly" \
  --env DATA_DIR=/data --env REQUIRE_EXISTING_DATA=true \
  "$VD_NEW_IMAGE" python -m app.migrations --data-dir /data associate \
  --manifest /protected/approved-ownership.json --writers-stopped
```

Skip association for a **verified empty** installation inventory: an empty
manifest is not accepted by the CLI and no ownership is needed. Existing IDs,
workspace strings, source files, answers and versions are not recreated.
Legacy records keep their retention hold after association.

13. Compare the pre/post quiesced inventory: installation/workspace IDs, original
    column hashes, original report hashes, uploads, answers/notes/metadata,
    evidence, SQLite/FK integrity, approved owners and schema 1–4. Verify the
    account's `must_change_password=1` and absence of user sessions by read-only
    metadata; never log password hashes or perform the user's first login.
14. Restart the existing service with the original volume and runtime variables.
    Verify minimal health/login/unauthenticated barriers and actual container/
    image/mount/startup logs. Reopen the route only after those checks and the
    real proxy/HTTPS verification pass. Use existing synthetic evidence for
    operations that would mutate production. Leave first login/change to the user.

**Alternative offline bootstrap, only if the real protected runtime env file is
verified:** the new image can create the user before push with the approved
Coolify-managed secret. Do not assume a file location or dump its contents. Set
`VD_VERIFIED_RUNTIME_ENV_FILE` to the confirmed readable protected file, then:

```sh
docker run --rm --network none --mount "$VD_MOUNT" \
  --env-file "$VD_VERIFIED_RUNTIME_ENV_FILE" \
  --env DATA_DIR=/data --env REQUIRE_EXISTING_DATA=true \
  "$VD_NEW_IMAGE" python -m app.auth bootstrap
```

This substitutes for the brief startup/stop in steps 11–12; association still
runs offline. Bootstrap leaves an existing account unchanged. Do not use recovery
or reset to force the temporary password onto an existing user. Remove only any
operator-created temporary secret copy, never Coolify's managed environment file;
remove the bootstrap variable in Coolify after initialization/first change.

## Rollback before reopening traffic

Stop writers and retain restricted access. Preserve the complete failed/current
generation first, including work accepted after the pre-upgrade backup; record
logs separately. Validate the chosen prior backup again. Restore its SQLite and
matching files together into the **original** volume only after moving the
stopped current tree to protected separate storage. Do not delete it or merge
old database state with new files. Apply the documented old permission inventory
where required by the old image; verify integrity/references and preserve later
work for reconciliation.

Use the recorded previous image/commit and previous resolved configuration.
The prior release may lack authentication: **keep maintenance/access restriction
in place** until confidential data cannot be accessed anonymously. Do not use
`down -v`, reset installations, replace the persistent mount or overwrite newer
data without preserving it. Rollback commands and non-destructive displacement/
restore snippets are in the linked detailed procedure; no rollback was executed
on production during this preparation.

## Existing HTTP routing and first-login boundary

Keep the existing domain as HTTP **inside Coolify** and external
`https://viyadocsas.porpamtech.com` through Cloudflare. Do not automatically force
Coolify HTTPS or change global `porpamtech.com` TLS mode. The actual immediate
proxy must deliver a trustworthy effective HTTPS scheme/Host to Uvicorn so CSRF
Origin checks and secure cookies work without redirect loops. The network
workstream must verify the actual TLS/tunnel/private-origin arrangement; a
blanket “switch to Full strict” instruction is not an approved action.

No application feature, extra identity provider or global session key is needed.
Outstanding blockers are actual access/inventory, runtime-secret configuration,
ownership/window approval and real backup/migration evidence, not another design
approval. The completed local backup/restart/auth tests remain scoped evidence;
they cannot certify production contents or current Cloudflare/Coolify settings.
