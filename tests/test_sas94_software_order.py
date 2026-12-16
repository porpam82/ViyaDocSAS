"""Software Order evidence semantics; synthetic sources, no live SAS."""
from copy import deepcopy
import hashlib
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources
from app.platforms.sas94.report import NS, Resolver, generate_report
from app.platforms.sas94.software_order import (
    SoftwareOrderData, revise_software_order, table_span, _order_table, catalog, prepare_order_table,
)
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_shell_files import parse, values
from tests.test_sas94_shell_entry import run, package


ORDER = '''<?xml version="1.0"?>
<order number="TEST01" time="2026-10-01T11:22:33" maint_level="TS1M9" installation_key="MUST_NOT_LEAVE_SOURCE">
 <description v="Example Site"/>
 <sids><sid setnumid="12345678" ver="9.4" rev="9.4" password="MUST_NOT_LEAVE_SOURCE"/></sids>
</order>'''
SID = """Order=TEST01
Release=9.4
SITEINFO NAME='Example Site' SITE=12345678 OSNAME='LIN X64';
BIRTHDAY='01OCT2026'D;
EXPIRE='01JAN2027'D;
"""


def bundle(tmp_path):
    tmp_path.mkdir(exist_ok=True)
    (tmp_path / 'order.xml').write_text(ORDER)
    (tmp_path / 'SAS94_example.txt').write_text(SID)
    return analyze_sources(tmp_path, client='Example Customer', environment='TEST',
                           source_bindings={'SAS94_example.txt':'node-a'})


def record(data, suffix):
    return SoftwareOrderData(Resolver(data, {})).resolve('software_order.' + suffix)


def test_five_fields_resolved_with_exact_sid_and_order_locators(tmp_path):
    data = bundle(tmp_path)
    mapping = SoftwareOrderData(Resolver(data, {})).page_mapping()
    assert mapping['summary'] == {'confirmed': 5, 'not_found': 5, 'withheld': 1, 'provided': 1}
    order = record(data, 'order_number')
    assert order['value'] == 'TEST01'
    assert {s['locator'] for s in order['sources']} == {'license-field:order_number', '/order/@number'}
    assert {s['line'] for s in order['sources']} == {1, 2}
    assert all(s['sha256'] and s['source_id'] for s in order['sources'])
    expiry = record(data, 'expiration_date')
    assert expiry['value'] == '2027-01-01'
    assert expiry['sources'][0]['locator'] == 'license-field:expiry_date'
    assert 'MUST_NOT_LEAVE_SOURCE' not in json.dumps(data) + json.dumps(mapping)
    assert record(data, 'order_date')['value'] is None  # neither order time nor SID birthday
    assert record(data, 'site_number')['value'] is None  # SID SITE is the technical site
    assert record(data, 'operating_systems')['value'] == 'Linux for x64'


def test_manual_commercial_answers_attributed_but_installation_key_never_used(tmp_path):
    data = bundle(tmp_path)
    model = SoftwareOrderData(Resolver(data, {
        'software_order.order_date': {'value': '2026-09-30', 'provided_by': 'customer contact',
            'source': {'path': '/redacted/order-summary.json', 'locator': 'Order Date'}},
        'software_order.installation_key': 'MUST_NOT_LEAVE_SOURCE'}))
    date = model.resolve('software_order.order_date')
    assert date['status'] == 'provided' and date['sources'][0]['provided_by'] == 'customer contact'
    assert 'MUST_NOT_LEAVE_SOURCE' not in json.dumps(model.page_mapping())
    assert model.resolve('software_order.installation_key')['status'] == 'withheld'


def test_multitier_licences_keep_site_associations_and_duplicate_sources(tmp_path):
    data = bundle(tmp_path)
    row = data['inventories']['licenses'][0]
    second = deepcopy(row)
    second.update(site_number='87654321', order_number='TEST02', expiry_date='2028-01-01')
    data['inventories']['licenses'] += [second, deepcopy(row)]
    expiry = record(data, 'expiration_date')
    assert expiry['value'] == 'TEST01 / 12345678: 2027-01-01\nTEST02 / 87654321: 2028-01-01'
    assert len(expiry['license_records']) == 2
    assert record(data, 'order_number')['value'] == 'TEST01\nTEST02'
    conflicting = deepcopy(row)
    conflicting['expiry_date'] = '2029-01-01'
    data['inventories']['licenses'].append(conflicting)
    assert record(data, 'expiration_date')['status'] == 'conflict'


