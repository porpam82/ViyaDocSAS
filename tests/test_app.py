import hashlib

from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.jobs import cleanup
from .support import csrf, package_bytes, wait_ready, authenticate




def test_upload_without_answers_versions_original_retention_and_ownership(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token=csrf(client.get('/'))
        raw=package_bytes()
        response=client.post('/installations',data={'csrf':token,'name':'<script>alert(1)</script>'},files={'archive':('cluster.tgz',raw,'application/gzip')})
        assert response.status_code==200
        ident=str(response.url).split('/')[-1]
        wait_ready(client,ident)
        page=client.get('/installations/'+ident)
        assert '&lt;script&gt;' in page.text
        assert 'não é obrigatório' in page.text
        v1=client.get(f'/installations/{ident}/reports/1')
        assert v1.status_code==200 and v1.content.startswith(b'PK')
        digest=hashlib.sha256(v1.content).digest()
        assert client.get(f'/installations/{ident}/original').content==raw
        # Empty optional responses still generate another report.
        result=client.post(f'/installations/{ident}/generate',data={'csrf':token,'revision':db.get(ident)['revision'],'engagement.support_cases':'','customer.name':'Cliente Exemplo'})
        assert result.status_code==200
        wait_ready(client,ident)
        assert client.get(f'/installations/{ident}/status').json()['generation']==2
        assert hashlib.sha256(client.get(f'/installations/{ident}/reports/1').content).digest()==digest
        assert db.get(ident)['answers']['customer.name']['value']=='Cliente Exemplo'
        assert db.get(ident)['expires_at'][:7]==db.expiry()[:7]
        # A browser without an authenticated session cannot access records or originals.
        old_cookies=dict(client.cookies)
        client.cookies.clear()
        assert client.get(f'/installations/{ident}', follow_redirects=False).status_code==303
        assert client.get(f'/installations/{ident}/original', follow_redirects=False).status_code==303
        assert 'Cliente Exemplo' not in client.get('/').text
        client.cookies.update(old_cookies)
        assert client.get(f'/installations/{ident}/reports/2').status_code==200


def test_csrf_and_foreign_origin_are_rejected(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token=csrf(client.get('/'))
        assert client.post('/installations',data={'csrf':'invalid'}).status_code==403
        assert client.post('/installations',data={'csrf':token},headers={'origin':'https://attacker.example'}).status_code==403


def test_deployment_attachment_is_downloaded_and_conserved(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token=csrf(client.get('/'))
        attachment=b'<html><body><h1>Deployment</h1><p>Verified report.</p><script>alert(1)</script></body></html>'
        response=client.post('/installations',data={'csrf':token},files={'archive':('cluster.tgz',package_bytes()),'deployment':('report.html',attachment,'text/html')})
        ident=str(response.url).split('/')[-1]
        wait_ready(client,ident)
        file=client.get(f'/installations/{ident}/attachments/deployment')
        assert file.content==attachment
        assert file.headers['content-disposition'].startswith('attachment;')
        assert file.headers['content-type']=='application/octet-stream'


def test_expiry_removes_only_expired_installations(isolated_data):
    with db.connect() as conn:
        owner=conn.execute('SELECT id FROM users').fetchone()[0]
    old=db.create('workspace','old','old.tgz',owner_id=owner)
    current=db.create('workspace','current','current.tgz',owner_id=owner)
    db.update(old,state='ready',expires_at='2000-01-01T00:00:00+00:00')
    db.update(current,state='ready')
    for ident in (old,current):
        folder=isolated_data/ident
        folder.mkdir();(folder/'original').write_text('retained content')
    cleanup()
    assert db.get(old) is None and not (isolated_data/old).exists()
    assert db.get(current) and (isolated_data/current/'original').exists()


def test_calendar_six_month_retention():
    assert db.expiry('2026-08-31T12:00:00+00:00')=='2027-02-28T12:00:00+00:00'
