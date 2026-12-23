"""Synthetic shared-media, replacement-site and environment-bound report checks."""
from copy import deepcopy
from hashlib import sha256
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.cover import CoverData
from app.platforms.sas94.evidence import consolidate
from app.platforms.sas94.general_summary import SummaryData
from app.platforms.sas94.licensing import LicenseData
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import NS, Resolver, generate_report
from app.platforms.sas94.software_order import SoftwareOrderData, _order_table
from tests.test_sas94_licence_registry_generation import HOST, adapt, data
from tests.test_sas94_licensing import SID
from tests.test_sas94_shell_files import parse


def installation(environment='Blue', host=HOST, level='Lev2', media='Production media',
                 site='31234567', platform='LIN X64', product='Analytics', *, session=True,
                 home_site=None, letter=True, order='RENEW', sibling=False):
    package = data()
    package['environment'] = environment
    package['hostname'] = host
    package['collection_id'] = host
    for fact in package['facts']:
        if fact.get('host'):
            fact['host'] = host
    original = package['facts'][-1]
    original['value'].update(site_number='22222222', platform='WX64', site_name='Independent media',
                             products=[dict(name='Unrelated Suite', site_number='22222222', line=11)])
    original['source']['file'] = '/shared/depot/sid_files/other.txt'

    def fact(key, value, path, kind='file_configuration'):
        package['facts'].append(dict(key=key, value=value, host=host, status='confirmed',
            evidence_class=kind, source=dict(file=path, sha256=sha256(path.encode()).hexdigest(),
                                            line=4, locator=key)))
    for key, value in [('order.number', 'SYNTHETIC-ORDER'), ('order.description.v', media),
                       ('order.expiration_date', '2027-01-01')]:
        fact(key, value, '/shared/depot/order.xml', 'software_order')
    for key, value in [('platform', 'WX64'), ('product', 'Unrelated SOI')]:
        fact('inventory.order_site_field', dict(order_number='SYNTHETIC-ORDER', site_number='22222222',
             field=key, value=value, platform='WX64', family='SAS'), '/shared/depot/soi.html', 'software_order')
    fact('sas.home', '/synthetic/home', '/synthetic/home/deploymntreg/registry.xml', 'installation_registry')
    fact('configuration.sid.site.num', home_site or site, '/synthetic/home/install.properties')
    fact('configuration.CONFIGURATION_LEVEL', level, '/configuration/'+level+'/app.properties')
    if session:
        fact('sas.license', dict(site_number=site, platform=platform, site_name='Licensed Site',
             expiry_date='2026-12-14'), '/capture/setinit.log', 'sas_session')
    if letter:
        raw = SID.replace('TEST01', order).replace('12345678', site).replace('LIN X64', platform).replace('Base SAS', product)
        for family in (['SAS', 'LSF'] if sibling else ['SAS']):
            source = f'/synthetic/home/licenses/{family}-current.txt'
            text = 'License_prod='+family+'\n'+raw
            rows, _ = parse(text, 'sid', host=host, source=source)
            for row in rows:
                row['source']['sha256'] = sha256(text.encode()).hexdigest()
            package['facts'].extend(rows)
    return adapt(package)


@pytest.mark.parametrize('environment,media,level', [
    ('Pre-production', 'Production/DR original', 'Lev4'),
    ('StageX', 'Pre-production original', 'Lev9'),
    ('Z', 'Commercial media without environment wording', 'Lev1')])
def test_shared_order_is_not_environment_authority(environment, media, level):
    bundle = installation(environment, level=level, media=media, sibling=True)
    before = deepcopy(bundle)
    resolver = Resolver(bundle, {'software_order.site_name': 'Unrelated', 'support.sites[].number': '22222222'})
    model = LicenseData(resolver)
    group, = model.report_groups
    assert group['site_number'] == '31234567' and group['order_number'] == 'RENEW'
    assert len(model.groups) == 4 and len(group['_commercial_siblings']) == 1
    assert model.resolve('expiration_date', group)['value'] == '14DEC2026'
    assert [r['value'] for r in model.products(group)] == ['Analytics', 'SAS Metadata Server']
    assert [r['value'] for r in CoverData(resolver).products] == ['Analytics', 'SAS Metadata Server']
    assert 'Windows' not in model.summary()['value']
    assert RemainingData(resolver).support_sites()['value'] == '31234567'
    order = SoftwareOrderData(resolver)
    for field, value in [('order_number', 'SYNTHETIC-ORDER'), ('order_description', media),
                         ('expiration_date', '2027-01-01'), ('site_name', 'Licensed Site'),
                         ('technical_support_sites[].display', '31234567'), ('operating_systems', 'Linux for x64')]:
        assert order.resolve('software_order.'+field)['value'] == value
    assert bundle == before