def test_plan_values_and_measured_disk_usage_cannot_fill_commercial_gaps(tmp_path):
    data = bundle(tmp_path)
    prototype = data['facts'][0]
    for key, value, evidence in [('software_order.site_number', '999', 'planned_configuration'),
                                 ('software_order.site_number', '123', 'planned'),
                                 ('software_order.order_date', '2026-10-01', 'installation_registry'),
                                 ('software_order.depot_space_required', '10 GiB', 'live_system')]:
        data['facts'].append(dict(prototype, key=key, value=value, status='confirmed', evidence_class=evidence))
        assert record(data, key.removeprefix('software_order.'))['value'] is None
    assert len(SoftwareOrderData(Resolver(data, {})).page_mapping()['excluded_planning_observations']) == 2


def test_revision_preserves_every_byte_outside_table_and_original_geometry(tmp_path):
    data = bundle(tmp_path / 'inputs')
    base, revised = tmp_path / 'base.docx', tmp_path / 'page6.docx'
    generate_report(data, base)
    result = revise_software_order(data, base, revised)
    assert result['validation']['status'] == 'passed'
    with ZipFile(base) as b, ZipFile(revised) as r, ZipFile(DEFAULT_TEMPLATE) as t:
        assert b.namelist() == r.namelist()
        for name in b.namelist():
            if name != 'word/document.xml':
                assert b.read(name) == r.read(name)
        before, after = b.read('word/document.xml'), r.read('word/document.xml')
        lo, hi = table_span(before, 4)
        new_lo, new_hi = table_span(after, 4)
        assert before[:lo] == after[:new_lo]
        assert before[hi:] == after[new_hi:]
        table = _order_table(etree.fromstring(after))
        original = _order_table(etree.fromstring(t.read('word/document.xml')))
        prepare_order_table(original)
        # The approved repeating header is the sole addition to template geometry.
        etree.SubElement(original.find('w:tr/w:trPr', NS), '{'+NS['w']+'}tblHeader')
        assert 'Por confirmar' not in text_of(table)
        assert 'Withheld — confidential' in text_of(table)
        assert text_of(table).count('To be confirmed') == 3
        assert len(table.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) == 3
        for tag in ('tblPr', 'tblGrid', 'trPr', 'tcPr', 'pPr'):
            canonical = lambda x: etree.tostring(x, method='c14n', exclusive=True)
            assert [canonical(e) for e in table.findall('.//w:' + tag, NS)] == [
                canonical(e) for e in original.findall('.//w:' + tag, NS)]
    with pytest.raises(FileExistsError):
        revise_software_order(data, base, revised)


def test_full_generation_uses_the_reviewed_page_rules_and_yellow_gaps(tmp_path):
    data = bundle(tmp_path / 'inputs')
    result = generate_report(data, tmp_path / 'full.docx')
    fields = [f for f in result['coverage']['fields'] if f['field'].startswith('software_order.')]
    assert len(fields) == len(catalog()['fields']) - 2 == 10
    assert sum(f['rendered'] == 'To be confirmed' for f in fields) == 3
    with ZipFile(tmp_path / 'full.docx') as z:
        table = _order_table(etree.fromstring(z.read('word/document.xml')))
        assert len(table.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) == 3


def test_customer_slot_uses_operator_customer_not_licence_site(tmp_path):
    data = bundle(tmp_path)
    customer = record(data, 'customer_representative')
    assert customer['value'] == 'Example Customer'
    assert customer['status'] == 'provided'
    assert customer['sources'] == Resolver(data, {}).pick('identity.client')['sources']
    assert 'Example Site' not in customer['value']


def depot_fact(data, value, *, human=True, host='depot.example', status='confirmed'):
    return dict(data['facts'][0], key='sas.paths.depot_size_' + ('human' if human else 'bytes'),
                value=value, status=status, evidence_class='live_system',
                scope={'host':host}, source=dict(data['facts'][0]['source'],
                command=['du -sh /sas/depot' if human else 'du -sk /sas/depot']))


