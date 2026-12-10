"""Final independent checks across authenticated routes and native engines."""
import hashlib
from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
from lxml import etree
import pytest

from app import db
from app.main import app
from app.platform_service import extract_installation, fields_and_records
from .support import authenticate, csrf, package_bytes, wait_ready
from .test_viya_web_sources import project_zip
from .test_web_platforms import sas_packages


def test_authenticated_row_append_preserves_readonly_note_and_reaches_native_word(isolated_data, tmp_path):
    packages = sas_packages(tmp_path / 'inputs', 1)
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'platform': 'sas94',
            'topology': 'single', 'customer': 'Synthetic example', 'environment': 'TEST'},
            files=[('archive', (name, raw, 'application/zip')) for name, raw in packages])
        assert response.status_code == 200, response.text
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        initial = db.get(ident)
        first_report = client.get(f'/installations/{ident}/reports/1').content
        _fields, records = fields_and_records(initial)
        identity_key = next(key for key in records if key.endswith('.summary.machine_name'))
        assert records[identity_key]['editable'] is False

        rejected = client.post(f'/installations/{ident}/rows', data={'csrf': token,
            'revision': initial['revision'], 'table': 'services', 'host': 'invented-machine'})
        assert rejected.status_code == 400
        assert db.get(ident)['revision'] == initial['revision']

        added = client.post(f'/installations/{ident}/rows', data={'csrf': token,
            'revision': initial['revision'], 'table': 'services', 'host': 'synthetic-1',
            'note:' + identity_key: 'Independent note on source-controlled identity',
            'document.author': 'Independent cross-platform reviewer'})
        assert added.status_code == 200, added.text
        current = db.get(ident)
        assert current['answers'][identity_key]['note'] == 'Independent note on source-controlled identity'
        keys = {key.rsplit('@row:', 1)[0].rsplit('.', 1)[-1]: key for key, value in current['answers'].items()
                if isinstance(value, dict) and value.get('web_table') == 'services'}
        assert 'service_type' in keys and 'script_location' in keys

        response = client.post(f'/installations/{ident}/generate', data={'csrf': token,
            'revision': current['revision'], identity_key: 'invented.example.test',
            keys['service_type']: 'Independent reviewed service'})
        assert response.status_code == 400
        assert db.get(ident)['revision'] == current['revision']

        response = client.post(f'/installations/{ident}/generate', data={'csrf': token,
            'revision': current['revision'], keys['service_type']: 'Independent reviewed service',
            keys['script_location']: '/synthetic/start-independent.sh'})
        assert response.status_code == 200, response.text
        wait_ready(client, ident)
        report = client.get(f'/installations/{ident}/reports/2').content
        with ZipFile(BytesIO(report)) as archive:
            text = ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        assert 'Independent reviewed service' in text
        assert '/synthetic/start-independent.sh' in text
        assert 'Independent cross-platform reviewer' in text
        assert 'synthetic-1.example.test' in text and 'invented.example.test' not in text
        assert db.get(ident)['answers'][identity_key]['note'] == 'Independent note on source-controlled identity'
        assert client.get(f'/installations/{ident}/reports/1').content == first_report


def test_viya_adapter_rejects_changed_supplement_before_using_its_facts(tmp_path):
    folder = tmp_path / 'installation'
    inputs = folder / 'input'
    inputs.mkdir(parents=True)
    raw = package_bytes()
    (inputs / 'archive.tgz').write_bytes(raw)
    project = project_zip(inputs / 'project.zip')
    job = {'platform': 'viya4', 'answers': {}, 'collections': [],
           'attachments': {'project_zip': {'stored': 'project.zip', 'name': 'project.zip',
                                          'sha256': hashlib.sha256(project.read_bytes()).hexdigest()}}}
    assert extract_installation(job, folder)['web_sources']['projects']
    # Only the synthetic retained file is changed. The registered digest remains
    # the original value; no candidate may be used after the mismatch.
    project.write_bytes(project.read_bytes() + b'synthetic tampering')
    with pytest.raises(ValueError, match='integridade'):
        extract_installation(job, folder)
