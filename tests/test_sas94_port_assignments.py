"""Configured port regression tests: synthetic XML/CSV, not a live SAS test."""
from pathlib import Path
import csv
import json
from xml.sax.saxutils import quoteattr
from zipfile import ZipFile

import pytest
from lxml import etree

from app.platforms.sas94.evidence import analyze_sources, consolidate, _adapt_collection
from app.platforms.sas94.port_rules import RULES, projection
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import revise_remaining
from app.documents.text_ranges import text_of
from tests.test_sas94_key_configuration import sample


def component(oid,cls,values,host='node-a',typ='SoftwareComponent',extra=''):
    note='\n'.join(k+'='+str(v) for k,v in values)
    return '<'+typ+' Id="'+oid+'" Name="Synthetic application" ClassIdentifier='+quoteattr(cls)+'>'+(
        '<AssociatedMachine><Machine Id="M-'+host+'" DNSName="'+host+'"/></AssociatedMachine>' if host else '')+extra+'<Notes><TextStore Id="N-'+oid+'" StoredText='+quoteattr(note)+'/></Notes></'+typ+'>'


def model(tmp_path,objects):
    p=tmp_path/'ports.xml';p.write_text('<GetMetadataObjects><Objects>'+''.join(objects)+'</Objects></GetMetadataObjects>')
    bundle=consolidate([sample(topology='Multi-Machine Deployment'),sample('node-b',topology='Multi-Machine Deployment'),
                        analyze_sources(p,client='Example',environment='TEST')])
    return RemainingData(Resolver(bundle,{}))


def test_every_selected_property_reaches_mapping_with_source_and_nondefault_port(tmp_path):
    objects=[]
    for i,r in enumerate(RULES):
        values=[(r['key'],12000+i)]
        if r['host']:values.append((r['host'],'smtp.remote' if r['kind']=='dependency' else 'node-a'))
        if r['enabled']:values.append((r['enabled'],'true'))
        objects.append(component('P'+str(i),r['cls'],values,typ='ServiceComponent' if not r['cls'] else
                                'ServerComponent' if r['cls'] in {'iom spawner','sasinfrastructuredata'} else 'SoftwareComponent'))
    m=model(tmp_path,objects);rows=m.ports('node-a')
    assert len(rows)==len(RULES) and not m.ports('node-b')
    assert {int(r['port']['value']) for r in rows}==set(range(12000,12000+len(RULES)))
    for row in rows:
        assert row['port']['status']=='confirmed'
        refs=[s for s in row['port']['sources'] if s.get('property')]
        assert refs and all(s.get('sha256') and s.get('locator') and s.get('property_line') for s in refs)
        assert not row['port']['port_assignments'][0]['operationally_tested']
    smtp=next(r for r in rows if r['product']['value']=='E-Mail Server')
    assert smtp['port']['port_assignments'][0]['endpoint_host']=='smtp.remote'


def test_invalid_conflicting_disabled_unowned_and_remote_properties_are_not_filled(tmp_path):
    objects=[component('D','globalroot',[('vfabrcersvrc.server.http.port','7880'),('vfabrcersvrc.host','node-a'),('vfabrcersvrc.is_enabled','false')]),
             component('X','jps',[('services.rmi.port','0'),('services.rmi.host','node-a')]),
             component('C','jps',[('services.rmi.port','5111'),('services.rmi.port','5112'),('services.rmi.host','node-a')]),
             component('U','jps',[('services.rmi.port','5113')],host=''),
             component('R','jps',[('services.rmi.port','5114'),('services.rmi.host','node-b')]),
             component('SECRET','jps',[('services.rmi.port','password=PRIVATE_SENTINEL'),('services.rmi.password','PRIVATE_SENTINEL')])]
    m=model(tmp_path,objects)
    assert not m.ports('node-a')
    assert [r['port']['value'] for r in m.ports('node-b')]==['5114']
    assert any('Conflicting configured port' in r['reason'] for r in m.issues)
    assert 'PRIVATE_SENTINEL' not in json.dumps(m.r.inventory)


