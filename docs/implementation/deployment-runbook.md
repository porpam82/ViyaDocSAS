# Local release validation and deployment runbook

## Large evidence persistence compatibility — 11 December 2026

The corrected reader accepts historical plain JSON unchanged. New private JSON
artifacts larger than 4 MiB may use `.json.gz`; the publication manifest hashes
their exact stored bytes and the authenticated download transparently serves JSON
with HTTP gzip encoding. Large SQLite `extracted` values use a versioned gzip JSON
envelope with logical-size and SHA-256 checks. This changes storage, not technical
facts, answers, report history or document validation.

Compatibility is **new reader → old plain state**. Older application releases do
not understand the compressed SQLite envelope or compressed provenance artifacts.
Before a future authorized deployment, retain a complete pre-upgrade database and
matching artifact backup. Rolling back to an older binary requires restoring that
matching backup, or a separately implemented and verified reverse migration; simply
switching the container image back is not sufficient. No reverse migration or
production deployment is performed by this correction task.

This release preserves the existing SQLite database, uploaded collections,
answers and metadata, historical reports, evidence and the persistent volume
mounted at `/data`. The authorized work is local implementation and synthetic
validation. Production changes, production migration, push, merge and deployment
require the user's separate approval. A push to `main` can trigger Coolify.

The numbered migration, account recovery and reviewed ownership contracts are in
[auth-migration.md](auth-migration.md). This document describes the operational
sequence and what the local Compose checks do and do not establish.

## Configuration to review before deployment

| Setting | Required production value or check |
|---|---|
| `DATA_VOLUME_NAME` | Exact **existing** Docker/Coolify volume name. Inspect the current container's `/data` mount and record its identity; do not infer it from a Compose project name. |
| `DATA_DIR` | `/data`, supplied by Compose. |
| `REQUIRE_EXISTING_DATA` | `true`, supplied by Compose. Missing database or pending schema must stop startup. |
| `AUTH_BOOTSTRAP_USERNAME` | `sas`, supplied through the protected deployment configuration. |
| `AUTH_BOOTSTRAP_PASSWORD` | Approved temporary secret, supplied through Coolify secret environment configuration, never source, Git, a command argument or build argument. Remove after account bootstrap. |
| `COOKIE_SECURE` | `true`; the public application uses HTTPS. |
| `FORWARDED_ALLOW_IPS` | Actual trusted proxy peer addresses/networks. The default only trusts loopback and usually needs adjustment for a separate Coolify proxy container. Do not use `*` on a network reachable by untrusted peers. |
| `MAX_UPLOAD_MB` / `MAX_EXPANDED_MB` | Defaults `250` / `2048`; request and extraction bounds. |
| `MAX_QUEUED_JOBS` / `JOB_TIMEOUT_SECONDS` | Defaults `20` / `1800`; queue capacity and processing time bound. |
| `MAX_STORAGE_MB` / `MIN_FREE_SPACE_MB` | Defaults `20480` / `256`; total admission bound and minimum free-space reserve. |
| `MAX_JOB_DISK_MB` / `JOB_MEMORY_MB` | Defaults `512` / `2048`; per-job attempt storage and child-process address-space bounds. These are application limits, not provisioned capacity or a whole-container memory limit. |
| Persistent volume permissions | Runtime UID/GID `10001:10001` must be able to read/write the existing database and required working directories. Inspect and rehearse on a copy; resolve any production permission changes explicitly during approved maintenance after backup. |
| Backup storage | Protected storage outside `/data`, with room for the complete database and matching files. It must not be reachable through application downloads. |
| Public routing | Proxy terminates HTTPS and forwards to internal port 8000. Compose exposes the internal port without publishing a host port. |

The Compose file directly maps the bootstrap, cookie, proxy, upload, queue,
timeout, storage and job-memory variables it lists. Other optional application variables
documented in `auth-migration.md` use application defaults unless explicitly
added to the service environment; merely setting an unused interpolation
variable does not pass it into a container. Never publish the fully expanded
Compose configuration or full container environment: both can reveal secrets.

