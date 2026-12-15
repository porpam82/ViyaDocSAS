"""Portable offline fixtures and simulated Linux installations. No SAS launch."""
import json

import pytest

from app.platforms.sas94.general_summary import SummaryData
from app.platforms.sas94.installation_distribution import DistributionData
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.software_order import SoftwareOrderData
from tests.test_sas94_shell_entry import run, tools_path, package


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def plan(number):
    return f'<Metadata><Group Name="Example"><Properties><Property Name="OrderNumber" DefaultValue="{number}"/></Properties><Members><Machine Id="A"/></Members></Group></Metadata>'


def collect(tmp_path, mode='extracts'):
    result, output = run(tmp_path, '--sas-home', tmp_path/'home', '--config-root', tmp_path/'config',
                         '--skip-sas', '--file-content', mode, tools=tools_path(tmp_path, optional=('sha256sum','du')))
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {x['path']:x for x in map(json.loads,(directory/'evidence/files.jsonl').read_text().splitlines())}
    return Resolver(bundle,{},index_facts=True), inventory


@pytest.mark.parametrize('mode',['original','extracts'])
def test_local_and_complementary_orders(tmp_path, mode):
    home = tmp_path/'home'
    depots = tmp_path/'distribution'
    depot = depots/'actual'
    level = tmp_path/'config'/'Lev27'
    put(home/'install.properties', f'sas.startup.location={depots}\n')
    put(home/'deploymntreg/registry.xml','''<Registry><Key name="Machine"><Key name="COMMON">
    <Value name="last_order" data="FIRST"/></Key><Key name="INSTALL"><Key name="platform"><Key name="component">
    <Key name="version" last_order="SECOND"/><Key name="old" last_order="OTHER"><Value name="status" data="removed"/></Key></Key></Key></Key></Key></Registry>''')
    put(level/'ConfigData/status.xml','<ConfigStatus><ConfiguredObject order="THIRD"/></ConfigStatus>')
    local=home/'SASDeploymentManager/12.3/order_data/FIRST'
    main=put(local/'order.xml','<order number="FIRST" maint_level="TS1M9" ship_event="940_26w38" installation_key="NEVER_EXPORT"><description v="Local"/></order>')
    ext=put(local/'order_ext.xml','<order_ext number="FIRST" order_date="2026-03-04"/>')
    for number in ['FIRST','SECOND','THIRD','OTHER']:
        put(depot/f'order_data/{number}/order.xml',f'<order number="{number}"><description v="{number}"/></order>')
    put(depots/'decoy/order_data/OTHER/order.xml','<order number="OTHER"/>')
    summary=put(depot/'install_doc/THIRD/soi.html','<table><tr><td>Order Number</td><td>THIRD</td></tr></table>')
    original=put(tmp_path/'plans/custom.xml',plan('FIRST'))
    put(level/'Utilities/configuration.properties', f'plan.dir={original.parent}\nplan.file={original.name}\n')
    r, files = collect(tmp_path,mode)
    host=r.hosts[0]['hostname']
    for path in (main,ext,summary):
        expected = 'sanitized_fields' if mode=='extracts' else ('sanitized' if path==main else 'original')
        assert files[str(path)]['content_status']==expected
    assert 'NEVER_EXPORT' not in json.dumps(r.bundle)
    assert not any('/OTHER/' in p for p in files)
    assert files[str(original)]['status']=='completed'
    order=SoftwareOrderData(r)
    assert order.resolve('software_order.order_number')['value']=='FIRST\nSECOND\nTHIRD'
    date=order.resolve('software_order.order_date')
    assert date['value']=='FIRST: 2026-03-04' and date['status']=='partial'
    assert SummaryData(r).resolve('sas_order_description',host)['value']=='FIRST: Local\nSECOND: SECOND\nTHIRD: THIRD'
    assert DistributionData(r).path('plan_file',host)['value']==str(original)
    usage=order.depot_usage()
    assert usage and '(occupied)' in usage['value'] and str(depot) in str(usage['sources'])


