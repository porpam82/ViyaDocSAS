# Authentication and preservation of existing data

The release uses the existing SQLite database and persistent `/data` volume.
Application startup never resets an existing account, rewrites historical reports,
claims anonymous workspaces, or replaces a missing production database.

## Runtime configuration

| Variable | Purpose |
|---|---|
| `DATA_DIR=/data` | Existing mounted persistent volume. Keep its actual Coolify volume identity. |
| `REQUIRE_EXISTING_DATA=true` | Production guard: refuse missing database and pending schema upgrades. |
| `AUTH_BOOTSTRAP_USERNAME=sas` | Initial local account; no multi-user administration UI. |
| `AUTH_BOOTSTRAP_PASSWORD` | Secret Coolify environment variable, needed only when no user exists. Never commit its value. |
| `COOKIE_SECURE=true` | HTTPS-only session and pre-login CSRF cookies. |
| `AUTH_SESSION_IDLE_SECONDS=1800` | Idle session expiry. |
| `AUTH_SESSION_ABSOLUTE_SECONDS=28800` | Maximum session lifetime. |
| `AUTH_LOGIN_MAX_ATTEMPTS=5` | Failures before bounded account/client cooldown. |
| `AUTH_LOGIN_WINDOW_SECONDS=900` | Login-attempt window. |
| `AUTH_LOGIN_BLOCK_SECONDS=900` | Cooldown; no permanent account lock. |
| `AUTH_PASSWORD_MIN_LENGTH=12` | Minimum new personal password length. Bootstrap temporary password has a minimum of eight. |
| `MAX_UPLOAD_FILES=64` | Files per request, not a maximum number of servers in an installation. |
| `MAX_FORM_FIELDS=10000` | Form parsing bound; existing request-byte limits still apply. |

Passwords use Argon2id. Sessions use random opaque tokens, stored only as hashes in
SQLite, with HttpOnly/Secure/SameSite=Lax cookies and CSRF/origin checks. Password
change revokes every session. Initial login cannot access confidential routes
until the temporary password has been changed. Remove the bootstrap password
from Coolify after initialization; retaining or changing it never resets a user.

Application pages, APIs, status and confidential downloads require a session.
Only `/login`, static assets and minimal `/health` are exempt. Uploaded HTML is a
download, never an inline page on the application's origin. Trusted forwarded
headers must come only from the configured Coolify reverse-proxy network;
application authentication does not justify trusting arbitrary peers.

## Existing-schema upgrades

Schema migration 1 adds users, hashed sessions, throttles and explicit workspace
ownership. Migration 2 adds platform, revision, job/publication metadata and answer
revision snapshots. Migration SQL has a checksum and numbered journal. All pending
steps run in one transaction, are idempotent, and refuse modified journals or a
database from a newer release. Existing IDs, workspace values, answer JSON,
unknown metadata, versions and filenames remain unchanged. Existing web records
come from the Viya-only legacy schema and receive `platform=viya4`; no legacy data
is reprocessed during this classification.

Migration 3 places all pre-existing installations on a retention hold. Reviewed
ownership association does not clear that hold. Unassigned records and held
legacy records remain excluded from automatic retention; the original files and
history remain preserved until a separate retention decision is approved. New
installations follow the existing retention policy. No public endpoint clears
the migration hold.

Migration4 adds a minimal operational audit table without rewriting existing
records. Event details are whitelisted operational fields, never credentials,
answer bodies or original collection content.

Fresh development/test storage can initialize automatically with
`REQUIRE_EXISTING_DATA=false`. Never use that setting to resolve a missing
production volume. A production startup with pending migration exits before
authentication bootstrap, worker startup or retention processing.

### Production runbook (requires separately authorized deployment)

1. Identify and record the **actual existing Coolify volume**, database location,
   current image digest/config and installation/version inventory. Pin the volume
   mapping: renaming the Compose project can otherwise create a different volume.
2. Stop the old application, workers, uploads and retention; put the proxy in
   maintenance. Do not let a rolling deployment run both schemas concurrently.
3. Provide protected backup storage outside `/data` using existing infrastructure.
   It must have enough space for the complete volume and remain inaccessible to
   HTTP downloads. Do not store its secret configuration in Git.
4. Run the new image as an offline one-shot process with the same existing volume,
   without starting Uvicorn. Supply paths appropriate to those mounted volumes:

   ```sh
   python -m app.migrations --data-dir /data migrate --backup-dir /backup/pre-enterprise-unique --writers-stopped
   ```

   This command takes migration and worker locks, snapshots SQLite using its
   backup API and copies the matching file tree, checks hashes and database/file
   references, and only then applies numbered upgrades. It refuses an existing
   backup destination, a destination inside live data, missing source database,
   changing data, unexpected symlinks and invalid backup contents. Old application
   versions did not take a worker lock, so the operational stop in step 2 remains
   mandatory. An `INVALID` snapshot is never suitable for restore.
