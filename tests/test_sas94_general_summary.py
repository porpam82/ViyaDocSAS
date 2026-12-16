"""General Summary: host/order provenance, portable collection and Word boundaries."""
from copy import deepcopy
from zipfile import ZipFile

import pytest
from lxml import etree

from app.documents.text_ranges import text_of
from app.documents.word import body_child_spans
from app.platforms.sas94.evidence import _adapt_collection, _identifier, _finish, analyze_sources, consolidate
from app.platforms.sas94.general_summary import SummaryData, revise_summary
from app.platforms.sas94.report import Resolver, generate_report, NS


def sample(host='node-a', order='ORDERA', site='12345678', *, home='/sas'):
    facts=[]
    def add(key,value,kind='live_system',file='/proc/fixture'):
        facts.append({'key':key,'value':value,'host':host,'status':'confirmed','evidence_class':kind,
                      'source':{'file':file,'sha256':'a'*64,'locator':'synthetic '+file}})
    for key,value in [('system.hostname',host),('system.fqdn',host+'.example.org'),
                      ('system.logical_cpus',8),('system.cores',4),('system.cpu_count',2),
                      ('system.processor_model','Fixture CPU'),('system.processor_mhz','1800'),
                      ('system.memory_bytes',8*1024**3),('system.model','Fixture Model')]:add(key,value)
    next(f for f in facts if f['key']=='system.processor_mhz')['source'].update(file='/proc/cpuinfo',locator='cpu MHz observed sample')
    add('sas.maintenance','9.4_M9','installation_registry','/sas/registry.xml')
    add('sas.order',order,'installation_registry','/sas/registry.xml')
    if home:
        add('sas.home',home,'installation_registry',home+'/registry.xml')
        add('configuration.sid.site.num',site,'file_configuration',home+'/install.properties')
        facts[-1]['source']['line'] = 1
    add('collection.roles','compute','manual_user','operator_prompt')
    for key,value in [('number',order),('sid.setnumid',site),('description.v',order+' description'),
                      ('maintenance','TS1M9'),('ship_event','940_26w38')]:
        add('order.'+key,value,'software_order','/depot/'+order+'/order.xml')
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
                             'hostname':host,'collected_utc':'2026-11-11T12:00:00Z','facts':facts},
                            {'path':host+'.json','sha256':'b'*64})


def test_host_orders_are_matched_by_identity_and_sources_retained():
    bundle=consolidate([sample(),sample('node-b','ORDERB','87654321')])
    model=SummaryData(Resolver(bundle,{}))
    for host,order,site in [('node-a','ORDERA','12345678'),('node-b','ORDERB','87654321')]:
        assert model.resolve('technical_support_site_numbers',host)['value']==site
        record=model.resolve('sas_order_description',host)
        assert record['value']==order+' description'
        assert {s['path'] for s in record['sources']}=={'/sas/registry.xml','/depot/'+order+'/order.xml'}
        assert model.resolve('sas_release',host)['value']=='SAS 9.4 TS1M9 Rev. 940_26w38'
    bundle['facts']=[f for f in bundle['facts'] if f.get('value')!='ORDERA' or f['key']!='order.number']
    assert SummaryData(Resolver(bundle,{})).resolve('sas_order_description','node-a')['value'] is None


def test_conflicting_matched_order_and_release_not_silently_confirmed():
    bundle=sample()
    description=next(f for f in bundle['facts'] if f['key']=='order.description.v')
    bundle['facts'].append(dict(deepcopy(description),value='Conflicting order description'))
    assert SummaryData(Resolver(bundle,{})).resolve('sas_order_description','node-a')['status']=='conflict'
    bundle['facts']=[f for f in bundle['facts'] if f['key']!='order.ship_event']
    record=SummaryData(Resolver(bundle,{})).resolve('sas_release','node-a')
    assert record['status']=='partial' and record['value']=='SAS 9.4 TS1M9 Rev. To be confirmed'


def test_hardware_has_units_and_is_never_inferred_from_licence_or_cpu_model():
    bundle=sample();model=SummaryData(Resolver(bundle,{}))
    assert model.resolve('cpu_count','node-a')['value']=='4 cores'
    assert model.resolve('processor_speed','node-a')['value']=='Fixture CPU'
    assert model.resolve('memory_ram','node-a')['value']=='8.00 GiB'
    bundle['facts']=[f for f in bundle['facts'] if f['key']!='system.model']
    assert SummaryData(Resolver(bundle,{})).resolve('manufacturer_model','node-a')['value'] is None
    for f in bundle['facts']:
        if f['key'].startswith('system.cpu.') or f['key']=='system.processor_model':f['evidence_class']='supplied_license'
    assert SummaryData(Resolver(bundle,{})).resolve('cpu_count','node-a')['value'] is None


