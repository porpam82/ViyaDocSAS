"""Engagement provenance and page isolation; synthetic evidence, no live SAS."""
from copy import deepcopy
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.word import body_child_spans
from app.documents.text_ranges import text_of
from app.platforms.sas94.engagement import EngagementData, engagement_bounds, revise_engagement, FIELDS
from app.platforms.sas94.report import NS, Resolver, generate_report
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_software_order import bundle


def test_date_reuses_history_but_people_are_never_inferred_from_author(tmp_path):
    data = bundle(tmp_path)
    model = EngagementData(Resolver(data, {'document.author': 'Report Writer', 'document.collection_date': '2026-11-06'}))
    assert model.resolve('customer.name')['value'] == 'Example Customer'
    assert model.resolve('engagement.dates')['value'] == 'November 2026'
    assert model.resolve('engagement.dates')['highlight']
    assert model.resolve('engagement.dates')['mapped_from'] == 'document.reviewers[].date'
    assert model.contacts('sas_contacts') == []
    assert model.resolve('engagement.deployment_summary')['dynamic_fields']['sas.release']['value'] is None
    assert all(model.resolve('engagement.' + k)['method'] == 'template_standard' for k in ('scope', 'preparation_summary', 'collaboration_and_migration', 'knowledge_transfer'))
    assert len(model.mapping()['fields']) == len(FIELDS) == 11


def test_installed_release_normalization_preserves_sources_and_rejects_plans(tmp_path):
    data = bundle(tmp_path)
    prototype = data['facts'][0]
    for value, cls in [('94M9', 'formatted_registry'), ('9.4_M9', 'installation_registry'), ('9.4_M8', 'planned')]:
        data['facts'].append(dict(prototype, id='release-' + cls, key='sas.release', value=value, status='confirmed', evidence_class=cls))
    model = EngagementData(Resolver(data, {}))
    record = model.installed_release()
    assert record['value'] == 'SAS 9.4 TS1M9'
    assert model.resolve('engagement.deployment_summary')['value'] == 'This implementation was for the Test Environment. The deployment was performed using SAS 9.4 TS1M9, Rev. To be confirmed.'
    assert set(record['fact_ids']) == {'release-formatted_registry', 'release-installation_registry'}
    assert record['sources'] and 'not copied from the template' in record['limitations']
    data['facts'].append(dict(prototype, key='sas.release', value='9.4_M8', status='confirmed', evidence_class='installation_registry'))
    assert EngagementData(Resolver(data, {})).installed_release()['status'] == 'conflict'


def test_contact_rows_keep_pairing_provenance_and_missing_roles(tmp_path):
    answers = {'engagement.customer_contacts': {'value': [{'name':'Contact A','role':'DBA'}, {'name':'Contact B'}],
               'provided_by':'Project Manager', 'source':{'path':'/engagement.json','locator':'customer_contacts'}},
               'engagement.sas_contacts': 'Consultant A | Technical Consultant; Consultant B | Project Manager'}
    model = EngagementData(Resolver(bundle(tmp_path), answers))
    rows = model.contacts('customer_contacts')
    assert len(rows) == 2
    assert rows[0]['engagement.customer_contacts[].role']['value'] == 'DBA'
    assert rows[1]['engagement.customer_contacts[].role']['value'] is None
    assert rows[1]['engagement.customer_contacts[].name']['sources'][0]['provided_by'] == 'Project Manager'
    assert model.resolve('engagement.customer_contacts[].role')['status'] == 'partial'
    assert len(model.contacts('sas_contacts')) == 2
    answers['engagement.customer_contacts'] = 'Ambiguous name/role without delimiter'
    assert EngagementData(Resolver(bundle(tmp_path), answers)).contacts('customer_contacts') == []


def test_targeted_revision_preserves_all_other_content_and_formatting(tmp_path):
    data = bundle(tmp_path / 'inputs')
    base, result = tmp_path / 'base.docx', tmp_path / 'reviewed.docx'
    generate_report(data, base, manual_answers={'document.collection_date': '2026-11-06'})
    answers = {'engagement.dates': '1–3 November 2026',
               'engagement.customer_contacts': 'Customer A | DBA; Customer B |',
               'engagement.sas_contacts': 'SAS A | Technical Consultant'}
    review = revise_engagement(data, base, result, manual_answers=answers)
    assert review['validation']['formatting']['status'] == 'passed'
    with ZipFile(base) as b, ZipFile(result) as r, ZipFile(DEFAULT_TEMPLATE) as t:
        assert b.namelist() == r.namelist()
        assert all(b.read(n) == r.read(n) for n in b.namelist() if n != 'word/document.xml')
        before, after = b.read('word/document.xml'), r.read('word/document.xml')
        lo, hi = engagement_bounds(etree.fromstring(before))
        old, new = body_child_spans(before), body_child_spans(after)
        assert before[:old[lo][0]] == after[:new[lo][0]]
        assert before[old[hi-1][1]:] == after[new[hi-1][1]:]
        target = list(etree.fromstring(after).find('w:body', NS))[lo:hi]
        text = ''.join(text_of(n) for n in target)
        assert 'November 2026' in text and '1–3 November 2026' not in text and 'Customer A' in text and 'Customer B' in text
        assert 'Por confirmar' not in text and 'Example Site' not in text
        assert text.count('To be confirmed') == 5
        assert sum(len(n.xpath('.//w:highlight[@w:val="yellow"]', namespaces=NS)) for n in target) == 6
        tables = [n for n in target if n.tag.endswith('}tbl')]
        assert len(tables[1].findall('w:tr', NS)) == 3
    with pytest.raises(FileExistsError):
        revise_engagement(data, base, result)


