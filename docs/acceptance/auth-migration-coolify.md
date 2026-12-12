# Authentication, migration and Coolify acceptance

Prepared on 2026-12-10 from the current source and existing local evidence.
This is a **local-preview acceptance document**, not authorization to migrate,
commit, push or deploy. No production HTTP request, Coolify inspection, production
database read or private customer input was performed for this document.
The intended public domain is `viyadocsas.porpamtech.com`; its live configuration
has not been verified. A push to `main` may automatically deploy through Coolify.

Acceptance correction addendum: the final local preview now runs image
`sha256:1333622d57bb41f9be1d6adb307c34a09a99dab24217ea388f366fa11237e1a8`.
Four presentation/evidence runtime files changed after the initial checks;
authentication, schema, migration, Dockerfile and production Compose contracts
remain unchanged. Final browser and nine-version backup/restore/restart evidence
is indexed in [the handoff](PREPRODUCTION_ACCEPTANCE.md). The earlier image and
13-check records below remain correctly attributed to that earlier execution.

## What is known, and what still requires an approved production inventory

| Item | Status |
|---|---|
| SQLite path in the supplied image/Compose configuration | `/data/reports.sqlite3`; confirmed in `app/config.py`, `app/db.py` and `compose.yaml`. |
| Persistent mount expected by Compose | An **external existing** Docker volume mounted at `/data`; `DATA_VOLUME_NAME` must name it exactly. |
| Actual Coolify volume name, mount source/type and permissions | **UNKNOWN — not accessed.** If the current deployment uses a bind mount, preserve that actual mount rather than silently converting it to a new named volume. |
| Actual database contents, installations, reports, workspaces and owners | **UNKNOWN — not accessed.** No production records have been assigned to `sas`. |
| Actual old image, backup storage, proxy peers and Cloudflare settings | **UNKNOWN — not accessed.** Record these before an approved maintenance operation. |
| Locally validated release image | `sha256:5e8cabca2a1cb46a9d6fc3e66035bbff14429d82f286145c4c5f4fa5617c4335`. |

The dedicated local preview volume is synthetic. Its user, installation IDs and
successful migration cannot establish the identity or condition of production.

## Exact environment contract

“Mandatory” below means required for the approved production configuration, even
where the application has a development default. Secret values belong in protected
Coolify runtime environment configuration, never source, Git, build arguments,
command arguments or an expanded Compose/environment dump.

