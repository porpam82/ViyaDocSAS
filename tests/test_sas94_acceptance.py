"""Consolidated acceptance fixtures. No customer archives or live services."""
from hashlib import sha256
import pytest

from app.platforms.sas94 import configuration_baseline as baseline
from app.platforms.sas94.architecture import machine_order, COMPONENT_ROLES
from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.general_summary import SummaryData
from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.registry_details import enrich_current_registry
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import service_display
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.shell_collection import _fact
from app.platforms.sas94.url_audience import select_web_interfaces
from tests.test_sas94_current_registry_details import collection, adapt, current_base, HOST
from tests.test_sas94_service_order import row
from tests.test_sas94_shell_files import parse


@pytest.mark.parametrize('verified',[True,False])
def test_original_current_receipt(verified):
    data=collection()
    data['collected_utc']=data['facts'][0]['source']['collected_utc']='2026-11-12T09:00:00Z'
    bundle=adapt(data)
    base=current_base(bundle)
    assert not base['installation_path']
    package=bundle['collection_packages'][0]
    source=next(s for s in bundle['sources'] if s['id']==base['source']['source_id'])
    package['integrity_verified']=source['package']['integrity_verified']=verified
    fact=next(f for f in bundle['facts'] if f['id']==base['fact_id'])
    fact['validation'].update(parser_location='analysis_machine',command_status='completed',command_exit_code=0,
                              shell_payload='gerados/registry-0012-current/DeploymentRegistry.txt')
    enrich_current_registry(bundle,data['collection_id'])
    result=current_base(bundle)
    assert bool(result['installation_path']) is verified
    if verified:
        assert result['field_sources']['installation_path']['sha256']=='b'*64


def model(path,raw):
    name='ficheiros'+path
    digest=sha256(raw).hexdigest()
    entry={'host':HOST,'source':{'file':path,'sha256':digest}}
    envelope={'schema':'sas94-collection-v1','hostname':HOST,'collected_utc':'2026-01-01T10:00:00Z',
              'client':'Synthetic','environment':'TEST','roles':['compute']}
    facts=[_fact(f,envelope,payload=n,line=f['source']['line'],source_hashes={path:digest})
           for n,f in baseline.project({name:raw},{name:entry},envelope,[])]
    facts.append({'key':'inventory.collection_files','host':HOST,'status':'confirmed','evidence_class':'collection_inventory',
                  'value':{'status':'completed','content_status':'original','sha256':digest,'path':path},
                  'source':{'file':'inventory','line':1,'sha256':'b'*64}})
    return Resolver(_adapt_collection(dict(envelope,facts=facts),{'path':'sample','sha256':'a'*64}),{})


@pytest.mark.parametrize('name,line',[
    ('level_env_usermods.sh','export SASMAKEHOMEDIR=1'),
    ('ObjectSpawner/ObjectSpawner.sh','CMD_OPTIONS="-dnsmatch $HOSTNAME -sspi"'),
    ('ObjectSpawner/ObjectSpawner_usermods.sh','CERT_KEY="${CERT_HOME}/node.key"'),
    ('ConnectSpawner/ConnectSpawner_usermods.sh','USERMODS_OPTIONS="-sslcalistloc $CALIST_LOC"'),
    ('Other/WorkspaceServer/autoexec_usermods.sas','options DATESTYLE=DMY;'),
    ('Other/OLAPServer/sasv9_usermods.cfg',"""-objectserverparms "classfactory=123 server='Other - Logical OLAP Server'" """.strip()),
    ('SASMeta/MetadataServer/sasv9_usermods.cfg','-netencryptalgorithm SSL'),
])
def test_site_settings_and_key_paths(name,line):
    path='/example/Lev22/'+name
    comment = '/* example */' if name.endswith(('.sas','.cfg')) else '# example'
    r=model(path,(comment+'\n'+line+'\nPASSWORD=NEVER\n').encode())
    item,=RemainingData(r).custom(HOST)
    assert item['change']['value']==line and item['type']['value']=='Current setting'
    assert item['change']['sources'][0]['line']==2
    assert not RemainingData(r).custom('other')
    assert [x['path']['value'] for _,rows in ConfigurationData(r).groups(HOST) for x in rows].count(path)==1
    assert 'NEVER' not in str(r.bundle)


