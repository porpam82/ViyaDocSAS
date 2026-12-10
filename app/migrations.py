"""Numbered SQLite upgrades and offline backup/ownership operations.

Run production upgrades only with the application and every writer stopped.
Normal production startup checks the schema; it never upgrades it implicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
from datetime import datetime, timezone


LEGACY_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS installations (
       id TEXT PRIMARY KEY, workspace TEXT NOT NULL, name TEXT NOT NULL,
       archive_name TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
       expires_at TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
       error TEXT, extracted TEXT, answers TEXT NOT NULL DEFAULT '{}',
       attachments TEXT NOT NULL DEFAULT '{}', generation INTEGER NOT NULL DEFAULT 0)""",
    'CREATE INDEX IF NOT EXISTS installation_workspace ON installations(workspace)',
    """CREATE TABLE IF NOT EXISTS versions (
       installation_id TEXT NOT NULL REFERENCES installations(id) ON DELETE CASCADE,
       number INTEGER NOT NULL, created_at TEXT NOT NULL, filename TEXT NOT NULL,
       unresolved INTEGER NOT NULL, answers TEXT NOT NULL,
       PRIMARY KEY (installation_id, number))""",
)

MIGRATIONS = (
    (1, 'authentication-and-ownership', (
        """CREATE TABLE users (
           id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
           password_hash TEXT NOT NULL, must_change_password INTEGER NOT NULL DEFAULT 1,
           session_epoch INTEGER NOT NULL DEFAULT 0,
           created_at TEXT NOT NULL, password_changed_at TEXT)""",
        """CREATE TABLE sessions (
           token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
           created_at INTEGER NOT NULL, last_seen INTEGER NOT NULL, expires_at INTEGER NOT NULL,
           session_epoch INTEGER NOT NULL)""",
        'CREATE INDEX sessions_user ON sessions(user_id)',
        """CREATE TABLE login_throttles (
           key TEXT PRIMARY KEY, failures INTEGER NOT NULL,
           window_start INTEGER NOT NULL, blocked_until INTEGER NOT NULL DEFAULT 0)""",
        """CREATE TABLE workspace_ownership (
           workspace TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
           approved_at TEXT NOT NULL, manifest_sha256 TEXT NOT NULL)""",
        'ALTER TABLE installations ADD COLUMN owner_id TEXT REFERENCES users(id)',
        'CREATE INDEX installation_owner ON installations(owner_id)',
    )),
    (2, 'platform-revisions-and-publication', (
        "ALTER TABLE installations ADD COLUMN platform TEXT NOT NULL DEFAULT 'viya4'",
        "ALTER TABLE installations ADD COLUMN customer TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE installations ADD COLUMN environment TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE installations ADD COLUMN topology TEXT NOT NULL DEFAULT ''",
        'ALTER TABLE installations ADD COLUMN revision INTEGER NOT NULL DEFAULT 0',
        "ALTER TABLE installations ADD COLUMN lifecycle TEXT NOT NULL DEFAULT 'active'",
        "ALTER TABLE installations ADD COLUMN collections TEXT NOT NULL DEFAULT '[]'",
        'ALTER TABLE installations ADD COLUMN job_token TEXT',
        'ALTER TABLE installations ADD COLUMN heartbeat TEXT',
        'ALTER TABLE installations ADD COLUMN stage TEXT',
        "ALTER TABLE installations ADD COLUMN progress TEXT NOT NULL DEFAULT '{}'",
        'ALTER TABLE installations ADD COLUMN error_code TEXT',
        'ALTER TABLE versions ADD COLUMN confidentiality_policy TEXT',
        "ALTER TABLE versions ADD COLUMN manifest TEXT NOT NULL DEFAULT '{}'",
        'ALTER TABLE versions ADD COLUMN source_revision INTEGER',
        """CREATE TABLE answer_revisions (
           installation_id TEXT NOT NULL REFERENCES installations(id) ON DELETE CASCADE,
           revision INTEGER NOT NULL, created_at TEXT NOT NULL, answers TEXT NOT NULL,
           collections TEXT NOT NULL, actor TEXT,
           PRIMARY KEY (installation_id, revision))""",
    )),
    (3, 'preserve-legacy-retention', (
        'ALTER TABLE installations ADD COLUMN retention_hold INTEGER NOT NULL DEFAULT 1',
    )),
    (4, 'minimal-operational-audit', (
        '''CREATE TABLE audit_events (
           id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, actor TEXT,
           event TEXT NOT NULL, installation_id TEXT, details TEXT NOT NULL DEFAULT '{}')''',
        'CREATE INDEX audit_events_recent ON audit_events(created_at)',
    )),
)