def test_two_hosts_and_replacement_site_reach_all_word_consumers(tmp_path):
    a = installation(home_site='22222222')
    b = installation(host='other.example', level='Lev7', site='41234567', product='Desktop',
                     platform='WX64', order='OTHER')
    bundle = consolidate([a, b])
    resolver = Resolver(bundle, {})
    for host, site in [(HOST, '31234567'), ('other.example', '41234567')]:
        assert SummaryData(resolver).resolve('technical_support_site_numbers', host)['value'] == site
    model = LicenseData(resolver)
    assert {g['site_number'] for g in model.report_groups} == {'31234567','41234567'}
    assert {model.products(g)[0]['value'] for g in model.report_groups} == {'Analytics','Desktop'}
    target = tmp_path/'scoped.docx'
    generated = generate_report(bundle, target)
    assert generated['validation']['license_instances'] == 2
    with ZipFile(target) as package:
        root = etree.fromstring(package.read('word/document.xml'))
    order = text_of(_order_table(root))
    assert all(v in order for v in ('Production media','SYNTHETIC-ORDER','31234567','41234567',
                                    'Linux for x64','Microsoft Windows for x64','Withheld'))
    assert all(v not in text_of(root) for v in ('22222222','Unrelated Suite','Unrelated SOI'))
    assert '31234567, 41234567' in text_of(root)
    assert sum('Information for Tech Support site - ' in text_of(p) for p in root.findall('w:body/w:p', NS)) == 2


def test_shared_commercial_site_keeps_each_host_and_each_environment_independent():
    for environment in ('StageA', 'StageB'):
        a = installation(environment)
        b = installation(environment, host='other.example', level='Lev8')
        model = LicenseData(Resolver(consolidate([a, b]), {}))
        group, = model.report_groups
        assert len(model.runtime) == 2 and len(model.products(group)[0]['sources']) == 2
        assert set(model.host_sites) == {HOST,'other.example'}


def test_cover_licence_selection_prefers_grid_worker_over_grid_control():
    from app.platforms.sas94.licensing import cover_license_groups

    control = installation(host='control.example')
    worker = installation(host='worker.example')
    bundle = consolidate([control, worker])
    for host, role in (('control.example', 'metadata,compute,grid-control'),
                       ('worker.example', 'grid-execution')):
        bundle['facts'].append({
            'key': 'collection.roles', 'value': role, 'host': host,
            'status': 'confirmed', 'evidence_class': 'manual_user',
            'scope': {'host': host},
            'source': {'file': 'operator_prompt', 'sha256': 'a' * 64,
                       'locator': 'role selection'}})
    model = LicenseData(Resolver(bundle, {}))
    groups, selection = cover_license_groups(model)
    assert selection['status'] == 'selected'
    assert selection['basis'] == 'Grid Worker/Grid Node physical role'
    assert selection['hosts'] == ['worker.example']
    assert len(groups) == len(model.host_groups['worker.example'])
    assert selection['source_hosts'] == ['worker.example']


def test_cover_licence_selection_uses_compute_without_grid():
    from app.platforms.sas94.licensing import cover_license_groups

    compute = installation(host='compute.example')
    middle = installation(host='middle.example', session=False, letter=False)
    bundle = consolidate([compute, middle])
    for host, role in (('compute.example', 'compute'), ('middle.example', 'middle-tier')):
        bundle['facts'].append({
            'key': 'collection.roles', 'value': role, 'host': host,
            'status': 'confirmed', 'evidence_class': 'manual_user',
            'scope': {'host': host},
            'source': {'file': 'operator_prompt', 'sha256': 'b' * 64,
                       'locator': 'role selection'}})
    model = LicenseData(Resolver(bundle, {}))
    groups, selection = cover_license_groups(model)
    assert selection['status'] == 'selected'
    assert selection['basis'] == 'Compute physical role'
    assert selection['hosts'] == ['compute.example']
    assert len(groups) == len(model.host_groups['compute.example'])
    assert selection['source_hosts'] == ['compute.example']


def test_order_only_and_unmatched_media_do_not_establish_a_site():
    bundle = adapt(data())
    model = LicenseData(Resolver(bundle, {}))
    assert model.groups and not model.report_groups
    assert not RemainingData(model.resolver).support_sites()['value']
    assert not SoftwareOrderData(model.resolver).resolve('software_order.site_name')['value']
    assert not SummaryData(model.resolver).resolve('technical_support_site_numbers', HOST)['value']


@pytest.mark.parametrize('change', ['foreign_scope','wrong_hash','unrelated_host','duplicate_session'])
def test_unresolved_or_conflicting_applicability_keeps_candidates_internal(change):
    bundle = installation()
    rows = bundle['inventories']['licenses']
    sid = next(r for r in rows if r.get('order_number')=='RENEW')
    if change == 'foreign_scope':
        sid['scope']['environment'] = 'Red'
    elif change == 'wrong_hash':
        sid['source']['sha256'] = 'a'*64
    elif change == 'unrelated_host':
        next(s for s in bundle['sources'] if s['id']==sid['source']['source_id'])['collection_host'] = 'wrong'
    else:
        session = next(r for r in rows if r['evidence_class']=='sas_session')
        rows.append(dict(session, site_number='77777777'))
    model = LicenseData(Resolver(bundle, {}))
    assert len(model.groups) == len(rows)
    if change == 'duplicate_session':
        assert not model.report_groups
    else:
        group, = model.report_groups
        assert group['evidence_class'] == 'sas_session'
    assert not any(r.get('value') in {'Analytics', 'Unrelated Suite'} for r in CoverData(model.resolver).products)


