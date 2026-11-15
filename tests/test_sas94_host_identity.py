"""Regressions for the machine/alias mix-up in a final report delivery."""
from copy import deepcopy
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.sas94.host_identity import W, fingerprint, load_identities, main, review


@pytest.fixture
def delivery(tmp_path):
    machine, alias = 'machine.example.org', 'service.example.org'
    source = tmp_path / 'install.properties'
    source.write_text('os.localhost.fqdn.host.name=' + machine + '\n'
                      'os.localhost.host.name=machine\n')
    capture = tmp_path / 'hostname.txt'
    capture.write_text(alias + '\n')

    def record(value, path, line, prop=None):
        result = {'value': value, 'source': {'path': path.name, 'line': line, 'sha256': fingerprint(path)}}
        if prop:
            result['source']['property'] = prop
        return result

    data = {'schema': 'sas94-host-identity-v1', 'environments': [{
        'environment': 'Production', 'classification_reason': 'Installer pair identifies machine; capture records service alias.',
        'machine_short_name': record('machine', source, 2, 'os.localhost.host.name'),
        'machine_fqdn': record(machine, source, 1, 'os.localhost.fqdn.host.name'),
        'sas_aliases': [record(alias, capture, 1)],
    }]}
    manifest = tmp_path / 'identity.json'
    manifest.write_text(json.dumps(data))
    root = etree.Element(W + 'document', nsmap={'w': W[1:-1]})
    body = etree.SubElement(root, W + 'body')

    def paragraph(parent, text, style=None):
        p = etree.SubElement(parent, W + 'p')
        if style:
            etree.SubElement(etree.SubElement(p, W + 'pPr'), W + 'pStyle').set(W + 'val', style)
        etree.SubElement(etree.SubElement(p, W + 'r'), W + 't').text = text
        return p

    paragraph(body, 'General Summary (' + machine + ')', 'Heading3')
    paragraph(body, 'General Summary (' + machine + ') 14', 'TOC3')
    paragraph(body, 'Name: ' + machine)
    paragraph(body, 'The SAS Software installation occurred on the ' + machine + ' server.')
    paragraph(body, 'The configured SAS service alias is ' + alias + '.')
    table = etree.SubElement(body, W + 'tbl')
    for label, value in [('Machine Name', machine), ('Service URL', 'https://' + alias + ':8343/')]:
        row = etree.SubElement(table, W + 'tr')
        paragraph(etree.SubElement(row, W + 'tc'), label)
        paragraph(etree.SubElement(row, W + 'tc'), value)
    doc = tmp_path / 'report.docx'
    with ZipFile(doc, 'w') as z:
        z.writestr('word/document.xml', etree.tostring(root))
    svg = tmp_path / 'diagram.svg'
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><text>' + machine + '</text></svg>')
    return manifest, doc, svg


def change_doc(doc, transform):
    with ZipFile(doc) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    transform(root)
    with ZipFile(doc, 'w') as z:
        z.writestr('word/document.xml', etree.tostring(root))


def test_evidenced_fqdn_passes_while_technical_alias_is_preserved(delivery):
    manifest, doc, svg = delivery
    before = doc.read_bytes()
    result = review(manifest, 'Production', doc, svg)
    assert result['status'] == 'passed'
    assert result['identity']['fqdn'] == 'machine.example.org'
    assert set(result['checked']) == {'heading', 'toc', 'name', 'machine_name', 'narrative', 'diagram'}
    assert doc.read_bytes() == before


@pytest.mark.parametrize('bad_name', ['machine', 'service.example.org', 'machine.wrong.example'])
def test_short_name_alias_and_wrong_domain_fail(delivery, bad_name):
    manifest, doc, svg = delivery
    def edit(root):
        for text in root.iter(W + 't'):
            text.text = text.text.replace('machine.example.org', bad_name)
    change_doc(doc, edit)
    result = review(manifest, 'Production', doc, svg)
    assert result['status'] == 'failed'
    assert {'heading', 'toc', 'name', 'machine_name', 'narrative'} <= {e['kind'] for e in result['errors']}


@pytest.mark.parametrize('index,kind', [(0, 'heading'), (1, 'toc'), (2, 'name'), (3, 'narrative'), (6, 'machine_name')])
def test_each_label_is_checked_independently(delivery, index, kind):
    manifest, doc, svg = delivery
    def edit(root):
        text = list(root.iter(W + 't'))[index]
        text.text = text.text.replace('machine.example.org', 'machine')
    change_doc(doc, edit)
    assert kind in {e['kind'] for e in review(manifest, 'Production', doc, svg)['errors']}


def test_stale_or_unrecognised_diagram_fails(delivery):
    manifest, doc, svg = delivery
    for name in ['machine', 'unrelated.example.org']:
        svg.write_text('<svg><text>' + name + '</text></svg>')
        result = review(manifest, 'Production', doc, svg)
        assert result['status'] == 'failed'
        assert any(e['kind'] == 'diagram' for e in result['errors'])


@pytest.mark.parametrize('index,kind', [(0, 'heading'), (1, 'toc'), (3, 'narrative')])
def test_unknown_machine_in_one_label_cannot_hide_among_correct_labels(delivery, index, kind):
    manifest, doc, svg = delivery
    def edit(root):
        text = list(root.iter(W + 't'))[index]
        text.text = text.text.replace('machine.example.org', 'unlisted.other.org')
    change_doc(doc, edit)
    errors = review(manifest, 'Production', doc, svg)['errors']
    assert any(e['kind'] == kind and e['actual'] == 'unlisted.other.org' for e in errors)


def test_original_source_change_blocks_reuse(delivery):
    manifest, doc, svg = delivery
    source = manifest.parent / 'install.properties'
    source.write_text(source.read_text().replace('machine.example.org', 'machine.changed.org'))
    with pytest.raises(ValueError, match='source changed'):
        review(manifest, 'Production', doc, svg)


def test_alias_fqdn_property_cannot_be_promoted_to_machine_fqdn(delivery):
    manifest, _, _ = delivery
    data = json.loads(manifest.read_text())
    item = data['environments'][0]
    item['machine_fqdn'] = deepcopy(item['sas_aliases'][0])
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='does not match'):
        load_identities(manifest)


def test_conflicting_property_cannot_pass_using_only_selected_line(delivery):
    manifest, _, _ = delivery
    source = manifest.parent / 'install.properties'
    source.write_text(source.read_text() + 'os.localhost.fqdn.host.name=machine.other.org\n')
    data = json.loads(manifest.read_text())
    for key in ['machine_short_name', 'machine_fqdn']:
        data['environments'][0][key]['source']['sha256'] = fingerprint(source)
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='Conflicting identity'):
        load_identities(manifest)


def test_unknown_environment_and_missing_categories_cannot_pass(delivery):
    manifest, doc, svg = delivery
    with pytest.raises(ValueError, match='Environment absent'):
        review(manifest, 'Other', doc, svg)
    change_doc(doc, lambda root: root.find(W + 'body').clear())
    assert review(manifest, 'Production', doc, svg)['status'] == 'failed'


def test_cli_returns_failure_and_keeps_audit(delivery, tmp_path):
    manifest, doc, svg = delivery
    svg.write_text('<svg><text>machine</text></svg>')
    output = tmp_path / 'audit.json'
    args = [str(manifest), 'Production', str(doc), '--diagram-svg', str(svg), '--output', str(output)]
    assert main(args) == 1
    assert json.loads(output.read_text())['status'] == 'failed'
    with pytest.raises(FileExistsError):
        main(args)