@pytest.mark.parametrize('value',[
    [{'interface':'eth0','address':'192.0.2.8','prefixlen':24}],
    [{'interface':'eth0','addresses':[{'local':'192.0.2.8','prefixlen':24}]}],
])
def test_both_collector_network_shapes_and_fqdn_derivation(value):
    bundle=sample();fact=deepcopy(bundle['facts'][0]);fact.update(key='system.network',value=value)
    bundle['facts'].append(fact);model=SummaryData(Resolver(bundle,{}))
    assert model.resolve('ip_addresses','node-a')['value']=='eth0: 192.0.2.8/24'
    assert model.resolve('network_domain','node-a')['value']=='example.org'
    fact['value']=[{'interface':'eth0','address':None}]
    record=SummaryData(Resolver(bundle,{})).resolve('ip_addresses','node-a')
    assert record['status']=='partial' and record['value']=='eth0: To be confirmed'


def test_recorded_webservices_authentication_is_not_global_web_policy():
    bundle=sample();fact=deepcopy(bundle['facts'][0])
    fact.update(key='configuration.webappsrv.authentication.type',value='host',evidence_class='recorded_configuration')
    bundle['facts'].append(fact)
    record=SummaryData(Resolver(bundle,{})).resolve('web_authentication_provider','node-a')
    assert record['value']=='SAS Authentication'
    assert record['status']=='inferred' and record['highlight'] is True
    assert record['sources'][0]['type']=='report_rule'
    assert record['related_observations'][0]['value']=='host'


def test_saved_owner_confirmation_removes_path_highlight_only_for_its_host():
    from app.platforms.sas94.evidence import add_manual_answers
    key='servers[node-a].summary.sas_executable'
    bundle=add_manual_answers(sample(),{key:{'value':'/confirmed/sas','host':'node-a'}},actor='Report owner')
    model=SummaryData(Resolver(bundle,{}))
    record=model.resolve('sas_executable','node-a')
    assert record['value']=='/confirmed/sas' and record['status']=='provided'
    assert not record.get('highlight') and record['sources']
    assert model.resolve('sas_executable','node-b')['value'] is None
    # Defaults remain reviewable; only a specific attributed provider answer replaces them.
    assert model.resolve('web_authentication_provider','node-a')['highlight'] is True
    answer={'servers[node-a].summary.web_authentication_provider':{'value':'Verified custom provider','provided_by':'Operator'}}
    assert SummaryData(Resolver(bundle,answer)).resolve('web_authentication_provider','node-a')['value']=='Verified custom provider'


def test_supplied_cpu_model_hypervisor_and_cores_have_exact_source_lines(tmp_path):
    path=tmp_path/'cpu.txt'
    path.write_text('CPU(s): 16\nSocket(s): 2\nCore(s) per socket: 4\n'
                    'Thread(s) per core: 2\nModel name: Example CPU @ 2.50GHz\nHypervisor vendor: VMware\n')
    bundle=analyze_sources(path,client='Example',source_bindings={'cpu.txt':'node-a'})
    model=SummaryData(Resolver(bundle,{}))
    assert model.resolve('cpu_count','node-a')['value']=='8 cores'
    assert model.resolve('processor_speed','node-a')['value']=='Example CPU @ 2.50GHz'
    hypervisor=model.resolve('manufacturer_model','node-a')
    assert hypervisor['value']=='VMware' and hypervisor['identity_kind']=='virtualization_platform'
    assert hypervisor['sources'][0]['line']==6
    assert hypervisor['sources'][0]['path']==str(path)
    unbound=analyze_sources(path,client='Example')
    assert SummaryData(Resolver(unbound,{})).resolve('manufacturer_model','node-a')['value'] is None


def test_all_disk_rows_columns_and_precision_are_retained(tmp_path):
    path=tmp_path/'disk.txt'
    path.write_text('Filesystem Size Used Avail Use% Mounted on\n'
                    'tmpfs 32G 1.5M 32G 1% /dev/shm\n'
                    '/dev/vda 4.0G 3.1G 912M 78% /\n'
                    '/dev/mapper/custom 123M 7.6M 116M 7% /custom mount\n')
    bundle=analyze_sources(path,client='Example',source_bindings={'disk.txt':'node-a'})
    record=SummaryData(Resolver(bundle,{})).resolve('disk_storage','node-a')
    assert record['status']=='confirmed'
    assert len(record['raw_value'])==3
    for value in ['tmpfs','1.5M','/dev/shm','4.0G','3.1G','912M','78%','/dev/mapper/custom','7.6M','/custom mount']:
        assert value in record['value']
    assert [r['line'] for r in record['raw_value']]==[2,3,4]
    path.write_text(path.read_text()+'malformed filesystem row\n')
    invalid=analyze_sources(path,client='Example',source_bindings={'disk.txt':'node-a'})
    disk=next(f for f in invalid['facts'] if f['key']=='system.filesystems.complete')
    assert disk['status']=='partial' and len(disk['value'])==3
    assert any(e['kind']=='disk_capture_rows_unparsed' for e in invalid['events'])