def test_collected_port_inventory_populates_section_without_metadata_objects():
    bundle = sample(topology='Multi-Machine Deployment')
    source = {'id': 'port-source', 'source_id': 'port-source', 'path': '/opt/sas/config/server.conf',
              'sha256': 'a' * 64, 'locator': 'property:server.mailsrv.port', 'line': 12}
    bundle['sources'].append(source)
    bundle['inventories']['ports'] = [{
        'key': 'server.mailsrv.port', 'port': '2525', 'product': None,
        'source_host': 'node-a', 'target_host': 'smtp.example.test',
        'status': 'confirmed', 'scope': {'host': 'node-a'}, 'source': source,
    }]
    model = RemainingData(Resolver(bundle, {}))
    rows = model.ports('node-a')
    row, = [item for item in rows if item['port']['value'] == '2525']
    assert row['product']['value'] == 'E-Mail Server'
    assert row['port']['port_assignments'][0]['endpoint_host'] == 'smtp.example.test'
    assert row['port']['port_assignments'][0]['operationally_tested'] is False


def test_middle_tier_does_not_promote_shared_compute_ports_and_names_web_instance():
    bundle = sample(topology='Multi-Machine Deployment')
    role = {'key': 'collection.roles', 'value': ['middle-tier'], 'host': 'node-a',
            'status': 'confirmed', 'evidence_class': 'operator_assertion',
            'source': {'file': '/capture/roles', 'sha256': 'b' * 64, 'locator': 'role'}}
    bundle['facts'].append(role)
    source = {'id': 'port-source', 'source_id': 'port-source',
              'path': '/custom/Lev1/Web/WebAppServer/SASServer11_1/conf/catalina.properties',
              'sha256': 'c' * 64, 'locator': 'property:nio.http.port', 'line': 12}
    bundle['sources'].append(source)
    bundle['inventories']['ports'] = [
        {'key': 'iomsrv.metadatasrv.port', 'port': '8561', 'source_host': 'node-a',
         'status': 'confirmed', 'scope': {'host': 'node-a'}, 'source': source},
        {'key': 'services.rmi.port', 'port': '5091', 'source_host': 'node-a',
         'status': 'confirmed', 'scope': {'host': 'node-a'}, 'source': source},
        {'key': 'nio.http.port', 'port': '9080', 'source_host': 'node-a',
         'status': 'confirmed', 'scope': {'host': 'node-a'}, 'source': source},
    ]
    rows = RemainingData(Resolver(bundle, {})).ports('node-a')
    assert not any(row['product']['value'] in {
        'SAS Metadata Server', 'SAS Foundation Services', 'SAS Workspace Server',
        'SAS/CONNECT Spawner'
    } for row in rows)
    web, = [row for row in rows if row['port']['value'] == '9080']
    assert web['product']['value'] == 'SAS Web Application Server SASServer11'


def test_equal_display_ports_keep_each_property_and_protocol(tmp_path):
    m=model(tmp_path,[component('IRS','txainfretsrv',[
        ('txainfretsrv.qs.server.port','12001'),('txainfretsrv.qs.server.udp.port','12001'),('txainfretsrv.server.host','node-a')])])
    rows=m.ports('node-a');assert len(rows)==1
    assert len(rows[0]['port']['port_assignments'])==2
    assert {r['protocol'] for r in rows[0]['port']['port_assignments']}=={'not specified','UDP'}