5. Verify the backup independently, and rehearse restoring a **copy** into isolated
   storage (never run a writable application against the immutable backup):

   ```sh
   python -m app.migrations verify-backup /backup/pre-enterprise-unique
   ```

   Confirm SQLite integrity/foreign keys, installation and version counts,
   historical document bytes, originals, attachments, notes/metadata and access.
   Migration tests exercise this process on synthetic data; they do not certify
   a particular production volume. A real restore rehearsal is required before
   opening production, ideally rehearsed before the maintenance window too.
6. Bootstrap the initial account offline using the protected environment already
   supplied to the one-shot container:

   ```sh
   python -m app.auth bootstrap
   ```

7. Prepare and review the ownership inventory. Apply only a concrete approved
   manifest, then confirm every legitimate existing installation is associated.
   Do not infer ownership from the presence of only one user.
8. Start the new application with `REQUIRE_EXISTING_DATA=true`; complete first
   password change, verify authorized access to old installations/reports, then
   reopen traffic. Unknown ownership is preserved and restricted pending review,
   never silently discarded. Do not declare migration complete until all
   legitimate existing records are accessible.

The backup includes uploaded collections and attachments, historical Word files,
per-version provenance and SQLite. WAL/SHM and process-lock files are operational
artifacts and are excluded. The SQLite backup contains their committed data.
Neither the migration nor the backup operation deletes original artifacts.

## Reviewed workspace association

Create the following manifest outside Git. The values below are placeholders, not
real workspace identifiers. Include **all installation IDs for each reviewed
workspace**, even if several belong to the same account:

```json
{
  "format": "viyadocsas-ownership-v1",
  "approved": true,
  "workspaces": [
    {
      "workspace": "REVIEWED_WORKSPACE_HASH",
      "username": "sas",
      "installation_ids": ["REVIEWED_INSTALLATION_ID"]
    }
  ]
}
```

```sh
python -m app.migrations --data-dir /data associate --manifest /protected/approved-ownership.json --writers-stopped
```

Association is transactional and records the manifest hash. It refuses incomplete
or changed inventories, unknown users, duplicate workspace entries and attempts to
take over a workspace or installation already assigned to a different user.
Reapplying the same association is safe. It changes only owner references; legacy
workspace values, files and answers remain intact.

## Rollback

Rollback is an operator action during maintenance, not a silent startup fallback.

1. Stop the new application and all writers. Keep the origin restricted.
2. Preserve the failed/new state separately, including any accepted work since
   the backup. Never overwrite that work without reconciliation. Before traffic
   has reopened, the pre-upgrade snapshot defines the clean rollback point;
   after reopening, restoring it alone would lose later changes.
3. Verify the immutable backup again. Restore its matching SQLite and complete
   file tree into the **same existing persistent volume**, with the application
   stopped. Remove no unrelated volume and never combine a backed-up DB with a
   newer file tree. Exclude old WAL/SHM, restore ownership/permissions, and keep
   the failed state outside the live tree for investigation.
4. Use the application image compatible with that restored schema. Check SQLite
   integrity, counts, historical bytes and references before restarting workers.
5. A restored authenticated schema may contain old sessions/password hashes:
   revoke restored sessions and establish the current credential through the
   local recovery command below before opening access. A pre-authentication
   image has **no login**: do not reopen it publicly; retain maintenance/restricted
   origin until authentication protection is restored.
6. Reconcile post-backup changes where applicable, verify every legitimate
   installation/version is accessible, then separately authorize reopening.

## Local account recovery

Recovery requires authorized operator access to the running host/container and
the existing database. Set `AUTH_RECOVERY_PASSWORD` through a protected environment
variable, never a command-line password argument or shell history. Then run:

```sh
python -m app.auth reset-password --username sas
```

This does not recreate the user or database. It replaces the hash, revokes all
sessions, clears login cooldowns and requires a personal password change on next
login. Remove the recovery variable afterward. There is no unauthenticated web
password-reset endpoint.

## Internal integration contracts

- Middleware exposes `request.state.user`, `csrf`, `session_token`, and a stable
  user-backed `workspace` compatibility key. Only `owner_id` authorizes access.
- `db.get_for_user(id,user_id)` and `list_for_user(user_id,...)` exclude foreign and
  deleting installations. Existing `get/listing/create` APIs remain for backend
  compatibility; public routes must use authenticated variants.
- `db.update_revision(id,expected_revision,owner_id=...,actor=...,**values)` performs
  a conditional active-record update and immutable answer-revision insert in one
  transaction. A stale edit returns `False`; it never writes the supplied values.
- Published version records include `manifest`, `confidentiality_policy` and
  `source_revision`. Legacy values are retained, not retroactively certified or
  regenerated. Both the new document policy and restricted access must distinguish
  potentially sensitive historical artifacts from sanitized new reports.