| Variable | Purpose / production value | Mandatory | Sensitive | Configuration / removal |
|---|---|---|---|---|
| `DATA_VOLUME_NAME` | Exact existing named volume identity | Yes for supplied Compose | Operational inventory; no credential | Compose interpolation only; retain. Do not invent a name or create replacement storage. |
| `DATA_DIR` | Persistent application root: `/data` | Yes | No | Already literal in image/Compose; retain for offline auth commands too. |
| `REQUIRE_EXISTING_DATA` | Refuse missing database or pending schema: `true` | Yes | No | Already literal in Compose. Never set `false` to bypass an upgrade failure. |
| `AUTH_BOOTSTRAP_USERNAME` | Initial account: `sas` | Yes at initialization | No | Compose maps it, default `sas`; retain if convenient. |
| `AUTH_BOOTSTRAP_PASSWORD` | User-approved temporary initial password; minimum eight characters | Only when no user exists | **Yes** | Compose maps it. Supply only through secret runtime configuration; remove after bootstrap/first change. It never resets an existing user. No value is recorded here. |
| `AUTH_RECOVERY_PASSWORD` | Authorized offline password recovery; minimum configured personal-password length | Only during recovery | **Yes** | Read by `python -m app.auth reset-password`; not mapped by supplied Compose. Inject only into the authorized recovery process and remove afterward. |
| `COOKIE_SECURE` | HTTPS-only auth cookies: `true` | Yes for public HTTPS | No | Compose maps it, default `true`; application-only default is `false`. An isolated HTTP preview setting does not certify production cookies. |
| `FORWARDED_ALLOW_IPS` | Actual trusted Uvicorn proxy peer IPs/CIDRs, comma separated | Yes, explicit review | No credential | Compose maps it; default `127.0.0.1` usually excludes a separate Coolify proxy container. Avoid `*` on a shared/untrusted network. |
| `AUTH_SESSION_IDLE_SECONDS` | Idle expiry, default `1800` | Default sufficient | No | Optional app setting; **not mapped by supplied Compose**. |
| `AUTH_SESSION_ABSOLUTE_SECONDS` | Absolute expiry/cookie maximum age, default `28800` | Default sufficient | No | Optional app setting; not mapped by supplied Compose. |
| `AUTH_LOGIN_MAX_ATTEMPTS` | Account/client quota, default `5` | Default sufficient | No | Optional app setting; not mapped by supplied Compose. |
| `AUTH_LOGIN_WINDOW_SECONDS` | Attempt window, default `900` | Default sufficient | No | Optional app setting; not mapped by supplied Compose. |
| `AUTH_LOGIN_BLOCK_SECONDS` | Bounded cooldown, default `900` | Default sufficient | No | Optional app setting; not mapped by supplied Compose. |
| `AUTH_PASSWORD_MIN_LENGTH` | New/recovery password minimum, default `12` | Default sufficient | No | Optional app setting; not mapped by supplied Compose. |
| `MAX_UPLOAD_MB` | Upload limit, default `250` | Review capacity | No | Compose mapped; retain. |
| `MAX_EXPANDED_MB` | Extraction limit, default `2048` | Review capacity | No | Compose mapped; retain. |
| `MAX_UPLOAD_FILES` | Files per form request, default `64` | Default sufficient | No | Optional app setting; not mapped by supplied Compose; not a server-count limit. |
| `MAX_FORM_FIELDS` | Form field limit, default `10000` | Default sufficient | No | Optional app setting; not mapped by supplied Compose. |
| `MAX_QUEUED_JOBS` | Queue admission, default `20` | Review capacity | No | Compose mapped; retain. |
| `JOB_TIMEOUT_SECONDS` | Per-job timeout, default `1800` | Review capacity | No | Compose mapped; retain. |
| `MIN_FREE_SPACE_MB` | Free-space reserve, default `256` | Review capacity | No | Compose mapped; retain. |
| `MAX_STORAGE_MB` | Application storage admission limit, default `20480` | Review capacity | No | Compose mapped; does not provision disk. |
| `MAX_JOB_DISK_MB` | Per-job attempt storage bound, default `512` | Review capacity | No | Compose mapped; retain. |
| `JOB_MEMORY_MB` | Child-process address-space limit, default `2048` | Review capacity | No | Compose mapped; not a whole-container memory limit. |
| `REPORT_TEMPLATE` | Optional Viya Word template override | No | No credential | App/worker support it; supplied Compose does not map it. Omit to use the bundled approved template. |

Setting a variable in Coolify's interpolation environment does not automatically
put an unmapped variable into the container. Optional overrides require an explicit
service runtime mapping in the separately approved deployment configuration.
No external identity provider, paid service or complex RBAC is required.

## Session and CSRF architecture actually implemented

There is **no `SESSION_SECRET`, `SECRET_KEY`, JWT signing secret or equivalent
environment variable in this implementation**. Do not invent one in Coolify.

- Passwords use Argon2id (`time_cost=3`, 64 MiB, parallelism 2). Online KDF work
  is limited to two concurrent operations. Account and client attempt reservations
  are persisted before verification, preventing parallel quota bypass.
- Login creates a random 32-byte token (`secrets.token_urlsafe(32)`, 43 encoded
  characters). The browser receives `viyadocsas_session`; SQLite stores only its
  SHA-256 digest, user ID, timestamps and credential epoch. The raw token is a
  bearer secret, not a password or a signed session payload.
- The cookie has `HttpOnly`, `SameSite=Lax`, path `/` and, when configured,
  `Secure`; no parent-domain cookie is configured. Idle and absolute expiry are
  checked against SQLite. Existing sessions can survive a restart using the same
  database, subject to expiry and revocation.
- Pre-login GET creates a separate random HttpOnly `viyadocsas_login_csrf` cookie
  with a one-hour maximum age. CSRF form tokens are SHA-256 of `csrf:` plus the
  current pre-login/session token. POST handlers use constant-time comparison.
  If an `Origin` header exists, its scheme and authority must match the request;
  no-Origin requests still require a valid CSRF token.
- Login rotates the previous session; password change revokes all sessions and
  requires a fresh login. First login can only proceed to password change/logout
  until the temporary password is replaced. Logout is POST plus CSRF, not GET.
- Offline recovery replaces the hash, revokes sessions, clears cooldowns and
  requires another first-login password change. It does not recreate the account.
