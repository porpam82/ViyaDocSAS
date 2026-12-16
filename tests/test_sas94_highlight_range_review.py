"""Source-bound highlighting and retained review policy in actual DOCX output."""
from copy import deepcopy
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of, replace_range, highlight_phrases, highlight_range
from app.platforms.sas94.cover import CoverData
from app.platforms.sas94.document_validation import (
    DocumentValidationError, _check_fields, _yellow_mask, validate_document,
)
from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.report import NS, W, generate_report
from app.platforms.sas94.shell_collection import ROW_KEYS
from tests.test_sas94_cover import model
from tests.test_sas94_shell_files import parse


def roots(path):
    with ZipFile(path) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    return etree.fromstring(parts['word/document.xml']), parts


def write_mutation(path, tree, parts):
    parts = dict(parts, **{'word/document.xml': etree.tostring(tree, encoding='UTF-8', xml_declaration=True, standalone=True)})
    with ZipFile(path, 'x', ZIP_DEFLATED) as archive:
        for name, value in parts.items():
            archive.writestr(name, value)
    return path


def validate(path, result, bundle):
    return validate_document(path, fields=result['coverage']['fields'], source_bundle=bundle,
        expected_hosts=result['validation']['server_instances'], architecture_mapping=result['architecture_mapping'])


@pytest.mark.parametrize('options', ['-Xmx384m', '-Xms192m'])
def test_generated_jvm_review_cell_stays_yellow_when_another_heap_value_is_missing(tmp_path, options):
    facts, _ = parse('CATALINA_BASE=/example/Web/WebAppServer/Application\nJVM_OPTS="'+options+'"\n',
        'shell_env', host='node-a', source='/example/Web/WebAppServer/Application/bin/setenv.sh')
    facts = [{**fact, 'key': ROW_KEYS.get(fact['key'], fact['key'])} for fact in facts]
    facts.append({'key': 'system.hostname', 'value': 'node-a', 'host': 'node-a', 'status': 'confirmed',
        'source': {'file': '/etc/hostname', 'sha256': 'd'*64, 'locator': 'hostname', 'line': 1}})
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
        'hostname': 'node-a', 'facts': facts}, {'path': 'synthetic.tar', 'sha256': 'e'*64})
    path = tmp_path / 'review.docx'
    result = generate_report(bundle, path)
    tree, parts = roots(path)
    record, = [record for record in result['coverage']['fields']
        if record['field'].endswith('.custom_configuration.item.change_text')]
    paragraph, = tree.xpath(record['paragraph_xpath'], namespaces=NS)
    missing_option = 'xms' if options.startswith('-Xmx') else 'xmx'
    assert missing_option + ' not established by this collection' in text_of(paragraph)
    assert options[1:].lower() in text_of(paragraph).replace(' ', '').lower()
    marked, black = _yellow_mask(paragraph)
    assert all(marked) and all(black)
    assert record['highlight'] and record['expected_highlight']
    assert result['validation']['document_validation']['status'] == 'passed'

    # Removing only the known sizing highlight reproduces the real defect.
    for run in paragraph.findall('w:r', NS):
        if options[1:].lower() in text_of(run).replace(' ', '').lower():
            for marker in run.findall('w:rPr/w:highlight', NS):
                marker.getparent().remove(marker)
    mutated = write_mutation(tmp_path / 'missing-review.docx', tree, parts)
    with pytest.raises(DocumentValidationError) as failure:
        validate(mutated, result, bundle)
    assert 'EVIDENCE_HIGHLIGHT_MISMATCH' in failure.value.codes


