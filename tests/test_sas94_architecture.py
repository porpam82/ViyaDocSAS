"""Page 10: no invented topology, scoped sources and exact OOXML boundaries."""
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from PIL import Image
import pytest

from app.documents.word import body_child_spans
from app.platforms.sas94.architecture import ArchitectureData, architecture_bounds, diagram_png, revise_architecture
from app.platforms.sas94.evidence import _adapt_collection, consolidate, validate_bundle
from app.platforms.sas94.report import Resolver, NS, generate_report, _format_audit
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_branding_deployment import host_bundle


def example(host='node-a', root='/custom/config/Lev2'):
    src={'file':'/collection/registry.xml','sha256':'a'*64,'locator':'/Registry/Key/Value'}
    def fact(key,value,kind='live_system',source=src):
        return {'key':key,'value':value,'host':host,'status':'confirmed','source':source,'evidence_class':kind}
    facts=[fact('system.hostname',host),fact('system.fqdn',host+'.example.org'),
           fact('system.os','Red Hat Enterprise Linux release 9.8 (Plow)'),
           fact('sas.version','9.4M9','sas_session'),fact('sas.paths.home','/custom/SASHome','installation_registry'),
           fact('deployment.type','Single Machine Deployment','operator_assertion'),
           fact('sas.products',{'name':'Base SAS','product_id':'base','version':'9.4','installation_path':'/custom/SASHome/SASFoundation/9.4'},'installation_registry'),
           fact('sas.configuration',{'key':'CATALINA_BASE','value':root+'/Web/WebAppServer/CustomInstance'},
                'literal_source_not_executed',{'file':'/collection/setenv.sh','sha256':'b'*64,'locator':'Shell assignment:CATALINA_BASE','line':3})]
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'PROD',
                              'hostname':host,'collected_utc':'2026-11-06T12:00:00Z','facts':facts},
                             {'path':host+'.json','sha256':'c'*64})


def model(bundle): return ArchitectureData(Resolver(bundle,{})).mapping()


def test_single_host_aliases_custom_paths_and_per_element_sources():
    bundle=example();assert validate_bundle(bundle)['passed']
    mapping=model(bundle);assert mapping['deployment']['value']=='Single Machine Deployment'
    host,=mapping['hosts']
    assert host['hostname']['value']=='node-a.example.org'
    assert host['operating_system']['value']=='Red Hat Enterprise Linux 9.8'
    assert host['configuration_roots'][0]['value']=='/custom/config/Lev2'
    assert host['web_instances'][0]['value'].endswith('/CustomInstance')
    assert host['installed_components'][0]['value']=='Base SAS 9.4'
    assert host['web_instances'][0]['sources'][0]['line']==3
    assert all(f['record']['sources'] for f in mapping['fields'] if f['record'].get('value'))
    assert mapping['status']=='partial' and host['configuration_coverage']['value'] is None


def test_plans_licences_and_remote_endpoints_do_not_create_machines_or_services():
    bundle=example();extra=deepcopy(bundle['inventories']['products'][0])
    extra.update(name='SAS Metadata Server',product_id='meta',scope={'host':'remote'},evidence_class='supplied_license')
    bundle['inventories']['products'].append(extra)
    bundle['inventories']['planned_machines']=[{'name':'planned-b'}]
    bundle['inventories']['endpoints']=[{'host':'vip.example.org','status':'confirmed','port':8561}]
    mapping=model(bundle)
    assert len(mapping['hosts'])==1
    assert [r['value'] for r in mapping['hosts'][0]['installed_components']]==['Base SAS 9.4']
    assert mapping['exclusions']['endpoint_hosts']==['vip.example.org']
    assert mapping['exclusions']['planned_machine_count']==1


def test_conflicting_configuration_and_unbound_registry_do_not_fill_graph():
    bundle=example()
    bundle['inventories']['products'][0]['scope']['host']=None
    bundle['inventories']['configuration'][0]['status']='conflict'
    mapping=model(bundle);host=mapping['hosts'][0]
    assert not host['installed_components'] and not host['web_instances']


