"""Per-host installation: original prose, source ownership and no truncation."""
from copy import deepcopy
from zipfile import ZipFile
import pytest
from lxml import etree

from app.documents.text_ranges import text_of
from app.documents.word import body_child_spans
from app.platforms.sas94.evidence import _adapt_collection, consolidate, validate_bundle
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.platforms.sas94.installation_distribution import DistributionData, render_host, revise_distribution, distribution_bounds


def sample(host='node-a',media=True):
    source={'file':'/capture/registry.xml','sha256':'a'*64,'locator':'/Registry/Key/Value'}
    def fact(key,value,kind='live_system'):
        return {'key':key,'value':value,'host':host,'status':'confirmed','evidence_class':kind,'source':source}
    facts=[fact('system.hostname',host),fact('system.fqdn',host+'.example.org'),
           fact('sas.version','9.4M9','sas_session'),fact('collection.roles','compute','manual_user'),
           fact('sas.paths.plan',f'/sas/{host}/plan.xml','manual_user'),
           fact('sas.sid_file',f'/sas/{host}/depot/sid_files/SAS94_test.txt','recorded_configuration'),
           fact('sas.products',{'product_id':'base','name':'Base SAS '+host,'version':'9.4','location':'/sas/SASHome'},'installation_registry')]
    if media:facts.append(fact('sas.paths.depot',f'/sas/{host}/depot','manual_user'))
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':host,
                             'collected_utc':'2026-11-06T12:00:00Z','facts':facts},{'path':host+'.json','sha256':'b'*64})


def test_host_resources_and_products_never_cross_tiers():
    bundle=consolidate([sample('a'),sample('b')]);assert validate_bundle(bundle)['passed']
    model=DistributionData(Resolver(bundle,{}))
    for host in ['a','b']:
        data=model.host(host)
        assert data['values']['hostname']['value']==host+'.example.org'
        assert data['values']['role']['value']=='Compute Server'
        assert data['values']['media_location']['value']==f'/sas/{host}/depot'
        assert data['values']['media_host']['value']==host+'.example.org'
        assert data['values']['plan_file']['value']==f'/sas/{host}/plan.xml'
        assert [r['value'] for r in data['products']]==['Base SAS '+host]
        assert all(r['sources'] for r in data['values'].values())


def test_unbound_depot_and_sid_parent_cannot_fill_actual_media():
    bundle=sample(media=False);r=next(f for f in bundle['facts'] if f['key']=='sas.sid_file')
    bundle['facts'].append(dict(deepcopy(r),key='configuration.sas.startup.location',value='/unbound/depot',scope={'host':None}))
    model=DistributionData(Resolver(bundle,{}));data=model.host('node-a')
    assert data['values']['media_location']['value'] is None
    assert data['values']['media_host']['value'] is None
    assert data['values']['sid_file']['value'].endswith('/sid_files/SAS94_test.txt')
    for f in bundle['facts']:
        if f['key']=='collection.roles':f['value']='Diagnostic narrative';f['evidence_class']='source_derived_summary'
    assert DistributionData(Resolver(bundle,{})).role('node-a')['value'] is None


def test_attributed_resource_answer_is_scoped_to_its_host():
    bundle=consolidate([sample('a',media=False),sample('b',media=False)])
    answers={'servers[a].installation.media_location':{'value':'/confirmed/depot','provided_by':'Operator'},
             'servers[a].installation.media_host':{'value':'depot-host','provided_by':'Operator'}}
    model=DistributionData(Resolver(bundle,answers))
    assert model.host('a')['values']['media_location']['value']=='/confirmed/depot'
    assert model.host('a')['values']['media_host']['value']=='depot-host'
    assert model.host('b')['values']['media_location']['value'] is None
    assert model.host('a')['values']['media_location']['status']=='provided'


@pytest.mark.parametrize('selected_status', ['confirmed','not_found','error'])
def test_plan_uses_collector_selection_not_historical_responsefile(selected_status):
    bundle=sample()
    selected=next(f for f in bundle['facts'] if f['key']=='sas.plan_file')
    selected['status']=selected_status
    historical=dict(deepcopy(selected),value='/old/installation/plan.xml',
                    evidence_class='recorded_configuration',status='confirmed')
    bundle['facts'].append(historical)
    model=DistributionData(Resolver(bundle,{}))
    record=model.path('plan_file','node-a')
    assert record['value']==('/sas/node-a/plan.xml' if selected_status=='confirmed' else None)
    assert model.mapping()['historical_plan_paths'][0]['value']=='/old/installation/plan.xml'
    # Without a collector selection, report the recorded installation path
    # without claiming a current filesystem or content verification.
    bundle['facts'].remove(selected)
    fallback=DistributionData(Resolver(bundle,{})).path('plan_file','node-a')
    assert fallback['value']=='/old/installation/plan.xml'
    assert fallback['resource_basis']=='recorded_installation_path'


