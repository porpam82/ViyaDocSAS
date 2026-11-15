from zipfile import ZipFile

from lxml import etree

from app.platforms.viya4.collector import extract
from app.provenance import TEMPLATE
from app.platforms.viya4.report import AI, W, generate, text_of, COMMAND_EXAMPLE_PARAMETERS


def command_examples(path):
    with ZipFile(path) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    examples = [p for p in root.find(W+'body')
                if 'kubectl' in text_of(p) and COMMAND_EXAMPLE_PARAMETERS.search(text_of(p))]
    return root, examples


def test_pod_and_application_parameters_remain_unmarked_template_examples(package, tmp_path):
    data = extract(package())
    path = tmp_path/'examples.docx'
    generate(data, {}, path)
    root, examples = command_examples(path)
    assert len(examples) == 8
    assert {token for p in examples for token in COMMAND_EXAMPLE_PARAMETERS.findall(text_of(p))} == {
        '<pod-name>', '<name-of-pod>', '<app-name>', '<backup-job-name>'}
    for command in examples:
        assert 'viya-test' in text_of(command)
        assert not command.findall('.//'+W+'highlight')
        assert AI not in text_of(command.getnext())
        assert 'Needs validation' not in text_of(command.getnext())
    parameter_entries = [e for e in data['content_provenance']['entries']
                         if COMMAND_EXAMPLE_PARAMETERS.search(e['text'])]
    assert parameter_entries and all(e['origin'] == TEMPLATE for e in parameter_entries)
    omitted = data['report_review']['omitted_notes']
    assert len([e for e in omitted if e['key'] == 'command.parameters']) == 8
    assert len([e for e in omitted if e['key'] == 'command.syntax']) == 3
    # Unresolved installation values still appear. The latest v2 corrected the
    # licence command's typographic dash; only the audit-only examples retain it.
    assert 'the template backup example invokes sas-start-all.' not in text_of(root)
    assert '--from=cronjob/sas-scheduled-backup-all-sources <backup-job-name>' in text_of(root)
    assert 'unresolved example values remain in this command' not in text_of(root)
    assert 'HTML Deployment Report was not provided' in text_of(root)
    assert 'the template command contains typographic dashes' not in text_of(root)
    assert data['report_validation']['passed']


def test_missing_installation_namespace_still_requires_validation(package, tmp_path):
    data = extract(package())
    data['facts'].pop('deployment.namespace', None)
    path = tmp_path/'missing-namespace.docx'
    generate(data, {}, path)
    _, examples = command_examples(path)
    for command in examples:
        assert 'name-of-namespace' in text_of(command)
        assert COMMAND_EXAMPLE_PARAMETERS.search(text_of(command))
        assert 'unresolved example values remain' in text_of(command.getnext())
        assert AI in text_of(command.getnext())
    assert not any(e['key'] == 'command.syntax' for e in data['report_review']['omitted_notes'])


def operator_section(root):
    body = list(root.find(W+'body'))
    start = next(i for i, p in enumerate(body) if text_of(p).strip() == 'Update Using the Deployment Operator')
    end = next(i for i, p in enumerate(body) if text_of(p).strip() == 'Important Files')
    return body[start:end]


def test_operator_filename_is_unmarked_and_documentation_note_is_retained(package, tmp_path):
    data = extract(package())
    output = tmp_path/'operator-example.docx'
    generate(data, {}, output)
    root, _ = command_examples(output)
    section = operator_section(root)
    assert not any(AI in text_of(p) for p in section)
    assert any('kubectl -n viya-test apply -f viya1-sasdeployment.yaml' in text_of(p) for p in section)
    assert 'For more information and detailed instructions, consult the SAS documentation for LTS 2025.09.' in text_of(root)
    assert len([n for n in data['report_review']['omitted_notes'] if n['key'] == 'command.operator_license_example']) == 1
    entries = [e for e in data['content_provenance']['entries'] if 'viya1-sasdeployment.yaml' in e['text']]
    assert entries and all(e['origin'] == TEMPLATE for e in entries)


def test_operator_missing_namespace_is_not_treated_as_an_example_filename(package, tmp_path):
    data = extract(package())
    data['facts'].pop('deployment.namespace', None)
    output = tmp_path/'operator-missing-namespace.docx'
    generate(data, {}, output)
    root, _ = command_examples(output)
    command = next(p for p in operator_section(root) if 'kubectl -n name-of-namespace apply' in text_of(p))
    assert 'viya1-sasdeployment.yaml' in text_of(command)
    assert AI in text_of(command.getnext())
    assert 'unresolved example values remain' in text_of(command.getnext())