- Pages, APIs, status endpoints and confidential downloads require authentication
  and the appropriate owner. Only `/login`, static assets and minimal `/health`
  are public. Unknown legacy ownership stays restricted. Responses use
  `Cache-Control: no-store`, `nosniff`, same-origin referrers and a restrictive CSP.

The source implements this behavior in `app/auth.py`, `app/web/security.py` and
`app/web/auth_routes.py`. Existing `regression.xml` records **12 auth, 2 auth
concurrency, 5 proxy, 8 migration and 1 retention cases passed**. These 28 cases
are subsets of the consolidated ledger, not additional passes. Source/test review
here did not rerun them. Proxy tests exercise Uvicorn's actual forwarded-header
middleware with synthetic trusted/untrusted peers, Secure cookies, CSRF and
restart. They do not verify the live Cloudflare/Coolify path.

## Offline production procedure — documented, not executed

These commands run inside the **approved new image as an offline one-shot
process**, with the original volume mounted at `/data`, protected backup storage
at `/backup`, and operator records at `/protected`. Do not start Uvicorn. The
exact Coolify container/volume mount commands cannot be supplied truthfully until
its unknown inventory is reviewed. Retain the existing image digest and config.

Stop every old/new application instance, worker, upload and retention writer and
restrict the public route first. The old image does not honor the new worker
lock; `--writers-stopped` records an operator prerequisite and cannot stop it.
Use the same runtime ownership as the image (`10001:10001`), or an authorized
maintenance operator that leaves restored files writable by that identity.
Resolve permissions on a copy before production; do not blindly chmod/chown an
unknown volume. `/protected` and `/backup` must be outside `/data` and not served
by HTTP. All names below are placeholder maintenance paths, not existing backups.

### 1. Capture a read-only inventory and an unapproved ownership draft

There is no inventory CLI subcommand. This standard-library command opens the
existing database read-only; it does not call `db.init()` or read password/session
tables. Run with all writers stopped. Output contains private operational IDs and
must remain outside Git. Reuse the same procedure with a new filename after
migration and compare IDs, version references and original-column hashes.

```sh
python - <<'PY'
import hashlib, json, os, sqlite3
from collections import defaultdict
from pathlib import Path
os.umask(0o077)
database = Path('/data/reports.sqlite3')
if not database.is_file():
    raise SystemExit('Missing existing database; stop and inspect the mount.')
conn = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
conn.row_factory = sqlite3.Row
assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
assert not conn.execute('PRAGMA foreign_key_check').fetchall()
legacy = ['id', 'workspace', 'name', 'archive_name', 'created_at', 'updated_at',
          'expires_at', 'state', 'error', 'extracted', 'answers', 'attachments', 'generation']
rows = [dict(row) for row in conn.execute('SELECT * FROM installations ORDER BY id')]
versions = [dict(row) for row in conn.execute(
    'SELECT installation_id,number,created_at,filename,unresolved,answers '
    'FROM versions ORDER BY installation_id,number')]
def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
inventory = {'database': str(database), 'installations': [
    {'id': row['id'], 'workspace': row['workspace'], 'name': row['name'],
     'owner_id': row.get('owner_id'),
     'legacy_columns_sha256': digest({key: row[key] for key in legacy})} for row in rows],
    'versions': [{'installation_id': row['installation_id'], 'number': row['number'],
                  'filename': row['filename'], 'row_sha256': digest(row)} for row in versions]}
workspaces = defaultdict(list)
for row in rows:
    workspaces[row['workspace']].append(row['id'])
draft = {'format': 'viyadocsas-ownership-v1', 'approved': False,
         'workspaces': [{'workspace': key, 'username': 'sas', 'installation_ids': ids}
                        for key, ids in sorted(workspaces.items())]}
for name, value in [('pre-migration-inventory.json', inventory), ('ownership-draft.json', draft)]:
    with (Path('/protected') / name).open('x') as output:
        json.dump(value, output, indent=2)
conn.close()
print('Protected inventory and UNAPPROVED draft written; no ownership changed.')
PY
```

The draft proposes `sas` for review because this release has one initial user;
that is not evidence of ownership. Review every workspace/installation against
the owner's actual records. Preserve unknown records; do not claim them merely
to make the UI look complete. Review/save the approved manifest separately as
`/protected/approved-ownership.json`, with `approved: true`, only after approval.