def _timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _digest(statements):
    return hashlib.sha256('\n'.join(statements).encode()).hexdigest()


def pending(conn):
    """Validate the journal, returning migrations not yet applied."""
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone()
    records = {row[0]: row[1] for row in conn.execute('SELECT version,checksum FROM schema_migrations')} if exists else {}
    known = {version: _digest(sql) for version, _name, sql in MIGRATIONS}
    if set(records) - set(known):
        raise RuntimeError('The database belongs to a newer application; downgrade refused.')
    for version, checksum in records.items():
        if checksum != known[version]:
            raise RuntimeError(f'Migration {version} checksum mismatch; database left unchanged.')
    if records and sorted(records) != list(range(1, max(records) + 1)):
        raise RuntimeError('The migration journal has a gap; database left unchanged.')
    return [(version, name, sql) for version, name, sql in MIGRATIONS if version not in records]


def apply(conn):
    """Apply all pending upgrades in one transaction; no existing row is rewritten."""
    conn.execute('BEGIN IMMEDIATE')
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if bool('installations' in tables) != bool('versions' in tables):
            raise RuntimeError('Incomplete legacy schema; refusing to initialize over existing data.')
        if 'installations' in tables:
            required = {'id', 'workspace', 'name', 'archive_name', 'created_at', 'updated_at',
                        'expires_at', 'state', 'error', 'extracted', 'answers', 'attachments', 'generation'}
            columns = {row[1] for row in conn.execute('PRAGMA table_info(installations)')}
            if not required <= columns:
                raise RuntimeError('Unrecognized legacy schema; no changes applied.')
        todo = pending(conn)
        for statement in LEGACY_SCHEMA:
            conn.execute(statement)
        conn.execute('''CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL)''')
        for version, name, statements in todo:
            for statement in statements:
                conn.execute(statement)
            conn.execute('INSERT INTO schema_migrations VALUES (?,?,?,?)',
                         (version, name, _digest(statements), _timestamp()))
        violations = conn.execute('PRAGMA foreign_key_check').fetchall()
        if violations:
            raise RuntimeError('Foreign-key validation failed; migrations rolled back.')
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return [version for version, _name, _sql in todo]


def _sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(part)
    return digest.hexdigest()