@pytest.mark.parametrize('values', [('ABC', 'ABC'), ('ABC', 'ABCD'), ('A\nBC', 'A\nBC')])
def test_generated_fields_bind_equal_or_overlapping_text_to_their_own_occurrence(tmp_path, monkeypatch, values):
    bundle, _ = model(tmp_path / 'inputs', ['Synthetic Licensed Product'])
    original = CoverData.resolve

    def resolve(self, field, index):
        if field in {'deployment.topology', 'deployment.operating_systems'}:
            record = self.resolver.pick('identity.client')
            slot = int(field == 'deployment.operating_systems')
            return dict(record, value=values[slot], highlight=bool(slot))
        return original(self, field, index)

    monkeypatch.setattr(CoverData, 'resolve', resolve)
    path = tmp_path / 'occurrences.docx'
    result = generate_report(bundle, path)
    tree, parts = roots(path)
    records = {record['field']: record for record in result['coverage']['fields']
        if record['field'] in {'deployment.topology', 'deployment.operating_systems'}
        and record.get('rendered_character_ranges')}
    first, second = (value.replace('\n', '') for value in values)
    assert records['deployment.topology']['rendered_character_ranges'] == [[0, len(first)]]
    assert records['deployment.operating_systems']['rendered_character_ranges'] == [[len(first)+3, len(first)+3+len(second)]]
    paragraph, = tree.xpath(records['deployment.topology']['paragraph_xpath'], namespaces=NS)
    marked, black = _yellow_mask(paragraph)
    assert marked == [False]*(len(first)+3) + [True]*len(second)
    assert all(black[index] for index, value in enumerate(marked) if value)

    changed_tree = deepcopy(tree)
    changed_paragraph, = changed_tree.xpath(records['deployment.topology']['paragraph_xpath'], namespaces=NS)
    replace_range(changed_paragraph, len(first)+3, len(first)+3+len(second), 'XYZ')
    changed = write_mutation(tmp_path / 'changed-occurrence.docx', changed_tree, parts)
    with pytest.raises(DocumentValidationError) as failure:
        validate(changed, result, bundle)
    assert 'FIELD_RANGE_INVALID' in failure.value.codes

    for corruption in ('missing', 'conflicting', 'missing_coordinate'):
        bad_result = deepcopy(result)
        field = next(record for record in bad_result['coverage']['fields']
            if record.get('rendered_character_ranges') and record['field'] == 'deployment.operating_systems')
        if corruption == 'missing':
            field.pop('rendered_character_ranges')
            field.pop('matching_character_offsets')
        elif corruption == 'missing_coordinate':
            field.pop('paragraph_xpath')
        else:
            field['matching_character_offsets'] = [0]
        with pytest.raises(DocumentValidationError) as failure:
            validate(path, bad_result, bundle)
        assert {'missing': 'FIELD_RANGE_UNAVAILABLE', 'conflicting': 'FIELD_RANGE_INVALID',
                'missing_coordinate': 'FIELD_COORDINATE_MISSING'}[corruption] in failure.value.codes

    # The same letters in the known field cannot inherit the review status.
    highlight_range(paragraph, 0, len(first))
    mutated = write_mutation(tmp_path / 'leaked-review.docx', tree, parts)
    with pytest.raises(DocumentValidationError) as failure:
        validate(mutated, result, bundle)
    assert 'EVIDENCE_HIGHLIGHT_MISMATCH' in failure.value.codes


def paragraph_fixture():
    root = etree.Element('{'+W+'}document', nsmap={'w': W})
    body = etree.SubElement(root, '{'+W+'}body')
    paragraph = etree.SubElement(body, '{'+W+'}p')
    for text in ('ABC; pending: ', 'ABC'):
        run = etree.SubElement(paragraph, '{'+W+'}r')
        etree.SubElement(run, '{'+W+'}t').text = text
    highlight_range(paragraph, 14, 17)
    path = root.getroottree().getpath(paragraph)
    fields = [{'rendered': 'ABC', 'field': 'known', 'paragraph_xpath': path,
               'highlight': False, 'matching_character_offsets': [0]},
              {'rendered': 'ABC', 'field': 'pending', 'paragraph_xpath': path,
               'highlight': True, 'matching_character_offsets': [14]}]
    return root, paragraph, fields


@pytest.mark.parametrize('mutation', ['none', 'known_marked', 'pending_unmarked', 'stale_offset', 'overlap',
                                     'changed_occurrence', 'xpath_scalar', 'xpath_text'])
