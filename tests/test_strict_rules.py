from app.platforms.viya4.product_table import template_tables
from io import BytesIO
import copy
import json
from zipfile import ZipFile

from lxml import etree
from openpyxl import load_workbook
import pytest

from app.platforms.viya4.collector import extract, resolve
from app.platforms.viya4.fields import CHOICES
from app.platforms.viya4.report import AI, GENERATED_STYLE, generate, NS, W, text_of
from app.platforms.viya4.source_facts import storage_facts
from app.platforms.viya4.questionnaire import export_workbook, import_workbook, merge_answers
from app.provenance import SOURCE, TEMPLATE, TECHNICIAN, CREATED, VALIDATION, ORIGINS
from app.platforms.viya4.validation import validate_report


def test_unknown_response_is_preserved_and_never_a_fact(package):
    result = resolve(extract(package()), {'software.products': {'value': 'NÃO SEI'}})['software.products']
    assert result['value'] == 'NÃO SEI'
    assert result['status'] == 'review'
    assert result['technician_response'] == 'NÃO SEI'


def test_questionnaire_customer_takes_precedence_and_licence_holder_stays_in_audit(package, tmp_path):
    data = extract(package())
    data['facts']['customer.name'] = {'value': 'Licence holder A', 'source': 'a.jwt / SITEINFO NAME', 'status': 'observed', 'note': ''}
    path = tmp_path/'report.docx'
    generate(data, {'customer.name': 'Customer B'}, path)
    with ZipFile(path) as z:
        text = text_of(etree.fromstring(z.read('word/document.xml')))
    assert 'Licence holder A' not in text and 'Customer B' in text
    assert '[CUSTOMER NAME]' not in text and '[CUSTOMER]' not in text
    assert 'no value was selected' not in text
    assert resolve(data, {'customer.name': 'Customer B'})['customer.name']['collected_reference']['value'] == 'Licence holder A'
    assert data['report_validation']['passed']


def test_namespace_substitutions_reach_nested_commands_and_remain_readable(package, tmp_path):
    data = extract(package())
    path = tmp_path/'report.docx'
    generate(data, {}, path)
    with ZipFile(path) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    text = text_of(root)
    assert '<name-of-namespace>' not in text and 'name-of-namespace' not in text
    assert 'kubectl -n viya-test get pods' in text
    assert 'kubectl -n viya-test apply -f viya1-sasdeployment.yaml' in text
    assert 'template backup example invokes sas-start-all' not in text
    for r in root.findall('.//'+W+'r'):
        if r.find('w:rPr/w:rStyle[@w:val="' + GENERATED_STYLE + '"]', NS) is not None:
            assert r.find('w:rPr/w:color', NS).get(W+'val') == '000000'


def test_english_dropdowns_and_legacy_unknown_roundtrip(questionnaire):
    raw = questionnaire({'cluster.tenancy': {'value': 'Dedicated', 'original_response': 'DEDICADO'},
                         'deployment.application_exposure': {'value': 'No', 'original_response': 'NÃO'},
                         'software.products': {'value': 'NÃO SEI', 'original_response': 'NÃO SEI'},
                         'deployment.internal_accounts': 'NÃO SEI'}, legacy=True)
    wb = load_workbook(BytesIO(raw))
    assert {'Instructions', 'Installation', 'Configuration', 'Personnel'} <= set(wb.sheetnames)
    matched = set()
    for sheet in wb:
        for row in sheet.iter_rows(min_row=2):
            if len(row) < 4:
                continue
            key = row[3].value
            if key in CHOICES:
                validations = [dv for dv in sheet.data_validations.dataValidation if row[1].coordinate in dv.cells]
                assert len(validations) == 1
                assert validations[0].formula1 == '"' + ','.join(CHOICES[key]) + '"'
                matched.add(key)
    assert matched == set(CHOICES)
    answers = import_workbook(raw)
    assert answers['deployment.application_exposure']['value'] == 'No'
    assert answers['deployment.application_exposure']['original_response'] == 'NÃO'
    assert answers['software.products']['original_response'] == 'NÃO SEI'
    assert answers['deployment.internal_accounts']['value'] == 'NÃO SEI'
    reopened = merge_answers(answers, import_workbook(export_workbook(answers)))
    assert reopened['software.products']['original_response'] == 'NÃO SEI'
    assert reopened['cluster.tenancy']['original_response'] == 'DEDICADO'