def test_occupied_depot_usage_preserves_measurement_and_scope(tmp_path):
    data = bundle(tmp_path)
    data['facts'].append(depot_fact(data, '21G'))
    result = record(data, 'depot_space_required')
    assert result['value'] == '21G (occupied)'
    assert result['sources'][0]['command'] == ['du -sh /sas/depot']
    data['facts'].append(depot_fact(data, '21G', host='other-depot.example'))
    assert record(data, 'depot_space_required')['status'] == 'conflict'


def test_depot_numeric_fallback_rejects_partial_and_offline_measurements(tmp_path):
    data = bundle(tmp_path)
    fact = depot_fact(data, {'allocated_bytes':21474836480,'complete':False}, human=False)
    data['facts'].append(fact)
    assert record(data, 'depot_space_required')['value'] is None
    fact['value']['complete'] = True
    fact['scope']['host'] = None
    assert record(data, 'depot_space_required')['value'] is None
    fact['scope']['host'] = 'depot.example'
    assert record(data, 'depot_space_required')['value'] == '20.00 GiB (occupied)'


def test_provisional_size_is_case_specific_and_yellow_in_both_generation_paths(tmp_path):
    data = bundle(tmp_path / 'inputs')
    answers = {'software_order.depot_space_required':{'value':'20GB','provided_by':'report owner',
                                                    'provisional':True,'note':'Temporary supplied value; not measured.'}}
    assert record(data, 'depot_space_required')['value'] is None
    model = SoftwareOrderData(Resolver(data, answers))
    assert model.resolve('software_order.depot_space_required')['highlight'] is True
    base, output = tmp_path / 'base.docx', tmp_path / 'revised.docx'
    generate_report(data, base, manual_answers=answers)
    revised = revise_software_order(data, base, output, manual_answers=answers)
    assert revised['page_mapping']['summary'] == {'confirmed':5,'not_found':4,'withheld':1,'provided':2}
    for path in (base, output):
        with ZipFile(path) as archive:
            table = _order_table(etree.fromstring(archive.read('word/document.xml')))
            paragraphs = table.xpath('.//w:p[w:r/w:t[contains(.,"20GB")]]', namespaces=NS)
            assert len(paragraphs) == 1
            assert paragraphs[0].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)


def test_real_measurement_replaces_only_a_provisional_manual_size(tmp_path):
    data = bundle(tmp_path)
    data['facts'].append(depot_fact(data, '19G'))
    answer = {'software_order.depot_space_required':{'value':'20GB','provisional':True}}
    measured = SoftwareOrderData(Resolver(data, answer)).resolve('software_order.depot_space_required')
    assert measured['value'] == '19G (occupied)'
    assert measured['provisional_answer_superseded'] is True
    assert not measured.get('highlight')
    answer['software_order.depot_space_required']['provisional'] = False
    assert SoftwareOrderData(Resolver(data, answer)).resolve('software_order.depot_space_required')['value'] == '20GB'


