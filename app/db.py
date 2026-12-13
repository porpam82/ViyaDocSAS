import calendar
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import DATA_DIR
from . import config, migrations


JSON_COLUMNS = {'extracted', 'answers', 'attachments', 'collections', 'progress'}
MUTABLE_COLUMNS = {'name', 'state', 'error', 'extracted', 'answers', 'attachments', 'generation',
                   'updated_at', 'expires_at', 'platform', 'customer', 'environment', 'topology',
                   'collections', 'lifecycle', 'job_token', 'heartbeat', 'stage', 'progress', 'error_code'}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def expiry(start=None):
    dt = datetime.fromisoformat(start or now())
    month = dt.month - 1 + 6
    year, month = dt.year + month // 12, month % 12 + 1
    return dt.replace(year=year, month=month, day=min(dt.day, calendar.monthrange(year, month)[1])).isoformat(timespec='seconds')


@contextmanager
def connect():
    if config.REQUIRE_EXISTING_DATA and not (DATA_DIR / 'reports.sqlite3').is_file():
        raise RuntimeError('Existing /data/reports.sqlite3 is missing; refusing to create a replacement database.')
    DATA_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    conn = sqlite3.connect(DATA_DIR / 'reports.sqlite3', timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init():
    existing = (DATA_DIR / 'reports.sqlite3').is_file()
    if config.REQUIRE_EXISTING_DATA and not existing:
        raise RuntimeError('Existing /data/reports.sqlite3 is missing; verify the original persistent volume.')
    DATA_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    DATA_DIR.chmod(0o700)
    with connect() as conn:
        if config.REQUIRE_EXISTING_DATA and migrations.pending(conn):
            raise RuntimeError('Database upgrade required: stop writers and run app.migrations migrate with a validated backup before starting.')
        conn.execute('PRAGMA journal_mode=WAL')
        migrations.apply(conn)
    (DATA_DIR / 'reports.sqlite3').chmod(0o600)


def create(workspace, name, archive_name, answers=None, *, owner_id=None, platform='viya4',
           collections=None, customer='', environment='', topology=''):
    if platform not in {'viya4', 'sas94'}:
        raise ValueError('Unsupported platform.')
    ident = secrets.token_urlsafe(24)
    timestamp = now()
    with connect() as conn:
        conn.execute('''INSERT INTO installations
            (id,workspace,name,archive_name,created_at,updated_at,expires_at,answers,state,
             owner_id,platform,collections,customer,environment,topology,retention_hold)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (ident,workspace,name,archive_name,timestamp,timestamp,expiry(timestamp),json.dumps(answers or {}),
             'receiving',owner_id,platform,json.dumps(collections or []),customer,environment,topology,0))
    return ident


def get(ident, workspace=None, *, include_extracted=True):
    with connect() as conn:
        columns = '*' if include_extracted else ','.join(
            'NULL AS extracted' if row[1] == 'extracted' else '"' + row[1].replace('"', '""') + '"'
            for row in conn.execute('PRAGMA table_info(installations)'))
        row = conn.execute('SELECT ' + columns + ' FROM installations WHERE id=?' + (' AND workspace=?' if workspace is not None else ''),
                           (ident, workspace) if workspace is not None else (ident,)).fetchone()
        if not row:
            return None
        result = dict(row)
        from .json_storage import decode_database_json
        for key in JSON_COLUMNS:
            decoder = decode_database_json if key == 'extracted' else json.loads
            result[key] = decoder(result[key]) if result[key] else (None if key == 'extracted' else [] if key == 'collections' else {})
        result['versions'] = [dict(v) for v in conn.execute('SELECT * FROM versions WHERE installation_id=? ORDER BY number DESC', (ident,))]
        for version in result['versions']:
            version['manifest'] = json.loads(version['manifest'] or '{}')
        return result


def listing(workspace):
    with connect() as conn:
        return [dict(r) for r in conn.execute('SELECT id, name, created_at, updated_at, expires_at, state, generation FROM installations WHERE workspace=? ORDER BY updated_at DESC', (workspace,))]


def update(ident, **values):
    if not set(values) <= MUTABLE_COLUMNS:
        raise ValueError('Unsupported installation update.')
    if not values:
        return
    from .json_storage import encode_database_json
    with connect() as conn:
        conn.execute('UPDATE installations SET ' + ','.join(k + '=?' for k in values) + ' WHERE id=?',
                     [encode_database_json(v) if k == 'extracted' else json.dumps(v, ensure_ascii=False)
                      if k in JSON_COLUMNS else v for k,v in values.items()] + [ident])


def get_for_user(ident, user_id, *, include_extracted=True):
    with connect() as conn:
        row = conn.execute("SELECT id FROM installations WHERE id=? AND owner_id=? AND lifecycle='active'", (ident, user_id)).fetchone()
    return get(ident, include_extracted=include_extracted) if row else None


def list_for_user(user_id, *, limit=100, offset=0, search='', platform=None):
    clauses, arguments = ["owner_id=?", "lifecycle='active'"], [user_id]
    if platform:
        clauses.append('platform=?')
        arguments.append(platform)
    if search:
        clauses.append("(name LIKE ? ESCAPE '\\' OR customer LIKE ? ESCAPE '\\' OR environment LIKE ? ESCAPE '\\')")
        escaped = search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        arguments.extend(['%' + escaped + '%'] * 3)
    with connect() as conn:
        return [dict(row) for row in conn.execute('''SELECT id,name,created_at,updated_at,expires_at,state,
            generation,platform,customer,environment,topology,revision,stage FROM installations WHERE ''' +
            ' AND '.join(clauses) + ' ORDER BY updated_at DESC LIMIT ? OFFSET ?',
            arguments + [min(max(int(limit), 1), 500), max(int(offset), 0)])]


def update_revision(ident, expected_revision, *, owner_id=None, actor=None, **values):
    """CAS edit: a stale browser can never silently replace a newer answer set."""
    if not set(values) <= MUTABLE_COLUMNS:
        raise ValueError('Unsupported installation update.')
    values.setdefault('updated_at', now())
    clauses, arguments = ["id=?", "revision=?", "lifecycle='active'"], [ident, expected_revision]
    if owner_id is not None:
        clauses.append('owner_id=?')
        arguments.append(owner_id)
    from .json_storage import encode_database_json
    with connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        result = conn.execute('UPDATE installations SET revision=revision+1,' +
                              ','.join(key + '=?' for key in values) + ' WHERE ' + ' AND '.join(clauses),
                              [encode_database_json(value) if key == 'extracted' else
                               json.dumps(value, ensure_ascii=False) if key in JSON_COLUMNS else value
                               for key, value in values.items()] + arguments)
        if not result.rowcount:
            return False
        conn.execute('''INSERT INTO answer_revisions (installation_id,revision,created_at,answers,collections,actor)
            SELECT id,revision,?,answers,collections,? FROM installations WHERE id=?''', (now(), actor or owner_id, ident))
        return True


def ownership_pending():
    with connect() as conn:
        return conn.execute('SELECT count(*) FROM installations WHERE owner_id IS NULL').fetchone()[0]


def audit(event, *, actor=None, installation_id=None, details=None, conn=None):
    """Minimal event trail: never include answers, filenames, tokens or credentials."""
    allowed = {'session.login','session.logout','password.changed','account.recovered',
        'installation.created','installation.saved','report.queued','report.published','report.failed','retention.claimed'}
    if event not in allowed:
        raise ValueError('Unsupported audit event.')
    safe_keys = {'revision','version','platform','stage','source_count','policy','reason_code'}
    if event == 'report.failed':
        safe_keys.update({'substage', 'elapsed_ms', 'stage_elapsed_ms', 'substage_elapsed_ms',
                          'exception_class', 'exception_detail', 'traceback', 'worker_exit_status'})
    supplied = details or {}
    if set(supplied) - safe_keys or any(not isinstance(value,(str,int,bool,type(None))) for value in supplied.values()):
        raise ValueError('Unsupported audit detail.')
    values = (now(), actor, event, installation_id, json.dumps(supplied, ensure_ascii=False))
    if conn is not None:
        conn.execute('INSERT INTO audit_events(created_at,actor,event,installation_id,details) VALUES (?,?,?,?,?)',values)
    else:
        with connect() as owned:
            owned.execute('INSERT INTO audit_events(created_at,actor,event,installation_id,details) VALUES (?,?,?,?,?)',values)