def test_defaults_are_host_scoped_yellow_and_verified_paths_win(tmp_path):
    bundle=sample(home=None);fact=deepcopy(bundle['facts'][0])
    fact.update(id='summary-home',key='sas.home',value='/custom/SASHome',evidence_class='installation_registry')
    fact['id']=_identifier(fact['key'],fact['value'],fact['scope'],fact['source'])
    bundle['facts'].append(fact)
    _finish(bundle)
    fields={'sas_hotfix_directory':'/InstallMisc/HotFixes','sas_executable':'/SASFoundation/9.4/sas',
            'sas_configuration_file':'/SASFoundation/9.4/sasv9.cfg'}
    model=SummaryData(Resolver(bundle,{}))
    for field,suffix in fields.items():
        record=model.resolve(field,'node-a')
        assert record['value']=='/custom/SASHome'+suffix
        assert record['status']=='inferred' and record['highlight'] is True
        assert model.resolve(field,'another-host')['value'] is None
    base=tmp_path/'base.docx';out=tmp_path/'out.docx'
    generate_report(bundle,base);review=revise_summary(bundle,base,out)
    with ZipFile(out) as z:body=etree.fromstring(z.read('word/document.xml')).find('w:body',NS)
    marked=[text_of(r) for i in review['validation']['changed_body_indices'] for r in body[i].xpath('.//w:r[w:rPr/w:highlight[@w:val="yellow"]]',namespaces=NS)]
    for suffix in fields.values():assert '/custom/SASHome'+suffix in marked
    for key,field in [('sas.paths.executable','sas_executable'),('sas.paths.batch_config','sas_configuration_file')]:
        bundle['facts'].append(dict(deepcopy(fact),id=key,key=key,value='/verified/custom-path',evidence_class='live_system'))
        record=SummaryData(Resolver(bundle,{})).resolve(field,'node-a')
        assert record['value']=='/verified/custom-path' and record['status']=='confirmed'


def test_collector_optional_lscpu_and_foundation_config_without_python(tmp_path):
    from tests.test_sas94_shell_entry import run,package,tools_path
    tools=tools_path(tmp_path)
    (tools/'lscpu').write_text('#!/bin/sh\nprintf "Hypervisor vendor: VMware\\nVirtualization type: full\\n"\n')
    (tools/'lscpu').chmod(0o755)
    home=tmp_path/'SASHome';config=home/'SASFoundation/9.4/sasv9.cfg'
    config.parent.mkdir(parents=True);config.write_text('-MEMSIZE 4G\n')
    result,destination=run(tmp_path,'--sas-home',home,'--skip-sas',tools=tools)
    assert result.returncode==0,result.stderr
    _,_,bundle=package(destination);facts={f['key']:f for f in bundle['facts']}
    assert facts['system.hypervisor']['value']=='VMware'
    assert facts['system.hypervisor']['source']['command']==['lscpu']
    assert facts['sas.paths.foundation_config']['value']==str(config)
    assert facts['sas.paths.foundation_config']['status']=='confirmed'
    assert facts['sas.paths.foundation_nls_config']['status']=='not_found'


def test_repeated_revision_accepts_evidenced_physical_hostname_for_report_alias(tmp_path):
    from tests.test_sas94_installation_distribution import installer_evidence
    bundle=consolidate([sample(),installer_evidence()])
    base=tmp_path/'base.docx';first=tmp_path/'first.docx';second=tmp_path/'second.docx'
    generate_report(bundle,base)
    revise_summary(bundle,base,first)
    result=revise_summary(bundle,first,second)
    machine=next(f for f in result['page_mapping']['fields'] if f['field'].endswith('.machine_name'))
    assert machine['record']['value']=='physical-host'


