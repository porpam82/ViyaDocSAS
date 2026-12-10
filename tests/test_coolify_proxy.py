"""HTTPS at the browser, HTTP between the trusted proxy and Uvicorn."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app import auth, config
from app.main import app
from .support import authenticate, csrf, package_bytes, wait_ready


PUBLIC_URL = 'https://reports.example.test'
PROXY_ADDRESS = '172.19.0.2'
FORWARDED = {'X-Forwarded-Proto': 'https', 'X-Forwarded-For': '203.0.113.42'}


def upstream_application(trusted_hosts):
    middleware = ProxyHeadersMiddleware(app, trusted_hosts=trusted_hosts)

    async def upstream(scope, receive, send):
        # The browser uses HTTPS, while Coolify connects to Uvicorn over HTTP.
        # Keep browser cookie handling realistic and require the actual Uvicorn
        # middleware to recover the public scheme from a trusted peer.
        if scope['type'] == 'http':
            scope = dict(scope, scheme='http')
        await middleware(scope, receive, send)

    return upstream


def browser(trusted_hosts):
    return TestClient(upstream_application(trusted_hosts), base_url=PUBLIC_URL,
                      client=(PROXY_ADDRESS, 43210), headers=FORWARDED)


@pytest.mark.parametrize('trusted_hosts', ['*', '172.19.0.0/24'])
def test_https_upload_download_and_restart_preserve_cookie_and_data(
        isolated_data, monkeypatch, trusted_hosts):
    monkeypatch.setattr(config, 'COOKIE_SECURE', True)
    raw = package_bytes()
    with browser(trusted_hosts) as client:
        anonymous = client.get('/', follow_redirects=False)
        assert anonymous.status_code == 303 and anonymous.headers['location'] == '/login'
        page = client.get('/login')
        cookie = page.headers['set-cookie'].lower()
        assert '; secure' in cookie and '; httponly' in cookie
        assert 'samesite=lax' in cookie
        assert page.headers['cache-control'] == 'no-store'
        authenticate(client)
        session = next(cookie for cookie in client.cookies.jar if cookie.name == auth.SESSION_COOKIE)
        assert session.secure and session.has_nonstandard_attr('HttpOnly')
        assert session.get_nonstandard_attr('SameSite').lower() == 'lax'
        page = client.get('/')
        token = csrf(page)
        response = client.post('/installations', headers={'Origin': PUBLIC_URL},
                               data={'csrf': token, 'name': 'Proxy deployment fixture'},
                               files={'archive': ('cluster.tgz', raw, 'application/gzip')})
        assert response.status_code == 200
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        report = client.get(f'/installations/{ident}/reports/1')
        assert report.status_code == 200 and report.content.startswith(b'PK')
        assert client.get(f'/installations/{ident}/original').content == raw
        cookies = dict(client.cookies)

    # Restart the application/queue while retaining the same persistent directory
    # and browser identity, as happens during a Coolify redeployment.
    assert (isolated_data / 'reports.sqlite3').is_file()
    with browser(trusted_hosts) as client:
        client.cookies.update(cookies)
        assert client.get('/health').json() == {'status': 'ok'}
        assert client.get(f'/installations/{ident}/reports/1').content == report.content
        assert client.get(f'/installations/{ident}/original').content == raw
        assert 'Proxy deployment fixture' in client.get('/').text


def test_https_proxy_keeps_origin_and_csrf_protection(isolated_data, monkeypatch):
    monkeypatch.setattr(config, 'COOKIE_SECURE', True)
    with browser(PROXY_ADDRESS) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        assert client.post('/installations', data={'csrf': token},
                           headers={'Origin': 'https://attacker.example'}).status_code == 403
        assert client.post('/installations', data={'csrf': 'invalid'},
                           headers={'Origin': PUBLIC_URL}).status_code == 403
        assert client.post('/installations', data={'csrf': token}, headers={
            'Origin': 'https://attacker.example',
            'X-Forwarded-Host': 'attacker.example',
        }).status_code == 403


def test_untrusted_peer_cannot_claim_https_with_forwarded_headers(isolated_data, monkeypatch):
    monkeypatch.setattr(config, 'COOKIE_SECURE', True)
    with browser('127.0.0.1') as client:
        # The helper deliberately omits Origin so a session can be established
        # for this transport-misconfiguration test. The actual mutation below
        # must reject HTTPS Origin when an untrusted peer claims that scheme.
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token},
                               headers={'Origin': PUBLIC_URL})
        assert response.status_code == 403
        assert 'origem do pedido' in response.text


def test_internal_http_health_works_with_secure_cookies(isolated_data, monkeypatch):
    monkeypatch.setattr(config, 'COOKIE_SECURE', True)
    with TestClient(app, base_url='http://localhost:8000') as client:
        health = client.get('/health')
        assert health.status_code == 200 and health.json() == {'status': 'ok'}
        with monkeypatch.context() as state:
            state.setattr(app.state, 'worker', SimpleNamespace(thread=None))
            assert client.get('/health').json() == {'status': 'starting'}