def validate_backup(backup):
    """Verify every payload byte and database reference before a restore/migration."""
    backup = Path(backup).resolve()
    if (backup / 'INVALID').exists():
        raise RuntimeError('This backup previously failed validation and cannot be used.')
    manifest = json.loads((backup / 'manifest.json').read_text())
    if manifest.get('format') != 'viyadocsas-backup-v1':
        raise RuntimeError('Unsupported backup manifest.')
    payload = backup / 'data'
    actual = {p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_file()}
    if actual != set(manifest['files']):
        raise RuntimeError('Backup file inventory does not match its manifest.')
    for relative, expected in manifest['files'].items():
        path = payload / relative
        if path.is_symlink() or not path.resolve().is_relative_to(payload) or _sha256(path) != expected:
            raise RuntimeError('Backup checksum/path validation failed.')
    # Read-only validation must not create WAL/SHM files in the backup itself.
    conn = sqlite3.connect(f'file:{payload / "reports.sqlite3"}?mode=ro&immutable=1', uri=True)
    try:
        if conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or conn.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Backup database integrity validation failed.')
        totals = dict(conn.execute('SELECT "installations",count(*) FROM installations UNION ALL SELECT "versions",count(*) FROM versions'))
        if totals != manifest['counts']:
            raise RuntimeError('Backup row counts do not match the inventory.')
        for ident, filename in conn.execute('SELECT installation_id,filename FROM versions'):
            target = payload / ident / 'reports' / filename
            if not target.resolve().is_relative_to(payload) or not target.is_file():
                raise RuntimeError('A published version has no matching backup file.')
        columns = {r[1] for r in conn.execute('PRAGMA table_info(installations)')}
        query = 'SELECT id,state,attachments' + (',collections' if 'collections' in columns else '') + ' FROM installations'
        for row in conn.execute(query):
            ident, state, attachments = row[:3]
            references = [value['stored'] for value in json.loads(attachments or '{}').values() if isinstance(value, dict) and value.get('stored')]
            collections = json.loads(row[3] or '[]') if len(row) > 3 else []
            references += [value['stored'] for value in collections if value.get('stored')]
            if not collections and state not in {'receiving', 'error'}:
                references.append('archive.tgz')
            for relative in references:
                path = payload / ident / 'input' / relative
                if not path.resolve().is_relative_to(payload) or not path.is_file():
                    raise RuntimeError('An uploaded collection or attachment has no matching backup file.')
    finally:
        conn.close()
    return manifest