### 2. Create and validate a preflight backup for an isolated restore rehearsal

There is no standalone backup CLI subcommand. The existing `backup_data` API
performs SQLite's backup operation and copies all matching files; this wrapper
takes the same exclusive migration/worker locks as the supported migration CLI.
The destination must be new and must not be inside/contain the live data tree.

```sh
python - /data /backup/preflight-UNIQUE <<'PY'
import fcntl, sys
from pathlib import Path
from app.migrations import backup_data, validate_backup
root, destination = map(Path, sys.argv[1:])
if not (root / 'reports.sqlite3').is_file():
    raise SystemExit('Missing existing database.')
with (root / '.migration.lock').open('a') as migration, (root / '.worker.lock').open('a') as worker:
    for handle in (migration, worker):
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    backup_data(root, destination)
    validate_backup(destination)
print('Quiesced backup validated.')
PY
python -m app.migrations verify-backup /backup/preflight-UNIQUE
```

Validation checks hashes/file inventory, SQLite integrity/foreign keys, row counts,
and references to historical reports, uploads and attachments. Backup includes
answers/notes/metadata, originals, imported Excel files and report provenance;
committed WAL data is incorporated into the SQLite snapshot. Operational WAL/SHM
and lock files are excluded. A destination containing `INVALID` is unusable.

### 3. Restore the rehearsal copy without touching the original or backup

There is **no restore CLI**. This explicit copy procedure uses the existing backup
validator, then verifies all restored payload bytes. `/restore` must be a
separately mounted, empty, isolated volume with sufficient capacity; never alias
it to `/data` or the backup. Keep the source backup read-only and immutable.

```sh
python - /backup/preflight-UNIQUE /restore <<'PY'
import hashlib, shutil, sys
from pathlib import Path
from app.migrations import validate_backup
backup, destination = (Path(value).resolve() for value in sys.argv[1:])
manifest = validate_backup(backup)
if (destination.is_relative_to(backup) or backup.is_relative_to(destination)
        or not destination.is_dir() or any(destination.iterdir())):
    raise SystemExit('Restore requires a separate existing empty destination.')
payload = backup / 'data'
shutil.copytree(payload, destination, dirs_exist_ok=True, copy_function=shutil.copy2)
actual = {p.relative_to(destination).as_posix(): p for p in destination.rglob('*') if p.is_file()}
assert set(actual) == set(manifest['files'])
for relative, path in actual.items():
    assert not path.is_symlink()
    with path.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == manifest['files'][relative]
validate_backup(backup)
print('Restored payload matches the validated backup; original backup remains valid.')
PY
```

Rehearse migration, account association and authenticated access on this copy
before production migration. Use an image compatible with its schema; do not
expose a restored pre-authentication application publicly. A copied backup is
not itself an application/access acceptance check.

### 4. Migrate the original database, bootstrap and associate reviewed ownership

Maintain the stop on every writer. The migration command creates **another new
validated backup before any schema change**, even if a preflight snapshot exists:

```sh
python -m app.migrations --data-dir /data migrate --backup-dir /backup/pre-enterprise-UNIQUE --writers-stopped
python -m app.migrations verify-backup /backup/pre-enterprise-UNIQUE
DATA_DIR=/data python -m app.auth bootstrap
python -m app.migrations --data-dir /data associate --manifest /protected/approved-ownership.json --writers-stopped
```

Bootstrap consumes the protected environment secret; no command above contains
its value. Migration is additive, numbered/checksummed and transactional, currently
versions 1–4. Pending schemas, modified journals or newer schemas prevent normal
production startup. Existing IDs, workspace hashes, answers, metadata, historical
reports and source files remain intact; the old Viya-only web schema receives its
platform classification without regenerating reports. Legacy installations gain
a retention hold; assigning ownership does not clear it.

Association requires all installation IDs for each listed workspace and refuses
changed/incomplete inventories, unknown users and takeover from another owner.
It does **not** prove that every workspace in the database was listed: reconcile
the protected full inventory separately. Successful acceptance requires every
legitimate installation/version to be accessible to its approved owner. Unresolved
ownership remains preserved/restricted and prevents claiming a complete migration.

Start only the approved image, privately at first, using the **same** actual mount
and `REQUIRE_EXISTING_DATA=true`. Verify first-login change, login/logout, original
installation/history downloads, notes/provenance, both platforms and restart
recovery. Remove the bootstrap password after initialization. Historical reports
are preserved restricted artifacts, not retroactively certified sanitized output.