def test_comparison_requires_compatible_verified_original():
    meta=dict(release='94M8',revision='rev',os='Linux',role='compute',product='SAS',component='Spawner',
              relative_path='Spawner/control.sh')
    source=baseline.snapshot('/a/control.sh',b'export PORT=10\nA=/old/lib\nB=1\nC=2\n',meta,{'home':'/old'})
    current=baseline.snapshot('/b/control.sh',b'export PORT=11\r\nA=/new/lib\n#B=1\nD=3\n',meta,{'home':'/new'})
    assert baseline.compare(current,[source]) is None
    original=dict(source,classification='installation_generated',verified=True,provenance='fixture')
    assert baseline.compare(current,[original])[1]==[
        ('Modified','PORT',1),('Disabled','B',None),('Removed','C',None),('Added','D',4)]
    for key in baseline.DIMENSIONS:
        assert baseline.compare(current,[dict(original,**{key:'other'})]) is None
    assert baseline.compare(current,[original,original]) is None


def test_stock_comments_and_multiline_expressions():
    raw=b'#CERT_KEY=example\nCERT_HOME=""\nUSERMODS="-sslcertloc \\\n$CERT_LOC"\n'
    assert list(baseline.site_settings('/x/server_usermods.sh',raw))==[(3,'USERMODS="-sslcertloc $CERT_LOC"')]
    assert list(baseline.site_settings('/x/autoexec_usermods.sas',b'/* example */\noptions\n DATESTYLE=DMY;'))==[(2,'options DATESTYLE=DMY;')]


def test_baseline_changes_surface_without_treating_stock_values_as_changes(monkeypatch):
    path='/config/Lev2/Agent/wrapper.conf'
    raw=b'wrapper.java.maxmemory=256\n'
    meta={'role':['compute'],'release':'94M9','os':'Linux'}
    ref=baseline.snapshot(path,raw,baseline.context_for(path,meta),{})
    monkeypatch.setattr(baseline,'REFERENCES',[dict(ref,classification='vendor_default',verified=True,provenance='fixture')])
    envelope={'hostname':HOST,'roles':['compute']}
    facts=[dict(host=HOST,status='confirmed',key=k,value=v) for k,v in [('sas.release','94M9'),('system.os','Linux')]]
    def project(content):
        entry={'host':HOST,'source':{'file':path,'sha256':sha256(content).hexdigest()}}
        return list(baseline.project({'file':content},{'file':entry},envelope,facts))
    assert not project(raw)
    assert project(raw.replace(b'256',b'512'))[0][1]['value']['statement']=='Modified wrapper.java.maxmemory'
    removed,=project(b'')
    assert 'line' not in removed[1]['source']
    assert removed[1]['value']['statement']=='Removed wrapper.java.maxmemory'


def test_current_defaults_do_not_create_modifications():
    from tests.test_sas94_custom_configuration_snapshot_scope import model as observed
    data=observed(['/srv/Lev4/SASMeta/MetadataServer/sasv9.cfg','/srv/Lev4/App/OLAPServer/sasv9_trace.cfg'])
    assert len(data.custom_candidates('node-a'))==2 and not data.custom('node-a')


def test_machine_priority_and_database_ownership():
    roles=[['Midtier'],['Database'],['Grid Node'],['Compute','Grid Control'],['Metadata','Midtier']]
    assert sorted(range(5),key=lambda i:machine_order({'roles':[{'value':v} for v in roles[i]]}))==[4,3,2,0,1]
    assert COMPONENT_ROLES['web_database']=='Database'


def test_service_fields_and_numeric_order():
    from app.platforms.sas94.service_order import order
    from tests.test_sas94_report_applicability import model as services
    entries=[row('SAS Web Application Server: SASServer'+i+'_1') for i in ('11','2','1')]
    assert order(services(),HOST,entries)==entries[::-1]
    account={'value':'operator (script SERVERUSER)','mapping_basis':'script_account_declaration'}
    dep={'value':'SAS prerequisite: SAS Metadata Server'}
    service_display([{'value':'SAS OLAP Server'},{},{},account,dep])
    assert account['display_value']=='operator' and dep['display_value']=='SAS Metadata Server'
    service_display([{'value':'LSF'},{},{},account,dep])
    assert not dep['display_value'] and dep['value']


@pytest.mark.parametrize('context,suffix,product',[
    ('SASPreferences','entryPoint.do','SAS Preferences Manager'),
    ('SASStoredProcess','do','SAS Stored Process Web Application')])
def test_external_pairs_preserve_distinct_endpoints(context,suffix,product):
    def item(value):
        return {'product':{'value':product},'url':{'value':value}}
    base='http://internal.example/'+context
    public='https://public.example/'+context
    internal=item(base)
    internal['url']['external_connections']=[public]
    rows=[internal,item(public),item(base+'/'+suffix),item(base+'/other'),item(base+'/'+suffix+'?action=x')]
    alternate=base.replace('.example/','.example:8080/')+'/'+suffix
    rows.append(item(alternate))
    selected,audit=select_web_interfaces(rows)
    assert {x['url']['value'] for x in selected}=={public,alternate,base+'/other',base+'/'+suffix+'?action=x'}
    assert len(audit['rows'])==6