Use one Uvicorn worker as configured. Graceful shutdown is 30 seconds. Do not run
old and new images concurrently against `/data`; SQLite schema compatibility,
in-flight processing and retention require an explicit maintenance boundary.
Numbered migration 4 adds the minimal operational audit table. Audit events record
approved action types and bounded, whitelisted operational fields; they must not
contain passwords, session tokens, answer contents or original collection bytes.
Migration and ownership assignment retain the existing legacy retention holds.

## Release record and local checks

After source changes are complete, record the branch, reviewed source revision
or source manifest, image ID, dependency lock and test results. An earlier image
check cannot certify later source edits. Local checks use synthetic data only.

`scripts/validate_local_release.py` deliberately addresses only the isolated
test socket at
`/home/porpam/.local/share/viyadocsas-test-tools/docker.sock`. It verifies the
engine's separate `engine-data` root and `vfs` driver, refuses the default Docker
context, and creates unique `viyadocsas-release-test-*` volumes. The local engine
and Compose binaries must already have been provisioned for this environment.
It is not a general production migration script.

Run from the reviewed repository after source freeze:

```sh
python3 scripts/validate_local_release.py --build --label final
```

The real Compose build and runtime test covers:

- Rejection of a missing external volume and of an existing empty volume, with
  no replacement database created; separate explicit fresh-storage bootstrap.
- Legacy schema startup refusal, validated complete backup, transactional
  numbered migration, and exact preservation of legacy answer JSON, notes,
  metadata, versions, originals, imported Excel bytes and provenance bytes.
- No automatic claim of legacy workspaces; rejection of an unapproved manifest
  and application of a complete approved synthetic ownership manifest.
- Actual HTTP login, mandatory initial password change, authenticated historic
  report download, Compose restart, persistent sessions and unchanged mounts.
- An accepted synthetic post-upgrade answer edit and additional report version,
  followed by a separate backup of that state. Restore of the pre-upgrade backup
  into a different synthetic volume must match the original inventory and file
  hashes, while the post-upgrade state remains intact. The immutable original
  backup is independently reverified after restore.

Results and redacted command logs are under `diagnostics/implementation/docker/`.
Each final run records the image ID, schema versions, actual resource-limit
environment, runtime source hashes, validator hash and an artifact checksum
manifest. A build run fails if runtime source files change before validation
finishes. Environment assertions establish configuration delivery; separate
job-limit tests establish enforcement behavior.
Temporary credentials use a mode-0600 file outside Git, are redacted from logged
output and are removed when the script finishes. Synthetic volumes remain for
investigation; the script stops its own Compose service without removing them.
Only synthetic fixture metadata belongs in these diagnostic artifacts.

The test uses host networking with Uvicorn bound to `127.0.0.1:18777`, and permits
non-Secure cookies for that isolated HTTP test. These are local test overrides,
not deployment settings. The test does **not** verify Coolify, Cloudflare, the
actual production volume, live TLS, trusted-proxy peer addresses or production
collection contents. It restores synthetic preservation blobs, not a real
customer database. Diagram/document-generation and browser accessibility tests
are separate release evidence.

### Executed local validation: 2026-12-10

The final corrected source-frozen Compose build and smoke passed all 13 positive checks in
175.2 seconds, completing at `2026-12-10T12:38:10Z`. It applied schema versions
1–4 and verified all resource settings in the table above reached the running
container. The test service was stopped afterward, synthetic volumes were
retained, and the temporary secret directory was removed.

- Image ID: `sha256:5e8cabca2a1cb46a9d6fc3e66035bbff14429d82f286145c4c5f4fa5617c4335`.
- Source-manifest SHA-256: `2f4273fb1eac82812b96caf2d0cba9a4e8f80cde2d93ddd3ba2dc4b92fa7719d`.
- Local evidence: `diagnostics/implementation/docker/final-corrected-20261210T123515-1fa109/`;
  `result.json`, `source-manifest.json`, `artifact-manifest.json` and redacted
  `commands.log`. All 159 runtime source file hashes and seven artifact hashes
  were rechecked after completion.

