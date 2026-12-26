"""Publication checks inspect actual DOCX bytes, including corrupt outputs.

All inputs are synthetic. Negative controls mutate the produced document after
generation, so successful parser/unit tests cannot conceal invalid Word output.
"""
from copy import deepcopy
import json
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.document_validation import DocumentValidationError, validate_document
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.report import NS, W, generate_report
from tests.test_sas94_configuration_evidence_contract import observed_contexts
from tests.test_sas94_log_destination_contract import destination, model as log_model, setting
from tests.test_sas94_product_folder_contract import registry_bundle


@pytest.fixture(scope='module')
def generated(tmp_path_factory):
    from tests.test_sas94_service_quality import service_model
    directory = tmp_path_factory.mktemp('synthetic-document-gate')
    registry_bundle(directory / 'registry')
    registry = analyze_sources(directory / 'registry', client='Example', environment='TEST',
                               source_bindings={'node-a.xml': 'node-a'})
    services = service_model().r.bundle
    services['client'] = 'Example'
    bundle = consolidate([
        registry,
        log_model([destination('/site/logs/session_%S{pid}_%d{yyyy-MM-dd}.log'),
                   setting('bihpgrdc.autoload.dir', '/site/repositories/AutoLoad')]).r.bundle,
        # Use a real synthetic member with unknown account/dependencies. A
        # coverage-only placeholder is no longer a customer-facing table row.
        services,
    ])
    contexts = observed_contexts()
    bundle['inventories']['discovered_components'].extend(contexts['inventories']['discovered_components'][1:])
    bundle['inventories'].setdefault('metadata_configuration_components', []).extend(
        contexts['inventories']['metadata_configuration_components'])
    document = directory / 'report.docx'
    rendered = generate_report(bundle, document)
    return document, rendered, bundle


def validate(path, rendered, **kwargs):
    return validate_document(path, fields=rendered['coverage']['fields'],
        expected_hosts=rendered['validation']['server_instances'],
        identity=kwargs.pop('identity', rendered['validation']['machine_identity']),
        architecture_mapping=rendered['architecture_mapping'],
        sections=rendered['coverage']['sections'], **kwargs)


def mutate(tmp_path, source, change, *, name='mutated.docx'):
    with ZipFile(source) as archive:
        parts = {entry: archive.read(entry) for entry in archive.namelist()}
    tree = etree.fromstring(parts['word/document.xml'])
    change(tree, parts)
    parts['word/document.xml'] = etree.tostring(tree, xml_declaration=True, encoding='UTF-8', standalone=True)
    output = tmp_path / name
    with ZipFile(output, 'x', ZIP_DEFLATED) as archive:
        for entry, data in parts.items():
            archive.writestr(entry, data)
    return output


def table(root, location_header):
    return next(item for item in root.findall('.//w:tbl', NS)
                if [text_of(cell) for cell in item.find('w:tr', NS).findall('w:tc', NS)][-1] == location_header)


def location(root, location_header):
    return table(root, location_header).findall('w:tr', NS)[1].findall('w:tc', NS)[1]


def replace_text(cell, value):
    nodes = cell.findall('.//w:t', NS)
    assert nodes
    nodes[0].text = value
    for node in nodes[1:]:
        node.text = ''


def add_highlight(cell):
    for run in cell.findall('.//w:r', NS):
        properties = run.find('w:rPr', NS)
        if properties is None:
            properties = etree.Element('{'+W+'}rPr')
            run.insert(0, properties)
        colour = properties.find('w:color', NS)
        if colour is None:
            colour = etree.SubElement(properties, '{'+W+'}color')
        colour.set('{'+W+'}val', '000000')
        marker = properties.find('w:highlight', NS)
        if marker is None:
            marker = etree.SubElement(properties, '{'+W+'}highlight')
        marker.set('{'+W+'}val', 'yellow')


def remove_highlight(cell):
    for marker in cell.findall('.//w:highlight', NS):
        marker.getparent().remove(marker)


def rejected(path, rendered, code):
    with pytest.raises(DocumentValidationError) as failure:
        validate(path, rendered)
    assert code in failure.value.codes
    audit = failure.value.report
    assert audit['publication_status'] == 'blocked' and not audit['download_allowed']
    assert audit['document_sha256']
    # Coordinates/codes provide useful feedback without leaking any document
    # cell value, filesystem location, secret or low-level exception message.
    assert set(key for row in failure.value.findings for key in row) <= {
        'code', 'severity', 'table', 'row', 'column', 'chapter', 'family', 'count'}
    return failure.value


