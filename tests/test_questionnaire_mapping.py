from app.platforms.viya4.product_table import template_tables
from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from openpyxl import load_workbook

from app.platforms.viya4.collector import extract, resolve
from app.platforms.viya4.fields import CHOICES
from app.provenance import TECHNICIAN
from app.platforms.viya4.report import AI, NS, W, generate, text_of
from app.platforms.viya4.questionnaire import export_workbook, import_workbook, merge_answers


def saved(wb):
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def test_requested_suggestions_accept_custom_answers_and_numeric_zones(package):
    expected = {
        'cluster.tenancy': ('Shared', 'Dedicated'),
        'cluster.infrastructure_as_code': ('Yes', 'No'),
        'cluster.infrastructure_as_code_owner': ('SAS', 'Customer', 'Partner'),
        'deployment.operator_used': ('SAS Deployment Operator', 'SAS Orchestration Deployment', 'Kubectl Commands'),
        'deployment.application_exposure': ('Private', 'Public', 'Both'),
        'identity.provider': ('LDAP', 'SCIM'),
        'identity.authentication_methods': ('LDAP', 'Kerberos', 'OIDC', 'SAML', 'PAM', 'SAS 9.4'),
        'security.ingress_tls_certificate': ('HTTPS - Internal Certificate', 'HTTPS - Customer Certificate', 'None'),
        'security.tls_mode': ('Front-Door TLS', 'Full-Stack TLS', 'No TLS'),
    }
    assert {k: CHOICES[k] for k in expected} == expected
    wb = load_workbook(BytesIO(export_workbook()))
    sheet = wb['Configuration']
    rows = {r[3].value: r for r in sheet.iter_rows(min_row=2)}
    for key, options in expected.items():
        cell = rows[key][1]
        dv = next(d for d in sheet.data_validations.dataValidation if cell.coordinate in d.cells)
        assert dv.formula1 == '"' + ','.join(options) + '"'
        assert not dv.showErrorMessage and not dv.showDropDown
        cell.value = 'Custom ' + key
    for key in ('deployment.namespace', 'deployment.kubernetes_deployment_account'):
        assert not any(rows[key][1].coordinate in dv.cells for dv in sheet.data_validations.dataValidation)
    zone = rows['cluster.availability_zone_scope'][1]
    dv = next(d for d in sheet.data_validations.dataValidation if zone.coordinate in d.cells)
    assert dv.type == 'whole' and dv.formula1 == '0'
    zone.value = 3
    answers = import_workbook(saved(wb))
    resolved = resolve(extract(package()), answers)
    for key in expected:
        assert answers[key]['value'] == 'Custom ' + key
        assert not any('controlled-choice' in n['text'] for n in resolved[key]['note_parts'])
    assert answers['cluster.availability_zone_scope']['value'] == '3'
    again = import_workbook(export_workbook(answers))
    assert not again
    assert merge_answers(answers, again) == answers


def test_known_fields_and_values_are_absent_from_excel_and_retained_in_history(package, tmp_path):
    data = extract(package())
    data['facts']['software.products'] = {'value': 'SAS Visual Analytics\nSAS Studio',
        'source': 'procsetinit.txt / products', 'status': 'observed', 'note': ''}
    answers = {'software.products': {'value': 'NÃO SEI', 'original_response': 'NÃO SEI'}, 'customer.name': 'CGD'}
    wb = load_workbook(BytesIO(export_workbook(answers, resolve(data, answers))))
    editable = {r[3].value for name in ('Installation', 'Configuration', 'Issues and support')
                for r in wb[name].iter_rows(min_row=2)}
    assert 'software.products' not in editable and 'deployment.namespace' not in editable
    assert 'customer.name' not in editable
    assert 'Collected data' not in wb.sheetnames
    assert all(sheet.max_column <= 5 for sheet in wb)
    for sheet in wb:
        for row in sheet:
            assert all(cell.value not in {'CGD', 'NÃO SEI', 'procsetinit.txt / products'} for cell in row)
    restored = merge_answers(answers, import_workbook(saved(wb)))
    assert restored['software.products']['original_response'] == 'NÃO SEI'
    assert 'deployment.namespace' not in restored
    output = tmp_path/'report.docx'
    generate(data, restored, output)
    with ZipFile(output) as z:
        text = text_of(etree.fromstring(z.read('word/document.xml')))
    assert 'SAS Visual Analytics' in text and 'SAS Studio' in text
    assert 'Technician response: NÃO SEI' not in text