def test_declared_default_storage_does_not_claim_measured_effective_path():
    resources = [{'kind': 'PodTemplate', 'metadata': {'name': 'sas-compute-job-config'},
                  'template': {'spec': {'volumes': [{'name': 'viya', 'emptyDir': {}}],
                                         'containers': [{'volumeMounts': [{'name': 'viya', 'mountPath': '/opt/sas/viya/config/var'}]}]}}}]
    facts = storage_facts(resources, 'podtemplates.json')
    assert 'emptyDir' in facts['deployment.sas_work']['value']
    assert facts['deployment.sas_work']['status'] == 'review'
    assert 'not measured' in facts['deployment.sas_work']['note']


@pytest.mark.parametrize('note', ['', 'Configured route; admission or availability was not confirmed.',
                                'Route was explicitly rejected by the controller.'])
def test_additional_url_omits_routine_notes_and_keeps_substantive_warning(package, tmp_path, note):
    data = extract(package())
    component = 'sas-drive-app-multitenant'
    url = 'https://tenant.gel-viya.apps.pdcesx41330.gelenable.sas.com/SASDrive'
    source = 'CS0000001_20260917_060632.tgz!:kubernetes/gel-viya/json/routes.json'
    data['additional_urls'] = [{'component': component, 'url': url, 'source': source,
                               'status': 'review' if note else 'observed', 'note': note}]
    path = tmp_path/'report.docx'
    generate(data, {}, path)
    with ZipFile(path) as z:
        table = template_tables(etree.fromstring(z.read('word/document.xml')))[8]
    assert len(table.findall(W+'tr')) == 12
    extra = table.findall(W+'tr')[-1]
    for value in ('SAS Drive', url):
        assert_source_text(extra, value)
    assert 'Source:' not in text_of(extra)
    assert any(e['text'] == url and e['reference'] == source for e in data['content_provenance']['entries'])
    highlighted = ''.join(text_of(r) for r in extra.findall('.//w:r', NS) if r.find('w:rPr/w:highlight[@w:val="yellow"]', NS) is not None)
    retained = note == 'Route was explicitly rejected by the controller.'
    assert highlighted == (AI + 'Needs validation: ' + note if retained else '')
    if note and not retained:
        assert any(e['text'] == note for e in data['report_review']['omitted_notes'])
    assert data['additional_urls'][0]['note'] == note
    assert 'SAS Theme Designer' in text_of(table)


def assert_source_text(root, value):
    runs = [r for r in root.findall('.//w:r', NS) if r.find('.//w:r', NS) is None and value in text_of(r)]
    assert runs, value
    for run in runs:
        assert AI not in text_of(run)
        assert run.find('w:rPr/w:highlight[@w:val="yellow"]', NS) is None
        assert run.find('w:rPr/w:shd[@w:fill="FFFF00"]', NS) is None


def test_reviewed_source_values_answers_and_provenance_are_not_generated(package, tmp_path):
    data = extract(package(extra={'assets/kustomization.yaml': 'namespace: viya-test\nresources:\n- supplied-resource.yaml\n'}))
    data['facts']['customer.name'] = {'value': 'Licence holder A', 'source': 'a.jwt / SITEINFO NAME', 'status': 'observed', 'note': ''}
    data['questionnaire_context_note'] = 'Applicability of the questionnaire requires validation.'
    answers = {'customer.name': 'Customer B', 'document.solution_name': 'Supplied solution',
               'software.products': 'NÃO SEI',
               'engagement.customer_personnel': 'Ana Source | Consultant',
               'deployment.namespace': {'note': 'Installation confirmed by technician.'}}
    output = tmp_path/'report.docx'
    generate(data, answers, output, deployment_report='Literal supplied deployment text.')
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    for value in ('Customer B', 'Supplied solution', 'NÃO SEI', 'Ana Source',
                  'Installation confirmed by technician.', 'https://viya.example.test/SASStudio',
                  'supplied-resource.yaml', 'Literal supplied deployment text.'):
        assert_source_text(root, value)
    assert 'Source:' not in text_of(root)
    references = {e['reference'] for e in data['content_provenance']['entries']}
    assert 'assets/kustomization.yaml' in references
    assert data['facts']['customer.name']['source'] == 'a.jwt / SITEINFO NAME'
    assert any(c['url'] == 'https://other.example.test/SASStudio' and c.get('exclusion_reason') for c in data['url_candidates'])
    assert data['report_validation']['content_origin_runs']['source_supported'] > 0
    assert 'Conflicting source values; no value was selected.' not in text_of(root)


