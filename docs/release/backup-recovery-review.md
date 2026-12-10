# Independent backup and recovery release review

2026-12-10. This workstream reviewed the implemented backup/validation APIs and
the release operator procedure. No production access, backup, restore, volume
creation, Docker execution or runtime change was performed by this reviewer.

**Assessment:** the implemented procedure is suitable for the existing SQLite
and file store when all writers are stopped and the actual mounts/permissions
are verified. Production backup and rollback readiness remain **unconfirmed**
until the real inventory, window, backup and restore records exist. The local
evidence does not satisfy that production gate by itself.

## Evidence and limits

The recorded final local rehearsal covered **196 files, four installations and
nine versions**, with matching restored hashes, SQLite integrity `ok`, no foreign
key violations and the untouched first-login state. Its restart record checked
nine Word and twelve original-collection hashes plus installation/version/answer
revision data. This reviewer inspected those records and `app/migrations.py`;
the earlier coordinator executed the rehearsal.

`backup_data` uses SQLite's backup API so committed WAL contents reach a canonical
database snapshot, then copies the accompanying file tree. Raw WAL/SHM/lock files
are excluded from that canonical payload. It rejects symlinks, overlapping paths
as seen inside the container, existing snapshot destinations and detected changes
during the copy. `validate_backup` checks the complete file inventory and SHA-256
values, SQLite integrity/foreign keys, row counts and referenced reports/uploads.
A snapshot marked `INVALID` is unusable. Failed snapshots are retained.

The `migrate` command makes and validates another full backup before the numbered
transactional schema changes. There is no standalone backup or restore CLI;
the documented Python wrappers call actual supported APIs. Reusing the same
schema or approved association is idempotent, but backup destination names must
always be fresh. The database's physical SHA changes during migration; compare
original-column/record identities and source/report file hashes instead.

Operational qualifications:

- Stop **every** old/new app, worker and cleanup writer sharing the mount. The
  old version does not honor the new worker lock. `--writers-stopped` is an
  operator assertion, not a command that stops containers.
- Different container paths `/data`, `/backup` and `/restore` do not prove the
  host paths are separate. Resolve and compare their actual host paths first.
- The normalized backup uses file mode 0600/directory mode 0700 and does not preserve all
  original UID/GID/modes. Keep the read-only inspector's permission inventory and
  verify the restored copy with the actual image user, normally 10001:10001. Do
  not blindly change ownership on production. This UID is already in the
  baseline image; it is not a demonstrated new compatibility break.
- Space must cover the source, full preflight backup, restore rehearsal, the
  additional migration backup, old image archive and any preserved failed state.
  A hash check does not prove available capacity or recoverability on another disk.
- Backups contain confidential originals and possibly authentication hashes and
  sessions. Keep them outside Git, HTTP, the app's mounts and public logs. Keep
  the parent directory private even when a maintenance UID owns its child mounts.

## Smallest next action: actual read-only inventory