def test_deleted_media_and_plan_with_retained_copy(tmp_path):
    home=tmp_path/'home'
    put(home/'install.properties','sas.startup.location=/unavailable/example\n')
    put(home/'deploymntreg/registry.xml','<Registry><Key name="Machine"><Key name="COMMON"><Value name="last_order" data="LOCAL"/></Key></Key></Registry>')
    put(home/'SASDeploymentManager/7/order_data/LOCAL/order.xml','<order number="LOCAL" time="2025-01-01"><description v="Local"/></order>')
    cfg=tmp_path/'config/Utilities'
    put(cfg/'configuration.properties','plan.file=/unavailable/original.xml\n')
    copy=put(cfg/'plan.earlier.xml',plan('LOCAL'))
    wrong=put(cfg/'plan.recent.xml',plan('UNRELATED'))
    r, files = collect(tmp_path)
    assert str(wrong) not in files and files[str(copy)]['rule']=='historical_plan'
    host=r.hosts[0]['hostname']
    assert SummaryData(r).resolve('sas_order_description',host)['value']=='Local'
    assert DistributionData(r).path('plan_file',host)['value']=='/unavailable/original.xml'
    assert DistributionData(r).path('media_location',host)['value']=='/unavailable/example'
    assert SoftwareOrderData(r).depot_usage() is None
    assert SoftwareOrderData(r).resolve('software_order.order_date')['value'] is None


@pytest.mark.parametrize('source',['preferences','log'])
def test_wizard_alternatives_and_ambiguous_plans(tmp_path,source):
    home=tmp_path/'home'
    depot=tmp_path/'media'
    put(home/'deploymntreg/registry.xml','<Registry><Key name="Machine"><Key name="COMMON"><Value name="last_order" data="INSTALLED"/></Key></Key></Registry>')
    (tmp_path/'obsolete').mkdir()
    put(home/'install.properties', f"sas.startup.location={tmp_path/'obsolete'}\n")
    if source=='preferences':
        put(tmp_path/'.sasappdata/SASDeploymentWizard/10/preferences.properties',
            f'LastSSDDir={depot}\nLastSidFile={depot}/sid_files/other.sid\npassword=NEVER_EXPORT')
    else:
        put(home/'InstallMisc/InstallLogs/SDW-install.log',f'startuplocation {depot}\npassword=NEVER_EXPORT')
    put(depot/'order_data/INSTALLED/order.xml','<order number="INSTALLED"/>')
    put(depot/'install_doc/INSTALLED/ordersummary.html','<tr><td>Order Number:</td><td>INSTALLED</td></tr><tr><td>Order Date:</td><td>March 04, 2026</td></tr>')
    for tag in ['a','b']:
        put(tmp_path/f'config/Utilities/plan.{tag}.xml',plan('INSTALLED'))
    r, files=collect(tmp_path)
    assert 'NEVER_EXPORT' not in json.dumps(r.bundle)
    assert not any('/Utilities/plan.' in p for p in files)
    assert SoftwareOrderData(r).resolve('software_order.order_date')['value']=='2026-03-04'
    assert DistributionData(r).path('media_location',r.hosts[0]['hostname'])['value']==str(depot)


def test_legacy_and_automatic_shared_resources_and_size_visibility():
    from zipfile import ZipFile
    from lxml import etree
    from app.platforms.sas94.evidence import consolidate
    from app.platforms.sas94.report import NS
    from app.platforms.sas94.software_order import _order_table, hide_site_rows
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    from tests.test_sas94_installation_distribution import sample
    bundle=consolidate([sample('first'),sample('second',media=False)])
    for p in bundle['collection_packages']:
        p.update(integrity_verified=True,report_identity_deferred=p['hostname']=='second',selected_roles=['metadata'])
    bundle['facts']=[f for f in bundle['facts'] if not (f['key']=='sas.plan_file' and f['scope']['host']=='second')]
    model=DistributionData(Resolver(bundle,{}))
    assert model.path('plan_file','second')['resource_host']=='first'
    for f in bundle['facts']:
        if f['key']=='sas.plan_file':
            f.update(key='configuration.plan.file',evidence_class='file_configuration')
            f['source']=dict(f['source'],path='/synthetic/Utilities/configuration.properties')
        elif f['key']=='sas.depot':
            f.update(key='sas.media_accessible',evidence_class='filesystem_inventory')
    assert model.path('plan_file','second')['resource_hosts']==['first']
    assert model.path('media_location','second')['resource_hosts']==['first']
    assert model.path('sid_file','second')['value'].startswith('/sas/second/')
    with ZipFile(DEFAULT_TEMPLATE) as template:
        table=_order_table(etree.fromstring(template.read('word/document.xml')))
    hide_site_rows(table,omit_size=True)
    assert len(table.findall('w:tr',NS))==9
    assert 'Space Required' not in ''.join(table.itertext())


