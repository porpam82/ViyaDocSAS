"""Local SQLite authentication. Passwords and bearer tokens never enter logs."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import secrets
import threading
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from . import config, db


SESSION_COOKIE = 'viyadocsas_session'
LOGIN_CSRF_COOKIE = 'viyadocsas_login_csrf'
HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
_DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(32))
# Argon2 uses 64 MiB per invocation. Bound online verification independently of
# Starlette's shared thread pool and do not queue untrusted requests for a slot.
_KDF_SLOTS = threading.BoundedSemaphore(2)
_KDF_BUSY_RETRY_SECONDS = 1


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def csrf(token):
    return _hash('csrf:' + token)


def _public_user(row):
    return {key: row[key] for key in ('id', 'username', 'must_change_password', 'session_epoch')}


def _valid_password(password, *, bootstrap=False):
    minimum = 8 if bootstrap else config.AUTH_PASSWORD_MIN_LENGTH
    return isinstance(password, str) and minimum <= len(password) <= 1024


def bootstrap():
    """Create the initial user once. An existing user is never reset by env vars."""
    with db.connect() as conn:
        if conn.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            return False
    password = os.environ.get('AUTH_BOOTSTRAP_PASSWORD', '')
    username = config.AUTH_BOOTSTRAP_USERNAME.strip()
    if not username or len(username) > 80 or not username.isprintable() or not _valid_password(password, bootstrap=True):
        raise RuntimeError('Initial authentication requires AUTH_BOOTSTRAP_USERNAME and a secure AUTH_BOOTSTRAP_PASSWORD environment variable (at least 8 characters).')
    hashed = HASHER.hash(password)
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if conn.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            return False
        conn.execute('INSERT INTO users (id,username,password_hash,must_change_password,created_at) VALUES (?,?,?,?,?)',
                     (secrets.token_urlsafe(24), username, hashed, 1, db.now()))
    return True


def _throttle_keys(username, address):
    return [_hash('account:' + username.casefold()), _hash('address:' + (address or 'unknown'))]


def login(username, password, address):
    """Return (user, token, retry_after). Credentials never appear in exceptions."""
    if not _KDF_SLOTS.acquire(blocking=False):
        return None, None, _KDF_BUSY_RETRY_SECONDS
    try:
        return _login_attempt(username, password, address)
    finally:
        _KDF_SLOTS.release()


def _login_attempt(username, password, address):
    timestamp = int(time.time())
    username = username.strip()[:80]
    keys = _throttle_keys(username, address)
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        retry = max((row[0] - timestamp for key in keys
                     if (row := conn.execute('SELECT blocked_until FROM login_throttles WHERE key=?', (key,)).fetchone())), default=0)
        if retry > 0:
            return None, None, retry
        # Reserve the attempt before releasing the transaction or running the
        # KDF. Counting only completed failures lets parallel requests bypass
        # the limit. A rejected request never extends an existing cooldown.
        for key in keys:
            current = conn.execute('SELECT * FROM login_throttles WHERE key=?', (key,)).fetchone()
            failures = current['failures'] + 1 if current and timestamp - current['window_start'] < config.AUTH_LOGIN_WINDOW_SECONDS else 1
            start = current['window_start'] if current and timestamp - current['window_start'] < config.AUTH_LOGIN_WINDOW_SECONDS else timestamp
            blocked = timestamp + config.AUTH_LOGIN_BLOCK_SECONDS if failures >= config.AUTH_LOGIN_MAX_ATTEMPTS else 0
            conn.execute('''INSERT INTO login_throttles VALUES (?,?,?,?)
                ON CONFLICT(key) DO UPDATE SET failures=excluded.failures,
                window_start=excluded.window_start,blocked_until=excluded.blocked_until''', (key, failures, start, blocked))
        conn.execute('DELETE FROM login_throttles WHERE window_start < ? AND blocked_until < ?',
                     (timestamp - config.AUTH_LOGIN_WINDOW_SECONDS * 2, timestamp))
        row = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    verified = False
    try:
        # Exercise the same password KDF for unknown users; cap malicious inputs.
        verified = HASHER.verify(row['password_hash'] if row else _DUMMY_HASH, password if len(password) <= 1024 else '')
    except (VerificationError, InvalidHashError):
        pass
    if not row or not verified:
        return None, None, 0
    token = secrets.token_urlsafe(32)
    with db.connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        # A concurrent password reset must invalidate credentials already verified.
        fresh = conn.execute('SELECT * FROM users WHERE id=?', (row['id'],)).fetchone()
        if not fresh or fresh['password_hash'] != row['password_hash'] or fresh['session_epoch'] != row['session_epoch']:
            return None, None, 0
        if HASHER.check_needs_rehash(fresh['password_hash']):
            conn.execute('UPDATE users SET password_hash=? WHERE id=?', (HASHER.hash(password), row['id']))
        for key in keys:
            conn.execute('DELETE FROM login_throttles WHERE key=?', (key,))
        conn.execute('DELETE FROM sessions WHERE expires_at<=? OR last_seen<=?',
                     (timestamp, timestamp - config.AUTH_SESSION_IDLE_SECONDS))
        conn.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)',
                     (_hash(token), row['id'], timestamp, timestamp, timestamp + config.AUTH_SESSION_ABSOLUTE_SECONDS, row['session_epoch']))
        db.audit('session.login', actor=row['id'], conn=conn)
    return _public_user(fresh), token, 0


def session_user(token):
    if not token or len(token) != 43 or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-' for c in token):
        return None
    timestamp = int(time.time())
    digest = _hash(token)
    with db.connect() as conn:
        row = conn.execute('''SELECT u.*,s.expires_at,s.last_seen,s.session_epoch AS token_epoch
            FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?''', (digest,)).fetchone()
        if not row:
            return None
        if row['expires_at'] <= timestamp or row['last_seen'] + config.AUTH_SESSION_IDLE_SECONDS <= timestamp or row['token_epoch'] != row['session_epoch']:
            conn.execute('DELETE FROM sessions WHERE token_hash=?', (digest,))
            return None
        conn.execute('UPDATE sessions SET last_seen=? WHERE token_hash=?', (timestamp, digest))
        return _public_user(row)


def logout(token):
    if token:
        with db.connect() as conn:
            row = conn.execute('SELECT user_id FROM sessions WHERE token_hash=?', (_hash(token),)).fetchone()
            conn.execute('DELETE FROM sessions WHERE token_hash=?', (_hash(token),))
            if row:
                db.audit('session.logout', actor=row['user_id'], conn=conn)


def change_password(user_id, current_password, new_password):
    if not _KDF_SLOTS.acquire(blocking=False):
        return False
    try:
        return _change_password(user_id, current_password, new_password)
    finally:
        _KDF_SLOTS.release()


def _change_password(user_id, current_password, new_password):
    if not _valid_password(new_password) or hmac.compare_digest(current_password.encode(), new_password.encode()):
        return False
    with db.connect() as conn:
        row = conn.execute('SELECT password_hash,session_epoch FROM users WHERE id=?', (user_id,)).fetchone()
    if not row or len(current_password) > 1024:
        return False
    try:
        HASHER.verify(row['password_hash'], current_password)
    except (VerificationError, InvalidHashError):
        return False
    hashed = HASHER.hash(new_password)
    with db.connect() as conn:
        result = conn.execute('''UPDATE users SET password_hash=?,must_change_password=0,
            session_epoch=session_epoch+1,password_changed_at=? WHERE id=? AND session_epoch=? AND password_hash=?''',
            (hashed, db.now(), user_id, row['session_epoch'], row['password_hash']))
        if not result.rowcount:
            return False
        conn.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
        db.audit('password.changed', actor=user_id, conn=conn)
    return True


def recover_password(username, password):
    """Operator-only local recovery, not an HTTP endpoint or bootstrap reset."""
    if not _valid_password(password):
        raise ValueError('Recovery password does not meet the configured length policy.')
    with db.connect() as conn:
        user = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
        if not user:
            raise ValueError('User does not exist.')
        conn.execute('UPDATE users SET password_hash=?,must_change_password=1,session_epoch=session_epoch+1,password_changed_at=? WHERE id=?',
                     (HASHER.hash(password), db.now(), user['id']))
        conn.execute('DELETE FROM sessions WHERE user_id=?', (user['id'],))
        conn.execute('DELETE FROM login_throttles')
        db.audit('account.recovered', actor=user['id'], conn=conn)


def main():
    parser = argparse.ArgumentParser(description='Local account recovery. Supply AUTH_RECOVERY_PASSWORD as a protected environment variable.')
    parser.add_argument('command', choices=['bootstrap','reset-password'])
    parser.add_argument('--username', default=config.AUTH_BOOTSTRAP_USERNAME)
    args = parser.parse_args()
    if not (db.DATA_DIR / 'reports.sqlite3').is_file():
        raise SystemExit('Existing database not found; no account or database was created.')
    if args.command == 'bootstrap':
        created = bootstrap()
        print('Initial account created; first-login password change required.' if created else 'Existing account preserved; no password reset.')
    else:
        recover_password(args.username, os.environ.get('AUTH_RECOVERY_PASSWORD', ''))
        print('Password reset. Existing sessions revoked; password change required on next login.')


if __name__ == '__main__':
    main()
