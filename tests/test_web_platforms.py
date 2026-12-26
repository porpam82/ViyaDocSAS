"""Authenticated end-to-end platform workflows using only synthetic evidence."""
from copy import deepcopy
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import pytest
from fastapi.testclient import TestClient
from app import db
from app.main import app
from app.jobs import cleanup
from app.platform_service import fields_and_records
from .support import authenticate, csrf, package_bytes, wait_ready


def sas_packages(tmp_path, count, *, grid=True):
    from .test_sas94_multihost_word import installation
    from app.platforms.sas94.evidence import _finish, validate_bundle
    originals = tmp_path/'synthetic-originals'
    combined, _ = installation(originals, count, grid=grid)
    payloads = {p.name:p.read_bytes() for p in originals.glob('*.properties')}
    packages = []
    for host in combined['hosts']:
        bundle = deepcopy(combined)
        name = host['hostname']
        bundle['hosts'] = [deepcopy(host)]
        bundle['facts'] = [f for f in bundle['facts'] if f.get('scope',{}).get('host') in {None,name}]
        bundle['inventories'] = {key:[r for r in rows if r.get('scope',{}).get('host') in {None,name}]
                                 for key,rows in bundle['inventories'].items()}
        _finish(bundle)
        assert validate_bundle(bundle)['passed']
        entries = {**payloads,'collection.json':json.dumps(bundle).encode()}
        manifest = {'schema':'sas94-collection-manifest-v1','files':[
            {'path':p,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} for p,raw in entries.items()]}
        entries['manifest.json'] = json.dumps(manifest).encode()
        entries['SHA256SUMS'] = ''.join(hashlib.sha256(raw).hexdigest()+'  '+p+'\n' for p,raw in entries.items()).encode()
        output = BytesIO()
        with ZipFile(output,'w',ZIP_DEFLATED) as archive:
            for p,raw in entries.items():
                archive.writestr(p,raw)
        packages.append((name+'.zip',output.getvalue()))
    return packages


def test_sas94_saved_conflict_with_plain_and_sourced_alternatives():
    sourced = {'value': '/logs/b', 'source': {'path': 'logconfig.xml'}}
    row = {'field': 'logs.path', 'status': 'conflict', 'candidates': ['/logs/a', sourced]}
    job = {'platform': 'sas94', 'extracted': {'_web_coverage': {'fields': [row]}}}
    _, records = fields_and_records(job)
    record = records['logs.path']
    assert record['alternatives'] == [{'value': '/logs/a'}, sourced]
    assert record['source'] == [sourced['source']]
    assert row['candidates'][0] == '/logs/a'


def test_stale_tab_notes_unknown_metadata_and_name_are_preserved(isolated_data):
    with TestClient(app) as client:
        authenticate(client); token=csrf(client.get('/'))
        result=client.post('/installations',data={'csrf':token,'name':'Environment name'},
                           files={'archive':('input.tgz',package_bytes())})
        ident=str(result.url).split('/')[-1];wait_ready(client,ident)
        job=db.get(ident)
        db.update(ident,answers={'customer.name':{'value':'Original','note':'Keep note',
            'imported_extra':{'cell':'B4','hash':'a'*64},'source':'historic.xlsx'}})
        current=db.get(ident)
        result=client.post(f'/installations/{ident}/save',data={'csrf':token,'revision':current['revision'],'customer.name':'Edited'})
        assert result.status_code==200
        changed=db.get(ident)
        assert changed['name']=='Environment name'
        assert changed['answers']['customer.name']['note']=='Keep note'
        assert changed['answers']['customer.name']['imported_extra']=={'cell':'B4','hash':'a'*64}
        assert changed['generation']==1
        stale=client.post(f'/installations/{ident}/save',data={'csrf':token,'revision':current['revision'],'customer.name':'Stale unsaved'})
        assert stale.status_code==409 and 'Stale unsaved' in stale.text
        assert db.get(ident)['answers']['customer.name']['value']=='Edited'
        exported=client.get(f'/installations/{ident}/answers.json').json()
        assert exported['answers']['customer.name']['note']=='Keep note'
        assert exported['platform']=='viya4'


def test_replacement_of_invalid_main_source_preserves_original_bytes(isolated_data):
    with TestClient(app) as client:
        authenticate(client);token=csrf(client.get('/'))
        result=client.post('/installations',data={'csrf':token},files={'archive':('bad.tgz',b'invalid synthetic archive')})
        ident=str(result.url).split('/')[-1]
        import time
        end=time.monotonic()+15
        while time.monotonic()<end and db.get(ident)['state']!='error':
            time.sleep(.05)
        old=db.get(ident);assert old['state']=='error'
        result=client.post(f'/installations/{ident}/generate',data={'csrf':token,'revision':old['revision']},
                          files={'archive':('correct.tgz',package_bytes())})
        assert result.status_code==200;wait_ready(client,ident)
        current=db.get(ident)
        assert len(current['collections'])==2 and not current['collections'][0]['active']
        first=current['collections'][0]
        assert client.get(f'/installations/{ident}/collections/{first["id"]}').content==b'invalid synthetic archive'
        assert client.get(f'/installations/{ident}/reports/1').status_code==200


