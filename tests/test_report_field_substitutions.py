from app.platforms.viya4.product_table import template_tables
from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from openpyxl import load_workbook
import pytest

from app.platforms.viya4.collector import extract, resolve
from app.provenance import SOURCE, TEMPLATE
from app.platforms.viya4.report import NS, W, AI, generate, text_of
from app.platforms.viya4.source_facts import resource_urls, merge_urls
from app.platforms.viya4.questionnaire import export_workbook


@pytest.mark.parametrize('available', [True, False])
def test_service_summary_values_replace_their_placeholders(package, tmp_path, available):
    data = extract(package())
    if available:
        data['facts']['software.products'] = {'value': 'SAS Visual Analytics\nSAS Studio',
            'source': 'procsetinit.txt', 'status': 'observed', 'note': ''}
    else:
        del data['facts']['software.order_number']
    output = tmp_path/'summary.docx'
    generate(data, {'customer.name': 'Customer Excel'}, output)
    with ZipFile(output) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    paragraphs = [text_of(p) for p in root.findall('.//w:p', NS)]
    summary = next(p for p in paragraphs if p.startswith('Customer Excel has licensed'))
    version = data['facts']['software.version']['value']
    assert version in summary and version not in paragraphs
    assert '[CADENCE AND VERSION]' not in summary
    if available:
        assert 'order ORDER1' in summary and 'ORDER1' not in paragraphs
        assert '[SAS ORDER NUMBER]' not in summary
        label = 'LIST OF PRODUCTS INCLUDED IN THE SAS SOFTWARE ORDER'
        assert label in paragraphs and '[' + label + ']' not in paragraphs
        assert any(e['text'] == label and e['origin'] == TEMPLATE for e in data['content_provenance']['entries'])
        assert any(e['text'] == 'ORDER1' and e['origin'] == SOURCE for e in data['content_provenance']['entries'])
    else:
        assert '[SAS ORDER NUMBER]' in summary
        assert '[LIST OF PRODUCTS INCLUDED IN THE SAS SOFTWARE ORDER]' in paragraphs


def test_collected_deploypath_wins_and_is_never_requested_in_excel(package, tmp_path):
    data = extract(package(extra={'.get-k8s-info/get-k8s-info.log': 'DEPLOYPATH: /home/cloud-user/project/gelocp\n'}))
    answers = {'deployment.directory': '/OLD/ANSWER'}
    result = resolve(data, answers)['deployment.directory']
    assert result['value'] == '/home/cloud-user/project/gelocp'
    assert result['status'] == 'observed' and not result['note_parts']
    assert result['questionnaire_reference']['value'] == '/OLD/ANSWER'
    output = tmp_path/'directory.docx'
    generate(data, answers, output)
    with ZipFile(output) as z:
        table = template_tables(etree.fromstring(z.read('word/document.xml')))[11]
    path = table.findall('w:tr/w:tc', NS)[-1]
    assert text_of(path) == '/home/cloud-user/project/gelocp'
    assert '/path/to/viya/directory' not in text_of(table) and '/OLD/ANSWER' not in text_of(table)
    assert AI not in text_of(path)
    for workbook in (export_workbook(), export_workbook(answers, resolve(data, answers))):
        wb = load_workbook(BytesIO(workbook))
        assert all(c.value != 'deployment.directory' for sheet in wb for row in sheet for c in row)


def test_wildcard_and_rejected_routes_are_audit_only_without_inventing_urls(package, tmp_path):
    def route(name, host, admitted, policy='None'):
        return {'kind': 'Route', 'metadata': {'name': name},
                'spec': {'host': host, 'path': '/SASCodeDebugger', 'tls': {'termination': 'reencrypt'}, 'wildcardPolicy': policy},
                'status': {'ingress': [{'conditions': [{'type': 'Admitted', 'status': admitted,
                    **({'message': 'wildcard routes are not allowed'} if policy == 'Subdomain' else {})}]}]}}
    candidates = resource_urls([
        route('sas-code-debugger-app', 'normal.example.test', 'True'),
        route('sas-code-debugger-app-multitenant', 'wildcard.example.test', 'False', 'Subdomain'),
        route('sas-code-debugger-app', 'rejected.example.test', 'False')], 'routes.json')
    data = extract(package())
    merge_urls(data, candidates)
    assert [u['url'] for u in data['additional_urls']] == ['https://normal.example.test/SASCodeDebugger']
    rejected = [c for c in data['url_candidates'] if c.get('exclusion_reason') and '/SASCodeDebugger' in c['url']]
    assert len(rejected) == 2
    assert rejected[0]['admission_conditions'][0]['message'] == 'wildcard routes are not allowed'
    output = tmp_path/'routes.docx'
    generate(data, {}, output)
    with ZipFile(output) as z:
        text = text_of(template_tables(etree.fromstring(z.read('word/document.xml')))[8])
    assert 'SAS Code Debugger' in text and 'https://normal.example.test/SASCodeDebugger' in text
    assert 'wildcard.example.test' not in text and 'rejected.example.test' not in text
    only_wildcard = {}
    merge_urls(only_wildcard, candidates[1:2])
    assert not only_wildcard['facts'] and not only_wildcard['additional_urls']
