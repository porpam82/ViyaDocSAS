"""Library paths keep explicit context, source-chain and field-level evidence."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import _adapt_collection, _finish, analyze_sources, consolidate, validate_bundle
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_key_configuration import sample
from tests.test_sas94_shell_files import parse


ROOT = '/synthetic/Lev7'


def parse_startup(content, path, host='node-a'):
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(content.encode()))}):
        return parse(content,'shell_env',source=path,host=host)[0]


def startup_scripts(context='Finance', *, root=ROOT):
    folder=root+'/'+context
    return {
        root+'/level_env.sh': 'LEVEL_ROOT="'+root+'"\n. $LEVEL_ROOT/level_env_usermods.sh\nif [ -f $LEVEL_ROOT/hadoop_env.sh ]; then\n. $LEVEL_ROOT/hadoop_env.sh\nfi\n',
        root+'/level_env_usermods.sh': 'CONTEXT_USERMODS_OPTIONS=\n',
        folder+'/appservercontext_env.sh': 'if [ -f `dirname $0`/../level_env.sh ]; then\n. `dirname $0`/../level_env.sh\nelse\n. `dirname $0`/../../level_env.sh\nfi\nAPPSERVER_ROOT=$LEVEL_ROOT/'+context+'\n. $APPSERVER_ROOT/appservercontext_env_usermods.sh\ncd $APPSERVER_ROOT\n',
        folder+'/appservercontext_env_usermods.sh': 'CONTEXT_USERMODS_OPTIONS=\n',
        folder+'/WorkspaceServer/WorkspaceServer.sh': '. `dirname $0`/../appservercontext_env.sh\nCONFIGDIR=$APPSERVER_ROOT/WorkspaceServer\n. $CONFIGDIR/WorkspaceServer_usermods.sh\nexec $SAS_COMMAND "$@"\n',
        folder+'/WorkspaceServer/WorkspaceServer_usermods.sh': 'USERMODS_OPTIONS="-memsize 2G"\n',
    }


def startup_facts(context='Finance', *, root=ROOT, host='node-a', change=None, replace=None):
    folder=root+'/'+context
    scripts=startup_scripts(context,root=root)
    if change=='dynamic':scripts[folder+'/appservercontext_env_usermods.sh']='APPSERVER_ROOT=$(arbitrary-command)\n'
    if change=='custom':scripts[folder+'/appservercontext_env_usermods.sh']='APPSERVER_ROOT="/alternate/'+context+'"\n'
    if change=='missing_override':del scripts[folder+'/WorkspaceServer/WorkspaceServer_usermods.sh']
    if replace:
        scripts.update({folder+'/'+path:content for path,content in replace.items()})
    facts=[]
    for path, content in scripts.items():
        for fact in parse_startup(content,path,host):
            if fact['key']!='sas.library_startup':continue
            fact['source']['sha256']=hashlib.sha256(content.encode()).hexdigest()
            if path.endswith('/WorkspaceServer.sh') and fact['value']['kind']=='assessment':
                fact['value'].update(context_level_file_present=False,level_hadoop_file_present=False)
            facts.append(fact)
    return facts


def model(tmp_path, *, facts=None, second=False, working=None, paths=('Data',), connection=False,
          xml_transform=None, startup_package='d'*64):
    objects=[]
    for suffix, context in [('', 'Finance')]+([('B','Research')] if second else []):
        dirs=''.join(f'<Directory Id="P{suffix}{i}" DirectoryName="{path}" IsRelative="0"/>' for i,path in enumerate(paths))
        props=f'<Property PropertyName="Command" DefaultValue="{ROOT}/{context}/WorkspaceServer/WorkspaceServer.sh"/>'
        if working:props+=f'<Property PropertyName="WorkingDirectory" DefaultValue="{working}/{context}"/>'
        objects.append(f'''<SASLibrary Id="L{suffix}" Name="{context} - DATA" Engine="BASE">
          <DeployedComponents><ServerContext Id="C{suffix}"/></DeployedComponents><UsingPackages>{dirs}</UsingPackages></SASLibrary>
          <ServerContext Id="C{suffix}" Name="{context}"><UsingComponents><LogicalServer Id="G{suffix}"/></UsingComponents></ServerContext>
          <LogicalServer Id="G{suffix}"><UsingComponents><ServerComponent Id="S{suffix}"/></UsingComponents></LogicalServer>
          <ServerComponent Id="S{suffix}" ClassIdentifier="440196d4-90f0-11d0-9f41-00a024bb830c">
            <AssociatedMachine><Machine Id="M{suffix}" DNSName="node-a"/></AssociatedMachine><Properties>{props}</Properties></ServerComponent>''')
    if connection:
        objects.append('''<SASLibrary Id="DB" Name="Warehouse" Engine="ORACLE"><UsingPackages><DatabaseSchema Id="SC" SchemaName="REPORTING"/></UsingPackages><LibraryConnection><SASClientConnection Id="CON" RemoteAddress="db.synthetic.example" Port="1521" Service="WAREHOUSE"/></LibraryConnection></SASLibrary><DatabaseCatalog Id="CAT" Name="Analytics"><DataPackages><DatabaseSchema Id="SC"/></DataPackages></DatabaseCatalog>''')
    xml='<GetMetadataObjects><Objects>'+''.join(objects)+'</Objects></GetMetadataObjects>'
    path=tmp_path/'metadata.xml';path.write_text(xml_transform(xml) if xml_transform else xml)
    metadata=analyze_sources(path,client='Example',environment='TEST')
    if facts is None:facts=startup_facts()+ (startup_facts('Research') if second else [])
    facts=list({json.dumps(f,sort_keys=True):f for f in facts}.values())
    collection=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a',
        'collection_id':'library-synthetic','facts':facts},{'path':'synthetic.zip','sha256':startup_package})
    # These synthetic XML snapshots and startup projections represent one
    # Collector archive; source bytes retain independent hashes.
    for source in metadata['sources']:source['package']={'path':'synthetic.zip','sha256':'d'*64}
    _finish(metadata)
    assert validate_bundle(metadata)['passed'],validate_bundle(metadata)
    assert validate_bundle(collection)['passed'],validate_bundle(collection)
    return RemainingData(Resolver(consolidate([sample(all_in_one=False),metadata,collection]),{}))


def test_complete_source_chain_resolves_distinct_application_contexts(tmp_path):
    data=model(tmp_path,second=True)
    before=deepcopy(data.r.bundle)
    rows={r['name']['value']:r for r in data.libraries()}
    assert rows['Finance - DATA']['location']['value']==ROOT+'/Finance/Data'
    assert rows['Research - DATA']['location']['value']==ROOT+'/Research/Data'
    assert not rows['Finance - DATA']['location'].get('highlight')
    assert data.r.bundle==before


@pytest.mark.parametrize('change',['dynamic','missing_override','other_host','missing_presence'])
def test_unproved_source_chain_preserves_confirmed_relative_path(tmp_path,change):
    facts=startup_facts(host='node-b' if change=='other_host' else 'node-a',change=change)
    if change=='missing_presence':
        for f in facts:
            f['value'].pop('context_level_file_present',None)
    row=model(tmp_path,facts=facts).libraries()[0]
    assert row['location']['value']=='Data'
    assert not row['location'].get('highlight')
    assert row['location']['status']=='confirmed'
    assert row['location']['locations'][0]['path_kind']=='configured_relative'


def test_metadata_working_directory_resolves_only_owning_server(tmp_path):
    rows=model(tmp_path,facts=[],second=True,working='/custom/start',paths=('Data/valib',)).libraries()
    assert {r['location']['value'] for r in rows}=={'/custom/start/Finance/Data/valib','/custom/start/Research/Data/valib'}


@pytest.mark.parametrize('working',['Data','$UNESTABLISHED_ROOT'])
def test_unsupported_working_directory_override_does_not_fall_back_to_launcher(tmp_path,working):
    row=model(tmp_path,working=working).libraries()[0]
    assert row['location']['value']=='Data'
    assert not row['location'].get('highlight')


def test_duplicate_directories_collapse_but_distinct_locations_and_connections_survive(tmp_path):
    rows={r['name']['value']:r for r in model(tmp_path,paths=('/data/one','/data/one','/data/two'),connection=True).libraries()}
    assert rows['Finance - DATA']['location']['value']=='/data/one\n/data/two'
    connection=rows['Warehouse']['location']['value']
    assert all(text in connection for text in ('Host: db.synthetic.example','Port: 1521','Service: WAREHOUSE','Schema: REPORTING','Database: Analytics'))
    assert rows['Warehouse']['engine']['value']=='ORACLE'


def test_actual_library_word_header_width_and_highlight(tmp_path):
    data=model(tmp_path,facts=[])
    output=tmp_path/'libraries.docx';generate_report(data.r.bundle,output)
    with ZipFile(output) as archive:document=etree.fromstring(archive.read('word/document.xml'))
    table=next(t for t in document.findall('.//w:tbl',NS) if 'Location/Connection' in text_of(t.findall('w:tr',NS)[0]))
    headers=[text_of(c).strip() for c in table.findall('w:tr',NS)[0].findall('w:tc',NS)]
    assert headers==['SAS Library','SAS Engine','Location/Connection']
    row=next(r for r in table.findall('w:tr',NS)[1:] if 'Finance - DATA' in text_of(r))
    assert not row.findall('.//w:highlight',NS)
    assert [int(c.get('{'+NS['w']+'}w')) for c in table.findall('w:tblGrid/w:gridCol',NS)][0]>2500
    _,mapping=render('libraries',data)
    assert tuple(mapping['layout']['column_percentages'].values())==(32,14,54)


def test_known_schema_does_not_hide_an_unresolved_library_connection(tmp_path):
    data=model(tmp_path,connection=True,xml_transform=lambda xml: xml.replace('Port="1521"','Port="unresolved"'))
    row=next(row for row in data.libraries() if row['name']['value']=='Warehouse')
    assert row['location']['value']=='Schema: REPORTING\nDatabase: Analytics\nTo be confirmed'
    assert row['location']['status']=='partial'
    assert not row['location']['highlight']
    assert len(row['location']['unresolved_locations'])==1
    assert any(issue.get('connection_id') for issue in data.issues)
    output=tmp_path/'partial-connection.docx'
    result=generate_report(data.r.bundle,output)
    assert result['validation']['document_validation']['publication_status']=='valid_draft'


@pytest.mark.parametrize('raw',['cd $(touch /never-execute)','APPSERVER_ROOT=`arbitrary-command`','cat <<EOF\ncd /bad\nEOF','function a() { cd /bad; }'])
def test_startup_projection_refuses_unknown_commands_without_execution(raw,tmp_path):
    facts=parse_startup(raw+'\n','/synthetic/appservercontext_env.sh')
    check=next(f for f in facts if f['key']=='sas.library_startup' and f['value']['kind']=='assessment')
    assert check['value']['complete'] is False


@pytest.mark.parametrize('raw',[
    "APPSERVER_ROOT='$LEVEL_ROOT/Finance'\n",
    'readonly APPSERVER_ROOT=/locked\nAPPSERVER_ROOT=/different\n',
    'APPSERVER_ROOT=${LEVEL_ROOT:=/different}\n',
    'IFS=/\n',
])
def test_shell_literal_and_mutation_semantics_cannot_manufacture_base(tmp_path,raw):
    facts=startup_facts(replace={'appservercontext_env_usermods.sh':raw})
    row=model(tmp_path,facts=facts).libraries()[0]
    assert row['location']['value']=='Data'
    assert not row['location'].get('highlight')


@pytest.mark.parametrize('quoted',[True,False])
def test_unquoted_cd_does_not_resolve_a_path_containing_spaces(tmp_path,quoted):
    env='APPSERVER_ROOT="/configured/library root"\ncd '+('"$APPSERVER_ROOT"' if quoted else '$APPSERVER_ROOT')+'\n'
    facts=startup_facts(replace={'WorkspaceServer/WorkspaceServer_usermods.sh':env})
    row=model(tmp_path,facts=facts).libraries()[0]
    assert row['location']['value']==('/configured/library root/Data' if quoted else 'Data')


@pytest.mark.parametrize('change',['other_capture','missing_timestamp','missing_host','missing_hash','inconsistent_hash','missing_source'])
def test_library_startup_never_joins_incomplete_or_unrelated_captures(tmp_path,change):
    facts=startup_facts()
    if change=='missing_timestamp':
        for f in facts:f['source'].pop('collected_utc',None)
    if change=='missing_host':
        for f in facts:f['host']='';f.get('scope',{}).pop('host',None)
    if change=='missing_hash':
        for f in facts:f['source'].pop('sha256',None)
    if change=='inconsistent_hash':
        facts[0]['source']['sha256']='f'*64
    if change=='missing_source':
        for f in facts:f['source']['file']=''
    row=model(tmp_path,facts=facts,startup_package='e'*64 if change=='other_capture' else 'd'*64).libraries()[0]
    assert row['location']['value']=='Data'


def test_complete_source_byte_count_is_required():
    with patch.dict(os.environ, {'S94_SOURCE_BYTES':'99999'}):
        facts,_=parse('APPSERVER_ROOT=/configured\n','shell_env',source='/synthetic/appservercontext_env.sh')
    check=next(f for f in facts if f['key']=='sas.library_startup' and f['value']['kind']=='assessment')
    assert check['value']['complete'] is False


def test_conflicting_override_cannot_be_dropped_from_complete_source_chain(tmp_path):
    facts=startup_facts(change='custom')
    override=next(f for f in facts if f['source']['file'].endswith('/appservercontext_env_usermods.sh') and f['value']['kind']=='assignment')
    conflicting=deepcopy(override);conflicting['value']['expression']='/inconsistent/base'
    row=model(tmp_path,facts=[*facts,conflicting]).libraries()[0]
    assert row['location']['value']=='Data'


def two_owner_contexts(xml):
    # One library belongs to both contexts; the second definition remains a
    # separate library with its original name and location.
    return xml.replace('<DeployedComponents><ServerContext Id="C"/></DeployedComponents>',
        '<DeployedComponents><ServerContext Id="C"/><ServerContext Id="CB"/></DeployedComponents>',1)


def test_partial_multi_server_resolution_cannot_replace_relative_value(tmp_path):
    rows=model(tmp_path,second=True,facts=startup_facts(),xml_transform=two_owner_contexts).libraries()
    row=next(r for r in rows if r['name']['value']=='Finance - DATA')
    assert row['location']['value']=='Data'
    assert row['location']['locations'][0]['resolution_status']=='incomplete_or_conflicting_server_bases'


def test_distinct_proved_multi_server_locations_are_preserved(tmp_path):
    row=next(r for r in model(tmp_path,second=True,xml_transform=two_owner_contexts).libraries()
             if r['name']['value']=='Finance - DATA')
    assert row['location']['value']==ROOT+'/Finance/Data\n'+ROOT+'/Research/Data'
    assert len(row['location']['locations'][0]['resolutions'])==2


def test_duplicate_display_rows_preserve_distinct_metadata_scopes(tmp_path):
    data=model(tmp_path,second=True,paths=('/shared/data',),
        xml_transform=lambda xml:xml.replace('Finance - DATA','Shared').replace('Research - DATA','Shared'))
    row,=data.libraries()
    assert row['name']['value']=='Shared' and row['location']['value']=='/shared/data'
    assert {c['name']['value'] for c in row['name']['library_contexts']}=={'Finance','Research'}
    assert len(row['name']['library_ids'])==2
    assert all(c['host']['value']=='node-a' for c in row['name']['library_contexts'])


@pytest.mark.parametrize('content_mode',['extracts','original'])
def test_normal_collector_captures_complete_library_chain_and_file_observations(tmp_path,content_mode):
    from app.platforms.sas94.library_locations import StartupDirectories
    from tests.test_sas94_shell_entry import run, package, tools_path
    config=tmp_path/'config/Lev8'
    scripts=startup_scripts(root=str(config))
    for filename,content in scripts.items():
        path=Path(filename);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content)
    before={path:hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in scripts}
    result,out=run(tmp_path,'--config-root',config,'--roles','compute','--skip-sas',
        '--file-content',content_mode,'--scan-seconds','30',
        tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=90)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(out)
    assert archives and bundle['package_verification']['verified']
    data=RemainingData(Resolver(bundle,{}))
    script=str(config/'Finance/WorkspaceServer/WorkspaceServer.sh')
    facts=[f for f in data.r.facts if f['key']=='sas.library_startup']
    assert {f['source']['path'] for f in facts}==set(scripts)
    assert all(f['value']['complete'] for f in facts if f['value']['kind']=='assessment')
    observed=next(f for f in facts if f['source']['path']==script)
    launcher={'value':script,'status':'confirmed','sources':[observed['source']]}
    resolved=StartupDirectories(data).resolve(launcher,observed['scope']['host'])
    assert [r['value'] for r in resolved]==[str(config/'Finance')]
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha for path,sha in before.items())
