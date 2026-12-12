"""Deployment vault policy distinguishes explicit absence from failed queries."""
import json
import csv
from zipfile import ZipFile

import pytest
from lxml import etree

from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.platforms.sas94.remaining_data import RemainingData
from tests.test_sas94_key_configuration import sample
from tests.test_sas94_shell_files import parse, values


def backup_bundle(tmp_path, properties, cls='svrbakupevm', object_type='SoftwareComponent'):
    source=tmp_path/'backup.xml'
    root=etree.Element('GetMetadataObjects');objects=etree.SubElement(root,'Objects')
    component=etree.SubElement(objects,object_type,Id='B',ClassIdentifier=cls)
    note=etree.SubElement(etree.SubElement(component,'Notes'),'TextStore',Id='N')
    note.set('StoredText',properties)
    source.write_bytes(etree.tostring(root))
    return consolidate([sample(all_in_one=False),analyze_sources(source,client='Example',environment='TEST')])


def test_explicit_empty_common_vault_is_confirmed_absence(tmp_path):
    bundle=backup_bundle(tmp_path,'svrbakupevm.shared.vault.dir=\nsvrbakupevm.retention.period.days=47')
    result=RemainingData(Resolver(bundle,{})).backup()
    assert result[0]['value']=='Not configured — Local vaults are used'
    assert not result[0].get('highlight')
    assert result[0]['evidence_state']=='confirmed_absence'
    assert result[0]['sources']
    assert result[1]['value']=='47'
    path=tmp_path/'backup.docx';generate_report(bundle,path)
    with ZipFile(path) as archive:
        root=etree.fromstring(archive.read('word/document.xml'))
    row=next(r for r in root.findall('.//w:tr',NS) if 'Common Vault Location' in ''.join(r.itertext()))
    cell=row.findall('w:tc',NS)[1]
    assert 'Not configured — Local vaults are used' in ''.join(cell.itertext())
    assert not cell.findall('.//w:highlight',NS)


@pytest.mark.parametrize('properties,cls',[
    ('svrbakupevm.retention.period.days=30','svrbakupevm'),
    ('svrbakupevm.shared.vault.dir=','unrelated'),
    ('svrbakupevm.shared.vault.dir=@UNRESOLVED@','svrbakupevm'),
    ('svrbakupevm.shared.vault.dir=relative/vault','svrbakupevm'),
])
def test_missing_inaccessible_or_unresolved_vault_never_becomes_absent(tmp_path,properties,cls):
    row=RemainingData(Resolver(backup_bundle(tmp_path,properties,cls),{})).backup()[0]
    assert row['value'] is None
    assert row.get('highlight')


def test_explicit_central_vault_and_conflicting_absence(tmp_path):
    bundle=backup_bundle(tmp_path,'svrbakupevm.shared.vault.dir=/network/custom/Lev9')
    row=RemainingData(Resolver(bundle,{})).backup()[0]
    assert row['value']=='/network/custom/Lev9' and not row.get('highlight')
    bundle=backup_bundle(tmp_path,'svrbakupevm.shared.vault.dir=\nsvrbakupevm.shared.vault.dir=/network/custom/Lev9')
    row=RemainingData(Resolver(bundle,{})).backup()[0]
    assert row['status']=='conflict' and row.get('highlight')


@pytest.mark.parametrize('value',['','/network/vault'])
def test_common_vault_requires_software_component_owner(tmp_path,value):
    bundle=backup_bundle(tmp_path,'svrbakupevm.shared.vault.dir='+value,object_type='ServerComponent')
    row=RemainingData(Resolver(bundle,{})).backup()[0]
    assert row['value'] is None and row.get('highlight')


@pytest.mark.parametrize('value',['abc','-1','30 days','3.5',''])
def test_retention_requires_explicit_nonnegative_integer(tmp_path,value):
    row=RemainingData(Resolver(backup_bundle(tmp_path,'svrbakupevm.retention.period.days='+value),{})).backup()[1]
    assert row['value'] is None


