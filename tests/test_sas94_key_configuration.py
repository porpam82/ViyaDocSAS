"""Original tier specifications, topology scope and missing-path traceability."""
from zipfile import ZipFile
from pathlib import Path
import json

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import _adapt_collection, add_manual_answers, analyze_sources, consolidate
from app.platforms.sas94.key_configuration import ConfigurationData, revise_configuration, render, catalog
from app.platforms.sas94.report import Resolver, generate_report, NS


def sample(host='node-a', kind='workspace_server', topology='Single Machine Deployment', all_in_one=True):
    root='/custom/'+host+'/Payments/WorkspaceServer' if kind=='workspace_server' else '/custom/'+host+'/Metadata'
    facts=[]
    def add(key,value,file,cls='live_system'):
        facts.append({'key':key,'value':value,'host':host,'status':'confirmed','evidence_class':cls,
                      'source':{'file':file,'sha256':'a'*64,'locator':'fixture value','line':1}})
    add('system.hostname',host,'/etc/hostname')
    if topology:
        add('deployment.type',topology,'operator_prompt','manual_user')
        if all_in_one and topology=='Single Machine Deployment':
            facts[-1]['source']['locator']='role_selection:all-in-one; scope=complete_environment'
    marker=root+('/MetadataServer.sh' if kind=='metadata_server' else '/WorkspaceServer.sh')
    add('sas.components',{'type':kind,'name':root.rsplit('/',1)[-1],'host':host,'locality':'local','paths':{'root':root},
                         'identification_status':'identified','collection_status':'partial',
                         'files':[{'path':marker,'kind':'file','lifecycle':'runtime','sha256':'a'*64}],
                         'processes':[],'services':[]},marker,'component_discovery')
    add('sas.configuration',{'key':'MEMSIZE','value':'4G'},root+'/sasv9.cfg','file_configuration')
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':host,
                              'collected_utc':'2026-11-11T00:00:00Z','facts':facts},
                             {'path':host+'.json','sha256':host.encode().hex().ljust(64,'0')[:64]})


def test_single_machine_uses_all_core_tier_specs_but_does_not_invent_paths():
    model=ConfigurationData(Resolver(sample(),{}));groups=dict(model.groups('node-a'))
    assert set(groups)=={'SAS Application Server','SAS Foundation','SAS Intelligence Platform','SAS Web Services'}
    assert 'SAS/Connect Server' not in groups and 'Additional Configuration files' not in groups
    rows=[r for values in groups.values() for r in values]
    observed=[r for r in rows if r['path'].get('value') and r['path']['status'] != 'inferred']
    assert len(observed)==1 and observed[0]['path']['value']=='/custom/node-a/Payments/WorkspaceServer/sasv9.cfg'
    assert all(r['path'].get('value') is None or
               (r['path']['status'] == 'inferred' and r['path']['highlight']) for r in rows if r not in observed)
    assert model.mapping()['hosts'][0]['status']=='partial'
    assert all(r['path'].get('sources') for r in observed)


def test_multi_machine_scopes_each_original_group_to_its_local_components():
    bundle=consolidate([sample(topology='Multi-Machine Deployment'),sample('node-b','metadata_server','Multi-Machine Deployment')])
    model=ConfigurationData(Resolver(bundle,{}))
    assert set(dict(model.groups('node-a')))=={'SAS Intelligence Platform'}
    assert set(dict(model.groups('node-b')))=={'SAS Application Server'}
    assert all('node-a' not in str(r['path'].get('value')) for _,rows in model.groups('node-b') for r in rows)
    assert model.topology['value']=='Multi-Machine Deployment'


def test_one_package_does_not_implicitly_declare_all_in_one():
    model=ConfigurationData(Resolver(sample(topology=None),{}))
    assert model.topology.get('value') is None
    assert set(dict(model.groups('node-a')))=={'SAS Intelligence Platform'}
    assert model.mapping()['hosts'][0]['status']=='partial'
    known_single=ConfigurationData(Resolver(sample(all_in_one=False),{}))
    assert set(dict(known_single.groups('node-a')))=={'SAS Intelligence Platform'}


def test_explicit_case_roles_seed_expected_files_without_proving_paths():
    bundle = add_manual_answers(sample(all_in_one=False), {
        'collection.roles': {'value': ['metadata', 'compute', 'middle-tier'], 'host': 'node-a'}})
    model = ConfigurationData(Resolver(bundle, {}))
    assert set(dict(model.groups('node-a'))) == {'SAS Application Server', 'SAS Foundation',
                                              'SAS Intelligence Platform', 'SAS Web Services'}
    assert model.mapping()['hosts'][0]['status'] == 'partial'


def test_unknown_local_components_remain_explicit_in_diagnostics():
    bundle = sample(kind='custom_component', all_in_one=False)
    mapping = ConfigurationData(Resolver(bundle, {})).mapping()
    assert mapping['hosts'][0]['status'] == 'partial'
    assert mapping['hosts'][0]['components_without_original_file_specification'][0]['type'] == 'custom_component'