def assert_validated_sas94_download(response, provenance, version):
    from app.documents.integrity import validate_docx_integrity
    assert response.status_code == 200 and '.docx' in response.headers['content-disposition']
    digest = hashlib.sha256(response.content).hexdigest()
    validation = provenance['validation']
    assert validation['document_validation']['download_allowed']
    assert validation['page_fields']['cached_page_numbers_verified']
    assert provenance['confidentiality']['passed']
    assert digest == validation['document_sha256'] == validation['document_validation']['document_sha256']
    assert digest == version['manifest']['document_integrity']['document_sha256']
    assert validate_docx_integrity(response.content, require_core_timestamps=True)['passed']


def assert_validated_sas94_pdf_download(response, version):
    from pypdf import PdfReader
    assert response.status_code == 200 and response.headers['content-type'].startswith('application/pdf')
    assert len(PdfReader(BytesIO(response.content)).pages) > 0
    expected = [item for item in version['manifest']['files'] if item['path'] == 'report.pdf']
    assert len(expected) == 1
    assert hashlib.sha256(response.content).hexdigest() == expected[0]['sha256']


@pytest.mark.parametrize('topology,count',[('single',1),('multi-tier',3),('grid',5)])
def test_sas94_topologies_multi_collection_web_edit_word_history_without_excel(isolated_data,tmp_path,topology,count):
    # Each Grid revision includes five chapters, Writer pagination and final
    # verification. CI reached verification at the default end-to-end deadline.
    timeout = 60 if topology == 'grid' else 20
    packages=sas_packages(tmp_path,count)
    with TestClient(app) as client:
        authenticate(client);token=csrf(client.get('/'))
        result=client.post('/installations',data={'csrf':token,'platform':'sas94','topology':topology,
            'name':'Synthetic '+topology,'customer':'Synthetic example','environment':'TEST'},
            files=[('archive',(name,content,'application/zip')) for name,content in packages])
        assert result.status_code==200,result.text
        ident=str(result.url).split('/')[-1];wait_ready(client,ident,timeout=timeout)
        job=db.get(ident)
        assert len(job['collections'])==count and len(job['extracted']['hosts'])==count
        assert job['extracted']['_web_identity']['status']=='ready'
        version=job['versions'][0]
        first=client.get(f'/installations/{ident}/reports/1')
        assert first.status_code==200 and first.content.startswith(b'PK')
        first_pdf = client.get(f'/installations/{ident}/reports/1.pdf')
        assert_validated_sas94_pdf_download(first_pdf, version)
        provenance=client.get(f'/installations/{ident}/versions/1/provenance').json()
        assert provenance['validation']['machine_identity']['delivery_ready']
        assert_validated_sas94_download(first, provenance, version)
        assert provenance['validation']['architecture']['host_count']==count
        fields,records=fields_and_records(job)
        key=next(f.key for f in fields if f.key=='document.author')
        response=client.post(f'/installations/{ident}/save',data={'csrf':token,'revision':job['revision'],
            key:'Synthetic web answer','note:'+key:'Synthetic operator note'})
        assert response.status_code==200,response.text
        saved=db.get(ident)
        assert saved['answers'][key]['note']=='Synthetic operator note' and saved['generation']==1
        response=client.post(f'/installations/{ident}/generate',data={'csrf':token,'revision':saved['revision']})
        assert response.status_code==200;wait_ready(client,ident,timeout=timeout)
        assert db.get(ident)['generation']==2
        import os
        artifact_root=os.environ.get('VIYADOC_TEST_ARTIFACT_DIR')
        if artifact_root:
            destination=Path(artifact_root)/('sas94-'+topology)
            destination.mkdir(parents=True,exist_ok=True)
            final=client.get(f'/installations/{ident}/reports/2').content
            (destination/'report.docx').write_bytes(final)
            evidence=client.get(f'/installations/{ident}/versions/2/provenance').json()
            (destination/'validation.json').write_text(json.dumps({'platform':'sas94','topology':topology,
                'host_count':count,'sha256':hashlib.sha256(final).hexdigest(),
                'validation':evidence['validation'],'confidentiality':evidence['confidentiality']},indent=2))
        from lxml import etree
        second = client.get(f'/installations/{ident}/reports/2')
        provenance = client.get(f'/installations/{ident}/versions/2/provenance').json()
        assert_validated_sas94_download(second, provenance, db.get(ident)['versions'][0])
        assert_validated_sas94_pdf_download(client.get(f'/installations/{ident}/reports/2.pdf'), db.get(ident)['versions'][0])
        with ZipFile(BytesIO(second.content)) as archive:
            assert 'Synthetic web answer' in ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        assert client.get(f'/installations/{ident}/reports/1').content==first.content
        assert client.get(f'/installations/{ident}/complement.xlsx').status_code==404
        page=client.get(f'/installations/{ident}')
        assert page.status_code==200 and 'Synthetic operator note' in page.text
        for record,(_name,raw) in zip(job['collections'],packages):
            assert client.get(f'/installations/{ident}/collections/{record["id"]}').content==raw
        client.cookies.clear()
        assert client.get(f'/installations/{ident}/reports/1',follow_redirects=False).status_code==303