@pytest.mark.parametrize('source', ['directory', 'depot'])
def test_matching_alternative_plan_keeps_configured_reference(tmp_path, source):
    depot = tmp_path / 'media'
    plans = tmp_path / 'plans'
    home = tmp_path / 'home'
    cfg = tmp_path / 'config'
    put(home / 'install.properties', f'sas.startup.location={depot}\n')
    put(cfg / 'ConfigData/status.xml', '<ConfigStatus><ConfiguredObject order="MATCH"/></ConfigStatus>')
    put(cfg / 'Utilities/configuration.properties', f'plan.dir={plans}\nplan.file=missing.xml\n')
    put(depot / 'order_data/MATCH/order.xml', '<order number="MATCH"/>')
    put(plans / 'malformed.xml', '<Metadata><Group/></Metadata>')
    put(plans / 'other.xml', plan('OTHER'))
    candidate = put(depot / 'plan_files/sub/plan.xml', plan('MATCH'))
    if source == 'directory':
        candidate = put(plans / 'alternative.xml', plan('MATCH'))
    resolver, files = collect(tmp_path)
    assert [p for p, row in files.items() if row['rule'] == 'matched_plan'] == [str(candidate)]
    host = resolver.hosts[0]['hostname']
    assert DistributionData(resolver).path('plan_file', host)['value'] == str(plans / 'missing.xml')


@pytest.mark.parametrize('location', ['local', 'configured', 'child'])
def test_preserve_media_when_order_probe_cannot_read_installation(tmp_path, location):
    home = tmp_path/'home'
    (tmp_path/'config').mkdir()
    depot = tmp_path/'distribution/actual'
    hint = depot if location == 'configured' else depot.parent
    put(home/'install.properties', f'sas.startup.location={hint}\n')
    put(home/'deploymntreg/registry.xml', '<Registry><Unknown/></Registry>')
    expected = []
    if location == 'local':
        expected.append(put(home/'SASDeploymentManager/9.4/order_data/FIRST/order.xml',
                            '<order number="FIRST"><description v="Local"/></order>'))
        put(depot.parent/'decoy/order_data/OTHER/order.xml', '<order number="OTHER"/>')
    for name in ('order.xml', 'order_ext.xml'):
        expected.append(put(depot/'order_data/FIRST'/name,
                            '<order number="FIRST" installation_key="PRIVATE_TEST" future="retain"/>'))
    for name in ('soi.html','ordersummary.html'):
        expected.append(put(depot/'install_doc/FIRST'/name,
                            '<tr><td>Order Number</td><td>FIRST</td></tr><p>Unmapped</p>'))
    put(depot/'install_doc/ORIGINAL/soi.html','retained')
    put(depot/'order_data/FIRST/other.xml','unrelated')
    put(depot/'plan.xml',plan('FIRST'))
    r, files = collect(tmp_path,'original')
    for path in expected:
        assert files[str(path)]['content_status'] in {'original','sanitized'}
    unexpected = [p for p in files if p.startswith('/') and
                  ('/ORIGINAL/' in p or '/decoy/' in p or p.endswith(('/other.xml','/plan.xml')))]
    assert not unexpected
    assert 'PRIVATE_TEST' not in json.dumps(r.bundle)
    assert r.facts_by_key({'order.number'})
    model = SoftwareOrderData(r)
    assert not model.installed
    assert model.resolve('software_order.order_number')['value'] is None
    assert model.resolve('software_order.order_description')['value'] is None


def test_identified_order_with_unparseable_depot_xml_keeps_summary(tmp_path):
    depot = tmp_path/'distribution/actual'
    put(tmp_path/'home/install.properties', f'sas.startup.location={depot.parent}\n')
    put(tmp_path/'config/ConfigData/status.xml','<ConfigStatus><ConfiguredObject order="FIRST"/></ConfigStatus>')
    xml = put(depot/'order_data/FIRST/order.xml','<unknown future="keep"/>')
    summary = put(depot/'install_doc/FIRST/soi.html',
                  '<tr><td>Order Number</td><td>FIRST</td></tr><tr><td>Order Date</td><td>2026-03-04</td></tr>')
    put(depot/'order_data/OTHER/order.xml','<order number="OTHER"/>')
    sid = put(depot/'sid_files/unrelated.txt','Order=FIRST\n')
    r, files = collect(tmp_path,'original')
    assert str(sid) not in files
    assert all(files[str(p)]['content_status']=='original' for p in (xml,summary))
    assert not any('/OTHER/' in p for p in files)
    date = SoftwareOrderData(r).resolve('software_order.order_date')
    assert date['value']=='2026-03-04' and any(s['path']==str(summary) for s in date['sources'])
