"""Acceptance regressions for exact conflict rows and source-backed server labels."""
from copy import deepcopy
import hashlib
import json

from fastapi.testclient import TestClient
from lxml import html

from app import db
from app.main import app
from app.platform_service import fields_and_records, installation_summary
from app.platforms.sas94.architecture import ArchitectureData
from app.platforms.sas94.general_summary import SummaryData
from app.platforms.sas94.report import Resolver
from .support import authenticate
from .test_sas94_multihost_word import installation


KEY = 'servers[synthetic-1].summary.memory_ram'


def conflict_bundle(tmp_path):
    bundle, _ = installation(tmp_path/'originals', 2)
    captures = []
    for index, (host, gib, category) in enumerate([
            ('synthetic-1',128,'live_system'), ('synthetic-1',96,'live_system'),
            ('synthetic-2',64,'live_system'), ('synthetic-1',16,'software_order')]):
        path = tmp_path/f'capture-{index}.txt'
        path.write_text(f'{host}\nMemTotal: {gib} GiB\n')
        source = {'source_id':f'capture-{index}', 'path':str(path), 'line':2,
                  'locator':'MemTotal', 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                  'collected_at':'2026-12-10T00:00:00Z'}
        bundle['facts'].append({'id':f'memory-{index}', 'key':'system.memory.bytes',
            'value':gib*1024**3, 'status':'conflict' if index<2 else 'confirmed',
            'evidence_class':category, 'scope':{'host':host}, 'source':source})
        captures.append((path,source))
    bundle['_web_architecture'] = ArchitectureData(Resolver(bundle, {})).mapping()
    # Reproduce the persisted pre-correction row, without rerendering a Word.
    bundle['_web_coverage'] = {'fields':[{'field':KEY,'answer_key':KEY,
        'normalized_field':'servers[].summary.memory_ram','host':'synthetic-1',
        'section':'4.<servidor>.1 General Summary','value':None,'status':'conflict',
        'sources':[],'fact_ids':[],'method':'unresolved',
        'reason':'Conflicting host-bound observations require source/context selection.'}]}
    return bundle, captures


def test_native_conflict_keeps_only_exact_host_class_candidates_and_redacts(tmp_path):
    bundle, captures = conflict_bundle(tmp_path)
    bundle['facts'][-4]['source']['description'] = 'password=SYNTHETIC_PRIVATE_VALUE'
    before = deepcopy(bundle)
    record = SummaryData(Resolver(bundle, {})).resolve('memory_ram','synthetic-1')
    assert record['value'] is None and record['status']=='conflict'
    assert {c['value'] for c in record['candidates']} == {128*1024**3,96*1024**3}
    assert {s['sha256'] for s in record['sources']} == {source['sha256'] for _,source in captures[:2]}
    assert {c['source']['locator'] for c in record['candidates']} == {'MemTotal'}
    assert 'SYNTHETIC_PRIVATE_VALUE' not in json.dumps(record)
    assert bundle == before


def test_existing_saved_conflict_renders_both_values_and_hashes_in_exact_row(isolated_data,tmp_path):
    bundle, captures = conflict_bundle(tmp_path)
    answers={'document.author':{'value':'Synthetic author','note':'Retain this note','legacy_metadata':{'unchanged':True}}}
    with TestClient(app) as client:
        authenticate(client)
        with db.connect() as conn:
            owner=conn.execute('SELECT id FROM users').fetchone()[0]
        ident=db.create('preview-test','Existing synthetic Grid','existing.zip',owner_id=owner,
                        platform='sas94',customer='Synthetic example',environment='TEST',topology='multi-tier')
        db.update(ident,state='ready',extracted=bundle,answers=answers)
        before=deepcopy(db.get(ident))
        response=client.get('/installations/'+ident)
        assert response.status_code==200
        document=html.fromstring(response.text)
        row=document.xpath('//*[@id="evidence"]//tr[th[contains(.,"Memória RAM")]]')[0]
        text=row.text_content()
        assert '128 GiB' in text and '96 GiB' in text
        assert '64 GiB' not in text and '16 GiB' not in text
        assert 'Conflito' in text and 'Por confirmar' in text
        for path,source in captures[:2]:
            assert source['sha256'] in text and 'MemTotal' in text
            assert hashlib.sha256(path.read_bytes()).hexdigest()==source['sha256']
        assert db.get(ident)==before, 'A GET must not rewrite stored coverage/answers/history.'
        assert db.get(ident)['answers']==answers
        servers=document.xpath('//*[@id="sources"]//table')[-1].xpath('.//tbody/tr')
        assert 'synthetic-1.example.test' in servers[0].text_content()
        assert 'Metadata' in servers[0].text_content()
        assert 'Detetado' in servers[0].text_content() and 'Declarado pelo técnico' in servers[0].text_content()
        assert 'FQDN por confirmar' not in servers[0].text_content()


def test_server_mapping_rejects_ambiguous_identity_and_preserves_role_attribution(tmp_path):
    bundle, _ = conflict_bundle(tmp_path)
    native = bundle['_web_architecture']['hosts'][0]
    assert bundle['hosts'][0]['fqdn'] is None
    configured=deepcopy(native['roles'][0]);configured.update(value='Configured example',evidence_classes=['file_configuration'],evidence_state='configured')
    manual=deepcopy(native['roles'][0]);manual.update(value='Manual example',evidence_classes=['operator_assertion'],evidence_state='operator-declared')
    native['roles']=[configured,manual]
    before=deepcopy(bundle)
    summary=installation_summary({'platform':'sas94','extracted':bundle})
    host=summary['hosts'][0]
    assert host['fqdn']=='synthetic-1.example.test' and host['identity_status']=='observed'
    assert [r['display_status'] for r in host['role_records']]==['configured','operator-declared']
    assert bundle==before
    native['hostname'].update(value=None,status='conflict')
    host=installation_summary({'platform':'sas94','extracted':bundle})['hosts'][0]
    assert host['fqdn'] is None and host['identity_status']=='conflict'
    bundle['_web_architecture']['hosts'].append(deepcopy(native))
    host=installation_summary({'platform':'sas94','extracted':bundle})['hosts'][0]
    assert host['fqdn'] is None and host['identity_status']=='conflict' and not host['role_records']
    bundle.pop('_web_architecture')
    host=installation_summary({'platform':'sas94','extracted':bundle})['hosts'][0]
    assert host['fqdn'] is None and host['identity_status']=='missing' and not host['role_records']