def backup_data(data_dir, backup_dir):
    """Snapshot a QUIESCED /data, using SQLite's backup API (never copy live WAL)."""
    source, destination = Path(data_dir).resolve(), Path(backup_dir).resolve()
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ValueError('Backup must use separate storage outside the live data directory.')
    if not (source / 'reports.sqlite3').is_file():
        raise RuntimeError('Existing database not found; refusing to create a replacement.')
    destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    payload = destination / 'data'
    payload.mkdir(mode=0o700)
    excluded = {'reports.sqlite3', 'reports.sqlite3-wal', 'reports.sqlite3-shm', '.worker.lock', '.migration.lock'}
    original = None
    try:
        original = sqlite3.connect(source / 'reports.sqlite3')
        data_version = original.execute('PRAGMA data_version').fetchone()[0]
        with sqlite3.connect(payload / 'reports.sqlite3') as saved:
            original.backup(saved)
            counts = dict(original.execute('SELECT "installations",count(*) FROM installations UNION ALL SELECT "versions",count(*) FROM versions'))
        saved.close()
        (payload / 'reports.sqlite3').chmod(0o600)
        before_inventory = {}
        for path in sorted(source.rglob('*')):
            relative = path.relative_to(source)
            if relative.as_posix() in excluded:
                continue
            if path.is_symlink():
                raise RuntimeError('Symlink in data directory; inspect before making a backup.')
            target = payload / relative
            if path.is_dir():
                target.mkdir(exist_ok=True, mode=0o700)
            elif path.is_file():
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                before = path.stat()
                before_inventory[relative.as_posix()] = (before.st_size, before.st_mtime_ns)
                shutil.copy2(path, target)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise RuntimeError('Data changed during backup; stop all writers and retry.')
                target.chmod(0o600)
        after_inventory = {p.relative_to(source).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
                           for p in source.rglob('*') if p.is_file() and p.relative_to(source).as_posix() not in excluded}
        if before_inventory != after_inventory or original.execute('PRAGMA data_version').fetchone()[0] != data_version:
            raise RuntimeError('Data changed during backup; stop all writers and retry.')
        manifest = {'format': 'viyadocsas-backup-v1', 'created_at': _timestamp(),
                    'counts': counts, 'files': {p.relative_to(payload).as_posix(): _sha256(p)
                                             for p in sorted(payload.rglob('*')) if p.is_file()}}
        (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (destination / 'manifest.json').chmod(0o600)
        validate_backup(destination)
        return manifest
    except Exception:
        # Keep failed snapshots for diagnosis; never advertise them as validated.
        (destination / 'INVALID').write_text('Backup did not pass validation. Do not restore it.\n')
        raise
    finally:
        if original is not None:
            original.close()


def associate_workspaces(conn, manifest):
    """Apply an explicitly reviewed, complete installation inventory per workspace."""
    if manifest.get('format') != 'viyadocsas-ownership-v1' or manifest.get('approved') is not True:
        raise ValueError('An explicitly approved ownership manifest is required.')
    entries = manifest.get('workspaces')
    if not isinstance(entries, list) or not entries:
        raise ValueError('No reviewed workspace associations were supplied.')
    checksum = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    conn.execute('BEGIN IMMEDIATE')
    try:
        seen = set()
        for entry in entries:
            workspace = entry['workspace']
            if workspace in seen:
                raise ValueError('Duplicate workspace in ownership manifest.')
            seen.add(workspace)
            user = conn.execute('SELECT id FROM users WHERE username=?', (entry['username'],)).fetchone()
            if not user:
                raise ValueError('Ownership manifest refers to an unknown user.')
            rows = conn.execute('SELECT id,owner_id FROM installations WHERE workspace=?', (workspace,)).fetchall()
            if not rows or {row[0] for row in rows} != set(entry['installation_ids']):
                raise ValueError('Workspace inventory changed or is incomplete; review it again.')
            if any(row[1] not in (None, user[0]) for row in rows):
                raise ValueError('Ownership cannot replace an existing different owner.')
            previous = conn.execute('SELECT user_id FROM workspace_ownership WHERE workspace=?', (workspace,)).fetchone()
            if previous and previous[0] != user[0]:
                raise ValueError('Workspace is already associated with another user.')
            conn.execute('INSERT OR IGNORE INTO workspace_ownership VALUES (?,?,?,?)',
                         (workspace, user[0], _timestamp(), checksum))
            conn.execute('UPDATE installations SET owner_id=? WHERE workspace=? AND owner_id IS NULL', (user[0], workspace))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path(os.environ.get('DATA_DIR', '/data')))
    commands = parser.add_subparsers(dest='command', required=True)
    upgrade = commands.add_parser('migrate')
    upgrade.add_argument('--backup-dir', type=Path, required=True)
    upgrade.add_argument('--writers-stopped', action='store_true', required=True)
    check = commands.add_parser('verify-backup')
    check.add_argument('backup', type=Path)
    ownership = commands.add_parser('associate')
    ownership.add_argument('--manifest', type=Path, required=True)
    ownership.add_argument('--writers-stopped', action='store_true', required=True)
    args = parser.parse_args()
    if args.command == 'verify-backup':
        validate_backup(args.backup)
        print('Backup integrity and file references validated.')
        return
    database = args.data_dir / 'reports.sqlite3'
    if not database.is_file():
        raise SystemExit('Existing database is missing; no database was created.')
    # This prevents two upgrade operators from racing. The application worker
    # lock is checked by the deployment procedure before this offline command.
    import fcntl
    with (args.data_dir / '.migration.lock').open('a') as lock, (args.data_dir / '.worker.lock').open('a') as worker_lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(worker_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with sqlite3.connect(database, timeout=30) as conn:
            conn.execute('PRAGMA foreign_keys=ON')
            if args.command == 'migrate':
                backup_data(args.data_dir, args.backup_dir)
                applied = apply(conn)
                print('Validated backup created; applied schema versions:', ', '.join(map(str, applied)) or 'none (already current)')
            else:
                associate_workspaces(conn, json.loads(args.manifest.read_text()))
                print('Reviewed ownership associations applied; original records and files retained.')


if __name__ == '__main__':
    main()