@pytest.mark.parametrize('filename,mode,raw',[
    ('order.xml','commercial','<order number="FIRST" ship_event="940_26w38" maint_level="TS1M9"><description v="Application"/></order>'),
    ('order_ext.xml','commercial','<order_ext number="FIRST" order_date="2026-03-04"/>'),
    ('soi.html','order_summary','<table><tr><td>Order Number</td><td>FIRST</td></tr><tr><td>Order Date</td><td>2026-03-04</td></tr></table>'),
    ('ordersummary.html','order_summary','<table><tr><td>Order Number</td><td>FIRST</td></tr><tr><td>Order Date</td><td>2026-03-04</td></tr></table>')])
def test_commercial_projection_is_consumed(monkeypatch,filename,mode,raw):
    from app.platforms.sas94.software_order import SoftwareOrderData
    monkeypatch.setenv('S94_EXPECTED_ORDER','FIRST')
    path='/depot/'+('install_doc/' if mode=='order_summary' else 'order_data/')+'FIRST/'+filename
    if mode=='order_summary':
        # The HTML parser locates cells by label, not physical line number.
        import json
        import subprocess
        from tests.test_sas94_shell_files import HELPER,PARSER
        monkeypatch.setenv('S94_SOURCE',path)
        monkeypatch.setenv('S94_SOURCE_SHA','a'*64)
        output=subprocess.check_output(['awk','-f',HELPER,'-f',PARSER,'-v','mode=order_summary'],input=raw.encode())
        records=[json.loads(line) for line in output.splitlines()]
        assert all(record['source']['locator'] for record in records)
    else:
        records,_=parse(raw,mode,source=path)
    envelope={'schema':'sas94-collection-v1','client':'Synthetic','environment':'TEST','hostname':HOST,
              'collected_utc':'2026-01-01T10:00:00Z'}
    facts=[_fact(f,envelope,payload='extract',line=i,source_hashes={path:'a'*64}) for i,f in enumerate(records,1)]
    facts.append({'key':'sas.order','value':'FIRST','host':HOST,'status':'confirmed','evidence_class':'installation_registry',
                  'source':{'file':'/home/deploymntreg/registry.xml','line':1,'sha256':'c'*64}})
    r=Resolver(_adapt_collection(dict(envelope,facts=facts),{'path':'fixture','sha256':'b'*64}),{})
    if filename=='order.xml':
        assert SummaryData(r).resolve('sas_order_description',HOST)['value']=='Application'
        assert any(f.get('value')=='940_26w38' for f in r.facts_by_key({'order.ship_event'}))
    else:
        assert SoftwareOrderData(r).resolve('software_order.order_date')['value']=='2026-03-04'


def test_web_server_logs_keep_verified_parent():
    from tests.test_sas94_log_destination_contract import model as logs, destination
    root='/srv/Lev8/Web/WebServer'
    data=logs([destination(root+'/logs/ftp_error.log',root+'/conf/httpd.conf')],
              kind='web_server',root=root,contexts=False)
    assert [row['path']['value'] for row in data.report_rows('node-a')]==[root+'/logs']


@pytest.mark.parametrize('role,foundation', [('middle-tier',False),('middle-tier',True),('metadata',True)])
def test_non_foundation_and_runtime_site_are_local(role,foundation):
    from tests.test_sas94_general_summary import sample
    from app.platforms.sas94.registry_details import MARKER
    from app.platforms.sas94.licensing import LicenseData
    b=sample()
    b['facts'].append(dict(b['facts'][0],key='web.roles',value=[role],evidence_class='manual_user'))
    ref=b['facts'][0]['source']
    b['inventories'].update(products=[dict(derivation=MARKER,name='Web',product_id='web',
        source=ref,status='confirmed',scope={'host':'node-a'},evidence_class='installation_registry')],
        licenses=[dict(site_number='9001',source=ref,status='confirmed',scope={'host':'node-a'},evidence_class='sas_session')])
    if foundation:
        b['inventories']['products'].append(dict(b['inventories']['products'][0],product_id='base',name='Base SAS'))
    resolver=Resolver(b,{})
    summary=SummaryData(resolver)
    assert len(LicenseData(resolver).report_groups)==int(foundation)
    assert summary.resolve('technical_support_site_numbers','node-a')['value']==('9001' if foundation else '12345678')
    for field in ('sas_root_directory','sas_configuration_file','sas_executable'):
        assert (summary.resolve(field,'node-a')['status']=='not_applicable') is not foundation
        assert summary.resolve(field,'other')['status']!='not_applicable'