def test_local_vault_projection_excludes_credentials_and_unrelated_settings():
    source='/synthetic/Lev8/Backup/BackupServer.ini'
    rows,raw=parse('''backupserver.vault.dir=/different/local/vault
backupserver.workspace.dir=/synthetic/Lev8/Backup
backupserver.tier.name=tier-special
backupserver.host.alias=node-a
pg.backup.list.db.names=PRIVATE_DATABASE_SENTINEL
scs.jdbc.password=PRIVATE_PASSWORD_SENTINEL
scs.jdbc.Url=PRIVATE_CONNECTION_SENTINEL
''','deployment_backup',source=source)
    selected=values(rows,'sas.deployment_backup')
    assert {(r['property'],r['value']) for r in selected}=={
        ('backupserver.vault.dir','/different/local/vault'),
        ('backupserver.workspace.dir','/synthetic/Lev8/Backup'),
        ('backupserver.tier.name','tier-special'),('backupserver.host.alias','node-a')}
    assert 'PRIVATE_' not in raw
    assert all(r['record_type']=='local_configuration' for r in selected)
    assert all(r['source']['sha256']=='a'*64 for r in rows[:-1])


@pytest.mark.parametrize('value',['@BASE@/Vault','$(unsafe)/Vault','relative/Vault','/safe/../other','/safe\x00vault'])
def test_local_vault_invalid_paths_are_not_projected(value):
    rows,_=parse('backupserver.vault.dir='+value+'\n','deployment_backup',source='/synthetic/Lev9/Backup/BackupServer.ini')
    assert not values(rows,'sas.deployment_backup')


@pytest.mark.parametrize('content_mode', ['extracts', 'original'])
def test_native_collector_collects_only_local_configuration(tmp_path, content_mode):
    from tests.test_sas94_allinone_discovery import put,records
    from tests.test_sas94_shell_entry import run,package,tools_path
    level=tmp_path/'site/Lev8'
    source=put(level,'Backup/BackupServer.ini','backupserver.vault.dir=/custom/shared-looking/local\nbackupserver.tier.name=tier8\npassword=PRIVATE_SENTINEL\n')
    put(level,'Backup/Vault/2026-11-04T01_00_00/private.bin','PRIVATE_PAYLOAD')
    result,output=run(tmp_path,'--skip-sas','--config-root',level,'--file-content',content_mode,
                      tools=tools_path(tmp_path,optional=('sha256sum',)))
    assert result.returncode==0,result.stderr
    directory,_,bundle=package(output)
    assert all(b'PRIVATE_SENTINEL' not in file.read_bytes() for file in directory.rglob('*') if file.is_file())
    originals = records(directory / 'evidence/original-files.jsonl')
    assert not any(row.get('source', {}).get('file') == str(source) for row in originals)
    selected=[f for f in bundle['facts'] if f['key']=='sas.deployment_backup']
    assert len(selected)==2
    assert all(f['source']['path']==str(source) for f in selected)
    assert 'PRIVATE_' not in json.dumps(bundle)
    model=RemainingData(Resolver(bundle,{}));row=model.backup()[0]
    assert row['value'] is None
    assert row['local_vaults']
    assert row['local_vaults'][0]['value']=='/custom/shared-looking/local'
    from app.platforms.sas94.product_repositories import RepositoryData
    repositories=RepositoryData(model.r).report_rows(selected[0]['scope']['host'])
    local=next(row for row in repositories if row['property']=='backupserver.vault.dir')
    assert local['product']=='SAS Deployment Backup and Recovery Tool — Local Vault'
    assert local['path']['value']=='/custom/shared-looking/local'
    assert not local['path'].get('highlight')


def local_bundle(*configurations):
    from app.platforms.sas94.evidence import _adapt_collection
    facts=[]
    for host,source,body in configurations:
        records,_=parse(body,'deployment_backup',host=host,source=source)
        facts.extend(records)
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
        'hostname':'node-a','facts':facts},{'path':'collector.json','sha256':'b'*64})


def test_conflicting_local_vaults_remain_visible_only_in_diagnostics():
    from app.platforms.sas94.product_repositories import RepositoryData
    bundle=local_bundle(('node-a','/synthetic/Lev8/Backup/BackupServer.ini',
        'backupserver.vault.dir=/one/Vault\nbackupserver.vault.dir=/other/Vault\n'))
    resolver=Resolver(bundle,{})
    local=RemainingData(resolver).backup()[0]['local_vaults']
    assert len(local)==1
    assert local[0]['status']=='conflict' and local[0]['value'] is None
    assert local[0]['candidates']==['/one/Vault','/other/Vault']
    assert len(local[0]['sources'])==2
    assert not any(row.get('property')=='backupserver.vault.dir'
        for row in RepositoryData(resolver).report_rows('node-a'))