def test_valid_draft_is_available_with_genuine_missing_optional_and_review_values(generated):
    document, rendered, _ = generated
    audit = validate(document, rendered)
    assert audit['status'] == 'passed' and audit['publication_status'] == 'valid_draft'
    assert audit['download_allowed'] and audit['legitimate_missing_fields']
    assert audit['checks']['technical_tables'] >= 4
    assert audit['checks']['technical_rows'] > 5
    assert audit['checks']['mapped_fields'] > 50
    assert {'MACHINE_IDENTITY_REVIEW_REQUIRED', 'LEGITIMATE_MISSING_INFORMATION',
            'INFORMATION_REVIEW_REQUIRED'} <= {row['code'] for row in audit['findings']}
    assert rendered['validation']['document_validation'] == audit


@pytest.mark.parametrize('change,code', [
    ('service_diagnostic', 'SERVICE_INTERNAL_EXPRESSION'),
    ('service_internal_operand', 'SERVICE_INTERNAL_EXPRESSION'),
    ('invalid_url', 'PRODUCT_URL_INVALID'),
    ('noncanonical_product', 'PRODUCT_NAME_NOT_CANONICAL'),
    ('duplicate_library', 'DUPLICATE_TECHNICAL_ROW'),
])
def test_remaining_table_contracts_are_checked_in_actual_docx(generated, tmp_path, change, code):
    document, rendered, _ = generated
    def alter(root, _parts):
        if change.startswith('service_'):
            target = table(root, 'Depends On').findall('w:tr', NS)[1].findall('w:tc', NS)
            column = 0 if change == 'service_diagnostic' else 2
            replace_text(target[column], 'SAS Service declared conditional reference; flow unresolved'
                         if column == 0 else 'start2_tag')
        elif change in {'invalid_url', 'noncanonical_product'}:
            try:
                url_table = table(root, 'URL')
            except StopIteration:
                pytest.skip('URL section is correctly omitted when no URL evidence exists')
            target = url_table.findall('w:tr', NS)[1].findall('w:tc', NS)
            replace_text(target[1 if change == 'invalid_url' else 0],
                         'not an endpoint' if change == 'invalid_url' else 'SAS Dm Lineage')
        else:
            try:
                target = table(root, 'Location/Connection')
            except StopIteration:
                pytest.skip('Library section is correctly omitted when no library evidence exists')
            original = target.findall('w:tr', NS)[1]
            replace_text(original.find('w:tc', NS), 'Synthetic Library')
            target.append(deepcopy(original))
    rejected(mutate(tmp_path, document, alter), rendered, code)


def test_generation_truncates_microseconds_only_in_word_properties(tmp_path, monkeypatch):
    from datetime import datetime
    from app.platforms.sas94 import report
    from tests.test_sas94_report_component_scope import bundle

    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            return cls(2030, 1, 2, 3, 4, 5, 987654, tzinfo=tz)

    monkeypatch.setattr(report, 'datetime', Clock)
    target = tmp_path / 'clock.docx'
    rendered = generate_report(bundle(), target)
    assert rendered['provenance']['created_at'] == '2030-01-02T03:04:05.987654+00:00'
    with ZipFile(target) as archive:
        core = etree.fromstring(archive.read('docProps/core.xml'))
    for field in ('created', 'modified'):
        assert core.findtext('{http://purl.org/dc/terms/}' + field) == '2030-01-02T03:04:05Z'


def test_final_core_times_match_generation_clock(generated):
    from datetime import datetime, timezone
    document, rendered, _ = generated
    instant = datetime.fromisoformat(rendered['provenance']['created_at'])
    expected = instant.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with ZipFile(document) as archive:
        core = etree.fromstring(archive.read('docProps/core.xml'))
    for field in ('created', 'modified'):
        node, = core.findall('{http://purl.org/dc/terms/}' + field)
        assert node.text == expected
        assert node.get('{http://www.w3.org/2001/XMLSchema-instance}type') == 'dcterms:W3CDTF'


