"""Remaining template sections with synthetic Metadata; no live SAS claim."""
from pathlib import Path
from zipfile import ZipFile
import json
from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.platforms.sas94.report_metadata import Metadata
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render, revise_remaining, catalog
from tests.test_sas94_key_configuration import sample


def fixture(tmp_path):
    p=tmp_path/'DocB.xml'
    p.write_text('''<GetMetadataObjects><Objects>
    <SoftwareComponent Id="G" ClassIdentifier="levdirroot"><Notes><TextStore StoredText="os.localhost.fqdn.host.name=node-a"/></Notes></SoftwareComponent>
    <ServerComponent Id="S" Name="Payments Workspace" ClassIdentifier="440196d4-90f0-11d0-9f41-00a024bb830c">
      <AssociatedMachine><Machine Id="M" DNSName="node-a"/></AssociatedMachine>
      <SourceConnections><TCPIPConnection Id="C" Name="Workspace bridge" HostName="node-a" Port="8599" CommunicationProtocol="TCP"/></SourceConnections>
      <Properties><Property PropertyName="Command" DefaultValue="/customer/Payments/WorkspaceServer.sh -metapass PRIVATE_SENTINEL"/></Properties>
    </ServerComponent>
    <SoftwareComponent Id="SW" ClassIdentifier="customweb" Name="Customer Portal"><DeployedComponents><DeployedComponent Id="D"/></DeployedComponents></SoftwareComponent>
    <DeployedComponent Id="D" Name="Registered SAS Application"><DescriptiveComponent><SoftwareComponent Id="SW"/></DescriptiveComponent>
      <SourceConnections><TCPIPConnection Id="W" Name="Portal" HostName="node-a" Port="8443" CommunicationProtocol="https" Service="/portal"/></SourceConnections>
    </DeployedComponent>
    <SASLibrary Id="L" Name="Payments Data" Engine="BASE" Libref="PAY"><UsingPackages><Directory Id="DIR" DirectoryName="/customer/payments"/></UsingPackages></SASLibrary>
    <SASLibrary Id="LR" Name="Relative Data" Engine="BASE"><UsingPackages><Directory Id="REL" DirectoryName="Data" IsRelative="0"/></UsingPackages></SASLibrary>
    <SoftwareComponent Id="B" ClassIdentifier="svrbakupevm" Name="Backup"><Notes><TextStore StoredText="svrbakupevm.retention.period.days=45&#10;svrbakupevm.shared.vault.dir=/customer/vault&#10;password=PRIVATE_SENTINEL"/></Notes></SoftwareComponent>
    </Objects></GetMetadataObjects>''')
    return consolidate([sample(all_in_one=False),analyze_sources(p,client='Example',environment='TEST')])


def test_metadata_edges_preserve_sources_and_drop_secret_command_operands(tmp_path):
    bundle=fixture(tmp_path)
    assert 'PRIVATE_SENTINEL' not in json.dumps(bundle)
    m=Metadata(Resolver(bundle,{}))
    assert m.targets('S','SourceConnections')==['C']
    assert m.prop('S','LaunchScript')['value']=='/customer/Payments/WorkspaceServer.sh'
    assert m.prop('B','svrbakupevm.retention.period.days')['value']=='45'
    assert m.prop('B','svrbakupevm.retention.period.days')['sources'][0]['locator'].endswith('/@StoredText')


def test_ports_urls_and_library_ownership_use_relationships(tmp_path):
    m=RemainingData(Resolver(fixture(tmp_path),{}))
    ports=m.ports('node-a')
    assert any(r['product']['value']=='SAS Workspace Server' and r['port']['value']=='8599' for r in ports)
    assert not m.ports('node-b')
    urls=m.urls()
    assert any(r['product']['value']=='Customer Portal' and r['url']['value']=='https://node-a:8443/portal' for r in urls)
    libs=m.libraries();assert len(libs)==2
    relative=next(r for r in libs if r['name']['value']=='Relative Data')
    assert relative['location']['value']=='Data' and not relative['location'].get('highlight')
    assert relative['location']['locations'][0]['path_kind']=='configured_relative'
    assert m.backup()[0]['value']=='/customer/vault' and m.backup()[1]['value']=='45'


def test_original_prose_and_prior_xml_preserved(tmp_path):
    bundle=fixture(tmp_path);base=tmp_path/'base.docx';generate_report(bundle,base)
    output=tmp_path/'remaining.docx';result=revise_remaining(bundle,base,output)
    assert result['validation']['other_body_xml_byte_identical']
    assert result['validation']['other_zip_members_byte_identical']
    assert len(result['sections'])==12
    with ZipFile(base) as a,ZipFile(output) as b:
        assert all(a.read(n)==b.read(n) for n in a.namelist() if n!='word/document.xml')
        body=etree.fromstring(b.read('word/document.xml')).find('w:body',NS)
        start=next(i for i,n in enumerate(body) if text_of(n).startswith('SAS Product port assignments ('))
        text='\n'.join(text_of(n) for n in list(body)[start:])
        assert 'Por confirmar' not in text
        assert 'The following table contains the ports that were assigned to SAS Products during installation.' in text
        assert 'Service Created (' in text
        assert 'PRIVATE_SENTINEL' not in text
    with pytest.raises(FileExistsError):revise_remaining(bundle,base,output)