def test_explicitly_generated_value_is_labelled_without_marking_provenance(package, tmp_path):
    data = extract(package())
    data['facts']['urls.grafana'] = {'value': 'https://inferred.test/grafana', 'source': 'Operator assessment',
                                    'status': 'review', 'note': 'URL inferred; verify before use.', 'content_origin': 'ai_generated'}
    output = tmp_path/'report.docx'
    generate(data, {}, output)
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    run = next(r for r in root.findall('.//w:r', NS) if 'https://inferred.test/grafana' in text_of(r))
    assert AI in text_of(run)
    assert run.find('w:rPr/w:highlight[@w:val="yellow"]', NS) is not None
    assert 'Source: Operator assessment' not in text_of(root)
    assert any(e['reference'] == 'Operator assessment' and e['origin'] == CREATED
               for e in data['content_provenance']['entries'])


def test_questionnaire_does_not_mark_technician_notes_as_generated(package):
    answers = {'deployment.namespace': {'note': 'Confirmed namespace during installation.'},
               'software.products': {'value': 'NÃO SEI', 'note': 'Waiting for licence from customer.'}}
    resolved = resolve(extract(package()), answers)
    wb = load_workbook(BytesIO(export_workbook(answers, resolved)))
    rows = {row[3].value: row for sheet in wb if sheet.title in {'Installation', 'Configuration', 'Issues and support', 'Collected data'}
            for row in sheet.iter_rows(min_row=2)}
    assert 'deployment.namespace' not in rows
    product = rows['software.products']
    assert product[1].value is None and product[2].value is None
    assert len(product) == 5
    assert answers['software.products']['note'] == 'Waiting for licence from customer.'
    assert all(AI not in str(c.value or '') for sheet in wb for row in sheet for c in row)


def test_project_ldap_export_is_allowlisted_and_context_scoped(tmp_path):
    import base64
    import yaml
    from app.platforms.viya4.source_facts import inspect_projects
    site = {'config': {'application': {'sas.identities.providers.ldap.connection': {
        'host': 'ldap.customer.test', 'port': 636, 'url': 'ldaps://ldap.customer.test:636',
        'password': 'MUST-NOT-EXPORT', 'userDN': 'CN=bind,DC=customer,DC=test'}}}}
    secret = {'kind': 'Secret', 'metadata': {'name': 'sas-consul-config'},
              'data': {'SITEDEFAULT_CONF': base64.b64encode(yaml.safe_dump(site).encode()).decode()}}
    path = tmp_path/'project.zip'
    with ZipFile(path, 'w') as z:
        z.writestr('customer/project/kustomization.yaml', 'namespace: customer-ns\n')
        z.writestr('customer/project/site.yaml', yaml.safe_dump(secret))
    project = inspect_projects(path)[0]
    assert project['namespace'] == 'customer-ns'
    assert project['facts']['identity.ldap.host']['value'] == 'ldap.customer.test'
    assert 'MUST-NOT-EXPORT' not in json.dumps(project)


def test_explicit_cas_cache_override_wins_over_declared_default_mount():
    spec = {'volumes': [{'name': 'cas-default-cache-volume', 'emptyDir': {}},
                        {'name': 'sascache', 'hostPath': {'path': '/var/srv/sascache'}}],
            'containers': [{'env': [{'name': 'CASENV_CAS_DISK_CACHE', 'value': '/sastmp/cache'}],
                            'volumeMounts': [{'name': 'cas-default-cache-volume', 'mountPath': '/cas/cache'},
                                             {'name': 'sascache', 'mountPath': '/sastmp/cache'}]}]}
    facts = storage_facts([{'kind': 'CASDeployment', 'spec': {'controllerTemplate': {'spec': spec}}}], 'site.yaml')
    assert facts['deployment.cas_disk_cache']['value'] == '/sastmp/cache → hostPath (/var/srv/sascache)'
    assert facts['deployment.cas_disk_cache']['status'] == 'observed'


