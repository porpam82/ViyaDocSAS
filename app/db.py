import calendar
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import DATA_DIR


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def expiry(start=None):
    dt = datetime.fromisoformat(start or now())
    month = dt.month - 1 + 6
    year, month = dt.year + month // 12, month % 12 + 1
    return dt.replace(year=year, month=month, day=min(dt.day, calendar.monthrange(year, month)[1])).isoformat(timespec='seconds')


@contextmanager
def connect():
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
    DATA_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    DATA_DIR.chmod(0o700)
    with connect() as conn:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.executescript('''
          CREATE TABLE IF NOT EXISTS installations (
            id TEXT PRIMARY KEY, workspace TEXT NOT NULL, name TEXT NOT NULL,
            archive_name TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            expires_at TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
            error TEXT, extracted TEXT, answers TEXT NOT NULL DEFAULT '{}',
            attachments TEXT NOT NULL DEFAULT '{}', generation INTEGER NOT NULL DEFAULT 0);
          CREATE INDEX IF NOT EXISTS installation_workspace ON installations(workspace);
          CREATE TABLE IF NOT EXISTS versions (
            installation_id TEXT NOT NULL REFERENCES installations(id) ON DELETE CASCADE,
            number INTEGER NOT NULL, created_at TEXT NOT NULL, filename TEXT NOT NULL,
            unresolved INTEGER NOT NULL, answers TEXT NOT NULL,
            PRIMARY KEY (installation_id, number));
        ''')


def create(workspace, name, archive_name, answers=None):
    ident = secrets.token_urlsafe(24)
    timestamp = now()
    with connect() as conn:
        conn.execute('INSERT INTO installations (id, workspace, name, archive_name, created_at, updated_at, expires_at, answers, state) VALUES (?,?,?,?,?,?,?,?,?)',
                     (ident, workspace, name, archive_name, timestamp, timestamp, expiry(timestamp), json.dumps(answers or {}), 'receiving'))
    return ident


def get(ident, workspace=None):
    with connect() as conn:
        row = conn.execute('SELECT * FROM installations WHERE id=?' + (' AND workspace=?' if workspace is not None else ''),
                           (ident, workspace) if workspace is not None else (ident,)).fetchone()
        if not row:
            return None
        result = dict(row)
        for key in ('extracted', 'answers', 'attachments'):
            result[key] = json.loads(result[key]) if result[key] else (None if key == 'extracted' else {})
        result['versions'] = [dict(v) for v in conn.execute('SELECT number, created_at, filename, unresolved FROM versions WHERE installation_id=? ORDER BY number DESC', (ident,))]
        return result


def listing(workspace):
    with connect() as conn:
        return [dict(r) for r in conn.execute('SELECT id, name, created_at, updated_at, expires_at, state, generation FROM installations WHERE workspace=? ORDER BY updated_at DESC', (workspace,))]


def update(ident, **values):
    allowed = {'name','state','error','extracted','answers','attachments','generation','updated_at','expires_at'}
    assert set(values) <= allowed
    if not values:
        return
    with connect() as conn:
        conn.execute('UPDATE installations SET ' + ','.join(k + '=?' for k in values) + ' WHERE id=?',
                     [json.dumps(v, ensure_ascii=False) if k in ('extracted','answers','attachments') else v for k,v in values.items()] + [ident])