@pytest.mark.parametrize('decision,value,status,highlight,resolution', [
    (None, '19G (occupied)', 'confirmed', False, 'provisional_answer_superseded'),
    ('observed', '19G (occupied)', 'confirmed', False, 'explicit_observed_resolution'),
    ('manual', '20GB', 'provided', True, 'explicit_manual_resolution'),
    ('unresolved', '19G (occupied)', 'conflict', True, 'unresolved_manual_difference'),
])
def test_provisional_depot_decisions_are_consistent_in_both_word_paths(
        tmp_path, decision, value, status, highlight, resolution):
    from app.platforms.sas94.evidence import _Output, validate_bundle
    data = bundle(tmp_path / 'inputs')
    capture = tmp_path / 'depot-usage.txt'
    capture.write_text('19G\t/sas/depot\n')
    source = {'id': 'synthetic-depot-measurement', 'path': str(capture),
              'relative_path': capture.name, 'source_group': 'synthetic-depot',
              'sha256': hashlib.sha256(capture.read_bytes()).hexdigest(),
              'command': ['du -sh /sas/depot']}
    data['sources'].append(source)
    _Output(data, source).fact('sas.paths.depot_size_human', '19G', host='depot.example',
                               line=1, evidence_class='live_system')
    assert validate_bundle(data)['passed']
    key = 'software_order.depot_space_required'
    answer = {'value': '20GB', 'provisional': True, 'note': 'Estimate awaiting review.',
              'provided_by': 'synthetic reviewer', 'source': 'Web · Software Order'}
    if decision is not None:
        answer['decision'] = decision
    answers = {key: answer}
    original = deepcopy(answers)
    base, revised = tmp_path / 'base.docx', tmp_path / 'revised.docx'
    generated = generate_report(data, base, manual_answers=answers)
    result = revise_software_order(data, base, revised, manual_answers=answers)
    records = [next(row for row in generated['coverage']['fields'] if row['field'] == key),
               next(row['record'] for row in result['page_mapping']['fields'] if row['field'] == key)]
    for row in records:
        assert row['value'] == value and row['status'] == status
        assert bool(row.get('highlight')) == highlight
        assert row['resolution']['type'] == resolution
        if decision == 'manual':
            assert row['resolution']['previous']['value'] == '19G (occupied)'
            assert row['sources'][0]['previous_answer_source'] == answer['source']
            assert row['reason'] == answer['note']
        else:
            audit = row['resolution'].get('rejected_manual') or row['resolution']['manual']
            assert audit == answer
            assert row['sources'][0]['command'] == ['du -sh /sas/depot']
    for path in (base, revised):
        with ZipFile(path) as archive:
            table = _order_table(etree.fromstring(archive.read('word/document.xml')))
        paragraphs = [p for p in table.findall('.//w:p', NS) if value in text_of(p)]
        assert len(paragraphs) == 1
        assert bool(paragraphs[0].xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) == highlight
        assert ('20GB' in text_of(table)) is (decision == 'manual')
    assert answers == original


@pytest.mark.parametrize('engine', [['awk'], ['busybox', 'awk']])
def test_order_xml_portable_projection_preserves_meaning_and_omits_secrets(engine):
    import shutil
    if not shutil.which(engine[0]):
        pytest.skip('Optional AWK verifier not available')
    rows, text = parse(ORDER, 'xml', executable=engine, source='/sas/depot/order_data/TEST01/order.xml')
    assert values(rows, 'order.number') == ['TEST01']
    assert values(rows, 'order.sid.setnumid') == ['12345678']
    assert values(rows, 'order.media_timestamp') == ['2026-10-01T11:22:33']
    facts = [r for r in rows if r['key'].startswith('order.')]
    assert all(r['host'] is None and r['evidence_class'] == 'software_order' for r in facts)
    assert 'MUST_NOT_LEAVE_SOURCE' not in text
    assert not any('order_date' in r['key'] for r in rows)
    assert next(r for r in rows if r['key'] == 'order.number')['source']['locator'] == '/order[1]/@number'


def test_shell_depot_order_collection_imports_without_python(tmp_path):
    depot = tmp_path / 'depot'
    order = depot / 'order_data/TEST01'
    order.mkdir(parents=True)
    (order / 'order.xml').write_text(ORDER)
    (order / 'order_ext.xml').write_text('<order_ext><creation user="NOT_CUSTOMER_CONTACT"/></order_ext>')
    sid = depot / 'sid_files'
    sid.mkdir()
    (sid / 'SAS94_example.txt').write_text(SID)
    result, destination = run(tmp_path, '--offline', '--depot', depot)
    assert result.returncode == 0, result.stderr
    directory, _, data = package(destination)
    assert record(data, 'order_number')['value'] == 'TEST01'
    assert any(f['key'] == 'order.number' for f in data['facts'])
    assert record(data, 'order_date')['value'] is None
    text = '\n'.join(p.read_text() for p in directory.rglob('*') if p.is_file())
    assert 'MUST_NOT_LEAVE_SOURCE' not in text
    assert 'NOT_CUSTOMER_CONTACT' not in text


