"""Effective accounts require stable process identity and exact source binding."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shlex
import subprocess
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from app.platforms.sas94.service_runtime import _matches
from tests.test_sas94_service_instances import CONTROLLER, INSTANCE, MID
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, WHEN, model


SOURCE = Path(__file__).resolve().parents[1] / 'collectors/sas94'


def observation(**changes):
    value = dict(pid=321, start_ticks='54321', effective_uid=1234,
                 effective_user='web-service', binding_kind='directory',
                 binding_path=str(Path(INSTANCE).parent.parent), process_name='java',
                 identity_stable=True, observation_basis='selected_proc_fields_and_ps_effective_identity')
    value.update(changes)
    return {'key':'sas.service.runtime_identity', 'value':value, 'host':'node-a',
            'status':'confirmed', 'evidence_class':'live_process_identity',
            'source':{'file':'collection/services/process-identities.tsv', 'sha256':'f'*64,
                      'collected_utc':WHEN, 'line':1}}


def data_for(*facts):
    return model({MAIN:'start_servers()\n{\n'+MID+' start\n}\n'+DISPATCH, MID:CONTROLLER+DISPATCH},
                 {INSTANCE:'b'*64}, extra_facts=facts)


def selected(data):
    return next(r for r in data.services('node-a') if r['script']['value']==INSTANCE)


def test_observed_effective_account_is_bound_to_exact_service_and_capture():
    data = data_for(observation())
    row = selected(data)
    assert row['run_as']['value'] == 'web-service'
    assert row['run_as']['mapping_basis'] == 'observed_effective_process_identity'
    assert not row['run_as']['highlight']
    assert row['run_as']['configured_account_verified'] is False
    assert row['run_as']['runtime_observations'][0]['start_ticks'] == '54321'
    assert row['depends_on']['value'] is None


@pytest.mark.parametrize('change', ['host','time','hash','catalog','package','uid','unstable','path','process','basis'])
def test_unbound_or_unstable_identity_cannot_supply_run_as(change):
    fact=observation()
    if change=='host':fact['host']='node-b'
    elif change=='time':fact['source']['collected_utc']='2025-01-01T00:00:00Z'
    elif change=='hash':fact['source']['sha256']=None
    elif change=='uid':fact['value']['effective_uid']=True
    elif change=='unstable':fact['value']['identity_stable']=False
    elif change=='path':fact['value']['binding_path']+='/other'
    elif change=='process':fact['value']['process_name']='unrelated'
    elif change=='basis':fact['value']['observation_basis']='PID-only join'
    data=data_for(fact)
    if change in {'catalog','package'}:
        source=next(s for s in data.r.bundle['sources'] if s['path']=='collection/services/process-identities.tsv')
        if change=='catalog':source['sha256']='c'*64
        else:source['package']={**source['package'],'sha256':'c'*64}
    assert selected(data)['run_as']['value'] is None


def test_conflicting_effective_users_remain_unresolved_without_tainting_script():
    one,two=observation(),observation(pid=322,effective_uid=1235,effective_user='other-user')
    two['source']['line']=2
    row=selected(data_for(one,two))
    assert row['run_as']['status']=='conflict' and row['run_as']['value'] is None
    assert not row['script']['highlight']


def test_one_process_with_conflicting_component_bindings_cannot_supply_account():
    first, other = observation(), observation(binding_path='/other/instance')
    other['source']['line'] = 2
    assert selected(data_for(first, other))['run_as']['value'] is None


def test_component_specific_paths_do_not_join_unrelated_processes():
    script='/custom/Lev7/SASMeta/MetadataServer/MetadataServer.sh'
    cfg=dict(binding_kind='config',binding_path='/custom/Lev7/SASMeta/MetadataServer/sasv9.cfg',process_name='sas')
    assert not _matches(script,cfg)
    assert not _matches(script,{**cfg,'process_name':'objspawn'})
    assert not _matches(script,{**cfg,'binding_path':'/custom/Lev7/SASMeta/MetadataServer/unrelated.cfg'})
    assert not _matches(script,{**cfg,'binding_path':'/custom/Lev7/Other/sasv9.cfg'})
    assert not _matches(script,{**cfg,'process_name':'java'})
    env='/custom/Lev7/Web/SASEnvironmentManager/server-8.2/bin/hq-server.sh'
    assert _matches(env,dict(binding_kind='directory',binding_path='/custom/Lev7/Web/SASEnvironmentManager/server-8.2/hq-engine/hq-server',process_name='java'))


def shell_functions():
    text=(SOURCE/'discovery_sas94.sh').read_text()
    return text[text.index('discovery_process_fingerprint() {'):text.index('discovery_service_batch() {')]


def test_collector_fingerprint_reads_start_time_and_effective_not_real_uid(tmp_path):
    process=tmp_path/'321';process.mkdir()
    (process/'stat').write_text('321 (name with ) bracket) S '+' '.join(['0']*18+['98765'])+'\n')
    (process/'status').write_text('Name:\tsynthetic\nUid:\t1\t2222\t3\t4\n')
    result=subprocess.run(['/bin/sh'],input=shell_functions()+'\ndiscovery_process_fingerprint 321 '+shlex.quote(str(tmp_path)),text=True,capture_output=True,check=True)
    assert result.stdout=='98765 2222\n'


@pytest.mark.parametrize('before,after,account,expected',[
    ('98765 2222','98765 2222',' 2222 service-user',True),
    ('98765 2222','98766 2222',' 2222 service-user',False),
    ('98765 2222','98765 2223',' 2222 service-user',False),
    ('98765 2222','98765 2222',' 2223 service-user',False),
    ('','98765 2222',' 2222 service-user',False),
    ('98765 2222','98765 2222',' 2222 unsafe;name',False),
    ('98765 2222','98765 2222',' 2222 truncated+',False),
])
def test_collector_identity_projection_rejects_pid_reuse_and_uid_races(before,after,account,expected):
    args=['321',before,after,account,'directory','/custom/Lev7/Web/WebAppServer/SASServer8_2','java']
    command=shell_functions()+'\ndiscovery_process_identity '+' '.join(map(shlex.quote,args))
    result=subprocess.run(['/bin/sh'],input=command,text=True,capture_output=True,check=True,
                          env={**os.environ,'JSON_AWK':str(SOURCE/'sas94_json.awk')})
    assert bool(result.stdout)==expected
    if expected:
        assert result.stdout=='321\t98765\t2222\tservice-user\tdirectory\t/custom/Lev7/Web/WebAppServer/SASServer8_2\tjava\n'


def test_hashed_sanitized_process_projection_is_importable(tmp_path):
    private=tmp_path/'private';private.mkdir()
    output=tmp_path/'output';output.mkdir()
    raw='321\t98765\t2222\tservice-user\tdirectory\t/custom/Lev7/Web/WebAppServer/SASServer8_2\tjava\n'
    (private/'service-runtime-identities.tsv').write_text(raw)
    script=shell_functions()+'''
hash_file() { HASH=$(sha256sum < "$1"); HASH=${HASH%% *}; }
append_facts() { cat "$2" >> "$1"; }
discovery_runtime_account_facts
'''
    subprocess.run(['/bin/sh'],input=script,text=True,capture_output=True,check=True,env={**os.environ,
                   'S94_PRIVATE':str(private),'OUT':str(output),'JSON_AWK':str(SOURCE/'sas94_json.awk'),
                   'FACT_HOST':'node-a','STARTED':WHEN})
    fact=json.loads((output/'collection/services/facts.jsonl').read_text())
    assert fact['source']['line']==1 and len(fact['source']['sha256'])==64
    assert fact['value']['effective_user']=='service-user'
    assert fact['evidence_class']=='live_process_identity'
    assert (output/'collection/services/process-identities.tsv').read_text()==raw


def test_actual_docx_contains_effective_account_without_unrelated_highlighting(tmp_path):
    output=tmp_path/'effective-account.docx'
    generate_report(data_for(observation()).r.bundle,output)
    with ZipFile(output) as package:
        document=etree.fromstring(package.read('word/document.xml'))
    row=next(r for r in document.findall('.//w:tr',NS) if [text_of(c).strip() for c in r.findall('w:tc',NS)][1:2]==[INSTANCE])
    cells=row.findall('w:tc',NS)
    assert text_of(cells[3]).strip()=='web-service'
    assert not any(c.findall('.//w:highlight',NS) for c in cells[:4])
    assert text_of(cells[4]).strip()==''