def test_metadata_associations_and_command_paths_are_selected_without_credentials(tmp_path):
    p=tmp_path/'DocB.xml'
    p.write_text('''<GetMetadataObjects><Objects><ServerComponent Id="S1" Name="Arbitrary workspace name"
     ClassIdentifier="440196D4-90F0-11D0-9F41-00A024BB830C"><AssociatedMachine><Machine Id="M1" Name="node-a"/></AssociatedMachine>
     <SourceConnections><TCPIPConnection Id="C1" HostName="node-a"/></SourceConnections>
     <Properties><Property PropertyName="Command" DefaultValue="/custom/Payments/WorkspaceServer/WorkspaceServer.sh -metapass PRIVATE_SENTINEL"/>
     <Property PropertyName="Password" DefaultValue="PRIVATE_SENTINEL"/></Properties></ServerComponent></Objects></GetMetadataObjects>''')
    bundle=analyze_sources(p,client='Example',environment='TEST')
    row,=bundle['inventories']['metadata_configuration_components']
    assert row['kind']=='workspace_server' and row['registered_host']=='node-a'
    assert row['configuration_root']=='/custom/Payments/WorkspaceServer'
    assert row['field_sources']['configuration_root']['locator'].endswith('/@DefaultValue')
    assert 'PRIVATE_SENTINEL' not in json.dumps(bundle)
    p.write_text(p.read_text().replace('HostName="node-a"','HostName="vip.example"'))
    row,=analyze_sources(p,client='Example',environment='TEST')['inventories']['metadata_configuration_components']
    assert row['registered_host'] is None  # A machine display label alone is insufficient.


def test_render_keeps_only_original_labels_and_yellow_unknown_values():
    model=ConfigurationData(Resolver(sample(),{}));nodes,_,rows=render(model,'node-a')
    assert text_of(nodes[0])=='The following is a list of key configuration files on the logical machine. The configuration files are sorted by SAS Product Name.'
    alltext=''.join(text_of(n) for n in nodes)
    assert 'D:' not in alltext and 'SASAMLPRD' not in alltext and 'Por confirmar' not in alltext
    assert alltext.count('To be confirmed') >= sum(r['path'].get('value') is None for r in rows)
    assert all(n.xpath('.//w:highlight[@w:val="yellow"]',namespaces=NS) for n in nodes if 'To be confirmed' in text_of(n))
    assert len(catalog()['specifications'])==37


def test_derived_paths_are_visible_yellow_and_keep_their_source():
    model = ConfigurationData(Resolver(sample(all_in_one=False), {}))
    nodes, _, rows = render(model, 'node-a')
    inferred = [r['path'] for r in rows if r['path']['status'] == 'inferred']
    assert len(inferred) == 4
    for record in inferred:
        assert record['sources'] and not record['existence_verified']
        assert any(p.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)
                   for n in nodes for p in n.findall('.//w:p', NS) if record['value'] in text_of(p))


def test_original_source_references_and_metadata_knownby_are_reusable(tmp_path):
    cfg = tmp_path / 'sasv9_usermods.cfg'
    cfg.write_text('''/* -objectserverparms "hostknownby=NOT_EVIDENCE" */
-objectserverparms "classfactory=0217E202-B560-11DB-AD91-001083FF6836 trustsaspeer='/custom/Lev2/SASMeta/MetadataServer/trustedPeers.xml' hostknownby='alias.example' password=PRIVATE_SENTINEL"
''')
    shell = tmp_path / 'setenv1_1.sh'
    shell.write_text('''CATALINA_BASE=/custom/Lev2/Web/WebAppServer/SASServer1_1
CLASSPATH="$CATALINA_BASE/lib:$CATALINA_BASE/conf"
PASSWORD=PRIVATE_SENTINEL
echo PRIVATE_SENTINEL
''')
    source = analyze_sources(tmp_path, client='Example', environment='TEST',
                             source_bindings={cfg.name: 'node-a', shell.name: 'node-a'})
    assert 'PRIVATE_SENTINEL' not in json.dumps(source)
    assert source['inventories']['local_metadata_configuration'][0]['source']['line'] == 2
    model = ConfigurationData(Resolver(consolidate([sample(all_in_one=False), source]), {}))
    assert model.belongs('alias.example', 'node-a') and not model.belongs('alias.example', 'node-b')
    web = [r for _, rows in model.groups('node-a') for r in rows if r['component']['kind'] == 'web_app_server']
    conf = next(r['path'] for r in web if r['required_file'] == 'conf')
    script = next(r['path'] for r in web if r['required_file'] == 'bin/setenv.sh')
    assert conf['value'] == '/custom/Lev2/Web/WebAppServer/SASServer1_1/conf'
    assert conf['status'] == 'confirmed' and conf['sources'][0]['line'] == 2
    assert script['status'] == 'inferred' and script['highlight']
    multi = ConfigurationData(Resolver(consolidate([
        sample(topology='Multi-Machine Deployment'), source]), {}))
    assert not multi.belongs('alias.example', 'node-a')