def test_no_session_requires_a_verified_installation_site():
    bundle = installation(session=False)
    model = LicenseData(Resolver(bundle, {}))
    assert [g['site_number'] for g in model.report_groups] == ['31234567']
    bundle['facts'] = [r for r in bundle['facts'] if r['key']!='configuration.sid.site.num']
    assert not LicenseData(Resolver(bundle, {})).report_groups


def test_same_number_different_platform_needs_independent_machine_evidence():
    linux = installation()
    other = installation(host='other.example', level='Lev5', session=False,
                         order='SECOND', platform='WX64', product='Desktop')
    model = LicenseData(Resolver(consolidate([linux, other]), {}))
    assert {g['platform'] for g in model.report_groups} == {'LIN X64', 'WX64'}
    assert [g['platform'] for g in model.host_groups[HOST]] == ['LIN X64']
    assert [g['platform'] for g in model.host_groups['other.example']] == ['WX64']


@pytest.mark.parametrize('session', [True, False])
def test_foreign_soi_with_matching_identifiers_cannot_replace_environment_letter(session):
    bundle = installation(session=session)
    for fact in bundle['facts']:
        if fact['key'] == 'inventory.order_site_field':
            block = fact['value']
            block.update(order_number='RENEW', site_number='31234567', platform='LIN X64')
            if block['field'] == 'platform':
                block.update(field='site_name', value='Another division')
    model = LicenseData(Resolver(bundle, {}))
    group, = model.report_groups
    assert model.resolve('site_name', group)['value'] == 'Licensed Site'
    assert [p['value'] for p in model.products(group)] == ['Analytics', 'SAS Metadata Server']


def test_conflicting_period_in_one_capture_does_not_choose_first_result():
    bundle = installation()
    rows = bundle['inventories']['licenses']
    session = next(r for r in rows if r['evidence_class'] == 'sas_session')
    rows.append(dict(session, expiry_date='2031-02-02'))
    model = LicenseData(Resolver(bundle, {}))
    assert not model.report_groups and model.host_sites[HOST]['status'] == 'conflict'


def test_distinct_configuration_levels_preserve_two_runtime_sites_on_one_host():
    bundle = installation()
    rows = bundle['inventories']['licenses']
    session = next(r for r in rows if r['evidence_class'] == 'sas_session')
    session['scope']['level'] = 'Lev3'
    rows.append(dict(session, site_number='41234567', scope=dict(session['scope'], level='Lev8')))
    model = LicenseData(Resolver(bundle, {}))
    assert {g['site_number'] for g in model.report_groups} == {'31234567', '41234567'}
    assert model.host_sites[HOST]['value'] == '31234567, 41234567'


def test_same_site_with_one_missing_letter_does_not_duplicate_commercial_group():
    first = installation(letter=False)
    second = installation(host='other.example', level='Lev5')
    model = LicenseData(Resolver(consolidate([first, second]), {}))
    group, = model.report_groups
    assert group['order_number'] == 'RENEW' and len(model.runtime) == 2
    assert [r['value'] for r in model.products(group)] == ['Analytics', 'SAS Metadata Server']


def test_excluded_local_files_are_not_repeated_in_installation_resources():
    from app.platforms.sas94.installation_distribution import DistributionData, licence_paths
    bundle = installation()
    rows = bundle['inventories']['licenses']
    current = next(row for row in rows if row.get('order_number') == 'RENEW')
    src = next(s for s in bundle['sources'] if s['id'] == current['source']['source_id'])
    for number, overrides in enumerate([{'platform':'WX64'}, {'environment':'Unrelated'}]):
        path = f'/synthetic/home/licenses/other{number}.txt'
        uid = f'other-{number}'
        bundle['sources'].append(dict(src, id=uid, path=path))
        rows.append(dict(current, source=dict(current['source'], source_id=uid, path=path), **overrides))
    model = DistributionData(Resolver(bundle, {}))
    assert [r['value'] for _, r in licence_paths(model, HOST, model.host(HOST)['values'])] == [
        current['source']['path']]


def test_local_renewal_alone_is_not_an_original_order():
    bundle = installation()
    bundle['facts'] = [f for f in bundle['facts'] if not f['key'].startswith(('order.', 'software_order.', 'inventory.products', 'inventory.registry_history_products', 'inventory.order_site_field'))]
    rows = bundle['inventories']['licenses']
    rows[:] = [r for r in rows if r.get('order_number') != 'SYNTHETIC-ORDER']
    order = SoftwareOrderData(Resolver(bundle, {}))
    for field in ('order_number', 'expiration_date'):
        assert not order.resolve('software_order.'+field)['value']
