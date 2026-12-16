"""Focused projection checks, without a document build or Collector invocation."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.general_summary import SummaryData
from app.platforms.sas94.installation_distribution import DistributionData, render_host
from app.platforms.sas94.licensing import LicenseData, supplied_products
from app.platforms.sas94.report import NS, Resolver
from app.platforms.sas94.software_order import SoftwareOrderData, _order_table, hide_site_rows
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_installation_distribution import sample
from tests.test_sas94_installer_observed_hostname import inputs, HOST
from tests.test_sas94_licence_registry_generation import adapt, data as registry_data
from tests.test_sas94_licensing import data
from tests.test_sas94_order_email import input_mail


def test_machine_pairs_work_both_ways_without_alias_or_ambiguous_joins():
    for full in (True, False):
        bundle = inputs(fqdn_hostname=full, configured_fqdn=HOST)
        resolver = Resolver(bundle, {}, index_facts=True)
        assert resolver.same_host('NODE-A.', HOST) and resolver.same_host(HOST, 'node-a')
        assert not resolver.same_host('node-a.other.test', HOST)
        bundle['hosts'].append({'hostname': 'node-a', 'fqdn': 'node-a.other.test'})
        assert not Resolver(bundle, {}).same_host('node-a', HOST)
    for alias in ('proxy.example.test', None):
        assert not Resolver(inputs(fqdn_hostname=True, configured_fqdn=alias), {}).same_host('node-a', HOST)
    bundle = inputs()
    next(f for f in bundle['facts'] if f['key'] == 'system.hostname')['status'] = 'conflict'
    assert not Resolver(bundle, {}).same_host('node-a', HOST)


def test_installed_order_filters_supplied_groups_and_cover_but_preserves_runtime(tmp_path):
    bundle = consolidate([data(tmp_path/'sid'), input_mail(tmp_path)])
    inventory = bundle['inventories']
    sid = inventory['licenses'][0]
    other = deepcopy(sid)
    other.update(order_number='OTHER', site_number='0099')
    other['source']['source_id'] = 'other'
    runtime = dict(other, evidence_class='sas_session', order_number=None)
    inventory['licenses'].extend([other, runtime])
    product = deepcopy(inventory['licensed_products'][0])
    product.update(site_number='0099', name='Unrelated')
    product['source']['source_id'] = 'other'
    inventory['licensed_products'].append(product)
    resolver = Resolver(bundle, {})
    model = LicenseData(resolver)
    assert len(model.groups) == 3
    assert [g['order_number'] for g in model.report_groups] == ['TEST01']
    assert [p['name'] for p in supplied_products(resolver)] == ['Base SAS', 'SAS Metadata Server']
    order = SoftwareOrderData(resolver)
    assert order.resolve('software_order.order_number')['value'] == 'TEST01'
    assert order.resolve('software_order.order_date')['value'] == '2026-10-07'
    assert order.resolve('software_order.technical_support_sites[].display')['value'] == '12345678'
    assert order.resolve('software_order.installation_key')['status'] == 'withheld'
    assert model.internal_reference(model.report_groups[0])['value'] == 'SAS 9.4 TS1M9, Rev. 940_26w38'
    inventory['licenses'].remove(sid)
    assert SoftwareOrderData(resolver).resolve('software_order.order_number')['value'] == 'TEST01'
    assert not supplied_products(resolver)


def test_status_is_distinct_from_media_and_requires_unambiguous_configuration(tmp_path):
    directory = tmp_path/'ConfigData'
    directory.mkdir()
    status = directory/'status.xml'
    for number, expected in [('FIRST', 'FIRST'), ('SECOND', None)]:
        status.write_text(f'<ConfigStatus><ConfiguredObject order="FIRST"/><ConfiguredObject order="{number}"/></ConfigStatus>')
        bundle = analyze_sources(tmp_path, client='Example', environment='TEST')
        record = SoftwareOrderData(Resolver(bundle, {})).resolve('software_order.order_number')
        assert record['value'] == expected
        if expected:
            assert record['sources'][0]['locator'].endswith('/@order')
        else:
            assert record['status'] == 'conflict'


def test_original_registry_timestamp_requires_verified_current_capture():
    bundle = adapt(registry_data())
    release = next(f for f in bundle['facts'] if f['key'] == 'sas.release')
    source = next(s for s in bundle['sources'] if s['id'] == release['source']['source_id'])
    package = bundle['collection_packages'][0]
    package['collected_utc'] = release['source']['collected_at'] = '2026-11-12T09:59:00Z'
    package['integrity_verified'] = source['package']['integrity_verified'] = True
    release['validation'].update(parser_location='analysis_machine', command_status='completed', command_exit_code=0,
                                 shell_payload='gerados/registry-0001-current/DeploymentRegistry.txt')
    model = LicenseData(Resolver(bundle, {}))
    def observed():
        return model.internal_reference(model.groups[0])['dynamic_fields']['sas.release']['value']
    assert observed() == 'SAS 9.4 TS1M9'
    package['integrity_verified'] = False
    assert observed() is None
    package['integrity_verified'] = True
    release['validation']['shell_payload'] = 'gerados/registry-0001-all/DeploymentRegistry.txt'
    assert observed() is None


def test_installation_selection_keeps_origin_and_does_not_replace_local_failure():
    bundle = consolidate([sample('first'), sample('second', media=False)])
    for p in bundle['collection_packages']:
        deferred = p['hostname'] == 'second'
        p.update(integrity_verified=True, report_identity_deferred=deferred,
                 selected_roles=['compute'] if deferred else ['metadata'])
    local = next(f for f in bundle['facts'] if f['key'] == 'sas.plan_file' and f['scope']['host'] == 'second')
    local['status'] = 'not_found'
    model = DistributionData(Resolver(bundle, {}))
    assert not model.path('plan_file', 'second')['value']
    bundle['facts'].remove(local)
    values = model.host('second')['values']
    assert values['media_host']['value'] == 'first.example.org'
    assert values['plan_file']['resource_host'] == 'first'
    assert values['sid_file']['value'].startswith('/sas/second/')
    nodes = render_host(model, 'second', etree.Element('heading'))
    assert values['plan_file']['value'] == '/sas/first/plan.xml'
    assert '/sas/first/plan.xml' == next(text_of(n) for n,i,_ in nodes if i == 186)
    assert values["media_location"]["value"] in next(text_of(n) for n,i,_ in nodes if i == 183)
    assert [text_of(n) for n,i,_ in nodes if i == 187] == [values['sid_file']['value']]
    assert all('Applied SID' not in text_of(n) and 'Supplied SID' not in text_of(n) for n,_,_ in nodes)


def test_foundation_file_must_be_original_and_host_bound():
    bundle = sample()
    base = bundle['facts'][0]
    path = '/home/example/SASFoundation/9.4/sasv9.cfg'
    item = dict(path=path, host='node-a', status='completed', content_status='original',
                rule='foundation_cfg', sha256='d'*64)
    bundle['facts'].extend([dict(base, key='sas.home', value='/home/example', evidence_class='manual_user'),
                            dict(base, key='inventory.collection_files', value=item, evidence_class='collection_inventory')])
    model = SummaryData(Resolver(bundle, {}))
    record = model.resolve('sas_configuration_file', 'node-a')
    assert record['value'] == path and record['status'] == 'confirmed' and not record.get('highlight')
    item['host'] = 'other'
    assert model.resolve('sas_configuration_file', 'node-a')['highlight']
    item.update(host='node-a', content_status='not_exported')
    assert model.resolve('sas_configuration_file', 'node-a')['highlight']


def test_visible_rows_keep_technical_support_and_remove_redundant_identifiers():
    with ZipFile(DEFAULT_TEMPLATE) as template:
        tree = etree.fromstring(template.read('word/document.xml'))
    order = _order_table(tree)
    hide_site_rows(order)
    assert len(order.findall('w:tr', NS)) == 10
    assert 'Technical Support Site Number' in text_of(order)
    assert 'Contracts Site Number' not in text_of(order)
    table = tree.find('w:body', NS)[166]
    LicenseData(Resolver({}, {})).describe_block(table, {})
    assert 'Tech Support Site Number' in text_of(table) and 'Contracts Site Number' not in text_of(table)


def test_status_original_retains_hash_and_order_locator():
    from app.platforms.sas94.shell_collection import _original_facts, _hash
    raw = b'<ConfigStatus>\n<ConfiguredObject order="FIRST"/>\n</ConfigStatus>'
    path = '/example/ConfigData/status.xml'
    name = 'ficheiros' + path
    envelope = {'hostname': HOST, 'collected_utc': '2026-01-01T10:00:00Z'}
    entry = {'host': HOST, 'parser': 'xml', 'source': {'file': path, 'sha256': _hash(raw)}}
    fact = next(_original_facts({name: raw}, {name: entry}, envelope, {path: _hash(raw)}, []))
    assert fact['value'] == 'FIRST' and fact['host'] == HOST
    assert fact['source']['line'] == 2 and fact['source']['sha256'] == _hash(raw)
    assert fact['source']['locator'] == '/ConfigStatus/ConfiguredObject/@order'


def test_order_linked_sid_stays_on_source_machine():
    bundle = adapt(registry_data())
    sid = bundle['inventories']['licenses'][0]
    depot = next(f for f in bundle['facts'] if f['key'] == 'software_order.order_number')
    bundle['facts'].append(dict(depot, key='sas.depot', value='/synthetic', evidence_class='manual_user'))
    model = DistributionData(Resolver(bundle, {}))
    owner = depot['scope']['host']
    record = model.path('sid_file', owner)
    assert record['value'] == sid['source']['path'] and record['resource_basis'] == 'supplied_entitlements'
    assert not model.path('sid_file', 'other')['value']
    sid['order_number'] = 'OTHER'
    assert not model.path('sid_file', owner)['value']