def test_collector_download_is_complete_authenticated_and_matches_checksum(isolated_data):
    with TestClient(app) as client:
        assert client.get('/collectors/sas94/download',follow_redirects=False).status_code==303
        authenticate(client)
        package=client.get('/collectors/sas94/download')
        checksum=client.get('/collectors/sas94/checksum').text.split()[0]
        assert hashlib.sha256(package.content).hexdigest()==checksum
        import tarfile
        with tarfile.open(fileobj=BytesIO(package.content),mode='r:gz') as archive:
            names={Path(name).name for name in archive.getnames()}
        assert {'collect_sas94.sh','collect_sas94.py','Collect-SAS94.ps1','sas94_json.awk','README.md'}<=names


def test_new_form_only_asks_for_name_platform_and_archives(isolated_data, tmp_path, monkeypatch):
    from app.jobs import Worker
    from app.platform_service import extract_installation
    from lxml import html
    monkeypatch.setattr(Worker, 'start', lambda self: None)
    with TestClient(app) as client:
        authenticate(client)
        form = html.fromstring(client.get('/installations/new').content).xpath('//form[@data-upload-form]')[0]
        assert set(form.xpath('.//*[@name]/@name')) == {'csrf', 'name', 'platform', 'archive'}
        assert form.xpath('.//input[@name="archive" and @multiple]')
        assert set(form.xpath('.//select[@name="platform"]/option/@value')) == {'sas94', 'viya4'}
        packages = sas_packages(tmp_path, 2)
        response = client.post('/installations', follow_redirects=False, data={
            'csrf': form.xpath('.//input[@name="csrf"]/@value')[0], 'platform': 'sas94', 'name': 'Project'},
            files=[('archive', package) for package in packages])
        assert response.status_code == 303
        ident = response.headers['location'].split('/')[-1]
        job = db.get(ident)
        assert job['state'] == 'queued' and job['answers'] == {}
        bundle = extract_installation(job, isolated_data / ident)
        assert len(bundle['hosts']) == 2 and bundle['client'] == 'Synthetic example'