def test_occurrence_gate_checks_exact_ranges_and_rejects_corrupt_bindings(mutation):
    root, paragraph, fields = paragraph_fixture()
    if mutation == 'known_marked':
        highlight_range(paragraph, 0, 3)
    elif mutation == 'pending_unmarked':
        for element in paragraph.findall('.//w:highlight', NS):
            element.getparent().remove(element)
    elif mutation == 'stale_offset':
        fields[1]['matching_character_offsets'] = [15]
    elif mutation == 'overlap':
        fields[0]['matching_character_offsets'] = [14]
    elif mutation == 'changed_occurrence':
        paragraph[-1].find('w:t', NS).text = 'XYZ'
    elif mutation == 'xpath_scalar':
        fields[1]['paragraph_xpath'] = 'string(/w:document/w:body/w:p)'
    elif mutation == 'xpath_text':
        fields[1]['paragraph_xpath'] = '/w:document/w:body/w:p/w:r/w:t/text()'
    findings = []
    _check_fields({'word/document.xml': root}, fields,
        lambda code, **coordinates: findings.append(code), {'mapped_fields': 0, 'highlighted_characters': 0})
    if mutation == 'none':
        assert not findings
    elif mutation in {'stale_offset', 'changed_occurrence'}:
        assert 'FIELD_RANGE_INVALID' in findings
    elif mutation == 'overlap':
        assert 'FIELD_RANGE_CONFLICT' in findings
    elif mutation.startswith('xpath_'):
        assert 'FIELD_COORDINATE_MISSING' in findings
    else:
        assert 'EVIDENCE_HIGHLIGHT_MISMATCH' in findings


def test_missing_marker_pass_preserves_deliberate_review_without_changing_initial_template_rule():
    root, paragraph, _ = paragraph_fixture()
    paragraph[0].find('w:t', NS).text = 'Known sizing: To be confirmed; '
    highlight_range(paragraph, 0, len(text_of(paragraph)))
    initial = deepcopy(root)
    highlight_phrases(root, 'To be confirmed', preserve_existing=True)
    assert all(_yellow_mask(paragraph)[0])
    highlight_phrases(initial, 'To be confirmed')
    initial_paragraph = initial.find('w:body/w:p', NS)
    text = text_of(initial_paragraph)
    marked, _ = _yellow_mask(initial_paragraph)
    start = text.index('To be confirmed')
    assert marked[:start] == [False]*start
    assert all(marked[start:start+len('To be confirmed')])


@pytest.mark.parametrize('control', ['page', 'column', 'clear', 'tab', 'lastRenderedPageBreak'])
def test_bound_highlight_preserves_word_controls_and_break_attributes(control):
    root, paragraph, _ = paragraph_fixture()
    run = paragraph[0]
    tag = control if control in {'tab', 'lastRenderedPageBreak'} else 'br'
    marker = etree.SubElement(run, '{'+W+'}'+tag)
    if tag == 'br':
        marker.set('{'+W+'}' + ('clear' if control == 'clear' else 'type'), 'all' if control == 'clear' else control)
    before = etree.tostring(marker)
    original_text = text_of(paragraph)
    highlight_range(paragraph, 0, 3)
    assert text_of(paragraph) == original_text
    actual, = paragraph.findall('.//w:'+tag, NS)
    assert etree.tostring(actual) == before
    paragraph.findall('.//w:t', NS)[0].text = 'To be confirmed'
    highlight_phrases(paragraph, 'To be confirmed', preserve_existing=True)
    actual, = paragraph.findall('.//w:'+tag, NS)
    assert etree.tostring(actual) == before


def test_specialized_installation_fields_bind_hostname_occurrence_separately_from_depot_path(tmp_path):
    from tests.test_sas94_installation_distribution import sample
    bundle = sample()
    path = tmp_path / 'distribution.docx'
    result = generate_report(bundle, path, manual_answers={
        'servers[node-a].installation.media_location': '/srv/node-a.example.org/depot'})
    record, = [record for record in result['coverage']['fields']
        if record['field'] == 'servers[node-a].installation.media_host']
    tree, _ = roots(path)
    paragraph, = tree.xpath(record['paragraph_xpath'], namespaces=NS)
    text = text_of(paragraph)
    assert text.count('node-a.example.org') == 2
    start = text.rindex('node-a.example.org')
    assert record['matching_character_offsets'] == [start]
    assert record['rendered_character_ranges'] == [[start, start+len('node-a.example.org')]]


def test_numeric_environment_support_site_has_exact_binding(tmp_path):
    from tests.test_sas94_environment_licences import installation
    result = generate_report(installation(site='12345678'), tmp_path / 'numeric-site.docx',
        manual_answers={'support.sites[].number': {'value': 12345}})
    record, = [record for record in result['coverage']['fields'] if record['field'] == 'support.sites[].number']
    assert record['value'] == '12345678' and record['rendered'] == '12345678'
    assert len(record['rendered_character_ranges']) == 1