def test_library_missing_connection_not_filled_from_another_library(tmp_path):
    b=fixture(tmp_path)
    for row in b['inventories']['report_metadata_edges']:
        if row['object_id']=='L' and row['association']=='UsingPackages':row['status']='error'
    m=RemainingData(Resolver(b,{}))
    row=next(r for r in m.libraries() if r['name']['value']=='Payments Data')
    assert row['location']['value'] is None


def test_client_library_remote_address_is_sourced_without_cross_library_fallback(tmp_path):
    source=tmp_path/'libraries.xml'
    source.write_text('''<GetMetadataObjects><Objects>
    <SASLibrary Id="L1" Name="LASR A" Engine="SASIOLA"><LibraryConnection>
      <SASClientConnection Id="C1" Name="Connection: LASR A" RemoteAddress="lasr-a.example" Port="10012"/>
    </LibraryConnection></SASLibrary>
    <SASLibrary Id="L2" Name="LASR B" Engine="SASIOLA"><LibraryConnection>
      <SASClientConnection Id="C2" RemoteAddress="lasr-b.example" Port="10032"/>
    </LibraryConnection></SASLibrary>
    <SASLibrary Id="L3" Name="Unresolved" Engine="SASIOLA"><LibraryConnection><SASClientConnection Id="C3"/></LibraryConnection></SASLibrary>
    <SASLibrary Id="L4" Name="Conflict" Engine="SASIOLA"><LibraryConnection>
      <SASClientConnection Id="C4" HostName="one.example" RemoteAddress="two.example" Port="10012"/>
    </LibraryConnection></SASLibrary>
    <SASLibrary Id="L5" Name="Bad port" Engine="SASIOLA"><LibraryConnection>
      <SASClientConnection Id="C5" RemoteAddress="bad.example" Port="65536"/>
    </LibraryConnection></SASLibrary>
    </Objects></GetMetadataObjects>''')
    m=RemainingData(Resolver(analyze_sources(source,client='Example',environment='TEST'),{}))
    rows={r['name']['value']:r for r in m.libraries()}
    assert rows['LASR A']['location']['value']=='Connection: LASR A\nHost: lasr-a.example\nPort: 10012'
    assert rows['LASR B']['location']['value']=='Connection: lasr-b.example\nHost: lasr-b.example\nPort: 10032'
    assert rows['LASR A']['location']['sources'] and rows['LASR A']['location']['status']=='confirmed'
    assert all(rows[name]['location']['value'] is None for name in ('Unresolved','Conflict','Bad port'))
    assert len(m.issues)==3


def test_rendered_support_is_standard_without_entitlement_question(tmp_path):
    m=RemainingData(Resolver(fixture(tmp_path),{}));nodes,mapping=render('support',m)
    p=next(n for n in nodes if 'Technical support is included' in text_of(n))
    assert not p.xpath('.//w:highlight[@w:val="yellow"]',namespaces=NS)
    assert mapping['cells'][0]['status']=='standard'
    assert mapping['cells'][0]['method']=='template_standard'
    assert mapping['cells'][0]['recorded_entitlement']['value'] is None
    assert mapping['cells'][1]['status']=='not_found'  # Missing site stays a real gap.
    assert mapping['pending_cells']==1
    assert '70341738' not in ''.join(text_of(n) for n in nodes)
    assert '70341739' not in ''.join(text_of(n) for n in nodes)


def test_contextroot_maps_custom_url_only_on_evidenced_host(tmp_path):
    from app.platforms.sas94.evidence import _adapt_collection
    p=tmp_path/'Context.xml'
    p.write_text('''<GetMetadataObjects><Objects>
    <SoftwareComponent Id="WEB" ClassIdentifier="webappsrv"><AssociatedMachine><Machine Id="M" DNSName="node-a"/></AssociatedMachine></SoftwareComponent>
    <SoftwareComponent Id="APP" ClassIdentifier="custom"><DependsOnComponents><SoftwareComponent Id="WEB"/></DependsOnComponents>
      <Notes><TextStore StoredText="webapp.custom.contextroot=UnusualPath&#10;webapp.custom.legal.name=Recorded Application"/></Notes>
    </SoftwareComponent></Objects></GetMetadataObjects>''')
    log=tmp_path/'GetTCPConnections.log'
    log.write_text(''.join('External URI https://'+host+':8443/UnusualPath/entry\n' for host in ('node-a','remote.example')))
    endpoints=analyze_sources(log,client='Example',environment='TEST')
    b=consolidate([sample(topology='Multi-Machine Deployment'),analyze_sources(p,client='Example',environment='TEST'),endpoints])
    rows=RemainingData(Resolver(b,{})).urls()
    assert next(r for r in rows if 'node-a' in r['url']['value'])['product']['value']=='Recorded Application'
    assert next(r for r in rows if 'remote.example' in r['url']['value'])['product']['value'] is None