### 5. Rollback: preserve newer work, then restore DB and files as one generation

Rollback is separately authorized maintenance. Stop every writer and restrict
traffic. Capture a validated backup of the complete failed/post-upgrade state
using step 2 with a new path such as `/backup/post-upgrade-UNIQUE`; preserve every
accepted edit/version made after the pre-upgrade backup. If that backup fails,
preserve the entire stopped state and investigate; do not overwrite it or call it
a validated snapshot. Reverify the chosen pre-upgrade backup:

```sh
python -m app.migrations verify-backup /backup/pre-enterprise-UNIQUE
```

The following **documented, not executed** standard-library operation displaces
the stopped current tree to protected separate storage without deleting it. The
destination must be new, outside `/data`, and have enough space. It retains the
original persistent volume itself. If an operation fails part-way, keep all
writers stopped and reconcile live/displaced entries; do not restart or rerun
blindly. This step follows verified preservation and explicit rollback approval.

```sh
python - /data /protected/displaced-post-upgrade-UNIQUE <<'PY'
import shutil, sys
from pathlib import Path
live, displaced = (Path(value).resolve() for value in sys.argv[1:])
if (not (live / 'reports.sqlite3').is_file() or displaced.is_relative_to(live)
        or live.is_relative_to(displaced)):
    raise SystemExit('Invalid original/displaced paths.')
displaced.mkdir(mode=0o700, exist_ok=False)
for entry in list(live.iterdir()):
    shutil.move(str(entry), str(displaced / entry.name))
print('Stopped prior state retained separately; original volume is now empty.')
PY
```

Run the **same restoration command in step 3**, substituting
`/backup/pre-enterprise-UNIQUE /data` for its two arguments. It restores the
matching database and complete file tree into the now-empty original volume,
not a replacement volume. Old WAL/SHM and lock files stay in the displaced tree,
not the restored tree. Verify hashes/inventory/permissions before any writer starts.
Never combine an older database with a newer report/upload tree.

Use the old image compatible with the restored schema. Keep a pre-authentication
image restricted; rollback must not reopen unauthenticated confidential downloads.
If the restored schema already has authentication, inject a protected recovery
secret and revoke its restored credentials/sessions through the existing command:

```sh
DATA_DIR=/data python -m app.auth reset-password --username sas
```

Remove `AUTH_RECOVERY_PASSWORD` afterward and require a new personal password.
This command is unsuitable for a schema with no users table. Reconcile the
separately preserved post-backup work before claiming no data loss. Reopening
traffic is a separate acceptance decision. Never use `down -v`, delete the
production volume, reset installations or disable the missing-data guard as a
rollback shortcut.

## Coolify / Cloudflare checklist for the future authorized HTTPS validation

All checks below remain **pending for production**. No request to
`https://viyadocsas.porpamtech.com` was issued during this task.

- Record the actual DNS/proxy routing and existing Cloudflare TLS mode; validate
  the actual browser-to-edge and edge-to-origin transport. Public HTTPS does not
  prove how the origin is protected. For the authorized release, follow the
  [current network procedure](../release/network-readiness.md): preserve the
  working HTTP domain inside Coolify and the global Cloudflare settings, inspect
  any existing encrypted Tunnel/private origin hop, and obtain approval before
  a verified issue requires a TLS/routing change. Do not apply a blanket mode
  change or reintroduce an HTTPS redirect inside Coolify.
- Route the named host to internal port 8000 and retain the original `/data`
  mount. Do not publish an unintended direct origin route around the proxy.
  Coolify/Cloudflare host routing must constrain the accepted public host; the
  application does not define a domain-allowlist environment variable.
- Configure Uvicorn trust for the actual immediate proxy peers. Preserve the
  public scheme/Host and a trustworthy client-address chain. Do not trust an
  arbitrary client-supplied `X-Forwarded-*` or `CF-Connecting-IP`; the application
  uses Uvicorn's effective `request.client`, not a separate Cloudflare-header
  authentication mechanism. Incorrect proxy trust also weakens per-client limits.