def test_five_origins_cover_every_text_and_preserve_template_commands(package, tmp_path):
    data = extract(package(extra={'assets/kustomization.yaml': 'namespace: viya-test\nsecretGenerator:\n- name: confidential-config\n  literals:\n  - password=NEVER-EXPORT\n'}))
    output = tmp_path/'report.docx'
    generate(data, {'document.solution_name': 'Technician solution', 'cluster.tenancy': 'DEDICADO'}, output)
    entries = data['content_provenance']['entries']
    assert set(data['content_provenance']['categories']) == set(ORIGINS)
    assert {e['origin'] for e in entries} == set(ORIGINS)
    assert data['report_validation']['unclassified_text_fragments'] == 0
    assert all(e['reference'] for e in entries)
    assert all(e['origin'] == TECHNICIAN for e in entries if e['text'] in {'Technician solution', 'Dedicated'})
    command_locations = {e['location'] for e in entries if e['origin'] == TEMPLATE and 'kubectl' in e['text']}
    assert command_locations
    assert any(e['origin'] == SOURCE and e['text'] == 'viya-test' and e['location'] in command_locations for e in entries)
    assert all(e['origin'] not in {CREATED, VALIDATION} for e in entries if e['location'] in command_locations)
    removed = [e for e in entries if '[REDACTED — secret definitions omitted' in e['text']]
    assert removed and all(e['origin'] == SOURCE for e in removed)
    assert 'NEVER-EXPORT' not in json.dumps(data['content_provenance'])
    assert any(e['origin'] == CREATED and 'get ingress -o yaml' in e['text'] for e in entries)


@pytest.mark.parametrize('answer', ['https://inferred.test/grafana', 'https://explicit.test/grafana'])
def test_technician_evidence_supersedes_inferred_value(package, answer):
    data = extract(package())
    data['facts']['urls.grafana'] = {'value': 'https://inferred.test/grafana', 'source': 'AI assessment',
                                    'status': 'review', 'note': 'Inferred URL.', 'content_origin': CREATED}
    value = resolve(data, {'urls.grafana': answer})['urls.grafana']
    assert value['value'] == answer
    assert value['content_origin'] == TECHNICIAN
    assert not value.get('alternatives')
    assert value['note_parts'] == []


def test_inferred_excel_value_leaves_an_empty_request_for_the_actual_value(package):
    data = extract(package())
    data['facts']['urls.grafana'] = {'value': 'https://inferred.test/grafana', 'source': 'AI assessment',
                                    'status': 'review', 'note': 'Inferred URL.', 'content_origin': CREATED}
    wb = load_workbook(BytesIO(export_workbook({}, resolve(data, {}))))
    row = next(row for row in wb['Configuration'].iter_rows(min_row=2) if row[3].value == 'urls.grafana')
    assert row[1].value is None and len(row) == 5
    assert all('inferred.test' not in str(c.value or '') for sheet in wb for cells in sheet for c in cells)


@pytest.mark.parametrize('path,key', [('/grafana', 'urls.grafana'), ('/SASGraphBuilder', None)])
def test_resource_url_supersedes_inference_in_either_merge_order(path, key):
    from app.platforms.viya4.source_facts import merge_urls
    inferred = {'component': 'app-resource', 'url': 'https://inferred.test' + path, 'source': 'AI assessment',
                'status': 'review', 'note': 'Inferred URL.', 'content_origin': CREATED}
    supplied = {'component': 'app-resource', 'url': 'https://gel-viya.apps.example.com' + path,
                'source': 'routes.json', 'status': 'review', 'note': 'Admission not confirmed.'}
    for candidates in ([inferred, supplied], [supplied, inferred]):
        data = {}
        merge_urls(data, copy.deepcopy(candidates))
        record = data['facts'][key] if key else data['additional_urls'][0]
        assert record.get('value', record.get('url')) == supplied['url']
        assert record.get('content_origin', SOURCE) == SOURCE
        assert 'inferred.test' not in json.dumps([data['facts'], data['additional_urls']])
        assert any(c['url'] == inferred['url'] for c in data['url_candidates'])


@pytest.mark.parametrize('tamper', ['missing_origin', 'wrong_text', 'false_template'])
def test_final_provenance_validation_rejects_untraceable_content(package, tmp_path, tamper):
    data = extract(package())
    output = tmp_path/'report.docx'
    generate(data, {'document.solution_name': 'Technician solution'}, output)
    entries = data['content_provenance']['entries']
    entry = next(e for e in entries if e['text'] == 'Technician solution')
    if tamper == 'missing_origin':
        entries.remove(entry)
    elif tamper == 'wrong_text':
        entry['text'] = 'Invented replacement'
    else:
        original = next(e for e in entries if e['origin'] == TEMPLATE)
        entry.update(origin=TEMPLATE, reference=original['reference'])
    with pytest.raises(AssertionError):
        validate_report(output, data)


