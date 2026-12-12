"""Collector archive formats traverse the authenticated web/report workflow."""
import asyncio
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import py7zr
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.datastructures import FormData, UploadFile

from app import db
from app.main import app
from app.web.routes import collection_uploads
from .support import authenticate, csrf, wait_ready
from .test_sas94_shell_package import archive, payloads
from .test_web_platforms import sas_packages


@pytest.mark.parametrize('extension', ['.tar', '.tar.gz', '.tgz'])
def test_web_accepts_native_shell_collector_formats(tmp_path, extension):
    source = archive(tmp_path / ('native' + extension), payloads(), compressed=extension != '.tar')
    raw = source.read_bytes()
    form = FormData([('archive', UploadFile(BytesIO(raw), filename=source.name))])
    records, changed = asyncio.run(collection_uploads(form, tmp_path / 'input', 'sas94'))
    assert changed and len(records) == 1
    assert records[0]['sha256'] == sha256(raw).hexdigest()
    assert (tmp_path / 'input' / records[0]['stored']).read_bytes() == raw


def test_sevenzip_and_multiple_uploads_preserve_report_history_and_identity(isolated_data, tmp_path):
    packages = sas_packages(tmp_path, 4)
    wrapper = tmp_path / 'two-servers.7z'
    with py7zr.SevenZipFile(wrapper, 'w') as output:
        # A delivery may mix an expanded Collector directory and a package.
        with ZipFile(BytesIO(packages[0][1])) as expanded:
            for name in expanded.namelist():
                output.writestr(expanded.read(name), 'expanded/' + name)
        output.writestr(packages[1][1], 'collected/' + packages[1][0])
    original = wrapper.read_bytes()
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={
            'csrf': token, 'platform': 'sas94', 'topology': 'multi-tier',
            'customer': 'Synthetic example', 'environment': 'TEST'}, files=[
                ('archive', (wrapper.name, original, 'application/x-7z-compressed')),
                ('archive', (*packages[2], 'application/zip'))])
        assert response.status_code == 200, response.text
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        job = db.get(ident)
        assert len(job['collections']) == 2
        assert len(job['extracted']['hosts']) == 3
        assert job['extracted']['_web_identity']['status'] == 'ready'
        first = client.get(f'/installations/{ident}/reports/1').content
        assert first.startswith(b'PK')
        source = next(row for row in job['collections'] if row['name'] == wrapper.name)
        assert source['sha256'] == sha256(original).hexdigest()
        assert client.get(f'/installations/{ident}/collections/{source["id"]}').content == original
        response = client.post(f'/installations/{ident}/generate', data={
            'csrf': token, 'revision': job['revision']}, files=[
                ('archive', (*packages[3], 'application/zip'))])
        assert response.status_code == 200, response.text
        wait_ready(client, ident)
        updated = db.get(ident)
        assert len(updated['extracted']['hosts']) == 4
        assert updated['generation'] == 2
        assert client.get(f'/installations/{ident}/reports/1').content == first
        evidence = client.get(f'/installations/{ident}/versions/2/provenance').json()
        assert evidence['validation']['machine_identity']['delivery_ready']
        assert evidence['validation']['architecture']['host_count'] == 4


def test_viya_accepts_multiple_tgz_and_rejects_other_formats(tmp_path):
    form = FormData([('archive', UploadFile(BytesIO(b'not-viya'), filename='input.7z'))])
    with pytest.raises(HTTPException) as error:
        asyncio.run(collection_uploads(form, tmp_path / 'input', 'viya4'))
    assert error.value.status_code == 400
    form = FormData([('archive', UploadFile(BytesIO(b'one'), filename='one.tgz')),
                     ('archive', UploadFile(BytesIO(b'two'), filename='two.tgz'))])
    records, changed = asyncio.run(collection_uploads(form, tmp_path / 'input', 'viya4'))
    assert changed and [r['name'] for r in records] == ['one.tgz', 'two.tgz']
    assert all(r['active'] for r in records)

    kept, changed = asyncio.run(collection_uploads(
        FormData([('exclude_collection', records[0]['id'])]), tmp_path / 'input', 'viya4', records))
    assert changed and [r['active'] for r in kept] == [False, True]
    assert all(r['active'] for r in records)
    assert (tmp_path / 'input' / kept[0]['stored']).read_bytes() == b'one'
    with pytest.raises(HTTPException):
        asyncio.run(collection_uploads(FormData([('exclude_collection', kept[1]['id'])]),
                                       tmp_path / 'input', 'viya4', kept))
