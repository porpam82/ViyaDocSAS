from .support import authenticate
import json
from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
from lxml import etree

from app import db
from app.platforms.viya4.collector import extract
from app.platforms.viya4.deployment import compile_deployment
from app.main import app
from app.platforms.viya4.report import NS, generate, text_of
from app.platforms.viya4.questionnaire import export_workbook
from .support import ark_files, csrf, package_bytes, wait_ready




def write_ark(tmp_path, **kwargs):
    html, data = ark_files(**kwargs)
    h, j = tmp_path/'deployment.html', tmp_path/'data.json'
    h.write_bytes(html)
    j.write_bytes(data)
    return h, j


def test_ark_summarises_allowlisted_fields_and_preserves_source_layout(package, tmp_path):
    h, j = write_ark(tmp_path)
    extracted = extract(package())
    result = compile_deployment(extracted, h, j)
    assert result['kind'] == 'viya4-ark'
    assert result['warnings'] == []
    assert 'Kubernetes server: v1.31.1' in result['text']
    assert 'CPU capacity: 8' in result['text']
    assert 'memory capacity (Kubernetes units): 32Gi' in result['text']
    assert 'SAS component inventory (1)' in result['text']
    assert 'DO-NOT-COPY' not in json.dumps(result)
    output = tmp_path/'report.docx'
    extracted['deployment'] = result
    generate(extracted, {}, output, deployment_report=result['text'], deployment_warnings=result['warnings'])
    with ZipFile(output) as report:
        root = etree.fromstring(report.read('word/document.xml'))
        assert '[DEPLOYMENT REPORT NOT PROVIDED]' not in text_of(root)
        assert 'DO-NOT-COPY' not in text_of(root)
        paragraphs = root.findall('w:body/w:p', NS)
        attachment = next(p for p in paragraphs if text_of(p).startswith('Evidence reference:'))
        assert str(h.resolve()) not in text_of(root)
        assert not attachment.findall('.//w:highlight', NS)
        assert 'could not be embedded' not in text_of(root)
        assert extracted['embedded_attachments'] == []
        assert not any('/embeddings/' in name for name in report.namelist())
        assert b'DO-NOT-COPY' not in b''.join(report.read(name) for name in report.namelist())
        assert extracted['report_validation']['artifacts'][0]['summary_verified']
        assert not extracted['report_validation']['artifacts'][0]['embedded']



def test_html_only_and_invalid_optional_data_still_produce_safe_summary(package, tmp_path):
    h, j = write_ark(tmp_path)
    extracted = extract(package())
    result = compile_deployment(extracted, h)
    assert result['warnings'] == []
    assert result['summary']['server'] == '1.31'
    assert result['summary']['sas_components'] == ['sas-studio']
    j.write_text('{invalid')
    result = compile_deployment(extracted, h, j)
    assert result['text'] and len(result['warnings']) == 1
    assert 'Could not read data.json' in result['warnings'][0]
    assert 'DO-NOT-COPY' not in result['text']


def test_namespace_version_and_node_conflicts_are_yellow(package, tmp_path):
    h, j = write_ark(tmp_path, namespace='different-installation', version='v1.32.0')
    extracted = extract(package())
    result = compile_deployment(extracted, h, j)
    assert any('namespace differs' in warning for warning in result['warnings'])
    assert any('Kubernetes differs' in warning for warning in result['warnings'])
    output = tmp_path/'conflict.docx'
    extracted['deployment'] = result
    generate(extracted, {}, output, deployment_report=result['text'], deployment_warnings=result['warnings'])
    with ZipFile(output) as report:
        root = etree.fromstring(report.read('word/document.xml'))
        paragraphs = root.findall('w:body/w:p', NS)
        warning = next(p for p in paragraphs if 'Needs validation: TGZ / viya4-ark: namespace' in text_of(p))
        assert warning.findall('.//w:highlight[@w:val="yellow"]', NS)
        # The installation's observed namespace is never overwritten by ARK.
        assert extracted['facts']['deployment.namespace']['value'] == 'viya-test'


def test_data_only_flags_unhealthy_or_unavailable_nodes(package, tmp_path):
    _, j = write_ark(tmp_path)
    data = json.loads(j.read_bytes())
    data['kubernetes']['nodes']['items']['worker-1']['resourceDefinition']['status']['conditions'][0]['status'] = 'False'
    data['_unavailableResources'] = ['pods']
    j.write_text(json.dumps(data))
    result = compile_deployment(extract(package()), data=j)
    assert result['text']
    assert any('Ready=False' in warning for warning in result['warnings'])
    assert any('1 resource types' in warning for warning in result['warnings'])


def test_four_file_upload_keeps_ark_originals_and_replaces_warnings(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        html, data = ark_files(namespace='wrong-installation')
        response = client.post('/installations', data={'csrf': token}, files=[
            ('archive', ('cluster.tgz', package_bytes())),
            ('excel', ('complement.xlsx', export_workbook())),
            ('deployment', ('deployment.html', html, 'text/html')),
            ('deployment', ('data.json', data, 'application/json')),
        ])
        assert response.status_code == 200
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        initial = client.get(f'/installations/{ident}/reports/1').content
        assert db.get(ident)['extracted']['deployment']['warnings']
        for kind, original in [('deployment', html), ('deployment_data', data)]:
            response = client.get(f'/installations/{ident}/attachments/{kind}')
            assert response.content == original
            assert response.headers['content-disposition'].startswith('attachment;')
        html, data = ark_files()
        response = client.post(f'/installations/{ident}/generate', data={'csrf': token, 'revision': db.get(ident)['revision']}, files=[
            ('deployment', ('deployment.html', html)), ('deployment', ('data.json', data)),
        ])
        assert response.status_code == 200
        wait_ready(client, ident)
        assert db.get(ident)['extracted']['deployment']['warnings'] == []
        assert client.get(f'/installations/{ident}/reports/1').content == initial
        with ZipFile(BytesIO(client.get(f'/installations/{ident}/reports/2').content)) as report:
            text = text_of(etree.fromstring(report.read('word/document.xml')))
            assert 'deployment.html' in text and 'wrong-installation' not in text
        assert len(list((isolated_data/ident/'input').glob('deployment*'))) == 4


def test_duplicate_deployment_files_are_not_silently_replaced(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        html, _ = ark_files()
        response = client.post('/installations', data={'csrf': token}, files=[
            ('archive', ('cluster.tgz', package_bytes())),
            ('deployment', ('one.html', html)), ('deployment', ('two.html', html)),
        ])
        assert response.status_code == 400
        assert 'apenas um relatório' in response.text
