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


def sas_packages(tmp_path, count):
    from .test_sas94_multihost_word import installation
    from app.platforms.sas94.evidence import _finish, validate_bundle
    originals = tmp_path/'synthetic-originals'
    combined, _ = installation(originals, count)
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


@pytest.mark.parametrize('topology,count',[('single',1),('multi-tier',3),('grid',5)])
def test_sas94_topologies_multi_collection_web_edit_word_history_without_excel(isolated_data,tmp_path,topology,count):
    packages=sas_packages(tmp_path,count)
    with TestClient(app) as client:
        authenticate(client);token=csrf(client.get('/'))
        result=client.post('/installations',data={'csrf':token,'platform':'sas94','topology':topology,
            'name':'Synthetic '+topology,'customer':'Synthetic example','environment':'TEST'},
            files=[('archive',(name,content,'application/zip')) for name,content in packages])
        assert result.status_code==200,result.text
        ident=str(result.url).split('/')[-1];wait_ready(client,ident)
        job=db.get(ident)
        assert len(job['collections'])==count and len(job['extracted']['hosts'])==count
        assert job['extracted']['_web_identity']['status']=='ready'
        version=job['versions'][0]
        first=client.get(f'/installations/{ident}/reports/1')
        assert first.status_code==200 and first.content.startswith(b'PK')
        provenance=client.get(f'/installations/{ident}/versions/1/provenance').json()
        assert provenance['validation']['machine_identity']['delivery_ready']
        assert provenance['validation']['architecture']['host_count']==count
        fields,records=fields_and_records(job)
        key=next(f.key for f in fields if f.key=='document.author')
        response=client.post(f'/installations/{ident}/save',data={'csrf':token,'revision':job['revision'],
            key:'Synthetic web answer','note:'+key:'Synthetic operator note'})
        assert response.status_code==200,response.text
        saved=db.get(ident)
        assert saved['answers'][key]['note']=='Synthetic operator note' and saved['generation']==1
        response=client.post(f'/installations/{ident}/generate',data={'csrf':token,'revision':saved['revision']})
        assert response.status_code==200;wait_ready(client,ident)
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
        with ZipFile(BytesIO(client.get(f'/installations/{ident}/reports/2').content)) as archive:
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