def test_published_web_endpoint_is_not_internal_connector_and_alias_is_explicit(tmp_path):
    edge='<DependsOnComponents><SoftwareComponent Id="W" ClassIdentifier="webappsrv"/></DependsOnComponents>'
    m=model(tmp_path,[component('W','webappsrv',[
        ('webappsrv.host','node-a'),('webappsrv.serverCustomer.name','Customer14'),
        ('webappsrv.serverCustomer.is_enabled','true'),('webappsrv.serverCustomer.https.port.actual','9444'),
        ('webappsrv.serverDisabled.name','Disabled'),('webappsrv.serverDisabled.is_enabled','false'),
        ('webappsrv.serverDisabled.https.port.actual','9333')]),
        component('APP','custom',[('webapp.custom.port','8344'),('webapp.custom.host','loadbalancer.remote'),
            ('webapp.custom.protocol','https'),('webapp.custom.legal.name','Custom Portal'),
            ('webapp.other.port','8555')],extra=edge)])
    rows=m.ports('node-a');assert {r['port']['value'] for r in rows}=={'9444','8344'}
    published=next(r for r in rows if r['port']['value']=='8344')
    assert published['product']['value']=='Custom Portal'
    assert published['port']['port_assignments'][0]['endpoint_host']=='loadbalancer.remote'
    assert any(s.get('property')=='webapp.custom.protocol' for s in published['port']['sources'])
    assert not m.ports('node-b')


def test_deployment_level_binding_does_not_spread_across_hosts(tmp_path):
    edge='<DependsOnComponents><SoftwareComponent Id="L" ClassIdentifier="levdirroot"/></DependsOnComponents>'
    m=model(tmp_path,[component('L','levdirroot',[('os.localhost.fqdn.host.name','node-a')],host=''),
                     component('Agent','hyperagntc',[('hyperagntc.agent.setup.agentPort','2149')],host='',extra=edge)])
    assert [r['port']['value'] for r in m.ports('node-a')]==['2149']
    assert not m.ports('node-b')


def test_sas_and_awk_allowlists_are_generated_from_same_rules():
    from scripts.sync_sas94_port_rules import sync
    sync(check=True)


def test_portable_awk_preserves_every_selected_field_and_service_component(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files,parse,PREFIX
    files=metadata_files(tmp_path);expected=[]
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as f:
        w=csv.writer(f)
        for i,(cls,keys) in enumerate(sorted(projection().items())):
            typ='ServiceComponent' if not cls else 'ServerComponent' if cls in {'iom spawner','sasinfrastructuredata'} else 'SoftwareComponent'
            oid='P'+str(i);w.writerow(PREFIX+[typ,oid,'ClassIdentifier',cls,'0','ok'])
            for key in sorted(keys):
                value='true' if key.endswith('is_enabled') else 'node-a' if key.endswith('host') else '12345'
                w.writerow(PREFIX+[typ,oid,'ReportProperty:'+key,value,'0','ok']);expected.append((oid,key,value))
            w.writerow(PREFIX+[typ,oid,'ReportProperty:password','PRIVATE_SENTINEL','0','ok'])
    result,facts=parse('metadata',files,salvage=True)
    assert 'PRIVATE_SENTINEL' not in result.stdout
    bundle=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                             {'path':'collector.json','sha256':'a'*64})
    m=RemainingData(Resolver(consolidate([sample(),bundle]),{}))
    for oid,key,value in expected:assert m.m.prop(oid,key)['value']==value,(oid,key)


def test_targeted_ports_revision_leaves_other_sections_and_styles_untouched(tmp_path):
    m=model(tmp_path,[component('S','iom spawner',[('spawner.objectspawnr.portbank.port1','8809'),('spawner.objectspawnr.host','node-a')])])
    bundle=consolidate([sample(),analyze_sources(tmp_path/'ports.xml',client='Example',environment='TEST')])
    base=tmp_path/'base.docx';generate_report(bundle,base)
    output=tmp_path/'ports.docx';result=revise_remaining(bundle,base,output,sections=['ports'])
    assert [s['section'] for s in result['sections']]==['ports']
    assert result['validation']['other_body_xml_byte_identical']
    with ZipFile(base) as old,ZipFile(output) as new:
        assert all(old.read(n)==new.read(n) for n in old.namelist() if n!='word/document.xml')
        body=etree.fromstring(new.read('word/document.xml')).find('w:body',NS)
        assert '8809' in ''.join(text_of(n) for n in body)
    with pytest.raises(ValueError):revise_remaining(bundle,base,tmp_path/'bad.docx',sections=['invalid'])
