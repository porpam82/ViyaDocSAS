import base64
from copy import deepcopy
import hashlib
import json
from io import BytesIO
from pathlib import Path
import stat
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from lxml import etree
import pytest
import yaml

from app.documents.confidentiality import validate_docx_confidentiality
from app.platforms.viya4.collector import extract
from app.platforms.viya4.deployment import compile_deployment
from app.platforms.viya4.report import generate
from app.platforms.viya4.source_facts import inspect_projects
from app.platforms.viya4.web_sources import apply_web_sources


def jwt(order='ORDER1', holder='Example Customer', site='12345', product='SAS Visual Analytics'):
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip('=')
    payload = {'license_payload': {'orderNumber': order, 'siteNumber': site,
               'setinit': "SITEINFO NAME='" + holder + "'; PRODNUM001='" + product + "';",
               'unrelated_password': 'JWT_PRIVATE_SENTINEL'}}
    return (encode({'alg': 'none'}) + '.' + encode(payload) + '.provided-signature').encode()


def project_zip(path, *, namespace='viya-test', order='ORDER1', holder='Example Customer',
                with_license=True, root='project/', extra=None, resource_namespace=None, url_host=None):
    settings = {'config': {'application': {'sas.identities.providers.ldap.connection': {
        'host': 'ldap.example.test', 'port': 636, 'url': 'ldaps://ldap.example.test:636',
        'userDN': 'CN=service,DC=example,DC=test', 'password': 'LDAP_PRIVATE_SENTINEL'}}}}
    resources = [{'kind': 'Secret', 'metadata': {'name': 'sas-consul-config', **({'namespace': resource_namespace} if resource_namespace else {})},
                  'data': {'SITEDEFAULT_CONF': base64.b64encode(yaml.safe_dump(settings).encode()).decode(),
                           'OTHER_SECRET': 'OPAQUE_PRIVATE_SENTINEL'}}]
    if url_host:
        resources.append({'kind': 'Ingress', 'metadata': {'name': 'sas-studio'},
                          'spec': {'tls': [{'hosts': [url_host]}], 'rules': [{'host': url_host,
                                   'http': {'paths': [{'path': '/SASStudio'}]}}]}})
    members = {root + 'kustomization.yaml': 'namespace: ' + namespace + '\n',
               root + 'site.yaml': yaml.safe_dump_all(resources),
               root + 'notes.txt': 'Example only https://unverified.example.test/SASStudio?token=DO_NOT_INVENT\nhttps://candidate.example.test/SASStudio\n'}
    if with_license:
        members[root + 'license.jwt'] = jwt(order, holder)
    members.update(extra or {})
    with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return path


def attachment(kind, path, name=None):
    return {'kind': kind, 'path': path, 'name': name or path.name}


def test_selected_supplements_generate_real_word_without_excel_or_raw_secrets(package, tmp_path):
    primary = package()
    data = extract(primary)
    data['deployment'] = compile_deployment(data)
    project = project_zip(tmp_path/'project.zip')
    license_path = tmp_path/'licence.jwt'
    license_path.write_bytes(jwt())
    proc = tmp_path/'procsetinit.txt'
    proc.write_text("Site number: 12345\nSite name: 'Example Customer'.\n---SAS Visual Analytics 31DEC2026\npassword=PROC_PRIVATE_SENTINEL\n")
    sources = [attachment('project_zip', project), attachment('license', license_path), attachment('procsetinit', proc)]
    digests = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (primary, project, license_path, proc)}
    before = deepcopy(data)
    unselected = apply_web_sources(data, sources)
    candidate = unselected['web_sources']['projects'][0]
    assert candidate['eligible'] and not candidate['selected']
    assert 'identity.ldap.host' not in unselected['facts']
    selected = apply_web_sources(data, sources, selected_project=candidate['id'])
    assert selected['facts']['identity.ldap.host']['value'] == 'ldap.example.test'
    assert selected['facts']['identity.ldap.host']['status'] == 'review'
    assert selected['web_sources']['procsetinit'][0]['matched']
    assert all(not item['signature_verified'] for item in selected['web_sources']['licenses'])
    assert not selected['web_sources']['procsetinit'][0]['execution_verified']
    output = tmp_path/'report.docx'
    generate(selected, {}, output)
    assert validate_docx_confidentiality(output)['passed']
    with ZipFile(output) as archive:
        payload = b'\n'.join(archive.read(name) for name in archive.namelist())
        text = ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        assert 'ldap.example.test' in text and 'SAS Visual Analytics' in text
        assert 'signature and entitlement were not verified' in text
        for marker in ('LDAP_PRIVATE_SENTINEL', 'OPAQUE_PRIVATE_SENTINEL', 'JWT_PRIVATE_SENTINEL', 'PROC_PRIVATE_SENTINEL'):
            assert marker.encode() not in payload and marker not in json.dumps(selected)
        assert b'provided-signature' not in payload
        for digest in digests.values():
            assert digest in text
    assert data == before
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == digest for path, digest in digests.items())
    assert not list(tmp_path.glob('*.xlsx'))