def test_full_generation_reuses_engagement_rules(tmp_path):
    data = bundle(tmp_path / 'inputs')
    result = generate_report(data, tmp_path / 'report.docx', manual_answers={
        'engagement.customer_contacts': 'A | Role A; B | Role B', 'engagement.scope': 'Installation only.'})
    assert result['engagement_mapping']['template_page'] == 8
    with ZipFile(tmp_path / 'report.docx') as z:
        tree = etree.fromstring(z.read('word/document.xml'))
        lo, hi = engagement_bounds(tree)
        text = ''.join(text_of(n) for n in list(tree.find('w:body', NS))[lo:hi])
        assert 'Installation only.' not in text and 'Role B' in text and 'Por confirmar' not in text
        assert 'The mission for this engagement was to assist Example Customer with the installation, configuration and testing of' in text
        assert 'Limited knowledge transfer was provided to Example Customer in support of the SAS® Software installation during the engagement.' in text


def test_shell_collects_environment_scoped_answers_without_python(tmp_path):
    from tests.test_sas94_shell_entry import run, package
    result, output = run(tmp_path, '--offline', '--engagement-dates', '1–3 November 2026',
                         '--customer-contacts', 'A | DBA; B |', '--sas-contacts', 'C | Consultant',
                         '--engagement-preparation', 'Approved prerequisites reviewed.',
                         '--engagement-collaboration', 'Not applicable', '--engagement-scope', 'Installation only.')
    assert result.returncode == 0, result.stderr
    _, _, data = package(output)
    facts = [f for f in data['facts'] if f['key'].startswith('engagement.')]
    assert len(facts) == 6 and all(f['scope']['host'] is None for f in facts)
    assert all(f['evidence_class'] == 'manual_user' and f['source']['path'] == 'operator_prompt' for f in facts)
    model = EngagementData(Resolver(data, {}))
    from app.platforms.sas94.document_history import resolve_history
    assert model.resolve('engagement.dates')['value'] == resolve_history(Resolver(data, {}), 'document.reviewers[].date')['value']
    assert len(model.contacts('customer_contacts')) == 2
    assert model.resolve('engagement.scope')['method'] == 'template_standard'
    assert 'Installation only.' not in model.resolve('engagement.scope')['value']


def test_conflicting_tier_declarations_are_not_silently_selected(tmp_path):
    data = bundle(tmp_path)
    for value in ('Contact A | DBA', 'Contact B | Engineer'):
        data['facts'].append(dict(data['facts'][0], key='engagement.customer_contacts', value=value, status='confirmed', evidence_class='manual_user'))
    model = EngagementData(Resolver(data, {}))
    assert model.resolve('engagement.customer_contacts[].name')['status'] == 'conflict'


def test_interactive_questions_store_answers_and_leave_blank_items_unresolved(tmp_path):
    from tests.test_sas94_shell_entry import interactive, package
    result = interactive(tmp_path, engagement_answers=('Customer A | DBA', 'SAS A | Consultant'))
    # interactive helper verifies the dialogue/terminal and returns output.
    assert result[0] == 0
    assert 'Contractual SAS technical support confirmed?' not in result[1]
    _, _, data = package(result[2])
    model = EngagementData(Resolver(data, {}))
    assert model.resolve('engagement.dates')['highlight']
    assert 'Actual engagement dates' not in result[1] and 'Confirmed planning/preparation' not in result[1]
    assert model.resolve('engagement.preparation_summary')['method'] == 'template_standard'
    assert model.contacts('sas_contacts')[0]['engagement.sas_contacts[].name']['value'] == 'SAS A'