def test_portable_metadata_report_properties_and_edges_feed_report(tmp_path):
    import csv
    from app.platforms.sas94.evidence import _adapt_collection
    from tests.test_sas94_shell_sas import metadata_files,parse,PREFIX
    files=metadata_files(tmp_path)
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as f:
        writer=csv.writer(f)
        for typ,oid,key,value in [
            ('SoftwareComponent','B','ClassIdentifier','svrbakupevm'),
            ('SoftwareComponent','B','ReportProperty:svrbakupevm.retention.period.days','45'),
            ('SoftwareComponent','B','RepositoryPath:svrbakupevm.shared.vault.dir','/custom/vault'),
            ('SoftwareComponent','APP','ClassIdentifier','custom'),
            ('SoftwareComponent','APP','Name','Recorded Portal'),
            ('SoftwareComponent','APP','ReportProperty:webapp.custom.contextroot','CustomRoot'),
            ('SoftwareComponent','APP','ReportProperty:password','PRIVATE_SENTINEL'),
            ('SoftwareComponent','APP','ReportProperty:svrbakupevm.retention.period.days','999'),
            ('DeployedComponent','D','Name','Deployed portal'),
            ('DeployedComponent','D','ClassIdentifier','custom')]:
            writer.writerow(PREFIX+[typ,oid,key,value,'0','ok'])
    with (tmp_path/'metadata-associations.csv').open('a',newline='') as f:
        csv.writer(f).writerow(PREFIX+['DeployedComponent','D','DescriptiveComponent','APP'])
    result,facts=parse('metadata',files,salvage=True)
    assert 'PRIVATE_SENTINEL' not in result.stdout
    imported=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                               {'path':'collector.json','sha256':'a'*64})
    model=RemainingData(Resolver(consolidate([sample(),imported]),{}))
    assert model.backup()[0]['value']=='/custom/vault'
    assert model.backup()[1]['value']=='45'
    assert model.m.prop('APP','webapp.custom.contextroot')['value']=='CustomRoot'
    assert model.product('D')['value']=='Recorded Portal'
    assert model.m.prop('APP','svrbakupevm.retention.period.days')['value'] is None


def test_metadata_cycles_and_conflicting_paths_remain_unresolved(tmp_path):
    p=tmp_path/'Conflict.xml'
    p.write_text('''<GetMetadataObjects><Objects>
      <SoftwareComponent Id="A"><DescriptiveComponent><SoftwareComponent Id="B"/></DescriptiveComponent></SoftwareComponent>
      <SoftwareComponent Id="B"><DescriptiveComponent><SoftwareComponent Id="A"/></DescriptiveComponent></SoftwareComponent>
      <SoftwareComponent Id="BACKUP" ClassIdentifier="svrbakupevm"><Notes><TextStore StoredText="svrbakupevm.shared.vault.dir=/one&#10;svrbakupevm.shared.vault.dir=/two"/></Notes></SoftwareComponent>
    </Objects></GetMetadataObjects>''')
    model=RemainingData(Resolver(consolidate([sample(),analyze_sources(p,client='Example',environment='TEST')]),{}))
    assert model.product('A')['value'] is None
    record=model.backup()[0]
    assert record['value'] is None
    assert model.m.prop('BACKUP','svrbakupevm.shared.vault.dir')['status']=='conflict'


def test_full_and_targeted_render_identical_remaining_cells(tmp_path):
    bundle=fixture(tmp_path)
    result=generate_report(bundle,tmp_path/'full.docx')
    review=revise_remaining(bundle,tmp_path/'full.docx',tmp_path/'targeted.docx')
    assert result['remaining_sections_mapping']['sections']==review['sections']


def test_no_python_collector_retains_manual_report_details_and_safe_properties(tmp_path):
    from tests.test_sas94_shell_entry import run,tools_path,package
    from tests.test_sas94_discovery import write
    config=tmp_path/'config'/'Lev9'
    write(config,'Utilities/configuration.properties','webapp.custom.contextroot=CustomRoot\npassword=PRIVATE_SENTINEL\n')
    result,output=run(tmp_path,'--config-root',config,'--skip-sas',
        '--report-custom-changes','SAS | /customer/Lev9 | sasv9_usermods.cfg | -MEMSIZE 4G | Approved sizing',
        '--report-group-purposes','sasusers | Authorized SAS users','--support-entitlement','yes',
        tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=60)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(output)
    assert archives and bundle['package_verification']['verified']
    model=RemainingData(Resolver(bundle,{}));host=bundle['hosts'][0]['hostname']
    assert model.custom(host)[0]['reason']['value']=='Approved sizing'
    assert model.custom(host)[0]['reason']['status']=='provided'
    assert model.groups()[0]['name']['value']=='sasusers'
    _,mapping=render('support',model)
    assert mapping['cells'][0]['status']=='standard'
    assert mapping['cells'][0]['recorded_entitlement']['value']=='yes'
    assert any(r.get('key')=='webapp.custom.contextroot' for r in bundle['inventories']['configuration'])
    assert 'PRIVATE_SENTINEL' not in json.dumps(bundle)