def test_targeted_revision_preserves_other_xml_original_prose_and_only_marks_gaps(tmp_path):
    bundle=sample(home=None);base=tmp_path/'base.docx';out=tmp_path/'summary.docx'
    full=generate_report(bundle,base);result=revise_summary(bundle,base,out)
    assert full['general_summary_mapping']['fields']==result['page_mapping']['fields']
    with ZipFile(base) as z:old={n:z.read(n) for n in z.namelist()}
    with ZipFile(out) as z:new={n:z.read(n) for n in z.namelist()}
    assert all(old[n]==new[n] for n in old if n!='word/document.xml')
    a,b=old['word/document.xml'],new['word/document.xml'];changed=result['validation']['changed_body_indices']
    for i,((s,e),(t,u)) in enumerate(zip(body_child_spans(a),body_child_spans(b))):
        if i not in changed:assert a[s:e]==b[t:u]
    body=etree.fromstring(b).find('w:body',NS)
    selected=[body[i] for i in changed]
    assert 'This section documents the general settings used in the installation of the SAS software on this machine.' in [text_of(n) for n in selected]
    assert 'Tier:Compute Server' in [text_of(n) for n in selected]
    for node in selected:
        for run in node.xpath('.//w:r[w:rPr/w:highlight[@w:val="yellow"]]',namespaces=NS):
            assert text_of(run) in {'To be confirmed','SAS Authentication'}
    assert not any('Por confirmar' in text_of(n) for n in selected)
    starts=body.xpath('.//w:bookmarkStart/@w:id',namespaces=NS)
    assert sorted(starts)==sorted(body.xpath('.//w:bookmarkEnd/@w:id',namespaces=NS))
    with pytest.raises(ValueError,match='expected host'):
        revise_summary(sample('wrong',home=None),base,tmp_path/'wrong.docx')


@pytest.mark.parametrize('offline,exists',[(False,True),(False,False),(True,True)])
def test_shell_records_checked_batch_config_hotfix_directory_without_python(tmp_path,offline,exists):
    from tests.test_sas94_shell_entry import run,package
    home=tmp_path/'SASHome';home.mkdir()
    cfg=tmp_path/'selected.cfg'
    if exists:
        (home/'InstallMisc/HotFixes').mkdir(parents=True)
        cfg.write_text('-MEMSIZE 4G\n')
    result,destination=run(tmp_path,'--sas-home',home,'--sas-config',cfg,'--skip-sas',*(['--offline'] if offline else []))
    assert result.returncode==0,result.stderr
    _,archives,bundle=package(destination);assert archives
    facts={f['key']:f for f in bundle['facts']}
    for key,path in [('sas.paths.batch_config',cfg),('sas.paths.hotfix_directory',home/'InstallMisc/HotFixes')]:
        if offline:assert key not in facts
        else:
            assert facts[key]['value']==str(path)
            assert facts[key]['source']['path']==str(path)
            assert facts[key]['status']==('confirmed' if exists else 'not_found')
    if not offline and exists:
        host=bundle['hosts'][0]['hostname'];model=SummaryData(Resolver(bundle,{}))
        assert model.resolve('sas_configuration_file',host)['value']==str(cfg)
        assert model.resolve('sas_hotfix_directory',host)['value']==str(home/'InstallMisc/HotFixes')


@pytest.mark.parametrize('cpu,sample_present', [('Model A @ 3.40GHz', True), ('Model B', True), ('Model C', False)])
def test_processor_retains_only_frequency_in_the_model(cpu, sample_present):
    data = sample()
    next(f for f in data['facts'] if f['key'] == 'system.processor_model')['value'] = cpu
    if not sample_present:
        data['facts'] = [f for f in data['facts'] if f['key'] != 'system.cpu.speed']
    record = SummaryData(Resolver(data, {})).resolve('processor_speed', 'node-a')
    assert record['value'] == cpu
    assert all(s['locator'] != 'cpu MHz observed sample' for s in record['sources'])


@pytest.mark.parametrize('os_name,home,config', [
    ('Red Hat Enterprise Linux', '/srv/tools/base', '/var/locations/Lev6/custom.cfg'),
    ('SUSE Linux Enterprise Server', '/packages/release', '/custom/level/other.cfg'),
])
def test_home_configuration_and_os_remain_host_bound(os_name, home, config):
    bundle = sample(home=home)
    for key, value, kind in [('system.os', os_name, 'live_system'),
                             ('sas.paths.batch_config', config, 'live_system')]:
        fact = deepcopy(bundle['facts'][0])
        fact.update(key=key, value=value, evidence_class=kind)
        fact['id'] = _identifier(key, value, fact['scope'], fact['source'])
        bundle['facts'].append(fact)
    model = SummaryData(Resolver(bundle, {}))
    for field, expected in [('operating_system', os_name), ('sas_configuration_file', config),
                            ('sas_hotfix_directory', home + '/InstallMisc/HotFixes')]:
        assert model.resolve(field, 'node-a')['value'] == expected
        assert model.resolve(field, 'other')['value'] is None


def test_conflicting_homes_do_not_generate_a_default_path():
    bundle = sample()
    other = next(f for f in sample(home='/other')['facts'] if f['key'] == 'sas.home')
    bundle['facts'].append(other)
    result = SummaryData(Resolver(bundle, {})).resolve('sas_hotfix_directory', 'node-a')
    assert result['status'] == 'conflict' and result['value'] is None
