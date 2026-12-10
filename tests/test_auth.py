"""Authentication invariants exercised with real SQLite, Argon2id and HTTP forms."""
from contextlib import asynccontextmanager
import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import auth, config, db
from app.web.auth_routes import router
from app.web.security import browser_context


INITIAL = 'Synthetic temporary password 19'
CHANGED = 'Synthetic changed password 27'


@pytest.fixture
def auth_data(tmp_path, monkeypatch):
    data = tmp_path / 'auth-data'
    monkeypatch.setattr(db, 'DATA_DIR', data)
    monkeypatch.setattr(config, 'DATA_DIR', data)
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    monkeypatch.setattr(config, 'AUTH_BOOTSTRAP_USERNAME', 'sas')
    monkeypatch.setattr(config, 'COOKIE_SECURE', True)
    monkeypatch.setenv('AUTH_BOOTSTRAP_PASSWORD', INITIAL)
    db.init()
    return data


@pytest.fixture
def client(auth_data):
    @asynccontextmanager
    async def lifespan(_app):
        auth.bootstrap()
        yield
    app = FastAPI(lifespan=lifespan)
    app.middleware('http')(browser_context)
    app.include_router(router)

    @app.get('/')
    @app.get('/installations/private/original')
    @app.get('/installations/private/reports/1')
    @app.get('/installations/private/complement.xlsx')
    @app.get('/installations/private/attachments/deployment')
    @app.get('/installations/private/status')
    def confidential():
        return {'confidential': True}

    @app.post('/api/action')
    def mutation():
        return {'mutated': True}

    @app.get('/health')
    def health():
        return {'status': 'ok'}

    with TestClient(app, base_url='https://reports.example.test', follow_redirects=False) as value:
        yield value


def token(response):
    return re.search(r'name="csrf" value="([^"]+)"', response.text).group(1)


def log_in(client, password=INITIAL):
    page = client.get('/login')
    return client.post('/login', data={'csrf': token(page), 'username':'sas', 'password':password})


def change(client, password=INITIAL, replacement=CHANGED):
    page=client.get('/account/password')
    return client.post('/account/password', data={'csrf':token(page),'current_password':password,
                       'new_password':replacement,'confirm_password':replacement})


def test_bootstrap_requires_env_and_never_resets_existing_account(auth_data, monkeypatch):
    monkeypatch.delenv('AUTH_BOOTSTRAP_PASSWORD')
    with pytest.raises(RuntimeError, match='AUTH_BOOTSTRAP_PASSWORD'):
        auth.bootstrap()
    monkeypatch.setenv('AUTH_BOOTSTRAP_PASSWORD', INITIAL)
    assert auth.bootstrap()
    with db.connect() as conn:
        before=dict(conn.execute('SELECT * FROM users').fetchone())
    assert before['password_hash'].startswith('$argon2id$')
    assert INITIAL not in before['password_hash']
    monkeypatch.setenv('AUTH_BOOTSTRAP_PASSWORD', 'Different bootstrap value 29')
    assert not auth.bootstrap()
    db.init()
    with db.connect() as conn:
        assert dict(conn.execute('SELECT * FROM users').fetchone()) == before


@pytest.mark.parametrize('path', ['/', '/installations/private/original', '/installations/private/reports/1',
    '/installations/private/complement.xlsx', '/installations/private/attachments/deployment'])
def test_every_confidential_page_and_download_requires_login(client, path):
    response=client.get(path)
    assert response.status_code==303 and response.headers['location']=='/login'
    assert 'confidential' not in response.text
    assert response.headers['cache-control']=='no-store'


def test_api_mutations_status_and_health_have_explicit_auth_contract(client):
    assert client.get('/installations/private/status').status_code==401
    assert client.post('/api/action').status_code==401
    assert client.get('/health').json()=={'status':'ok'}