def test_viya_combines_verified_captures_and_exposes_conflicts(tmp_path):
    from app.platform_service import extract_installation, catalogue_labels
    from app.platforms import CollectionScopeError
    folder = tmp_path / 'input'
    folder.mkdir()
    job = {'platform': 'viya4', 'collections': [], 'answers': {}}
    for i, author in enumerate(['Alice', 'Bob']):
        name = f'cluster-{i}.tgz'
        path = folder / name
        path.write_bytes(package_bytes(extra={'reports/kviya-report_viya-test.txt':
            f'Customer Name: Example\nEnvironment: QA\nDocument Author: {author}\nCustomer Website: https://example.test/'}))
        job['collections'].append({'stored': name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    extracted = extract_installation(job, tmp_path)
    _, records = fields_and_records({**job, 'extracted': extracted})
    assert catalogue_labels('viya4', extracted, {}) == ('Example', 'QA', '')
    assert len(extracted['source_records']) == 2
    assert records['customer.website']['value'] == 'https://example.test/'
    assert records['document.author']['value'] == ''
    candidates = records['document.author']['alternatives']
    assert {r['value'] for r in candidates} == {'Alice', 'Bob'}
    assert len({r['source'] for r in candidates}) == 2
    path.write_bytes(package_bytes(namespace='different'))
    job['collections'][1]['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(CollectionScopeError):
        extract_installation(job, tmp_path)


@pytest.mark.parametrize('count,grid,expected', [(1, False, 'single'), (3, False, 'multi-tier'), (3, True, 'multi-tier-grid'), (7, True, 'multi-tier-grid')])
def test_sas_catalogue_uses_resolved_architecture(tmp_path, count, grid, expected):
    from app.platform_service import catalogue_labels
    from app.platforms.sas94.architecture import ArchitectureData
    from app.platforms.sas94.cover import CoverData
    from app.platforms.sas94.report import Resolver
    from .test_sas94_multihost_word import installation
    bundle, _ = installation(tmp_path, count)
    if not grid:
        for fact in bundle['facts']:
            if fact['key'] == 'collection.roles':
                fact['value'] = [role for role in fact['value'] if not role.startswith('grid')]
    resolver = Resolver(bundle, {})
    cover = CoverData(resolver)
    bundle['_web_coverage'] = {'fields': [{'field': k, **cover.resolve(k, None)}
        for k in ('customer.name', 'deployment.environment')]}
    bundle['_web_architecture'] = ArchitectureData(resolver).mapping()
    assert catalogue_labels('sas94', bundle, {}) == ('Synthetic example', 'Test Environment', expected)
    bundle['_web_architecture']['deployment']['status'] = 'conflict'
    assert catalogue_labels('sas94', bundle, {})[-1] == ''


def test_catalogue_publication_uses_collection_license_and_environment(isolated_data):
    from app.platform_service import automatic_catalogue
    from .test_viya_web_sources import jwt
    main = package_bytes(extra={
        'assets/license.jwt': jwt(),
        'kubernetes/viya-test/json/deployments.json': json.dumps({'items': [
            {'metadata': {'labels': {'sas.com/component-name': 'sas-studio'}}}]})})
    other = package_bytes(extra={'reports/kviya-report_viya-test.txt': 'Environment: UAT'})
    with TestClient(app) as client:
        authenticate(client)
        response = client.post('/installations', follow_redirects=False, data={
            'csrf': csrf(client.get('/')), 'name': 'Viya project', 'platform': 'viya4'},
            files=[('archive', ('cluster.tgz', main)), ('archive', ('capture.tgz', other))])
        assert response.status_code == 303
        url = response.headers['location']
        ident = url.split('/')[-1]
        wait_ready(client, ident)
        current = db.get(ident)
        assert current['customer'] == 'Example Customer' and current['environment'] == 'UAT'
        assert automatic_catalogue(current)
        assert not automatic_catalogue({'customer': 'Historic operator label', 'versions': []})
        extracted = current['extracted']
        assert 'SAS Visual Analytics' in extracted['facts']['software.products']['value']
        assert extracted['facts']['software.deployed_components']['value'] == 'sas-studio'
        assert 'JWT_PRIVATE_SENTINEL' not in json.dumps(extracted)
        assert client.get(url + '/reports/1').content.startswith(b'PK')
        for record, original in zip(current['collections'], (main, other), strict=True):
            assert client.get(url + '/collections/' + record['id']).content == original


def test_retry_saved_multitier_collections_after_optional_logo_failure(isolated_data, tmp_path, monkeypatch):
    from app import jobs
    from app.platforms.sas94 import logo_acquisition
    from app.web.application import worker

    monkeypatch.setattr(worker, 'start', lambda: None)
    site = 'https://www.example.com/'
    attempts = []

    def unavailable(url):
        attempts.append(url)
        raise logo_acquisition.LogoUnavailable('private detail')

    monkeypatch.setattr(logo_acquisition, '_site_logo', unavailable)
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        packages = sas_packages(tmp_path, 3, grid=False)
        response = client.post('/installations', data={'csrf': token, 'name': 'Retry', 'platform': 'sas94'},
                               files=[('archive', package) for package in packages])
        assert response.status_code == 200
        url = response.url.path
        ident = url.split('/')[-1]
        saved = db.get(ident)
        db.update(ident, state='error', stage='failed', error='Falha ao obter ou validar o logótipo do site oficial.')
        retry = client.post(url + '/generate', data={'csrf': token, 'revision': saved['revision'],
                                                     'identity.customer_website': site})
        assert retry.status_code == 200 and db.get(ident)['state'] == 'queued'
        jobs.process(ident)
        job = db.get(ident)
        assert attempts == [site]
        assert job['state'] == 'ready', job['error']
        assert job['collections'] == saved['collections']
        assert job['customer'] == 'Synthetic example' and job['topology'] == 'multi-tier'
        assert len(job['versions']) == 1
        detail = client.get(url)
        assert 'sem o logótipo do cliente' in detail.text and 'private detail' not in detail.text
        word = client.get(url + '/reports/1')
        assert word.status_code == 200
        from app.platforms.sas94.cover import ASSETS
        from PIL import Image, ImageChops
        with ZipFile(BytesIO(word.content)) as report:
            cover = Image.open(BytesIO(report.read('word/media/image4.png'))).convert('RGB')
        placeholder = Image.open(ASSETS/'customer-logo-missing-en.png').convert('RGB')
        assert cover.size == placeholder.size and ImageChops.difference(cover, placeholder).getbbox() is None
