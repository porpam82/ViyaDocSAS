"""Cross-platform review regressions: decisions must affect the actual delivery."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from lxml import etree

from app.platforms.sas94.architecture import ArchitectureData
from app.platforms.sas94.evidence import _adapt_collection, add_manual_answers, consolidate
from app.platforms.sas94.host_identity import load_identities, review
from app.platforms.sas94.report import Resolver, generate_report
from app.platforms.sas94.remaining_sections import mapped_record
from app.platforms.sas94.remaining_data import RemainingData
from .test_sas94_multihost_word import installation


def document_text(path):
    with ZipFile(path) as archive:
        root=etree.fromstring(archive.read('word/document.xml'))
    return ''.join(root.itertext())


def test_manual_specialized_rows_and_observed_decision_reach_actual_word(tmp_path):
    bundle,identity=installation(tmp_path/'originals',1)
    # Optional repository/log rows are intentionally omitted without a useful
    # location. Exercise editing against genuine host-bound synthetic evidence.
    # Keep active component evidence outside the reserved originals tree.
    component_root=tmp_path/'config'/'Lev7'/'Finance'/'WorkspaceServer'
    component_root.mkdir(parents=True)
    marker=component_root/'sasv9.cfg'
    marker.write_text('bihpgrdc.autoload.dir=/synthetic/autoload\n')
    logging=component_root/'logconfig.xml'
    logging.write_text('<logging><appender name="File"><param name="FileNamePattern" value="/synthetic/logs/session_%d.log"/></appender></logging>')
    marker_hash=hashlib.sha256(marker.read_bytes()).hexdigest()
    def fact(key,value,path):
        return {'key':key,'value':value,'host':'synthetic-1','status':'confirmed',
                'evidence_class':'component_discovery' if key=='sas.components' else 'file_configuration',
                'source':{'file':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'line':1}}
    extra=_adapt_collection({'schema':'sas94-collection-v1','client':'Synthetic example',
        'environment':'TEST','hostname':'synthetic-1','facts':[
            fact('sas.components',{'type':'workspace_server','locality':'local',
                'identification_status':'identified','paths':{'root':str(component_root)},
                'files':[{'path':str(marker),'kind':'file','lifecycle':'runtime','sha256':marker_hash}]},marker),
            fact('sas.configuration',{'key':'bihpgrdc.autoload.dir','value':'/synthetic/autoload'},marker),
            fact('sas.log_locations',{'path':'/synthetic/logs/session_%d.log','appender':'File',
                'property':'FileNamePattern','record_type':'configured_file'},logging)]},
        {'path':'synthetic-specialized-rows.json','sha256':marker_hash})
    bundle=consolidate([bundle,extra])
    baseline=generate_report(bundle,tmp_path/'baseline.docx',identity_manifest=identity)
    fields=baseline['coverage']['fields']
    answers={}
    patterns=['configuration_files.item.path','repositories.item.path','logs.item.path']
    expected=[]
    for index,pattern in enumerate(patterns):
        rows=[row for row in fields if pattern in row['field']]
        keys=[row['answer_key'] for row in rows]
        assert len(keys)==len(set(keys)), 'Different visible table rows need different editable keys.'
        value=f'/synthetic/reviewed-path-{index}'
        answers[keys[0]]={'value':value,'note':'Explicit synthetic operator correction','decision':'manual'}
        expected.append(value)
    answers['document.author']={'value':'Synthetic Independent Reviewer','note':'Document control'}
    answers['servers[synthetic-1].summary.operating_system']={
        'value':'Rejected synthetic operating system','decision':'observed','note':'Use the captured operating system.'}
    answers['deployment.topology']={'value':'Multi-Machine Deployment','decision':'manual',
                                    'note':'Operator declares additional machines outside this partial collection.'}
    result=generate_report(bundle,tmp_path/'edited.docx',identity_manifest=identity,manual_answers=answers)
    text=document_text(tmp_path/'edited.docx')
    assert all(value in text for value in expected)
    assert 'Synthetic Independent Reviewer' in text
    assert 'Rejected synthetic operating system' not in text
    assert 'Red Hat Enterprise Linux' in text
    assert result['architecture_mapping']['deployment']['value']=='Multi-Machine Deployment'
    assert result['architecture_mapping']['deployment']['status']=='provided'
    assert result['validation']['machine_identity']['delivery_ready']
    observed=next(row for row in result['coverage']['fields'] if row['field']=='servers[synthetic-1].summary.operating_system')
    assert observed['resolution']['type']=='explicit_observed_resolution'
    assert observed['resolution']['rejected_manual']['note']=='Use the captured operating system.'
    for key in [k for k in answers if '@row:' in k]:
        actual=next(row for row in result['coverage']['fields'] if row.get('answer_key')==key)
        assert actual['value']==answers[key]['value'] and actual['status']=='provided'
        assert actual['resolution']['previous']['status'] in {'not_found','inferred','confirmed','provided'}


def test_unresolved_decision_and_physical_identity_cannot_be_relabelled_confirmed(tmp_path):
    bundle,_=installation(tmp_path/'originals',1)
    key='servers[synthetic-1].summary.operating_system'
    resolver=Resolver(bundle,{key:{'value':'Another system','decision':'unresolved','note':'Still under review.'}})
    result=resolver.resolve(key,{'host':'synthetic-1'})
    assert result['status']=='conflict' and result['resolution']['manual']['value']=='Another system'
    identity='servers[synthetic-1].summary.machine_name'
    resolver=Resolver(bundle,{identity:{'value':'invented.example.test','decision':'manual','note':'Not original evidence.'}})
    result=resolver.resolve(identity,{'host':'synthetic-1'})
    assert result['value']=='synthetic-1.example.test'
    assert result['status']=='conflict' and result['resolution']['type']=='identity_evidence_required'


def test_single_machine_edit_cannot_hide_multiple_observed_hosts(tmp_path):
    from app.platforms.sas94.deployment import DeploymentData
    bundle,_=installation(tmp_path/'originals',3)
    resolver=Resolver(bundle,{'deployment.topology':{'value':'Single Machine Deployment','decision':'manual','note':'Incorrect declaration'}})
    result=DeploymentData(resolver).resolve('deployment.topology')
    assert result['status']=='conflict'
    assert len(result['automatic_evidence']['observed_sas_machines'])==3


def test_manual_roles_keep_prior_observations_and_unknown_scope_fails(tmp_path):
    bundle,_=installation(tmp_path/'originals',3)
    modified=add_manual_answers(bundle,{'web.roles':{'value':['grid-controller','compute'],
        'host':'synthetic-1','status':'confirmed','note':'Operator role correction'}},actor='reviewer')
    mapping=ArchitectureData(Resolver(modified,{})).mapping()
    host=next(row for row in mapping['hosts'] if row['hostname']['value']=='synthetic-1.example.test')
    assert {row['value'] for row in host['roles']}=={'Grid Control','Compute'}
    assert all(row['evidence_state']=='operator-declared' for row in host['roles'])
    assert any(original['value']==['metadata'] for original in host['roles'][0]['resolution']['previous'])
    invalid=add_manual_answers(bundle,{'web.roles':{'value':['compute'],'host':'unverified-host',
        'status':'confirmed','note':'Unsupported scope'}},actor='reviewer')
    with pytest.raises(ValueError,match='unknown/ambiguous'):
        ArchitectureData(Resolver(invalid,{})).mapping()


def test_remaining_row_keys_survive_reorder_and_observed_keeps_row_evidence(tmp_path):
    bundle,_=installation(tmp_path/'originals',1)
    model=RemainingData(Resolver(bundle,{}))
    row={'port':{'value':'8591','status':'confirmed','sources':[{'path':'synthetic.properties','line':7}],'fact_ids':['port-a']}}
    first=mapped_record(model,'ports',0,'port',row['port'],'synthetic-1',row_identity=row)
    moved=mapped_record(model,'ports',9,'port',row['port'],'synthetic-1',row_identity=row)
    assert first['answer_key']==moved['answer_key']
    model.r.manual[first['answer_key']]={'value':'1234','decision':'observed','note':'Retain source port.'}
    selected=mapped_record(model,'ports',9,'port',row['port'],'synthetic-1',row_identity=row)
    assert selected['value']=='8591' and selected['sources']==row['port']['sources']
    assert selected['resolution']['rejected_manual']['value']=='1234'


def test_published_identity_evidence_and_diagram_paths_survive_atomic_rename(isolated_data,tmp_path):
    from app import db, jobs
    from .test_web_platforms import sas_packages
    packages=sas_packages(tmp_path/'inputs',1)
    name,raw=packages[0]
    ident=db.create('review-workspace','Synthetic reviewed publication',name,platform='sas94',
                    customer='Synthetic example',environment='TEST',topology='single')
    folder=isolated_data/ident/'input'
    folder.mkdir(parents=True)
    (folder/'input.zip').write_bytes(raw)
    db.update(ident,state='queued',collections=[{'id':'source-one','stored':'input.zip','name':name,
              'sha256':hashlib.sha256(raw).hexdigest(),'active':True,'platform':'sas94'}])
    jobs.process(ident)
    job=db.get(ident)
    assert job['state']=='ready'
    version=job['versions'][0]
    root=isolated_data/ident/'reports'/Path(version['filename']).parent
    manifest=Path(job['extracted']['_web_identity']['manifest'])
    manifest=manifest if manifest.is_absolute() else root/manifest
    assert manifest.is_file(), 'Publication must retain a usable path to verified original identity evidence.'
    assert load_identities(manifest)
    artifacts=json.loads((root/'engine-architecture_artifacts.json').read_text())
    svg=Path(artifacts['svg']);svg=svg if svg.is_absolute() else root/svg
    assert svg.is_file()
    assert review(manifest,'TEST',root/'report.docx',svg)['status']=='passed'
    for payload in ('provenance.json','engine-architecture_artifacts.json','engine-validation.json'):
        assert '/attempts/' not in (root/payload).read_text(), 'Published references must not target a removed staging directory.'
    stored=json.loads((root/'manifest.json').read_text())
    assert all(hashlib.sha256((root/item['path']).read_bytes()).hexdigest()==item['sha256'] for item in stored['files'])


def test_unclaimed_historical_originals_and_versions_are_not_exposed_by_routes(isolated_data):
    from app import db
    from app.main import app
    from fastapi.testclient import TestClient
    from .support import authenticate
    ident=db.create('unclaimed-legacy','Unclaimed installation','original.tgz')
    root=isolated_data/ident
    (root/'input').mkdir(parents=True)
    (root/'reports').mkdir()
    (root/'input/archive.tgz').write_bytes(b'SYNTHETIC RESTRICTED ORIGINAL')
    (root/'input/old.html').write_text('SYNTHETIC RESTRICTED ATTACHMENT')
    (root/'reports/old.docx').write_bytes(b'SYNTHETIC RESTRICTED HISTORY')
    (root/'reports/v1-provenance.json').write_text('{}')
    db.update(ident,state='ready',attachments={'deployment':{'stored':'old.html','name':'old.html'}})
    with db.connect() as conn:
        conn.execute('INSERT INTO versions (installation_id,number,created_at,filename,unresolved,answers) VALUES (?,?,?,?,?,?)',
                     (ident,1,db.now(),'old.docx',0,'{}'))
    with TestClient(app) as client:
        authenticate(client)
        for suffix in ('original','attachments/deployment','reports/1','versions/1/provenance','answers.json'):
            response=client.get(f'/installations/{ident}/{suffix}')
            assert response.status_code==404 and b'SYNTHETIC RESTRICTED' not in response.content
    assert (root/'input/archive.tgz').read_bytes()==b'SYNTHETIC RESTRICTED ORIGINAL'


def test_two_appended_rows_in_each_native_table_survive_word_and_keep_scope(tmp_path):
    from app.platforms.sas94.web_editing import web_row_schemas,row_schema
    bundle,identity=installation(tmp_path/'originals',1)
    answers={};expected=[]
    for table in web_row_schemas(bundle):
        schema=row_schema(bundle,table['id'],'synthetic-1' if table['scope']=='host' else None)
        for index in range(2):
            ident='manual-'+str(index+1).zfill(32)
            for column in schema['columns']:
                value=f'Synthetic-{table["id"]}-{column["column"]}-{index}'
                if column['column'] in {'path','directory','script','location'}:
                    value='/synthetic/'+value
                if table['id']=='ports' and column['column']=='port':value=str(8591+index)
                if table['id']=='urls' and column['column']=='url':value=f'https://synthetic{index}.example.test/SASStudio/'
                if table['id']=='urls' and column['column']=='product':value=f'Synthetic-URL-label-{index}'
                key=column['field']+'@row:'+ident
                answers[key]={'value':value,'note':'Explicit additional row supplied by operator','provided_by':'reviewer','decision':'manual'}
                expected.append((key,value))
    result=generate_report(bundle,tmp_path/'additional-rows.docx',manual_answers=answers,identity_manifest=identity)
    text=document_text(tmp_path/'additional-rows.docx')
    records={row.get('answer_key',row['field']):row for row in result['coverage']['fields']}
    for key,value in expected:
        assert key in records, key
        assert records[key]['value']==value, key
        assert records[key]['status']=='provided', key
        assert value in text, key
    assert result['validation']['machine_identity']['delivery_ready']
    assert len(result['architecture_mapping']['hosts'])==1  # Manual table rows never invent machines.
    with pytest.raises(ValueError,match='source-identified'):
        row_schema(bundle,'services','unknown-host')
    with pytest.raises(ValueError,match='Unknown'):
        row_schema(bundle,'invented-table')


def test_empty_added_row_remains_visible_missing_and_standard_fields_are_readonly(tmp_path):
    from app.platforms.sas94.web_editing import row_schema,appended_rows
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.remaining_sections import render
    bundle,_=installation(tmp_path/'originals',1)
    schema=row_schema(bundle,'services','synthetic-1')
    answers={column['field']+'@row:manual-'+'b'*32:{'value':'','note':'Row created for completion'} for column in schema['columns']}
    resolver=Resolver(bundle,answers)
    rows=appended_rows(resolver,'services','synthetic-1')
    assert len(rows)==1 and all(record['status']=='not_found' for record in rows[0]['cells'].values())
    nodes,mapping=render('services',RemainingData(resolver),'synthetic-1')
    assert len(mapping['cells'])==len(schema['columns'])
    assert all(row['answer_key'] in answers for row in mapping['cells'])