def test_installation_site_is_bound_to_sashome_and_separate_from_runtime_and_lsf():
    from app.platforms.sas94.shell_collection import _installation_settings
    from app.platforms.sas94.licensing import LicenseData
    from tests.test_sas94_service_configuration import model
    home='/opt/alternate/runtime'
    path='/mnt/entitlements/current.lic'
    facts=[dict(key='sas.home',value=home,host='node-a',status='confirmed',
                evidence_class='manual_user',source={'file':'input'})]
    for file, text in [(home+'/install.properties','# install\nsid.site.num = 00713'),
                       ('/other/install.properties','sid.site.num=8824'),
                       ('/old/install.properties','sid.site.num=0813')]:
        raw=text.encode()
        for key,value,line,locator in _installation_settings(file,raw):
            facts.append(dict(key=key,value=value,host='node-a',status='confirmed',
                evidence_class='file_configuration',source=dict(file=file,sha256=sha256(raw).hexdigest(),
                                                               line=line,locator=locator)))
    assert len(facts)==3
    for file,key in [('/schedule/conf/js.conf','JS_LICENSE_FILE'),('/grid/conf/lsf.conf','LSF_LICENSE_FILE')]:
        facts.extend(parse(key+'='+path+'\n','grid',source=file,host='node-a')[0])
        if key=='JS_LICENSE_FILE':
            assert not LicenseData(model(facts).r).lsf_location('node-a')['value']
    resolver=model(facts).r
    licences=LicenseData(resolver)
    location=licences.lsf_location('node-a')
    assert location['value']==path and len(location['sources'])==2
    assert not licences.runtime and not licences.lsf_location('other')['value']
    site=SummaryData(resolver).resolve('technical_support_site_numbers','node-a')
    assert site['value']=='00713' and site['sources'][0]['line']==2
    assert site['sources'][0]['path']==home+'/install.properties'
    assert not SummaryData(resolver).installation_site('other')['value']


def test_shared_supplied_files_keep_origin():
    from app.platforms.sas94.installation_distribution import DistributionData
    from tests.test_sas94_licence_registry_generation import data
    bundle=adapt(data())
    order=next(f for f in bundle['facts'] if f['key']=='software_order.order_number')
    bundle['hosts'].append({'hostname':'peer'})
    for host in (HOST,'peer'):
        scope={**order['scope'],'host':host}
        bundle['facts'].append(dict(order,key='sas.depot',value='/synthetic',scope=scope,evidence_class='manual_user'))
        bundle['facts'].append(dict(order,key='system.fqdn',value=host,scope=scope,evidence_class='live_system'))
    peer=dict(order,scope=scope)
    bundle['facts'].append(peer)
    model=DistributionData(Resolver(bundle,{}))
    shared=model.path('sid_file','peer')
    assert shared['resource_host']==HOST and shared['resource_basis']=='shared_entitlements'
    peer['value']='UNKNOWN'
    assert not model.path('sid_file','peer')['value']


def test_long_row_and_short_row_flow():
    from lxml import etree
    from app.platforms.sas94.report import NS
    from app.platforms.sas94.remaining_sections import service_pagination, catalog, service_column_widths
    table=next(n for n in (etree.fromstring(x.encode()) for x in catalog()['sections']['services']['nodes']) if n.tag.endswith('tbl'))
    header,row=table.findall('w:tr',NS)
    row.findall('w:tc',NS)[3].find('.//w:t',NS).text='long_account_name'
    assert service_column_widths(table)['column_percentages']['run_as']>11
    service_pagination(table)
    assert header.find('w:trPr/w:tblHeader',NS) is not None
    assert row.find('w:trPr/w:cantSplit',NS) is not None
    row.find('.//w:t',NS).text='long/path/'*150
    service_pagination(table)
    assert row.find('w:trPr/w:cantSplit',NS) is None


def test_revision_uses_actual_chapter_order_and_rejects_repeated_hosts():
    r=model('/example/level_env_usermods.sh',b'export SASMAKEHOMEDIR=1')
    r.hosts=[{'hostname':'node1'}, {'hostname':'node10'}]
    headings=['General Summary (node10):','General Summary (node1):']
    assert r.chapter_hosts(headings)==r.hosts[::-1]
    assert r.chapter_hosts(headings[::-1])==r.hosts
    with pytest.raises(ValueError):
        r.chapter_hosts([headings[0]]*2)


def test_uploaded_reference_claim_cannot_establish_a_modification():
    r=model('/example/level_env_usermods.sh',b'export SASMAKEHOMEDIR=1')
    row,=r.inventory['configuration_instructions']
    row.update(reference_sha256='a'*64,reference_origin='untrusted',reference_class='vendor_default')
    assert not RemainingData(r).custom(HOST)