This evidence includes the independently reviewed SAS 9.4 Software Order
provisional-value correction. Exactly `app/platforms/sas94/report.py` and
`app/platforms/sas94/software_order.py` changed relative to the earlier frozen
image. The earlier `final-20261210T120710-c877b7/` and initial-image artifacts
remain preserved as historical checks of their respective source manifests;
the corrected run above is the current release evidence. Later runtime edits
require a new build/validation;
documentation-only changes do not alter the verified image. A separate
specialist reviewed the script and runbook read-only and found no material
safety/provenance issue within that scope. This is not production acceptance.

A separate direct-engine check then generated **four new Word reports inside
that exact corrected image**: Viya 4 and SAS 9.4 Single Machine (one host),
Multi-Tier (three hosts), and Grid (five hosts). The container ran as UID 10001,
without networking, with a read-only root filesystem; no application source was
mounted from the host. It used existing synthetic fixture builders and the
image's installed templates and `extract_installation`/`render_installation`
engines. All four reports passed confidentiality checks with no embedded
originals, retained the manual answer, preserved collection hashes, and had
decodable PNG media. All three SAS 9.4 reports additionally passed final
source-backed machine identity and architecture checks with exact host counts.

The clean run completed at `2026-12-10T12:42:14Z` in 38.122 seconds. Evidence and
all specimens are under
`diagnostics/implementation/docker/container-workflows/20261210T124134Z/`, with
`result.json`, `container.log`, `artifact-manifest.json` and
`specimens/<case>/report.docx`. All 95 artifact hashes and the unchanged 159
runtime source hashes were checked. Python 3.12.16, Pillow 12.2.0, its bundled
FreeType font and `mawk` were available in the image; LibreOffice and Node were
absent. Word and diagram generation therefore worked without those host tools.
PDF pagination and visual rendering in Microsoft Word remain separate checks.
The minimal synthetic fixtures intentionally have unresolved questionnaire
fields; successful generation does not claim their documentation is complete.

The first direct-engine run also generated all four reports but its diagnostic
host wrapper failed while attempting an unnecessary `chown` unsupported by the
workspace mount. Its specimens and error record remain in
`container-workflows/20261210T124035Z/`. Only that diagnostic wrapper was changed
to verify readability; no runtime source or image changed before the clean run.

## Approved production migration sequence

Execute only after production deployment and the exact ownership inventory are
approved. Retain a protected release record; do not commit customer IDs, secret
values or private volume inventories.

1. Identify the actual current `/data` mount, old image digest and configuration.
   Record database integrity, installation/version inventory and relevant file
   hashes. Rehearse the entire upgrade and restore on an isolated copy before
   relying on the maintenance window. Pin `DATA_VOLUME_NAME` to the existing
   volume; a missing name or volume must fail rather than create a replacement.
2. Put the public route into maintenance and stop all application instances,
   background workers, uploads and retention. Confirm old writers have stopped.
   Build/pull the separately approved new image without opening the application.
3. Mount the same existing `/data` and separate protected backup storage into an
   offline one-shot new-image container. Do not start Uvicorn. With the approved
   bootstrap secret supplied through protected environment configuration, run:

   ```sh
   python -m app.migrations --data-dir /data migrate --backup-dir /backup/pre-enterprise-UNIQUE --writers-stopped
   python -m app.migrations verify-backup /backup/pre-enterprise-UNIQUE
   ```

   Replace `UNIQUE` with the recorded maintenance identifier. The destination
   must not already exist and must be outside live `/data`. Migration validates
   the backup before altering schema. `--writers-stopped` acknowledges an
   operator prerequisite; it cannot stop a legacy application itself. An
   `INVALID` backup is never an acceptable restore point.
4. Restore a copy of that validated backup into **separate isolated storage**
   and verify SQLite integrity/foreign keys, inventory, full file hashes and
   database references. Do not start a writable application on the immutable
   backup. Review and resolve permission problems on the restored copy first.
   Confirm production's original files, IDs, workspaces, JSON and historic
   versions remain preserved by the migration.
5. Bootstrap the account and apply only the reviewed complete ownership map:

   ```sh
   python -m app.auth bootstrap
   python -m app.migrations --data-dir /data associate --manifest /protected/approved-ownership.json --writers-stopped
   ```

   The manifest format is in `auth-migration.md`. Include all installations in
   each approved workspace. Unknown ownership remains restricted and preserved;
   account creation alone does not claim it. Migration puts pre-existing
   installations on retention hold, and association does not clear that hold.