def test_recorded_plan_conflicts_and_unbound_paths_remain_unresolved():
    bundle=sample();bundle['facts']=[f for f in bundle['facts'] if f['key']!='sas.plan_file']
    prototype=deepcopy(bundle['facts'][0])
    prototype.update(key='sas.plan_file',value='/one/plan.xml',evidence_class='recorded_configuration')
    bundle['facts'].append(prototype)
    bundle['facts'].append(dict(deepcopy(prototype),value='/two/plan.xml'))
    assert DistributionData(Resolver(bundle,{})).path('plan_file','node-a')['status']=='conflict'
    for f in bundle['facts']:
        if f['key']=='sas.plan_file':f['scope']['host']=None
    assert DistributionData(Resolver(bundle,{})).path('plan_file','node-a')['value'] is None


def installer_evidence(*,aliases=('physical-host','node-a'),identity_source='/capture/install.properties'):
    facts=[]
    for key,value,path,scope,kind in [
        ('configuration.sas.startup.location','/recorded/depot','/capture/install.properties',None,'file_configuration'),
        ('configuration.os.localhost.host.name','physical-host',identity_source,None,'file_configuration'),
        ('system.host_aliases',list(aliases),'/operator/aliases.json','node-a','operator_assertion')]:
        facts.append({'key':key,'value':value,'host':scope,'status':'confirmed','evidence_class':kind,
                      'source':{'file':path,'sha256':'c'*64,'locator':key}})
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':None,'facts':facts},
                             {'path':'installer-capture.json','sha256':'d'*64})


def test_installer_depot_joins_same_file_hostname_with_scoped_alias_provenance():
    bundle=consolidate([sample(media=False),installer_evidence()])
    assert validate_bundle(bundle)['passed']
    before=deepcopy(bundle)
    data=DistributionData(Resolver(bundle,{})).host('node-a')['values']
    assert data['media_location']['value']=='/recorded/depot'
    assert data['media_host']['value']=='physical-host'
    assert data['hostname']['value']=='node-a.example.org'
    for key in ['media_location','media_host']:
        assert {s['path'] for s in data[key]['sources']}=={'/capture/install.properties','/operator/aliases.json'}
        assert {s['locator'] for s in data[key]['sources']}=={'configuration.sas.startup.location','configuration.os.localhost.host.name','system.host_aliases'}
    assert bundle==before  # No global rebinding or additional physical host.


@pytest.mark.parametrize('case',['undeclared','different_host','different_file','conflicting_aliases','failed_location','conflicting_location','other_report_host'])
def test_installer_depot_cannot_borrow_an_unrelated_or_unresolved_identity(case):
    installer=installer_evidence(aliases=() if case=='undeclared' else ('physical-host','another-alias') if case=='different_host' else ('physical-host','node-a'),
                                 identity_source='/other/install.properties' if case=='different_file' else '/capture/install.properties')
    bundle=consolidate([sample(media=False),installer])
    if case=='other_report_host':bundle=consolidate([bundle,sample('physical-host',media=False)])
    if case=='conflicting_aliases':
        alias=next(f for f in bundle['facts'] if f['key']=='system.host_aliases');alias['status']='conflict'
    if case in {'failed_location','conflicting_location'}:
        location=next(f for f in bundle['facts'] if f['key']=='configuration.sas.startup.location')
        location['status']='error' if case=='failed_location' else 'conflict'
    assert DistributionData(Resolver(bundle,{})).path('media_location','node-a')['value'] is None


def test_explicit_depot_selection_has_priority_over_recorded_installer_location():
    bundle=consolidate([sample(),installer_evidence()])
    values=DistributionData(Resolver(bundle,{})).host('node-a')['values']
    assert values['media_location']['value']=='/sas/node-a/depot'
    assert values['media_host']['value']=='node-a.example.org'
    selected=next(f for f in bundle['facts'] if f['key']=='sas.depot')
    selected['status']='not_found'
    assert DistributionData(Resolver(bundle,{})).path('media_location','node-a')['value'] is None