def test_shared_depot_requires_matching_media_in_each_measurement_capture(tmp_path):
    data = bundle(tmp_path)
    media = next(f for f in data['facts'] if f['key']=='order.number')
    for owner in ('alpha','beta'):
        usage = depot_fact(data,'37G',host=owner)
        usage['scope']['source_group'] = owner
        local = dict(media, scope={'host':None, 'source_group':owner+':/sas/depot/order_data/TEST01'},
                     source=dict(media['source'],path='/sas/depot/order_data/TEST01/order.xml',
                                 hash_basis='source_content',source_id='xml-'+owner))
        data['facts'].extend([usage,local])
    assert record(data,'depot_space_required')['value']=='37G (occupied)'
    for i,owner in enumerate(('alpha','beta')):
        measured = depot_fact(data, {'allocated_bytes':37*1024**3-i,'complete':True}, host=owner, human=False)
        measured['scope']['source_group'] = owner
        data['facts'].append(measured)
    assert record(data,'depot_space_required')['status']=='conflict'
    del data['facts'][-2:]
    local['source']['sha256']='f'*64
    assert record(data,'depot_space_required')['status']=='conflict'


def test_order_description_in_t05_uses_only_matched_installed_orders():
    from app.platforms.sas94.evidence import consolidate
    from tests.test_sas94_general_summary import sample

    with ZipFile(DEFAULT_TEMPLATE) as z:
        table = _order_table(etree.fromstring(z.read('word/document.xml')))
    prepare_order_table(table)
    prepare_order_table(table)
    rows = table.findall('w:tr', NS)
    labels = [text_of(row.find('w:tc', NS)) for row in rows]
    assert labels.count('Order Description:') == 1
    row = rows[labels.index('Order Date:') + 1]
    assert text_of(row) == 'Order Description:{{software_order.order_description}}'
    key = 'software_order.order_description'
    data = consolidate([sample(), sample('node-b', 'ORDERB', '87654321')])
    record = Resolver(data, {}).resolve(key, {})
    assert record['value'].splitlines() == ['ORDERA: ORDERA description', 'ORDERB: ORDERB description']
    assert {s['path'] for s in record['sources']} == {
        '/sas/registry.xml', '/depot/ORDERA/order.xml', '/depot/ORDERB/order.xml'}
    assert all(s['source_id'] and s['sha256'] == 'a' * 64 for s in record['sources'])
    data['facts'] = [f for f in data['facts'] if f.get('value') != 'ORDERB description']
    assert Resolver(data, {}).resolve(key, {})['status'] == 'partial'
    desc = next(f for f in data['facts'] if f['key'] == 'order.description.v')
    data['facts'].append(dict(deepcopy(desc), value='Conflicting description'))
    assert Resolver(data, {}).resolve(key, {})['status'] == 'conflict'


def test_site_lines_keep_order_site_and_platform_without_repeating_identifiers(tmp_path):
    data = bundle(tmp_path)
    row = data['inventories']['licenses'][0]
    extra = dict(deepcopy(row), site_name='Second', site_number='55555', platform='Windows', expiry_date='2028-03-01')
    data['inventories']['licenses'] += [extra, deepcopy(row)]
    sites = 'technical_support_sites[].display'
    assert record(data, sites)['value'] == '12345678\n55555'
    assert record(data, 'expiration_date')['value'] == '12345678: 2027-01-01\n55555: 2028-03-01'
    assert record(data, 'site_name')['value'] == '12345678: Example Site\n55555: Second'
    platforms = record(data, 'operating_systems')
    assert platforms['value'] == '12345678: Linux for x64\n55555: Windows'
    assert len(platforms['sources']) == 2 and len(platforms['license_records']) == 2
    alternate = dict(deepcopy(extra), order_number='SECOND')
    alternate['source']['source_id'] = 'another-tier'
    origin = next(s for s in data['sources'] if s['path']==alternate['source']['path'])
    data['sources'].append(dict(origin, id='another-tier', host_binding={'host':'node-b','status':'confirmed'}))
    data['inventories']['licenses'].append(alternate)
    assert record(data, sites)['value'] == 'TEST01: 12345678\nTEST01: 55555\nSECOND: 55555'
    assert 'SECOND / 55555: Windows' in record(data, 'operating_systems')['value']
