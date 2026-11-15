import hashlib
from zipfile import ZipFile

from lxml import etree

from app.platforms.viya4.collector import extract
from app.config import TEMPLATE_PATH
from app.platforms.viya4.product_table import template_tables
from app.platforms.viya4.report import W, generate, text_of


def test_v2_white_headers_corrected_commands_and_new_sample_output(package, tmp_path):
    assert TEMPLATE_PATH.name == 'SAS_Viya_Platform_Installation_Report_Template_v2.docx'
    data = extract(package())
    path = tmp_path/'v2.docx'
    generate(data, {}, path)
    with ZipFile(TEMPLATE_PATH) as original, ZipFile(path) as generated:
        before = etree.fromstring(original.read('word/document.xml'))
        after = etree.fromstring(generated.read('word/document.xml'))
    assert data['template']['sha256'] == hashlib.sha256(TEMPLATE_PATH.read_bytes()).hexdigest()
    for index in (1, 2, 5):
        header = template_tables(after)[index].find(W+'tr')
        assert etree.tostring(header) == etree.tostring(template_tables(before)[index].find(W+'tr'))
        assert all(c.get(W+'val') == 'FFFFFF' for c in header.iter(W+'color'))
        assert list(header.iter(W+'color'))
    text = text_of(after)
    assert '$ kubectl -n viya-test get pods -l app=<app-name>' in text
    assert '$ kubectl create job -n viya-test --from=cronjob/sas-scheduled-backup-all-sources <backup-job-name>' in text
    assert 'template backup example invokes sas-start-all' not in text
    assert ' all -n ' not in text
    assert 'Service Account:  sas-logon-app' in text
    assert 'Controlled By:  ReplicaSet/sas-logon-app-585578b8c8' in text
    assert data['report_validation']['passed']


def test_latest_v2_extra_commands_are_preserved_and_tail_is_populated(package, tmp_path):
    with ZipFile(TEMPLATE_PATH) as archive:
        template = etree.fromstring(archive.read('word/document.xml'))
    assert len(template.find(W+'body')) == 281
    data = extract(package())
    path = tmp_path/'latest-v2.docx'
    generate(data, {}, path)
    with ZipFile(path) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    text = text_of(root)
    assert 'sas-stop-all-`date +%s`' in text
    assert 'sas-start-all-`date +%s`' in text
    assert '$kustomize build -o site.yaml' in text
    assert '--prune-allowlist=autoscaling/v2/HorizontalPodAutoscaler' in text
    assert 'HTML Deployment Report was not provided' in text
    assert data['report_validation']['passed']