def test_plan_conflicts_require_resolution_and_scoped_answer_never_crosses_hosts():
    bundle=consolidate([sample('a'),sample('b')])
    selected=next(f for f in bundle['facts'] if f['key']=='sas.plan_file' and f['scope']['host']=='a')
    bundle['facts'].append(dict(deepcopy(selected),value='/different/plan.xml'))
    assert DistributionData(Resolver(bundle,{})).path('plan_file','a')['status']=='conflict'
    answers={'servers[a].installation.plan_file':{'value':'/confirmed/plan.xml','provided_by':'Collector operator'}}
    model=DistributionData(Resolver(bundle,answers))
    assert model.path('plan_file','a')['value']=='/confirmed/plan.xml'
    assert model.path('plan_file','b')['value']=='/sas/b/plan.xml'


def test_product_sources_deduplicate_only_within_host_and_reject_plans():
    bundle=sample();rows=bundle['inventories']['products'];copy=deepcopy(rows[0]);copy['source']['source_id']='second-source';rows.append(copy)
    for kind in ['supplied_license','planned']:
        rows.append(dict(deepcopy(copy),name='Never installed',evidence_class=kind))
    rows.append(dict(deepcopy(copy),name='Unbound component',scope={'host':None}))
    rows.append(dict(deepcopy(copy),name='Unknown status',status='conflict'))
    result=DistributionData(Resolver(bundle,{})).products('node-a')
    assert [r['value'] for r in result]==['Base SAS node-a',None]
    assert len(result[0]['sources'])==2


def test_original_sentence_spacing_labels_and_missing_only_highlight():
    model=DistributionData(Resolver(sample(media=False),{}));heading=etree.Element('{'+NS['w']+'}p')
    nodes=render_host(model,'node-a',heading)
    texts={i:text_of(n) for n,i,_ in nodes}
    assert texts[179]=='Compute Server (node-a.example.org)'
    assert texts[180]=='The SAS Software installation occurred on the  node-a.example.org server. The location of the SAS Installation Media, SAS Installation Plan file, SAS Installation Data (SID) file and installed SAS Product bundles are documented below:'
    assert texts[182]=='SAS Installation Media:' and texts[185]=='SAS Installation Resources:' and texts[189]=='Products:'
    assert texts[183]=='To be confirmed on To be confirmed'
    media=next(n for n,i,_ in nodes if i==183)
    marked=media.xpath('.//w:r[w:rPr/w:highlight[@w:val="yellow"]]',namespaces=NS)
    assert [text_of(r) for r in marked]==['To be confirmed','To be confirmed']


def test_large_product_list_uses_one_original_paragraph_per_name():
    bundle=sample();rows=bundle['inventories']['products'];proto=deepcopy(rows[0])
    for i in range(80):rows.append(dict(deepcopy(proto),name=f'Extra component {i:03d}'))
    nodes=render_host(DistributionData(Resolver(bundle,{})),'node-a',etree.Element('{'+NS['w']+'}p'))
    products=[text_of(n) for n,i,_ in nodes if i==190]
    assert len(products)==81 and products==sorted(products,key=str.casefold)


def test_full_and_targeted_paths_share_rules_and_preserve_other_sections(tmp_path):
    bundle=sample();base=tmp_path/'full.docx';out=tmp_path/'target.docx'
    result=generate_report(bundle,base);revised=revise_distribution(bundle,base,out)
    assert result['installation_distribution_mapping']['hosts']==revised['page_mapping']['hosts']
    with ZipFile(base) as z:a={n:z.read(n) for n in z.namelist()}
    with ZipFile(out) as z:b={n:z.read(n) for n in z.namelist()}
    assert all(a[n]==b[n] for n in a if n!='word/document.xml')
    old,new=a['word/document.xml'],b['word/document.xml'];ot,nt=etree.fromstring(old),etree.fromstring(new)
    sa,ea,_=distribution_bounds(ot);sb,eb,_=distribution_bounds(nt);pa,pb=body_child_spans(old),body_child_spans(new)
    assert old[:pa[sa][0]]==new[:pb[sb][0]] and old[pa[ea-1][1]:]==new[pb[eb-1][1]:]
    for tree in [ot,nt]:
        starts=tree.xpath('//w:bookmarkStart/@w:id',namespaces=NS);ends=tree.xpath('//w:bookmarkEnd/@w:id',namespaces=NS)
        assert sorted(starts)==sorted(ends) and len(set(starts))==len(starts)
    other=sample('wrong-host')
    with pytest.raises(ValueError,match='expected source host'):revise_distribution(other,base,tmp_path/'wrong.docx')