@pytest.mark.parametrize('options', [
    {'namespace': 'another-installation'}, {'order': 'OTHER_ORDER'},
    {'holder': 'Another Customer'}, {'resource_namespace': 'another-installation'},
])
def test_conflicting_projects_remain_visible_and_cannot_be_selected(package, tmp_path, options):
    data = extract(package())
    path = project_zip(tmp_path/'project.zip', **options)
    files = [attachment('project_zip', path)]
    result = apply_web_sources(data, files, {'customer.name': {'value': 'Example Customer'}})
    candidate = result['web_sources']['projects'][0]
    assert candidate['issues'] and not candidate['eligible']
    assert result['facts'] == data['facts']
    with pytest.raises(ValueError, match='selected project'):
        apply_web_sources(data, files, {'customer.name': {'value': 'Example Customer'}}, selected_project=candidate['id'])


def test_namespace_alone_never_promotes_project(package, tmp_path):
    data = extract(package())
    source = project_zip(tmp_path/'project.zip', with_license=False)
    result = apply_web_sources(data, [attachment('project_zip', source)])
    assert not result['web_sources']['projects'][0]['eligible']
    assert any('Namespace alone' in message for message in result['web_sources']['projects'][0]['issues'])
    project_zip(source, with_license=False, url_host='viya.example.test')
    result = apply_web_sources(data, [attachment('project_zip', source)])
    assert result['web_sources']['projects'][0]['eligible']
    assert 'identity.ldap.host' not in result['facts']  # Still requires explicit selection.


def test_recorded_installation_customer_is_checked_without_rewriting_answers(package, tmp_path):
    source = project_zip(tmp_path/'project.zip')
    answers = {}
    result = apply_web_sources(extract(package()), [attachment('project_zip', source)], answers,
                               installation_customer='Another Customer')
    assert not result['web_sources']['projects'][0]['eligible']
    assert answers == {}


def test_multiple_projects_are_distinct_and_selection_stable_after_rename(package, tmp_path):
    path = project_zip(tmp_path/'one.zip', root='first/')
    second = project_zip(tmp_path/'two.zip', root='second/')
    with ZipFile(second) as archive:
        extra = {n: archive.read(n) for n in archive.namelist()}
    with ZipFile(path, 'a') as archive:
        for name, content in extra.items():
            archive.writestr(name, content)
    data = extract(package())
    before = apply_web_sources(data, [attachment('project_zip', path, 'Original.zip')])
    after = apply_web_sources(data, [attachment('project_zip', path, 'Renamed.zip')])
    assert len(before['web_sources']['projects']) == 2
    assert [p['id'] for p in before['web_sources']['projects']] == [p['id'] for p in after['web_sources']['projects']]
    assert before['web_sources']['selected_project'] is None
    assert 'identity.ldap.host' not in before['facts']


def test_multiple_licences_inside_one_project_remain_visible_and_block_implicit_choice(package, tmp_path):
    path = project_zip(tmp_path/'project.zip', extra={'project/other_license.jwt': jwt(order='OTHER_ORDER')})
    result = apply_web_sources(extract(package()), [attachment('project_zip', path)])
    project = result['web_sources']['projects'][0]
    assert len(project['licenses']) == 2
    assert not project['eligible']
    assert any('contradictory licence' in message for message in project['issues'])


@pytest.mark.parametrize('kind,member', [
    ('path', '../escape.txt'), ('path', '/absolute.txt'), ('path', 'C:/file.txt'),
    ('path', 'folder\\evil.txt'), ('symlink', 'link'), ('duplicate', 'project/site.yaml'),
])
def test_entire_zip_is_validated_before_selected_source_reads(package, tmp_path, kind, member):
    path = project_zip(tmp_path/'unsafe.zip')
    with ZipFile(path, 'a') as archive:
        if kind == 'symlink':
            info = ZipInfo(member)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, '/private')
        else:
            archive.writestr(member, 'ignored but unsafe')
    with pytest.raises(ValueError, match='invalid or exceeds'):
        apply_web_sources(extract(package()), [attachment('project_zip', path)])