Use the existing Coolify **server** terminal or authorized SSH, not the developer
machine or app-container terminal. Follow
[the two inspector commands](production-data-auth.md#remote-read-only-inventory--first-operator-step).
Return only the safe summary first; the detailed inventory stays protected.
No stop, backup or migration is needed merely to identify the real container and
mount. An unreadable live WAL snapshot must fail rather than ignore its WAL.

## Concrete commands for the approved maintenance window

These are preparation instructions, **not commands already executed**. They use
the actual `runtime.json` produced by the inspector and an already built, verified
maintenance image from the final source archive. Do not push `main` to obtain that
image before the production prerequisites. The existing remote Docker engine is
sufficient; no permanent local Docker service or new production application is
required.

The examples assume the inventoried data is accessible to 10001:10001. If it is
not, select an authorized read-capable maintenance identity and rehearse the
permission transition before using these commands. They deliberately do not
guess a volume name or automatically change existing storage permissions.
Run the command sequence in Bash with fail-on-error enabled; after any failure,
inspect the recorded state rather than continuing or rerunning blindly.

```sh
set -euo pipefail
read -r -p 'Protected inspector runtime.json path: ' VD_RUNTIME_JSON
read -r -p 'Verified new maintenance image ID: ' VD_NEW_IMAGE
read -r -p 'NEW protected host operation directory outside /data: ' VD_BACKUP_OPERATION
docker image inspect "$VD_NEW_IMAGE" >/dev/null
```

The following host-side check creates **only new protected operator directories**
outside the actual source mount. Run with the maintenance operator's authority;
it does not touch the existing volume. Python must run normally, without `-O`.

```sh
python3 - "$VD_RUNTIME_JSON" "$VD_BACKUP_OPERATION" <<'PY'
import json, os, sys
from pathlib import Path
runtime = json.loads(Path(sys.argv[1]).read_text())
source = Path(runtime['mount']['Source']).resolve(strict=True)
operation = Path(sys.argv[2]).resolve()
if operation.is_relative_to(source) or source.is_relative_to(operation):
    raise SystemExit('Operator storage overlaps existing /data; nothing created.')
operation.mkdir(mode=0o700, exist_ok=False)
for name in ('backups', 'restore'):
    child = operation / name
    child.mkdir(mode=0o700)
    os.chown(child, 10001, 10001)  # These two directories were just created.
print('Separate protected operation directories created; production untouched.')
PY
VD_CONTAINER=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["container_id"])' "$VD_RUNTIME_JSON")
VD_OLD_IMAGE=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["previous_image_id"])' "$VD_RUNTIME_JSON")
VD_MOUNT=$(python3 -c 'import json,sys;r=json.load(open(sys.argv[1]))["mount"];s=r["Name"] if r["Type"]=="volume" else r["Source"];assert "," not in s;print("type="+r["Type"]+",src="+s+",dst=/data")' "$VD_RUNTIME_JSON")
```

Before stopping anything, record the **actual prior production commit** from
Coolify deployment metadata; remote GitHub HEAD alone does not establish it.
Retain the old image and full container metadata privately, along with copies
of the actual confirmed Compose and Coolify environment configuration. This
metadata capture can contain secrets: do not display or attach its output.

```sh
umask 077
docker inspect "$VD_CONTAINER" > "$VD_BACKUP_OPERATION/previous-container-private.json"
docker image save --output "$VD_BACKUP_OPERATION/previous-image.tar" "$VD_OLD_IMAGE"
sha256sum "$VD_BACKUP_OPERATION/previous-image.tar" > "$VD_BACKUP_OPERATION/previous-image.sha256"
```

Disable automatic deployment during the approved window and restrict/stop the
existing application using its operator controls. Confirm all container and
host-process writers sharing the inspected mount are stopped. Do not stop an
unrelated container or assume stopping only one instance is sufficient.

Take the complete quiesced preflight backup:

```sh
docker run --rm -i --pull never --network none --read-only \
  --mount "$VD_MOUNT" \
  --mount "type=bind,src=$VD_BACKUP_OPERATION/backups,dst=/backup" \
  "$VD_NEW_IMAGE" python - <<'PY'
import fcntl
from pathlib import Path
from app.migrations import backup_data, validate_backup
root = Path('/data')
if not (root / 'reports.sqlite3').is_file():
    raise SystemExit('Existing database missing; inspect mount, do not initialize.')
with (root / '.migration.lock').open('a') as migration, (root / '.worker.lock').open('a') as worker:
    for handle in (migration, worker):
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    manifest = backup_data(root, Path('/backup/preflight'))
    validate_backup(Path('/backup/preflight'))
print('Complete quiesced backup verified:', manifest['counts'], 'files:', len(manifest['files']))
PY
```

Restore into the **new empty test directory**, with backup read-only and no
production mount attached to this command:

```sh
docker run --rm -i --pull never --network none --read-only \
  --mount "type=bind,src=$VD_BACKUP_OPERATION/backups,dst=/backup,readonly" \
  --mount "type=bind,src=$VD_BACKUP_OPERATION/restore,dst=/restore" \
  "$VD_NEW_IMAGE" python - <<'PY'
import hashlib, shutil
from pathlib import Path
from app.migrations import validate_backup
backup, destination = Path('/backup/preflight'), Path('/restore')
manifest = validate_backup(backup)
if any(destination.iterdir()):
    raise SystemExit('Restore target is not empty; nothing overwritten.')
shutil.copytree(backup / 'data', destination, dirs_exist_ok=True, copy_function=shutil.copy2)
actual = {p.relative_to(destination).as_posix(): p for p in destination.rglob('*') if p.is_file()}
if set(actual) != set(manifest['files']):
    raise SystemExit('Restored file inventory mismatch.')
for relative, path in actual.items():
    if path.is_symlink(): raise SystemExit('Unexpected restored symlink.')
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != manifest['files'][relative]:
            raise SystemExit('Restored byte checksum mismatch.')
validate_backup(backup)
print('Restored database and complete file tree match the validated backup.')
PY
```

Rehearse the documented migration and approved ownership association on that
copy before the real migration. Keep it offline. Bootstrap must use a verified
protected Coolify-managed runtime secret source; no password is supplied in
these commands. Use a new backup destination for the rehearsal and real migration.
Do not continue on any error. The auth/storage guide defines the first-start
worker conditions and the user's mapping/window approval boundary.

## Rollback sequence and acceptance

1. Keep traffic restricted; stop every writer. Preserve logs and a new complete
   backup of the failed/post-upgrade state, including any accepted later work.
   If its normal validator fails, retain the stopped state for diagnosis and
   do not overwrite it or call it validated.
2. Revalidate the selected pre-upgrade backup with the new maintenance image's
   `python -m app.migrations verify-backup` command and its backup mount read-only.
3. Use the existing [non-destructive displacement and restore snippets](../acceptance/auth-migration-coolify.md#5-rollback-preserve-newer-work-then-restore-db-and-files-as-one-generation):
   move the stopped current tree into a fresh protected location, then restore
   SQLite **and matching files** into the original persistent volume. Never
   overlay an old DB on newer uploads/reports. Keep both generations available
   until later work is reconciled. Stop and inspect any interrupted copy/move.
4. Restore the recorded previous image/configuration, using the protected image
   archive if necessary; verify its archive hash before loading. Apply only the
   permission restoration established by the recorded inventory and rehearsal.
5. Check SQLite integrity/FKs, original installation/workspace IDs, versions,
   answers/notes/metadata and file hashes. Check availability privately first.
   The old release may lack authentication: **do not reopen confidential URLs**
   merely because the old health endpoint returns 200. Retain maintenance until
   access protection and any post-backup work reconciliation are approved.

No volume removal, `down -v`, database reset, new application, synthetic production
data or automatic ownership claim is part of this procedure. Rollback is feasible
in design and was rehearsed locally; actual production recovery is unverified
until its inventory, protected backup, restored-copy checks and image/configuration
records are available.

The five shell blocks and three embedded Python snippets above passed syntax
checks during this review. Those checks do not execute Docker, create a backup
or establish production restoration success. Recorded result:
`diagnostics/release/backup-review-snippets.json`.