@pytest.mark.parametrize('field,value', [
    ('created', '2030-01-02T03:04:05.123456+00:00'),
    ('modified', '2030-01-02T03:04:05+00:00'),
    ('created', '2030-01-02T03:04:05-05:00'),
    ('modified', '2030-01-02T03:04:05'),
    ('created', '2030-01-02T03:04:05.001Z'),
    ('modified', '2030-02-30T03:04:05Z'),
])
def test_invalid_core_time_rejected_in_actual_package(generated, tmp_path, field, value):
    source, rendered, _ = generated
    def change(tree, parts):
        core = etree.fromstring(parts['docProps/core.xml'])
        core.find('{http://purl.org/dc/terms/}' + field).text = value
        parts['docProps/core.xml'] = etree.tostring(core)
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'DOCX_CORE_TIMESTAMP_INVALID')


def test_timestamp_regression_during_pagination_blocks_publication(generated, tmp_path, monkeypatch):
    from app.platforms.sas94 import toc
    def corrupt(parts, **kwargs):
        core = etree.fromstring(parts['docProps/core.xml'])
        core.find('{http://purl.org/dc/terms/}modified').text = '2030-01-02T03:04:05.123456+00:00'
        parts['docProps/core.xml'] = etree.tostring(core)
        return {}
    monkeypatch.setattr(toc, 'measure_generated_pages', corrupt)
    target = tmp_path / 'blocked.docx'
    with pytest.raises(DocumentValidationError) as error:
        generate_report(generated[2], target)
    assert 'DOCX_CORE_TIMESTAMP_INVALID' in error.value.codes
    assert not target.exists()


def test_normal_generation_contains_no_postprocessing_dependency_for_property_order_or_page_refresh(generated):
    document, rendered, _ = generated
    assert rendered['validation']['property_order_repairs']['word/document.xml'] > 0
    pages = rendered['validation']['page_fields']
    assert not pages['automatic_update_on_open'] and pages['page_fields_marked_dirty'] == 0
    assert pages['cached_page_numbers_verified'] is False
    with ZipFile(document) as archive:
        settings = etree.fromstring(archive.read('word/settings.xml'))
        body = etree.fromstring(archive.read('word/document.xml'))
    assert settings.find('w:updateFields', NS).get('{'+W+'}val') == 'false'
    assert not body.xpath('.//w:fldChar[@w:dirty="true"]', namespaces=NS)
    from app.platforms.sas94.toc import entries, label_cache
    from app.platforms.sas94.word_review import inspect_fields
    with ZipFile(document) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    for name, data in parts.items():
        if name.startswith(('word/header', 'word/footer')) and name.endswith('.xml'):
            assert not etree.fromstring(data).xpath('.//w:fldChar[@w:dirty="true"]', namespaces=NS)
    field_audit = inspect_fields(parts)
    assert not field_audit['errors']
    assert {row['instruction'].split()[0] for row in field_audit['fields']} == {'PAGE', 'NUMPAGES', 'PAGEREF', 'TOC'}
    assert all(row['type'] == 'hyperlink' for row in field_audit['external_relationships'])
    for name, data in parts.items():
        if name.startswith('word/') and name.endswith('.xml'):
            assert not etree.fromstring(data).xpath(
                '//*[@w:dirty="1" or @w:dirty="on" or @w:dirty="true" or '
                '@w:fldLock="1" or @w:fldLock="on" or @w:fldLock="true"]', namespaces=NS)
    starts = body.findall('.//w:bookmarkStart', NS)
    ids = [node.get('{'+W+'}id') for node in starts]
    assert len(set(ids)) == len(ids)
    assert sorted(ids) == sorted(node.get('{'+W+'}id') for node in body.findall('.//w:bookmarkEnd', NS))
    targets = {node.get('{'+W+'}name') for node in starts}
    instructions = [row['instruction'].split() for row in field_audit['fields']]
    assert sum(tokens[0] == 'TOC' for tokens in instructions) == 1
    refs = [tokens[1].strip('"') for tokens in instructions if tokens[0] == 'PAGEREF']
    assert refs == [anchor for _, _, anchor in entries(body)] and set(refs) <= targets
    assert all(value.text not in {'?'} for _, link, _ in entries(body) for value in link.iter('{'+W+'}t'))
    cache = [label_cache(link)[1] for _, link, _ in entries(body)]
    assert 'SAS Solution Configuration Information' not in cache
    assert 'SAS Training' in cache
    # This fixture has no evidenced Visual Analytics deployment.
    assert 'SAS Visual Analytics' not in cache
    assert not any(text_of(p).strip() == 'SAS Visual Analytics' for p in body.findall('w:body/w:p', NS))
    assert not body.xpath('.//w:p[w:pPr/w:pStyle[@w:val="Heading2"] and not(.//w:t)]', namespaces=NS)
    assert 'SAS Solution Configuration Information' not in text_of(body)
    assert 'No applicable solution-specific' not in text_of(body)
    assert not etree.fromstring(parts['docProps/core.xml']).xpath('//*[local-name()="revision" or local-name()="lastPrinted"]')