def test_first_change_cookie_flags_sessions_and_logout(client):
    response=log_in(client)
    assert response.status_code==303 and response.headers['location']=='/account/password'
    cookie=response.headers['set-cookie'].lower()
    assert 'secure' in cookie and 'httponly' in cookie and 'samesite=lax' in cookie
    bearer=client.cookies[auth.SESSION_COOKIE]
    with db.connect() as conn:
        stored=conn.execute('SELECT token_hash FROM sessions').fetchone()[0]
    assert stored!=bearer and stored==auth._hash(bearer)
    assert client.get('/').headers['location']=='/account/password'
    assert client.get('/installations/private/status').status_code==403
    assert change(client).headers['location']=='/login'
    assert auth.session_user(bearer) is None
    assert log_in(client, INITIAL).status_code==401
    assert log_in(client, CHANGED).headers['location']=='/'
    assert client.get('/').json()['confidential']
    bearer=client.cookies[auth.SESSION_COOKIE]
    csrf=token(client.get('/account/password'))
    assert client.get('/logout').status_code==405
    assert client.post('/logout',data={'csrf':csrf}).status_code==303
    assert auth.session_user(bearer) is None


def test_login_and_password_change_enforce_csrf_and_origin(client):
    page=client.get('/login')
    data={'csrf':token(page),'username':'sas','password':INITIAL}
    assert client.post('/login',data={**data,'csrf':'invalid'}).status_code==403
    assert client.post('/login',data=data,headers={'Origin':'https://attacker.example'}).status_code==403
    assert client.post('/login',data=data,headers={'Origin':'https://reports.example.test'}).status_code==303
    assert client.post('/account/password',data={'csrf':'invalid'}).status_code==403


def test_change_revokes_every_session_and_recovery_cannot_be_bootstrap_reset(client, monkeypatch):
    log_in(client)
    user, other, _=auth.login('sas', INITIAL, 'second-browser')
    assert auth.session_user(other)
    assert change(client).status_code==303
    assert auth.session_user(other) is None
    assert not auth.bootstrap()
    assert auth.login('sas',INITIAL,'third')[0] is None
    auth.recover_password('sas','Synthetic recovered password 42')
    assert auth.login('sas',CHANGED,'third')[0] is None
    recovered, _, _=auth.login('sas','Synthetic recovered password 42','third')
    assert recovered['must_change_password']==1


def test_throttle_has_bounded_cooldown_and_uses_supplied_trusted_peer(auth_data, monkeypatch):
    auth.bootstrap()
    monkeypatch.setattr(config,'AUTH_LOGIN_MAX_ATTEMPTS',2)
    monkeypatch.setattr(config,'AUTH_LOGIN_WINDOW_SECONDS',30)
    monkeypatch.setattr(config,'AUTH_LOGIN_BLOCK_SECONDS',20)
    monkeypatch.setattr(auth.time,'time',lambda:1000)
    assert auth.login('sas','wrong','peer-a')[0] is None
    assert auth.login('sas','wrong','peer-a')[0] is None
    assert auth.login('sas',INITIAL,'peer-b')[2]==20  # Account throttle survives IP changes.
    assert auth.login('unknown',INITIAL,'peer-a')[2]==20  # Shared peer throttle.
    monkeypatch.setattr(auth.time,'time',lambda:1021)
    assert auth.login('sas',INITIAL,'peer-a')[0]


def test_idle_absolute_expiry_and_external_navigation_do_not_replace_legacy_workspace(client, monkeypatch):
    log_in(client)
    change(client)
    client.cookies.set('viya_workspace','old-browser-cookie')
    log_in(client,CHANGED)
    response=client.get('/',headers={'Referer':'https://external.example/'})
    assert response.status_code==200 and 'viya_workspace' not in response.headers.get('set-cookie','')
    assert client.cookies['viya_workspace']=='old-browser-cookie'
    bearer=client.cookies[auth.SESSION_COOKIE]
    with db.connect() as conn:
        conn.execute('UPDATE sessions SET last_seen=0 WHERE token_hash=?',(auth._hash(bearer),))
    assert auth.session_user(bearer) is None
    _, bearer, _=auth.login('sas',CHANGED,'peer')
    with db.connect() as conn:
        conn.execute('UPDATE sessions SET expires_at=0 WHERE token_hash=?',(auth._hash(bearer),))
    assert auth.session_user(bearer) is None