def test_shared_configuration_components_do_not_change_declared_physical_grid_role():
    """Shared SASConfig remains evidence while the diagram keeps physical roles."""
    from tests.test_sas94_report_component_scope import component as scoped_component, fact, bundle as scoped_bundle
    metadata = scoped_component('/shared/Lev1/SASMeta/MetadataServer',
                                'metadata_server', 'MetadataServer.sh')
    database = scoped_component('/shared/Lev1/WebInfrastructurePlatformDataServer/data',
                                'web_database', 'postgresql.conf')
    role = fact('collection.roles', ['grid-execution'], '/capture/roles',
                kind='operator_assertion')
    mapped = model(scoped_bundle(metadata, database, role))
    host, = mapped['hosts']
    assert {row['value'] for row in host['roles']} == {'Grid Node', 'Compute'}
    assert {row['type'] for row in host['component_placement_evidence']} >= {
        'metadata_server', 'web_database'
    }


def test_multimachine_and_conflicting_single_declaration():
    bundle=consolidate([host_bundle('a'),host_bundle('b')])
    mapping=model(bundle)
    assert mapping['deployment']['value']=='Multi-Machine Deployment' and len(mapping['hosts'])==2
    assert Image.open(BytesIO(diagram_png(mapping))).format=='PNG'
    bundle=consolidate([example('a'),example('b')])
    mapping=model(bundle)
    assert mapping['deployment']['status']=='conflict' and mapping['deployment']['value'] is None
    assert len(mapping['hosts'])==2


def test_no_hosts_and_capacity_are_explicit_without_silent_truncation():
    mapping=model({'facts':[],'inventories':{}})
    assert not mapping['hosts'] and mapping['deployment']['value'] is None
    blob=diagram_png(mapping);assert blob==diagram_png(mapping)
    assert Image.open(BytesIO(blob)).size==(3200,1432)
    mapping['hosts']=model(example())['hosts']*5
    assert Image.open(BytesIO(diagram_png(mapping))).height > 1432


def test_targeted_change_preserves_controlled_styles_and_other_document_sections(tmp_path, constructed_sas94_template):
    bundle=example();out=tmp_path/'architecture.docx'
    result=revise_architecture(bundle,constructed_sas94_template,out)
    assert result['validation']['evidence_coverage']=='partial'
    with ZipFile(constructed_sas94_template) as z: old={n:z.read(n) for n in z.namelist()}
    with ZipFile(out) as z: new={n:z.read(n) for n in z.namelist()}
    for name in ['word/styles.xml', 'word/numbering.xml', 'word/theme/theme1.xml']:
        assert old[name] == new[name]
    assert not any('embeddings/' in name or name.startswith('customXml/') for name in new)
    a,b=etree.fromstring(old['word/document.xml']),etree.fromstring(new['word/document.xml'])
    start,end=architecture_bounds(a);new_start,new_end=architecture_bounds(b)
    s1=body_child_spans(old['word/document.xml']);s2=body_child_spans(new['word/document.xml'])
    assert old['word/document.xml'][:s1[start][0]]==new['word/document.xml'][:s2[start][0]]
    assert old['word/document.xml'][s1[end-1][1]:]==new['word/document.xml'][s2[new_end-1][1]:]
    section = b.find('w:body', NS)[new_start:new_end]
    assert sum(len(node.findall('.//wp:inline', NS)) for node in section) == 1
    assert [name for name in new if '/architecture-panel-' in name] == ['word/media/architecture-panel-1.png']
    assert result['validation']['architecture']['embedded_png_hashes_verified']
    assert _format_audit([a],[b])['status']=='passed'
    # The exception must not admit an unrelated layout change.
    p=b.find('w:body/w:p/w:pPr',NS);etree.SubElement(p,'{'+NS['w']+'}pageBreakBefore')
    with pytest.raises(ValueError,match='formatting'): _format_audit([a],[b])


def test_full_generation_and_targeted_revision_share_diagram(tmp_path, constructed_sas94_template):
    bundle=example();full=tmp_path/'full.docx';target=tmp_path/'target.docx'
    result=generate_report(bundle,full)
    revise_architecture(bundle,constructed_sas94_template,target)
    assert result['architecture_mapping']['hosts'][0]['hostname']['value']=='node-a.example.org'
    with ZipFile(full) as a,ZipFile(target) as b:
        assert a.read('word/media/architecture-panel-1.png')==b.read('word/media/architecture-panel-1.png')
        for archive in (a, b):
            assert [name for name in archive.namelist() if '/architecture-panel-' in name] == ['word/media/architecture-panel-1.png']