@pytest.mark.parametrize('header', ['Installation Folder', 'Repository Location', 'Log File Location'])
def test_duplicate_technical_rows_are_detected_in_actual_docx(tmp_path, generated, header):
    source, rendered, _ = generated
    def change(tree, parts):
        item = table(tree, header)
        item.append(deepcopy(item.findall('w:tr', NS)[1]))
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'DUPLICATE_TECHNICAL_ROW')


@pytest.mark.parametrize(('header', 'value'), [
    ('Installation Folder', 'To be discussed in collector diagnostics'),
    ('Repository Location', 'Backups'),
    ('Repository Location', '/site/Backups (relative policy value; absolute destination unverified)'),
    ('Log File Location', '@config.lev.appservercontext.dir@/WorkspaceServer/PerfLogs/session.log'),
    ('Log File Location', 'Scheduling_#Y.#m.#d.log'),
    ('Log File Location', '/site/${UNKNOWN_ROOT}/session.log'),
    ('Log File Location', '/site/WorkspaceServer/logconfig.xml'),
    ('Log File Location', 'ARM instrumentation — configured appender ARM; runtime not verified'),
    ('Log File Location', '/site/logs (observed files only; active logging not verified)'),
])
def test_invalid_paths_and_internal_diagnostics_are_rejected(tmp_path, generated, header, value):
    source, rendered, _ = generated
    target = mutate(tmp_path, source, lambda tree, parts: replace_text(location(tree, header), value))
    rejected(target, rendered, 'TECHNICAL_LOCATION_INVALID')


def test_valid_but_changed_path_and_component_attribution_do_not_match_provenance(tmp_path, generated):
    source, rendered, _ = generated
    changed = mutate(tmp_path, source, lambda tree, parts: replace_text(
        location(tree, 'Log File Location'), '/another-host/logs/session.log'))
    rejected(changed, rendered, 'TECHNICAL_VALUE_PROVENANCE_MISMATCH')
    def wrong_owner(tree, parts):
        row = table(tree, 'Log File Location').findall('w:tr', NS)[1]
        replace_text(row.find('w:tc', NS), 'Operating System Services Scheduling Server')
    changed_owner = mutate(tmp_path, source, wrong_owner, name='owner.docx')
    rejected(changed_owner, rendered, 'TECHNICAL_PRODUCT_PROVENANCE_MISMATCH')


def test_confirmed_file_must_not_become_yellow(tmp_path, generated):
    source, rendered, _ = generated
    def change(tree, parts):
        cell = next(cell for cell in tree.findall('.//w:tc', NS)
                    if text_of(cell) == '/custom/node-a/Finance/sasv9_usermods.cfg')
        add_highlight(cell)
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'EVIDENCE_HIGHLIGHT_MISMATCH')


def test_inferred_file_and_missing_value_must_keep_highlight(tmp_path, generated):
    source, rendered, _ = generated
    def change(tree, parts):
        cell = next(cell for cell in tree.findall('.//w:tc', NS)
                    if text_of(cell) == '/custom/node-a/Finance/appserver_autoexec.sas')
        remove_highlight(cell)
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'EVIDENCE_HIGHLIGHT_MISMATCH')
    def missing(tree, parts):
        cell = next(cell for cell in tree.findall('.//w:tc', NS) if text_of(cell) == 'To be confirmed')
        remove_highlight(cell)
    target = mutate(tmp_path, source, missing, name='missing.docx')
    rejected(target, rendered, 'EVIDENCE_HIGHLIGHT_MISMATCH')