@pytest.mark.parametrize('yaml_text', ['a: &secret {kind: Secret}\nb: *secret',
                                     'kind: Secret\nkind: ConfigMap',
                                     '!!python/object/apply:os.system [echo unsafe]',
                                     '\n'.join('  '*i + 'nested:' for i in range(70))])
def test_yaml_aliases_duplicate_keys_tags_and_deep_trees_rejected(package, tmp_path, yaml_text):
    path = project_zip(tmp_path/'unsafe.zip', extra={'project/site.yaml': yaml_text})
    with pytest.raises(ValueError):
        apply_web_sources(extract(package()), [attachment('project_zip', path)])


def test_zip_entry_and_expanded_member_limits(package, tmp_path, monkeypatch):
    from app.platforms.viya4 import source_facts
    path = project_zip(tmp_path/'project.zip')
    for name in ('MAX_PROJECT_ENTRIES', 'MAX_PROJECT_EXPANDED_BYTES', 'MAX_PROJECT_MEMBER_BYTES'):
        with monkeypatch.context() as patch:
            patch.setattr(source_facts, name, 1)
            with pytest.raises(ValueError):
                apply_web_sources(extract(package()), [attachment('project_zip', path)])


def test_conflicting_unsigned_licence_and_procsetinit_never_change_primary(package, tmp_path):
    data = extract(package())
    licence = tmp_path/'licence.jwt'
    licence.write_bytes(jwt(order='OTHER_ORDER'))
    proc = tmp_path/'procsetinit.txt'
    proc.write_text("Site number: 99999\nSite name: 'Wrong Customer'.\n---Wrong Product 31DEC2026\n")
    result = apply_web_sources(data, [attachment('license', licence), attachment('procsetinit', proc)])
    assert result['facts'] == data['facts']
    assert not result['web_sources']['licenses'][0]['eligible']
    assert not result['web_sources']['procsetinit'][0]['matched']
    assert 'procsetinit_inventory' not in result


def test_text_url_inventory_stays_unverified_and_credentials_are_not_exposed(package, tmp_path):
    path = project_zip(tmp_path/'project.zip')
    result = apply_web_sources(extract(package()), [attachment('project_zip', path)])
    candidates = result['web_sources']['url_audit']['candidates']
    assert any(c['url'] == 'https://candidate.example.test/SASStudio' for c in candidates)
    assert all('DO_NOT_INVENT' not in c['url'] for c in candidates)
    assert 'candidate.example.test' not in json.dumps(result['facts'])


def test_existing_project_reader_accepts_project_at_zip_root(tmp_path):
    path = project_zip(tmp_path/'root.zip', root='')
    projects = inspect_projects(path)
    assert len(projects) == 1 and projects[0]['namespace'] == 'viya-test'


def test_repeated_supplementary_license_never_overwrites_an_unresolved_conflict(package, tmp_path):
    data = extract(package())
    data['facts']['software.products'] = {'value': 'Different collected product', 'source': 'primary TGZ', 'status': 'observed'}
    project = project_zip(tmp_path/'project.zip')
    licence = tmp_path/'license.jwt'
    licence.write_bytes(jwt())
    sources = [attachment('project_zip', project), attachment('license', licence)]
    selected = apply_web_sources(data, sources)['web_sources']['projects'][0]['id']
    result = apply_web_sources(data, sources, selected_project=selected)
    record = result['facts']['software.products']
    assert record['value'] == '' and record['status'] == 'review'
    assert any(a['value'] == 'Different collected product' for a in record['alternatives'])
    assert any('SAS Visual Analytics' in a['value'] for a in record['alternatives'])


@pytest.mark.parametrize('kind', ['license', 'procsetinit', 'project_zip'])
def test_upload_limits_are_checked_before_parsing(package, tmp_path, monkeypatch, kind):
    from app.platforms.viya4 import web_sources
    path = tmp_path/'large-source'
    path.write_bytes(b'private source bytes')
    monkeypatch.setitem(web_sources.UPLOAD_LIMITS, kind, 1)
    with pytest.raises(ValueError, match='upload limit'):
        apply_web_sources(extract(package()), [attachment(kind, path)])


def test_malformed_source_error_does_not_echo_source_content(package, tmp_path):
    path = tmp_path/'broken.jwt'
    path.write_bytes(b'HEADER.PRIVATE_PARSER_SENTINEL.SIGNATURE')
    with pytest.raises(ValueError) as error:
        apply_web_sources(extract(package()), [attachment('license', path)])
    assert 'PRIVATE_PARSER_SENTINEL' not in str(error.value)


