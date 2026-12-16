"""Saved review coverage and isolated Word fragments, without document generation."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import highlight_phrases, replace_range, text_of
from app.jobs import _publication_paths
from app.platform_service import fields_and_records
from app.platforms.sas94.document_validation import _check_highlight
from app.platforms.sas94.evidence import consolidate
from app.platforms.sas94.general_summary import SummaryData
from app.platforms.sas94.installation_distribution import DistributionData
from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.report import NS, TAG, Resolver
from app.platforms.sas94.software_order import SoftwareOrderData, _order_table, prepare_order_table, MISSING
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_installation_distribution import sample
from tests.test_sas94_key_configuration import sample as configured
from tests.test_sas94_licence_registry_generation import adapt, data, HOST


@pytest.mark.parametrize('registry', [False, True])
def test_no_commercial_exports(registry, tmp_path):
    bundle = adapt(data()) if registry else {}
    resolver = Resolver(bundle, {}, index_facts=True)
    order = SoftwareOrderData(resolver)
    summary = SummaryData(resolver)
    assert not resolver.facts_by_key({'order.number', 'order.date', 'order.description.v'})
    assert summary.resolve('sas_order_description', HOST)['value'] is None
    if registry:
        assert summary.resolve('sas_release', HOST)['value'] == 'SAS 9.4 TS1M9 Rev. ' + MISSING
    mapping = order.page_mapping()
    assert _publication_paths(mapping, tmp_path/'stage', tmp_path/'final') == mapping
    with ZipFile(DEFAULT_TEMPLATE) as template:
        table = _order_table(etree.fromstring(template.read('word/document.xml')))
    prepare_order_table(table)
    assert len(table.findall('w:tr', NS)) == 11
    assert len([f for f in mapping['fields'] if f['visible']]) == 10
    assert 'Order Description:' in text_of(table) and 'Software Depot Size:' in text_of(table)
    findings = []
    for p in table.findall('.//w:p', NS):
        for match in reversed(list(TAG.finditer(text_of(p)))):
            record = resolver.resolve(match[1], {})
            replace_range(p, match.start(), match.end(), record['value'] or MISSING)
            highlight_phrases(p, MISSING)
            _check_highlight(p, record, lambda code, **kw: findings.append(code))
    size, = [r for r in table.findall('w:tr', NS) if text_of(r).startswith('Software Depot Size:')]
    assert MISSING in text_of(size) and size.find('.//w:highlight[@w:val="yellow"]', NS) is not None
    assert not findings and MISSING in text_of(table) and '{{' not in text_of(table)
    assert ('SYNTHETIC-ORDER' in text_of(table)) == registry


def review(bundle, rows, answers=None):
    job = {'platform':'sas94', 'answers':answers or {}, 'extracted':{**bundle, '_web_coverage':{'fields':rows}}}
    before = deepcopy(job)
    fields, records = fields_and_records(job)
    assert job == before
    return {f.key:f for f in fields}, records


def gap(field, host=None, **extra):
    return dict(field=field, host=host, status='not_found', value=None, required=True, **extra)


def test_old_three_tier_review_uses_word_plan_and_local_sid_rules():
    hosts = ['first', 'second', 'third']
    bundle = consolidate([sample(host, media=host=='first') for host in hosts])
    for package in bundle['collection_packages']:
        deferred = package['hostname'] != 'first'
        package.update(integrity_verified=True, report_identity_deferred=deferred,
                       selected_roles=['compute'] if deferred else ['metadata'])
    bundle['facts'] = [f for f in bundle['facts'] if f['scope'].get('host')=='first'
                       or f['key'] not in {'sas.plan_file','sas.sid_file'}]
    rows = [gap(f'servers[{host}].installation.{key}',host) for host in hosts
            for key in ('plan_file','sid_file','media_location','media_host')]
    _, records = review(bundle, rows)
    model = DistributionData(Resolver(bundle, {}))
    for host in hosts:
        expected = model.host(host)['values']
        for field in ('plan_file','sid_file','media_location','media_host'):
            record = records[f'servers[{host}].installation.{field}']
            assert record['value'] == (expected[field]['value'] or '')
        if host != 'first':
            assert records[f'servers[{host}].installation.plan_file']['resource_host'] == 'first'
            assert not records[f'servers[{host}].installation.sid_file']['value']


def test_saved_paths_use_stable_component_keys_and_keep_meaningful_labels():
    bundle = configured()
    key = 'servers[node-a].configuration_files.item.path'
    rows = [gap(key, 'node-a', answer_key=item['answer_key'], location='key-configuration:'+group)
            for group, items in ConfigurationData(Resolver(bundle, {})).groups('node-a') for item in items]
    fields, records = review(bundle, rows)
    assert any(r.get('value','').endswith('/sasv9.cfg') for r in records.values())
    assert any('sasv9.cfg' in f.label and 'node-a' in f.label for f in fields.values())
    assert any(r['status']=='not_found' and r.get('expected_file') for r in records.values())


def test_inapplicable_saved_cells_optional_omissions_and_existing_answers():
    bundle = configured(topology='Multi-Machine Deployment')
    web = 'servers[node-a].web_applications.item.product'
    va = 'visual_analytics.monitor_host'
    optional = 'servers[node-a].logs.item.path@row:old'
    rows = [gap(web, 'node-a'), gap(va)]
    bundle['_web_review_fields'] = [dict(gap(optional, 'node-a'), required=False, rendered_in_document=False)]
    fields, records = review(bundle, rows)
    assert web not in records and va not in records
    assert fields[optional].optional and records[optional]['status'] == 'optional'
    fields, _ = review(bundle, rows, {va:{'value':'operator.example.test'}})
    assert va in fields


def test_changed_configuration_scope_does_not_hide_required_paths_or_move_answers():
    bundle = configured()
    field = 'servers[node-a].configuration_files.item.path'
    old = field + '@row:previous'
    rows = [gap(field, 'node-a', answer_key=old, location='key-configuration:old')]
    expected = {item['answer_key'] for _, group in ConfigurationData(Resolver(bundle, {})).groups('node-a')
                for item in group}
    _, records = review(bundle, rows)
    assert old not in records and expected <= records.keys()
    answers = {old:{'value':'/previous/only', 'scope_review_required':True}}
    _, records = review(bundle, rows, answers)
    assert old in records and all(records[key]['value'] != '/previous/only' for key in expected)


def test_matching_supplied_sid_is_distinct_from_an_installed_sid():
    bundle = adapt(data())
    fact = next(f for f in bundle['facts'] if f['key']=='software_order.order_number')
    bundle['facts'].append(dict(fact, key='sas.depot', value='/synthetic', evidence_class='manual_user'))
    key = f'servers[{HOST}].installation.sid_file'
    _, records = review(bundle, [gap(key, HOST)])
    assert records[key]['resource_basis'] == 'supplied_entitlements'
    assert 'Applied SID unknown' in records[key]['note']