def test_yellow_cell_shading_cannot_bypass_highlight_checks(tmp_path, generated):
    source, rendered, _ = generated
    def change(tree, parts):
        cell = location(tree, 'Log File Location')
        props = cell.find('w:tcPr', NS)
        etree.SubElement(props, '{'+W+'}shd').set('{'+W+'}fill', 'FFFF00')
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'EVIDENCE_HIGHLIGHT_MISMATCH')


def test_missing_mandatory_section_and_missing_technical_table_are_detected(tmp_path, generated):
    source, rendered, _ = generated
    def remove_section(tree, parts):
        paragraph = next(p for p in tree.find('w:body', NS) if text_of(p).strip() == 'Backing up SAS 9.4 content')
        paragraph.getparent().remove(paragraph)
    target = mutate(tmp_path, source, remove_section)
    rejected(target, rendered, 'MANDATORY_CHAPTER_MISSING')
    def remove_table(tree, parts):
        item = table(tree, 'Log File Location')
        item.getparent().remove(item)
    target = mutate(tmp_path, source, remove_table, name='table.docx')
    rejected(target, rendered, 'MANDATORY_TECHNICAL_TABLE_MISSING')


@pytest.mark.parametrize('secret', [
    'password=synthetic-private-password',
    'Authorization: Bearer synthetic-secret-token',
    '-----BEGIN PRIVATE KEY-----\nSYNTHETICKEY\n-----END PRIVATE KEY-----',
])
def test_confidential_content_is_blocked_without_exposing_values_in_error(tmp_path, generated, secret):
    source, rendered, _ = generated
    def change(tree, parts):
        paragraph = etree.SubElement(tree.find('w:body', NS), '{'+W+'}p')
        etree.SubElement(etree.SubElement(paragraph, '{'+W+'}r'), '{'+W+'}t').text = secret
    target = mutate(tmp_path, source, change)
    error = rejected(target, rendered, 'CONFIDENTIALITY_POLICY_FAILED')
    assert secret not in str(error) and secret not in json.dumps(error.report)


def test_unapproved_embedded_artifact_is_blocked(tmp_path, generated):
    source, rendered, _ = generated
    target = mutate(tmp_path, source, lambda tree, parts: parts.update(
        {'word/embeddings/private.bin': b'synthetic confidential payload'}))
    rejected(target, rendered, 'CONFIDENTIALITY_POLICY_FAILED')


def test_unpaired_order_description_text_id_blocks_publication(tmp_path, generated):
    from app.platforms.sas94.software_order import _order_table
    from app.platforms.sas94.word_integrity import PARA_ID, TEXT_ID

    source, rendered, _ = generated

    def change(tree, parts):
        row, = [r for r in _order_table(tree).findall('w:tr', NS)
                if text_of(r).startswith('Order Description:')]
        paragraphs = row.findall('w:tc/w:p', NS)
        assert len(paragraphs) == 2
        for paragraph in paragraphs:
            assert PARA_ID not in paragraph.attrib and TEXT_ID not in paragraph.attrib
            paragraph.set(TEXT_ID, '77777777')

    rejected(mutate(tmp_path, source, change), rendered, 'DOCX_PARAGRAPH_IDENTIFIERS_INVALID')


def test_broken_relationship_is_rejected(tmp_path, generated):
    source, rendered, _ = generated
    def change(tree, parts):
        relations = etree.fromstring(parts['word/_rels/document.xml.rels'])
        item = next(row for row in relations if row.get('Type', '').endswith('/image'))
        item.set('Target', 'media/missing.png')
        parts['word/_rels/document.xml.rels'] = etree.tostring(relations)
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'DOCX_BROKEN_RELATIONSHIP')


def test_architecture_image_cannot_be_replaced_by_other_valid_png(tmp_path, generated):
    from io import BytesIO
    from PIL import Image
    source, rendered, _ = generated
    def change(tree, parts):
        prop = next(item for item in tree.findall('.//wp:docPr', NS)
                    if item.get('name', '').startswith('SAS94 Architecture panel '))
        panel = prop.getparent()
        blip = panel.xpath('.//*[local-name()="blip"]')[0]
        relation_id = blip.get('{'+NS['r']+'}embed')
        relations = etree.fromstring(parts['word/_rels/document.xml.rels'])
        target = next(item.get('Target') for item in relations if item.get('Id') == relation_id)
        stream = BytesIO()
        Image.new('RGB', (80, 40), '#ffffff').save(stream, format='PNG')
        parts['word/'+target] = stream.getvalue()
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'ARCHITECTURE_ASSOCIATION_FAILED')