def test_authenticated_http_supplements_selection_word_and_history_without_excel(isolated_data, tmp_path):
    from fastapi.testclient import TestClient
    from app import db
    from app.main import app
    from .support import authenticate, csrf, package_bytes, wait_ready

    project = project_zip(tmp_path/'project.zip')
    original = {
        'project_zip': project.read_bytes(),
        'license': jwt(),
        'procsetinit': b"Site number: 12345\nSite name: 'Example Customer'.\n---SAS Visual Analytics 31DEC2026\npassword=PROC_PRIVATE_SENTINEL\n",
    }
    primary = package_bytes()
    digests = {kind: hashlib.sha256(content).hexdigest() for kind, content in original.items()}
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'platform': 'viya4',
            'name': 'Supplementary evidence test'}, files=[
                ('archive', ('primary.tgz', primary, 'application/gzip')),
                ('project_zip', ('project.zip', original['project_zip'], 'application/zip')),
                ('license', ('license.jwt', original['license'], 'application/octet-stream')),
                ('procsetinit', ('procsetinit.txt', original['procsetinit'], 'text/plain')),
            ])
        assert response.status_code == 200, response.text
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        job = db.get(ident)
        candidate = job['extracted']['web_sources']['projects'][0]
        assert candidate['eligible'] and not candidate['selected']
        assert 'identity.ldap.host' not in job['extracted']['facts']
        first = client.get(f'/installations/{ident}/reports/1').content
        response = client.post(f'/installations/{ident}/save', data={'csrf': token,
            'revision': job['revision'], 'selected_project': candidate['id'],
            'engagement.issues_encountered': 'Reviewed through the web',
            'note:engagement.issues_encountered': 'Operator review note'})
        assert response.status_code == 200, response.text
        saved = db.get(ident)
        assert saved['generation'] == 1
        assert saved['attachments']['project_zip']['selected_project'] == candidate['id']
        assert saved['answers']['engagement.issues_encountered']['note'] == 'Operator review note'
        response = client.post(f'/installations/{ident}/generate', data={'csrf': token, 'revision': saved['revision']})
        assert response.status_code == 200, response.text
        wait_ready(client, ident)
        current = db.get(ident)
        assert current['generation'] == 2
        assert current['extracted']['web_sources']['selected_project'] == candidate['id']
        report = client.get(f'/installations/{ident}/reports/2')
        assert report.status_code == 200
        with ZipFile(BytesIO(report.content)) as archive:
            payload = b'\n'.join(archive.read(name) for name in archive.namelist())
            text = ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
            assert 'ldap.example.test' in text and 'SAS Visual Analytics' in text
            assert 'Reviewed through the web' in text and 'Operator review note' in text
            for marker in (b'LDAP_PRIVATE_SENTINEL', b'JWT_PRIVATE_SENTINEL', b'PROC_PRIVATE_SENTINEL', b'OPAQUE_PRIVATE_SENTINEL'):
                assert marker not in payload
            assert not any('/embeddings/' in name for name in archive.namelist())
        provenance = client.get(f'/installations/{ident}/versions/2/provenance')
        assert provenance.status_code == 200
        assert provenance.headers['x-artifact-policy'] == 'restricted-evidence-not-a-sanitized-delivery'
        version = provenance.json()
        assert version['attachments']['project_zip']['selected_project'] == candidate['id']
        for kind, digest in digests.items():
            assert version['attachments'][kind]['sha256'] == digest
            assert digest in text
            source = client.get(f'/installations/{ident}/attachments/{kind}')
            assert source.content == original[kind]
            assert source.headers['x-artifact-policy'] == 'restricted-original'
        assert client.get(f'/installations/{ident}/reports/1').content == first
        assert client.get(f'/installations/{ident}/original').content == primary
        assert 'excel' not in current['attachments']
        import os
        artifact_root=os.environ.get('VIYADOC_TEST_ARTIFACT_DIR')
        if artifact_root:
            destination=Path(artifact_root)/'viya4'
            destination.mkdir(parents=True,exist_ok=True)
            (destination/'report.docx').write_bytes(report.content)
            (destination/'validation.json').write_text(json.dumps({'platform':'viya4',
                'sha256':hashlib.sha256(report.content).hexdigest(),'source_hashes':digests,
                'confidentiality':version['confidentiality'],'web_selection':True,
                'versions_preserved':True,'originals_preserved':True,'without_excel':True},indent=2))