def test_cover_replaces_placeholders_with_questionnaire_identity_without_generic_notice(package, tmp_path):
    data = extract(package())
    data['facts']['customer.name'] = {'value': 'Licence holder text', 'source': 'licence.jwt', 'status': 'observed', 'note': ''}
    data['questionnaire_context_note'] = 'Questionnaire context differs from the collected environment.'
    output = tmp_path/'report.docx'
    generate(data, {'document.solution_name': 'VISUAL ANALYTICS', 'customer.name': 'CGD'}, output)
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    cover = root.find(W+'body')[0]
    for box in cover.findall('.//'+W+'txbxContent'):
        paras = box.findall(W+'p')
        assert text_of(paras[8]) == 'VISUAL ANALYTICS'
        assert text_of(paras[12]) == 'CGD'
        assert not text_of(paras[9]) and not text_of(paras[13])
    assert '[ Insert SAS Solution name ]' not in text_of(cover)
    assert '[INSERT CUSTOMER NAME OR LOGO]' not in text_of(cover)
    assert AI not in text_of(cover) and 'Needs validation' not in text_of(cover)
    assert not cover.findall('.//w:highlight[@w:val="yellow"]', NS)
    assert 'Licence holder text' not in text_of(root)
    assert 'Conflicting source values' not in text_of(root)
    assert len(data['report_validation']['cover_placeholders_replaced']) == 2


def test_cover_keeps_requested_fields_when_no_identity_is_supplied(package, tmp_path):
    data = extract(package())
    output = tmp_path/'report.docx'
    generate(data, {}, output)
    with ZipFile(output) as z:
        cover = etree.fromstring(z.read('word/document.xml')).find(W+'body')[0]
    assert '[ Insert SAS Solution name ]' in text_of(cover)
    assert '[INSERT CUSTOMER NAME OR LOGO]' in text_of(cover)
    assert not data['report_validation']['cover_placeholders_replaced']


def test_source_context_warning_does_not_mark_completed_distribution_or_dates(package, tmp_path):
    data = extract(package())
    data['questionnaire_context_note'] = 'The questionnaire and collection describe different customers.'
    answers = {'document.distribution': 'CGD | Paulo Morgado | Timestamp',
               'engagement.start_date': '2026-05-01', 'engagement.end_date': '2026-06-01',
               'software.products': 'NÃO SEI', 'deployment.namespace': 'other-environment'}
    resolved = resolve(data, answers)
    for key in ('document.distribution', 'engagement.start_date', 'engagement.end_date'):
        assert resolved[key]['status'] == 'provided'
        assert resolved[key]['context_note'] == data['questionnaire_context_note']
        assert resolved[key]['note_parts'] == [] and resolved[key]['note'] == ''
    assert resolved['software.products']['status'] == 'review'
    assert resolved['deployment.namespace']['status'] == 'review'
    assert resolved['deployment.namespace']['alternatives']
    output = tmp_path/'report.docx'
    generate(data, answers, output)
    with ZipFile(output) as z:
        body = list(etree.fromstring(z.read('word/document.xml')).find(W+'body'))
    for start, end in [('Document Distribution', 'Revision History'), ('Dates of Engagement', 'Key Personnel')]:
        i = next(i for i, e in enumerate(body) if text_of(e) == start)
        j = next(i for i, e in enumerate(body[i+1:], i+1) if text_of(e) == end)
        section = ''.join(text_of(e) for e in body[i:j])
        assert AI not in section and 'Needs validation' not in section
        assert not any(e.findall('.//w:highlight[@w:val="yellow"]', NS) for e in body[i:j])
    assert all(any(value in text_of(e) for e in body) for value in ('CGD', 'Paulo Morgado', 'Timestamp', '2026-05-01 - 2026-06-01'))
    wb = load_workbook(BytesIO(export_workbook(answers, resolved)))
    for row in wb['Installation'].iter_rows(min_row=2):
        if row[3].value in {'engagement.start_date', 'engagement.end_date'}:
            assert row[8].value is None