def test_invalid_zip_has_safe_failure(tmp_path):
    document = tmp_path / 'broken.docx'
    document.write_bytes(b'not a ZIP package')
    with pytest.raises(DocumentValidationError) as error:
        validate_document(document)
    assert error.value.codes == ('DOCX_INVALID_PACKAGE',)
    assert not error.value.report['download_allowed']


def test_identity_failure_is_not_successful_validation(generated):
    document, rendered, _ = generated
    with pytest.raises(DocumentValidationError) as error:
        validate(document, rendered, identity={'status': 'failed', 'delivery_ready': False})
    assert 'MACHINE_IDENTITY_FAILED' in error.value.codes


def test_stale_identity_audit_cannot_approve_different_final_bytes(generated):
    document, rendered, _ = generated
    with pytest.raises(DocumentValidationError) as error:
        validate(document, rendered, identity={'status': 'passed', 'delivery_ready': True,
            'docx_sha256': '0' * 64, 'manifest_sha256': 'a' * 64, 'diagram_svg_sha256': 'b' * 64})
    assert 'MACHINE_IDENTITY_AUDIT_UNBOUND' in error.value.codes


def test_chapter_order_cannot_change_while_retaining_every_title(tmp_path, generated):
    source, rendered, _ = generated
    def change(tree, parts):
        body = tree.find('w:body', NS)
        backup = next(p for p in body if text_of(p).strip() == 'Backing up SAS 9.4 content')
        library = next(p for p in body if text_of(p).strip() == 'SAS Libraries Assigned in Metadata')
        body.remove(backup)
        body.insert(body.index(library), backup)
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'MANDATORY_CHAPTER_ORDER_INVALID')


def test_generation_itself_blocks_a_corrupt_rendered_table(tmp_path, generated, monkeypatch):
    from app.platforms.sas94 import log_locations
    _, _, bundle = generated
    original = log_locations.render
    def corrupted(*args, **kwargs):
        nodes, origins, rows = original(*args, **kwargs)
        if rows:
            cell = nodes[-1].findall('w:tr', NS)[1].findall('w:tc', NS)[1]
            replace_text(cell, '/site/logconfig.trace.xml')
        return nodes, origins, rows
    monkeypatch.setattr(log_locations, 'render', corrupted)
    with pytest.raises(DocumentValidationError) as error:
        generate_report(bundle, tmp_path / 'blocked.docx')
    assert 'TECHNICAL_LOCATION_INVALID' in error.value.codes


def test_support_field_binding_uses_template_marker_not_coincidental_text(tmp_path, generated, monkeypatch):
    _, _, bundle = generated
    # A displayed answer may also occur in unrelated static support prose.
    # Its final provenance must still identify the actual substituted field.
    # Isolate field placement from the applicability rule. Free-text manual
    # overrides cannot supply a support site in an environment report.
    from app.platforms.sas94.remaining_data import RemainingData
    from app.platforms.sas94.report import Resolver
    marker = Resolver(bundle, {'test.marker': 'SAS'}).manual_record('test.marker', {})
    monkeypatch.setattr(RemainingData, 'support_sites', lambda self: marker)
    report = generate_report(bundle, tmp_path / 'support.docx')
    row = next(row for row in report['coverage']['fields'] if row['field'] == 'support.sites[].number')
    assert row['rendered'] == 'SAS' and row['paragraph_xpath']
    assert report['validation']['document_validation']['download_allowed']


def test_intentionally_blank_service_cell_cannot_acquire_unmapped_text(tmp_path, generated):
    source, rendered, _ = generated
    def change(tree, parts):
        item = next(t for t in tree.findall('.//w:tbl', NS)
                    if text_of(t.find('w:tr/w:tc', NS)) == 'Service Type')
        cell = next(cell for row in item.findall('w:tr', NS)[1:] for cell in row.findall('w:tc', NS)
                    if text_of(cell) == '')
        replace_text(cell, 'Internal implementation diagnostic')
    target = mutate(tmp_path, source, change)
    rejected(target, rendered, 'FIELD_VALUE_PROVENANCE_MISMATCH')