def test_local_vaults_keep_distinct_hosts_and_configurations_without_assuming_existence():
    bundle=local_bundle(
        ('node-a','/synthetic/Lev8/Backup/BackupServer.ini','backupserver.vault.dir=/first/local\n'),
        ('node-a','/other/Lev2/Backup/BackupServer.ini','backupserver.vault.dir=/second/local\n'),
        ('node-b','/synthetic/Lev8/Backup/BackupServer.ini','backupserver.vault.dir=/third/local\n'))
    local=RemainingData(Resolver(bundle,{})).backup()[0]['local_vaults']
    assert {(r['host'],r['value']) for r in local}=={
        ('node-a','/first/local'),('node-a','/second/local'),('node-b','/third/local')}
    assert all(r['existence_verified'] is False and not r.get('highlight') for r in local)


@pytest.mark.parametrize('source',[
    '/synthetic/Lev8/Backup/Vault/2026-11-04T01_00_00/computeserver/Backup/BackupServer.ini',
    '/synthetic/Lev8/SASMeta/MetadataServer/Backups/2026-11-04T01_00_00/Backup/BackupServer.ini',
])
def test_snapshot_configuration_is_not_a_current_local_vault(source):
    bundle=local_bundle(('node-a',source,'backupserver.vault.dir=/historical/Vault\n'))
    assert not RemainingData(Resolver(bundle,{})).backup()[0]['local_vaults']


def test_absent_local_configuration_never_creates_a_default_vault():
    row=RemainingData(Resolver(sample(),{})).backup()[0]
    assert row['value'] is None and row['local_vaults']==[]


@pytest.mark.parametrize('query_type',['SoftwareComponent','ServerComponent'])
@pytest.mark.parametrize('owner,status,code,attribute,accepted',[
    ('svrbakupevm','ok','0','ReportProperty:svrbakupevm.shared.vault.dir',True),
    ('other','ok','0','ReportProperty:svrbakupevm.shared.vault.dir',False),
    ('svrbakupevm','not_available','0','ReportProperty:svrbakupevm.shared.vault.dir',False),
    ('svrbakupevm','ok','-1','ReportProperty:svrbakupevm.shared.vault.dir',False),
    ('svrbakupevm','ok','0','RepositoryPath:svrbakupevm.shared.vault.dir',False),
    ('svrbakupevm','ok','0','ReportProperty:svrbakupevm.retention.period.days',False),
])
def test_portable_successful_empty_property_preserves_absence_only_for_its_owner(tmp_path,owner,status,code,attribute,accepted,query_type):
    from tests.test_sas94_shell_sas import metadata_files,parse as parse_results,PREFIX
    from app.platforms.sas94.evidence import _adapt_collection
    files=metadata_files(tmp_path)
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(PREFIX+[query_type,'B','ClassIdentifier',owner,'0','ok'])
        writer.writerow(PREFIX+[query_type,'B',attribute,'',code,status])
    result,facts=parse_results('metadata',files,salvage=True)
    bundle=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
        'hostname':'node-a','facts':facts},{'path':'collector.json','sha256':'b'*64})
    row=RemainingData(Resolver(bundle,{})).backup()[0]
    accepted=accepted and query_type=='SoftwareComponent'
    assert (row['value']=='Not configured — Local vaults are used') is accepted
    if accepted:
        assert row['sources'] and not row.get('highlight')
    else:
        assert row['value'] is None and row.get('highlight')


def test_chapter_ten_displays_the_configured_local_vault_for_each_host():
    from app.platforms.sas94.remaining_sections import render
    bundle = local_bundle(('node-a','/one/Backup/BackupServer.ini','backupserver.vault.dir=/local/a\n'),
                          ('node-b','/two/Backup/BackupServer.ini','backupserver.vault.dir=/local/b\n'))
    nodes, mapping = render('backup', RemainingData(Resolver(bundle,{})))
    table = next(node for node in nodes if node.tag.endswith('}tbl'))
    text = ''.join(table.itertext())
    assert 'Local Vault Location (configured) — node-a/local/a' in text
    assert 'Local Vault Location (configured) — node-b/local/b' in text
    assert not any(c['existence_verified'] for c in mapping['cells'] if c.get('vault_type')=='local')