- Confirm `Secure`, `HttpOnly`, `SameSite=Lax`, path `/` and no unintended Domain
  on both pre-login/session cookies. Confirm HTTPS forms succeed with the correct
  Origin/CSRF and wrong/missing CSRF or foreign Origin fails. Do not log cookie
  values, form passwords or CSRF tokens in acceptance artifacts.
- Confirm first-login password change blocks installations, APIs and downloads;
  old password rejection, fresh login, POST logout, idle/absolute expiry and
  session revocation behave as in the local evidence. Test cooldown only in an
  approved controlled window, avoiding a real-user lockout.
- Ensure Cloudflare/proxy caching never stores authenticated pages, JSON,
  originals or reports, or strips/overrides `Cache-Control: no-store`/Set-Cookie.
  Check that proxy request-size/time limits align with chosen app bounds; do not
  infer the app's 250 MiB default is supported by the actual Cloudflare plan.
- Confirm unauthenticated APIs return 401, protected browser pages redirect to
  login, unclaimed historical downloads remain unavailable, and `/health` reveals
  only minimal readiness. Historical originals remain restricted downloads.
- Restart the approved service against the same volume; reconcile installations,
  version/file hashes, metadata and provenance, and confirm queue recovery.
  Preserve rollback artifacts and the reviewed ownership record outside HTTP/Git.

## Nine private cases remain unexecuted

Only test source definitions were read. No private directories, source files,
archives or customer databases were opened or loaded into the preview.

| Definition | Cases | What it would establish / remaining limitation |
|---|---:|---|
| `test_real_package.py::test_reference_openshift_package_end_to_end` | 1 | A local real Viya/OpenShift archive exercises extraction, LDAP/report rows and secret omission. Synthetic Viya acceptance does not certify that archive. |
| `test_sas94_pipeline.py::test_bic_originals_and_independent_inventory_counts` | 1 | Private SAS 9.4 input inventory totals, source preservation and evidence comparisons. Real-case inventory parity remains untested. |
| `test_sas94_shell_files.py::test_bic_xml_registry_and_plan_parity_without_using_reference_word` | 1 | Registry product/hotfix and plan-machine/component/deployment counts from private originals. Synthetic topology does not establish those counts. |
| `test_sas94_shell_files.py::test_all_bic_nonprogram_sources_are_recognized_without_raw_secret_export` | 1 | Recognition of the private nonprogram source set; parser/secret-export coverage for those bytes remains unverified. |
| `test_sas94_startup_observations.py::test_supplied_laboratory_sources_keep_actual_function_scope` | 3 | Parameterized `sas.servers`, `sas.servers.pre`, `sas.servers.mid` control-flow/function observations; those supplied controllers remain unvalidated. |
| `test_sas94_startup_observations.py::test_all_three_real_controllers_survive_portable_collection` | 1 | Portable collection of those three real laboratory controllers with retained evidence; not exercised here. |
| `test_sas94_service_configuration.py::test_original_lab_templates_are_reference_only_and_preserve_selected_calls` | 1 | Private laboratory template calls remain observations, not confirmed running services; specific template coverage remains untested. |

The first four cases carry `private_fixture`; the last five invocations were
explicitly excluded despite lacking that marker. They are **unexecuted**, not
passing or PowerShell skips. Authorizing a local synthetic preview does not
authorize running them. Their outstanding risk concerns real-input/parser parity;
they do not negate the separately recorded synthetic auth, ownership and migration
tests, and those synthetic tests do not resolve the private-case gap.

The consolidated exact-node-ID ledger remains unchanged: **1,662 passed,
18 PowerShell-dependent skips, 1 retained baseline failure, 9 private cases not
executed**. The baseline failure is the operational-log inventory discrepancy in
`test_actual_shell_inventories_rotated_large_old_logs_and_extracts_logging_xml`,
documented in [known-deviations.md](../implementation/known-deviations.md).
No broad audit, comprehensive rerun or private-case execution was performed for
this acceptance note.

Evidence: [test-summary.json](../../diagnostics/implementation/test-summary.json),
[regression.xml](../../diagnostics/implementation/regression.xml),
[auth/migration contract](../implementation/auth-migration.md),
[deployment runbook](../implementation/deployment-runbook.md), and corrected-image
Compose artifacts under
`diagnostics/implementation/docker/final-corrected-20261210T123515-1fa109/`.
The 13 Compose checks include actual local login/first change, persistent sessions,
backup/restore, reviewed ownership and retained post-upgrade work. They are local
evidence and are not a production migration certificate.