6. Start the approved image privately with the original pinned volume and
   production guard. Check minimal `/health`, first login and required password
   change, old installation access, historic Word/version downloads, review and
   editing, both platform generation paths, and restart recovery. Remove the
   bootstrap secret after successful initialization. Its presence never resets
   an existing password.
7. Through the actual HTTPS endpoint, confirm Secure/HttpOnly/SameSite session
   cookies, forwarded scheme handling, CSRF/origin behavior, login/logout,
   protected APIs/downloads and inaccessible unauthenticated historic artifacts.
   Verify the origin cannot bypass intended proxy access controls. Check that
   only the configured trusted proxy can supply effective forwarded headers.
8. Reconcile the inventory: every legitimate existing installation and version
   must be accessible to its approved owner. Check original collections, notes,
   metadata and evidence provenance, without treating old reports as newly
   sanitized. Reopen traffic only after these checks and the approved migration
   criteria are met. Preserve the immutable backup and the maintenance record.

No step resets installations, recreates the database, deletes historical
originals, or makes Excel part of the primary documentation workflow.

## Rollback without losing later work

Rollback remains an explicit maintenance operation, never an automatic response
to failed startup. Keep traffic restricted and stop all writers first.

1. Preserve the complete failed/post-upgrade state in separate protected storage
   before restoring anything, including every accepted edit or version after
   the original snapshot. Validate this preservation copy. Reconcile later work
   separately; the pre-upgrade backup alone cannot include it.
2. Reverify the immutable chosen backup. Restore its matching SQLite database
   and complete file tree together, with correct permissions and without old
   WAL/SHM or lock files. Maintain the existing production volume identity and
   keep the displaced state outside the live tree. Do not merge generations or
   remove unrelated volumes. Rehearse the precise restore commands on the
   isolated copy before carrying out this production operation.
3. Select an image compatible with the restored schema and verify database
   integrity, counts, historical file hashes and references before writers
   start. If it is a pre-authentication image, leave maintenance and origin
   restrictions in place; it must not become publicly accessible.
4. If restoring an authenticated schema, revoke restored sessions and recover
   the current credential through the documented offline account-recovery
   command. Require a new personal password change. Restored credentials and
   sessions must not silently become current again.
5. Reconcile preserved post-backup work and verify legitimate installations and
   versions. Reopening traffic requires a separate explicit decision; preserving
   a snapshot is not itself a completed rollback or availability test.

Do not use `docker compose down -v`, remove the production volume, disable
`REQUIRE_EXISTING_DATA`, or point to a new empty volume to bypass an upgrade
failure. These actions cannot repair or preserve the existing installation.

Final housekeeping: all synthetic application containers were stopped. The isolated
Docker test daemon was stopped gracefully at 2026-12-10T12:46:04Z; its images,
synthetic volumes and diagnostic artifacts remain preserved. No system or
production Docker daemon was targeted. Re-running the local Docker harness
requires starting that isolated test engine again.
## Safe generation failure categories

The durable `report.failed` audit records a bounded `reason_code`. The application
shows a static explanation and preserves uploaded archives, answers and previous
report versions. Exception text, traceback locals and technical source values are
never copied into these messages or audit records.

| Code | Meaning |
| --- | --- |
| `cover_capacity` | The product catalogue exceeds the approved cover layout's capacity; review the cover catalogue or approved layout. |
| `worker_memory_limit` | A Python allocation failed; review processing capacity before retrying. |
| `worker_timeout` | Processing raised a timeout; review capacity and duration limits. |
| `worker_disk_space` | The filesystem reported insufficient space or an exhausted quota. |
| `document_validation` | The deterministic document gate blocked publication; its safe rule codes remain available. |
| `validation_or_generation` | An unclassified validation or generation exception; no raw details are disclosed. |

Resource defaults are unchanged. These child-exception categories complement the
queue supervisor's existing timeout, resource-limit and unexpected-exit checks.
A successful retry clears the visible error and preserves the earlier audit event
as history; no new persistent error-code state is introduced.