def test_complete_url_table_does_not_trigger_missing_url_commands_or_optional_warnings(package, tmp_path):
    from app.platforms.viya4.fields import URL_KEYS
    data = extract(package())
    for key in URL_KEYS:
        data['facts'][key] = {'value': 'https://first.test/' + key + '\nhttps://second.test/' + key,
                              'source': 'supplied-routes.json', 'status': 'review',
                              'note': 'Multiple URLs were found. Confirm the applicable URL; no candidate was silently discarded.'}
    output = tmp_path/'report.docx'
    generate(data, {}, output)
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    text = text_of(root)
    assert 'some application URLs were not found' not in text
    assert 'Suggested retrieval command:' not in text
    table = template_tables(root)[8]
    assert AI not in text_of(table)
    assert 'Source:' not in text
    for key in URL_KEYS:
        assert_source_text(table, 'https://first.test/' + key)
        assert_source_text(table, 'https://second.test/' + key)
    omitted = {n['key'] for n in data['report_review']['omitted_notes']}
    assert {'deployment.custom_configurations', *URL_KEYS} <= omitted
    assert text.count('No incidents were reported.') == 4
    assert '[INFORMATION NOT PROVIDED]' in text  # Required fields still need an answer.


def test_review_cleanup_keeps_conflicting_values_notes_and_scope_limitations(package, tmp_path):
    data = extract(package())
    data['facts']['customer.name'] = {'value': 'Licence holder A', 'source': 'licence.jwt', 'status': 'observed', 'note': ''}
    data['facts']['deployment.sas_work'] = {
        'value': '/declared/mount', 'source': 'podtemplates.json', 'status': 'review',
        'note': 'Collected programming volume; the effective session WORK path was not measured.'}
    output = tmp_path/'report.docx'
    generate(data, {'customer.name': 'Customer B', 'deployment.sas_work': '/technician/path',
                    'deployment.application_exposure': 'No',
                    'deployment.custom_configurations': {'note': 'Source: literal technician note'}}, output)
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    text = text_of(root)
    assert text.count('Conflicting source values; no value was selected.') == 1
    for value in ('Customer B',
                  '/declared/mount', '/technician/path', 'Source: literal technician note'):
        assert_source_text(root, value)
    assert 'effective session WORK path was not measured' in text
    assert 'response does not resolve this controlled-choice question' in text
    assert 'template backup example invokes sas-start-all' not in text
    assert 'HTML Deployment Report was not provided' in text
    assert 'Licence holder A' not in text


def test_source_review_uses_explicit_edited_questionnaire_and_preserves_it(package, tmp_path, monkeypatch, questionnaire):
    from app import cli as review
    folder = tmp_path/'input'
    folder.mkdir()
    (folder/'CS000-test.tgz').write_bytes(package().read_bytes())
    old = questionnaire({'engagement.start_date': '2025-01-01'})
    (folder/'original.xlsx').write_bytes(old)
    edited = tmp_path/'edited-questionnaire.xlsx'
    new = questionnaire({'document.distribution': 'CGD | Paulo Morgado | Timestamp',
                           'engagement.start_date': '2026-05-01', 'engagement.end_date': '2026-06-01'})
    edited.write_bytes(new)
    output = tmp_path/'new-report'
    monkeypatch.setattr('sys.argv', ['app.cli', 'review', str(folder), str(output),
                                    '--version', '9', '--complement', str(edited)])
    review.main()
    provenance = json.loads((output/'provenance.json').read_text())
    assert provenance['answers']['document.distribution']['value'] == 'CGD | Paulo Morgado | Timestamp'
    assert provenance['answers']['engagement.start_date']['value'] == '2026-05-01'
    assert provenance['questionnaire_source']['path'] == str(edited.resolve())
    assert edited.read_bytes() == new and (folder/'original.xlsx').read_bytes() == old
    assert (output/'supplied-edited-questionnaire.xlsx').read_bytes() == new
    with ZipFile(output.with_suffix('.zip')) as z:
        assert z.read('supplied-edited-questionnaire.xlsx') == new
    answers = import_workbook((output/'installation-questionnaire-v9.xlsx').read_bytes())
    assert not answers
    assert merge_answers(provenance['answers'], answers)['document.distribution']['value'] == 'CGD | Paulo Morgado | Timestamp'