@pytest.mark.parametrize('text', [
    'CATALINA_BASE=/one\nCATALINA_BASE=/two\nCLASSPATH="$CATALINA_BASE/conf"\n',
    'CATALINA_BASE=$(touch NEVER_RUN)\nCLASSPATH="$CATALINA_BASE/conf"\n',
    'cat <<EOF\nCATALINA_BASE=/one\nCLASSPATH="$CATALINA_BASE/conf"\nEOF\n',
    "CATALINA_BASE=/one\nCLASSPATH='$CATALINA_BASE/conf'\n",
    'CATALINA_BASE=/one\nCLASSPATH="\\$CATALINA_BASE/conf"\n',
])
def test_ambiguous_or_executable_shell_is_not_path_evidence(tmp_path, text):
    source = tmp_path / 'setenv.sh'; source.write_text(text)
    bundle = analyze_sources(source, client='Example', source_bindings={source.name: 'node-a'})
    assert not bundle['inventories'].get('configuration_file_references')
    assert not (tmp_path / 'NEVER_RUN').exists()


@pytest.mark.parametrize('instances', [
    ['SASServer14_1'],
    ['SASServer1_1', 'SASServer2_1', 'SASServer12_1', 'SASServer13_1', 'SASServer14_1'],
    ['SASServer13_1', 'SASServer13_2', 'SASServer14_1', 'PaymentsWeb'],
    ['SASServer987_3'],
])
@pytest.mark.parametrize('renamed_copies', [False, True])
def test_web_instances_follow_collected_roots_without_a_fixed_number_list(tmp_path, instances, renamed_copies):
    bindings = {}
    for number, instance in enumerate(instances):
        # Original filenames and renamed offline copies must both use the
        # content's CATALINA_BASE, never a number guessed from the filename.
        relative = f'setenv{number + 200}_1.sh' if renamed_copies else f'{instance}/bin/setenv.sh'
        source = tmp_path / relative; source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(f'CATALINA_BASE=/customer/Lev4/Web/WebAppServer/{instance}\n'
                          'CLASSPATH="$CATALINA_BASE/lib:$CATALINA_BASE/conf"\n')
        bindings[relative] = 'node-a'
    bundle = analyze_sources(tmp_path, client='Example', environment='TEST', source_bindings=bindings)
    model = ConfigurationData(Resolver(consolidate([sample(all_in_one=False), bundle]), {}))
    rows = [r for _, group in model.groups('node-a') for r in group if r['component']['kind'] == 'web_app_server']
    assert len(rows) == 2 * len(instances)
    expected = {f'/customer/Lev4/Web/WebAppServer/{name}/{file}' for name in instances
                for file in ('conf', 'bin/setenv.sh')}
    assert {r['path']['value'] for r in rows} == expected
    assert all(r['path']['sources'] for r in rows)
    labels = {r['product'] for r in rows}
    assert len(labels) == len(instances)
    if 'SASServer13_2' in instances:
        assert 'SAS Web Application Server (13_1)' in labels
        assert 'SAS Web Application Server (13_2)' in labels
    if 'SASServer987_3' in instances:
        assert labels == {'SAS Web Application Server (987_3)'}


def test_shell_discovery_web_instances_feed_report_without_numeric_limits():
    from tests.test_sas94_component_classifier import entry, run
    instances = ('SASServer13_1', 'SASServer14_1', 'PaymentsWeb')
    entries = []
    for name in instances:
        root = '/srv/sas/Lev4/Web/WebAppServer/' + name
        entries.extend([entry(root, kind='directory'), entry(root + '/bin/catalina.sh'),
                        entry(root + '/bin/setenv.sh', parser='shell_env'),
                        entry(root + '/conf/server.xml', parser='xml'),
                        'outcome\t' + root + '/bin/catalina.sh\tcompleted\tparsed\t' + 'a' * 64 + '\t123'])
    facts = run(entries)
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                                'hostname': 'observed-host', 'collected_utc': '2026-11-11T00:00:00Z',
                                'facts': facts}, {'path': 'synthetic-discovery.json', 'sha256': 'b' * 64})
    model = ConfigurationData(Resolver(bundle, {}))
    rows = [r for _, group in model.groups('observed-host') for r in group if r['component']['kind'] == 'web_app_server']
    assert len(rows) == 6
    assert {r['component']['name'] for r in rows} == set(instances)


@pytest.mark.parametrize('multi',[False,True])
def test_full_and_targeted_generation_keep_other_sections_identical(tmp_path,multi):
    bundle=sample()
    if multi:bundle=consolidate([sample(topology='Multi-Machine Deployment'),sample('node-b','metadata_server','Multi-Machine Deployment')])
    base=tmp_path/'base.docx';full=generate_report(bundle,base)
    output=tmp_path/'revised.docx';result=revise_configuration(bundle,base,output)
    assert result['validation']['status']=='passed'
    assert result['validation']['other_body_xml_byte_identical']
    assert len(result['page_mapping']['hosts'])==(2 if multi else 1)
    with ZipFile(base) as a,ZipFile(output) as b:
        assert all(a.read(n)==b.read(n) for n in a.namelist() if n!='word/document.xml')
        root=etree.fromstring(b.read('word/document.xml'))
        assert not root.xpath('.//w:t[contains(text(),"{{")]',namespaces=NS)
    assert full['key_configuration_mapping']['hosts']