def test_template_roles_seed_excel_and_named_excel_rows_exclusively_fill_word(package, tmp_path):
    existing = {'engagement.sas_personnel': {'value': 'PAULO | Deployment'}}
    wb = load_workbook(BytesIO(export_workbook(existing)))
    sheet = wb['Personnel']
    roles = {r[2].value: r for r in sheet.iter_rows(min_row=2) if r[1].value == 'SAS'}
    assert set(roles) == {'Project Manager', 'Technical Architect', 'Install Consultant'}
    roles['Project Manager'][0].value = 'Maria Excel'
    answers = merge_answers(existing, import_workbook(saved(wb)))
    assert answers['engagement.sas_personnel']['value'] == 'PAULO | Deployment\nMaria Excel | Project Manager'
    data = extract(package())
    data['facts']['engagement.sas_personnel'] = {'value': 'Do not use | Inferred role', 'source': 'notes.txt', 'status': 'observed'}
    output = tmp_path/'report.docx'
    generate(data, answers, output)
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    table = template_tables(root)[4]
    assert [[text_of(c) for c in r.findall(W+'tc')] for r in table.findall(W+'tr')[1:]] == [
        ['PAULO', 'Deployment'], ['Maria Excel', 'Project Manager']]
    assert AI not in text_of(table) and 'Technical Architect' not in text_of(table)
    assert data['report_validation']['passed']
    # An unfilled incremental workbook must not remove previously supplied people.
    for r in sheet.iter_rows(min_row=2):
        r[0].value = None
    assert merge_answers(answers, import_workbook(saved(wb))) == answers


def test_empty_incident_sections_use_user_supplied_note_without_ai_label(package, tmp_path):
    data = extract(package())
    path = tmp_path/'empty.docx'
    generate(data, {}, path)
    entries = [e for e in data['content_provenance']['entries'] if e['text'] == 'No incidents were reported.']
    assert len(entries) == 4 and all(e['origin'] == TECHNICIAN for e in entries)
    answers = {'engagement.issues_encountered': 'Incident recorded.',
               'engagement.resolved_issues': 'Incident resolved.',
               'engagement.outstanding_issues': {'note': 'Waiting for confirmation.'},
               'engagement.support_cases': '2026-09-17 | CS123 | Incident | Open'}
    generate(data, answers, tmp_path/'filled.docx')
    assert not any(e['text'] == 'No incidents were reported.' for e in data['content_provenance']['entries'])


def test_partial_questionnaire_cli_reuses_adjacent_provenance(package, tmp_path, monkeypatch, questionnaire):
    import json
    from app import cli as review
    folder = tmp_path/'input'
    folder.mkdir()
    (folder/'CS000-test.tgz').write_bytes(package().read_bytes())
    (folder/'original.xlsx').write_bytes(questionnaire({'customer.name': 'Prior Customer',
        'engagement.sas_personnel': 'Paulo | Deployment', 'engagement.start_date': '2026-05-01'}))
    first = tmp_path/'v1'
    monkeypatch.setattr('sys.argv', ['app.cli', 'review', str(folder), str(first), '--version', '1'])
    review.main()
    partial = first/'installation-questionnaire-v1.xlsx'
    wb = load_workbook(partial)
    row = next(r for r in wb['Configuration'].iter_rows(min_row=2) if r[3].value == 'deployment.custom_configurations')
    row[1].value = 'New technician detail'
    wb.save(partial)
    second = tmp_path/'v2'
    monkeypatch.setattr('sys.argv', ['app.cli', 'review', str(folder), str(second), '--version', '2', '--complement', str(partial)])
    review.main()
    result = json.loads((second/'provenance.json').read_text())
    assert result['answers']['customer.name']['value'] == 'Prior Customer'
    assert result['answers']['engagement.sas_personnel']['value'] == 'Paulo | Deployment'
    assert result['answers']['engagement.start_date']['value'] == '2026-05-01'
    assert result['answers']['deployment.custom_configurations']['value'] == 'New technician detail'
    assert result['base_provenance']['path'] == str(first/'provenance.json')
    wb2 = load_workbook(second/'installation-questionnaire-v2.xlsx')
    assert 'Collected data' not in wb2.sheetnames and 'Content provenance' not in wb2.sheetnames
    assert not import_workbook((second/'installation-questionnaire-v2.xlsx').read_bytes())


def test_url_rows_use_readable_names_and_keep_unique_endpoints(package, tmp_path):
    data = extract(package())
    primary = {'component': 'sas-code-debugger-app', 'url': 'https://main.test/SASCodeDebugger',
               'source': 'routes.json', 'note': '', 'status': 'observed'}
    wildcard = {**primary, 'component': 'sas-code-debugger-app-multitenant',
                'url': 'https://wildcard.test/SASCodeDebugger'}
    data['additional_urls'] = [primary, {**primary, 'source': 'second-collection.json'}, wildcard]
    path = tmp_path/'urls.docx'
    generate(data, {}, path)
    with ZipFile(path) as z:
        table = template_tables(etree.fromstring(z.read('word/document.xml')))[8]
    rows = [r for r in table.findall(W+'tr') if text_of(r.find(W+'tc')) == 'SAS Code Debugger']
    assert len(rows) == 1
    text = text_of(rows[0])
    assert text.count(primary['url']) == 1 and wildcard['url'] not in text
    assert any(c['url'] == wildcard['url'] for c in data['report_url_exclusions'])
    assert 'sas-code-debugger-app' not in text and AI not in text
    assert len(data['report_url_groups'][0]['candidates']) == 3
    assert data['additional_urls'][1]['source'] == 'second-collection.json'