def test_xml_byte_bounds_handle_nested_and_empty_elements():
    raw = b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p/><w:tbl><w:tr><w:tc><w:p>text</w:p></w:tc></w:tr></w:tbl><w:p>last</w:p></w:body></w:document>'
    spans = body_child_spans(raw)
    assert len(spans) == 3
    assert raw[spans[0][0]:spans[0][1]] == b'<w:p/>'
    assert raw[spans[-1][0]:spans[-1][1]] == b'<w:p>last</w:p>'


def test_standard_substitutions_do_not_replace_words_inside_customer_values(tmp_path):
    data = bundle(tmp_path)
    for fact in data['facts']:
        if fact['key'] == 'identity.client':
            fact['value'] = 'Production Services'
        if fact['key'] == 'identity.environment':
            fact['value'] = 'Pre-production'
    model = EngagementData(Resolver(data, {'engagement.scope': 'obsolete free text'}))
    record = model.resolve('engagement.collaboration_and_migration')
    assert record['value'] == ('During that time, the SAS and Production Services teams have collaborated closely to provide an '
        'initial test environment as part of the preparation activities to ensure a successful implementation, user and content '
        'migration to the Pre-production Environment, and environment support.')
    assert record['sources'][0]['type'] == 'template_standard'
    assert 'obsolete free text' not in model.resolve('engagement.scope')['value']


def revision_bundle(tmp_path, *, registry_order='TEST01', media_order='TEST01', maintenance='TS1M9', revision='940_26w38'):
    from app.platforms.sas94.evidence import analyze_sources
    tmp_path.mkdir(exist_ok=True)
    (tmp_path/'registry.xml').write_text(f'<Registry><Key name="Machine"><Key name="COMMON"><Value name="last_order" data="{registry_order}"/></Key></Key></Registry>')
    (tmp_path/'DeploymentRegistry.txt').write_text('SAS Installed Software And Components\nMAINTENANCE: 94M9\n')
    (tmp_path/'order.xml').write_text(f'<?xml version="1.0"?>\n<order number="{media_order}" maint_level="{maintenance}" ship_event="{revision}" installation_key="PRIVATE_TEST_KEY"/>')
    return analyze_sources(tmp_path, client='Example Customer', environment='TEST')


def test_revision_maps_ship_event_to_installed_order_and_keeps_field_provenance(tmp_path):
    import json
    data = revision_bundle(tmp_path)
    model = EngagementData(Resolver(data, {}))
    revision = model.media_revision()
    assert revision['value'] == '940_26w38' and revision['status'] == 'confirmed'
    assert revision['revision_kind'] == 'software_order_ship_event'
    source = next(s for s in revision['sources'] if s['locator'] == '/order/@ship_event')
    assert source['line'] == 2 and source['sha256'] and source['path'].endswith('/order.xml')
    assert model.resolve('engagement.deployment_summary')['value'].endswith('SAS 9.4 TS1M9, Rev. 940_26w38.')
    assert model.resolve('engagement.scope')['value'].endswith('SAS 9.4 TS1M9, Rev. 940_26w38.')
    assert model.resolve('engagement.preparation_summary')['value'].startswith('Example Customer and SAS Institute')
    assert 'PRIVATE_TEST_KEY' not in json.dumps(data) + json.dumps(model.mapping())


@pytest.mark.parametrize('options', [{'media_order':'OTHER01'}, {'maintenance':'TS1M8'}, {'revision':'940_26w99'}])
def test_revision_rejects_unmatched_order_maintenance_and_invalid_revision(tmp_path, options):
    model = EngagementData(Resolver(revision_bundle(tmp_path, **options), {}))
    assert model.media_revision()['value'] is None
    assert 'Rev. To be confirmed' in model.resolve('engagement.deployment_summary')['value']


def test_revision_requires_coverage_for_every_installed_order_and_rejects_conflicts(tmp_path):
    data = revision_bundle(tmp_path)
    reg = next(f for f in data['facts'] if f['key']=='software_order.order_number')
    extra = dict(reg, value='SECOND01')
    data['facts'].append(extra)
    assert EngagementData(Resolver(data, {})).media_revision()['missing_orders'] == ['SECOND01']
    data['facts'].remove(extra)
    ship = next(f for f in data['facts'] if f['key']=='order.ship_event')
    data['facts'].append(dict(ship, value='940_25w38'))
    assert EngagementData(Resolver(data, {})).media_revision()['status'] == 'conflict'


def test_existing_portable_collector_already_exports_revision_without_installation_key():
    from tests.test_sas94_shell_files import parse, values
    rows, output = parse('<order number="TEST01" maint_level="TS1M9" ship_event="940_26w38" installation_key="PRIVATE_TEST_KEY"/>', 'xml')
    assert values(rows, 'order.ship_event') == ['940_26w38']
    assert values(rows, 'order.number') == ['TEST01']
    assert 'PRIVATE_TEST_KEY' not in output
