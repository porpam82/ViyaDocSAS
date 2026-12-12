"""Untouched generated packages, exact settings regression and atomic delivery."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from threading import Barrier
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.integrity import (CT, PKG, R, W, M, W14, SETTINGS_ORDER,
    DocxIntegrityError, set_update_fields, settings_issues, staged_docx,
    validate_docx_integrity, write_docx)


def package(settings=None):
    """Small complete synthetic OPC package; no customer or template bytes."""
    parts = {
        '[Content_Types].xml': f'''<Types xmlns="{CT[1:-1]}">
          <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
          <Default Extension="xml" ContentType="application/xml"/>
          <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
          <Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
        </Types>'''.encode(),
        '_rels/.rels': f'<Relationships xmlns="{PKG[1:-1]}"><Relationship Id="main" Type="{R[1:-1]}/officeDocument" Target="word/document.xml"/></Relationships>'.encode(),
        'word/_rels/document.xml.rels': f'<Relationships xmlns="{PKG[1:-1]}"><Relationship Id="settings" Type="{R[1:-1]}/settings" Target="settings.xml"/></Relationships>'.encode(),
        'word/document.xml': f'<w:document xmlns:w="{W[1:-1]}"><w:body><w:p><w:r><w:t>Synthetic — A&amp;B</w:t></w:r></w:p><w:sectPr/></w:body></w:document>'.encode(),
        'word/settings.xml': settings or f'<w:settings xmlns:w="{W[1:-1]}"><w:updateFields w:val="true"/><w:compat/></w:settings>'.encode(),
    }
    return parts


def test_existing_out_of_order_update_fields_reproduces_actual_template_defect():
    """Baseline _prepare_page_field_updates leaves this invalid sequence intact."""
    from app.platforms.sas94.report import _prepare_page_field_updates
    parts = package(f'<w:settings xmlns:w="{W[1:-1]}"><w:zoom w:percent="100"/><w:compat/><w:updateFields w:val="false"/></w:settings>'.encode())
    before = deepcopy(parts)
    assert validate_docx_integrity(parts, raise_on_error=False)['findings'] == [
        {'code': 'DOCX_SETTINGS_ORDER_INVALID', 'part': 'word/settings.xml'}]
    _prepare_page_field_updates(etree.fromstring(parts['word/document.xml']), parts)
    settings = etree.fromstring(parts['word/settings.xml'])
    assert [etree.QName(node).localname for node in settings] == ['zoom', 'updateFields', 'compat']
    assert settings.find(W + 'updateFields').get(W + 'val') == 'false'
    assert validate_docx_integrity(parts)['passed']
    assert {k: v for k, v in parts.items() if k != 'word/settings.xml'} == {
        k: v for k, v in before.items() if k != 'word/settings.xml'}


@pytest.mark.parametrize('boundary', [W + 'compat', M + 'mathPr', W + 'themeFontLang', W + 'listSeparator', W14 + 'docId'])
@pytest.mark.parametrize('existing', [True, False])
def test_settings_insertion_uses_full_schema_sequence(boundary, existing):
    settings = etree.Element(W + 'settings')
    etree.SubElement(settings, W + 'zoom', {W + 'percent': '80'})
    etree.SubElement(settings, boundary)
    if existing:
        etree.SubElement(settings, W + 'updateFields', {W + 'val': 'false'})
    set_update_fields(settings, True)
    assert [node.tag for node in settings] == [W + 'zoom', W + 'updateFields', boundary]
    assert not settings_issues(settings)
    before = etree.tostring(settings)
    set_update_fields(settings, True)
    assert etree.tostring(settings) == before


def test_duplicate_settings_are_rejected_and_unrelated_properties_not_repaired():
    root = etree.Element(W + 'settings')
    etree.SubElement(root, W + 'updateFields'); etree.SubElement(root, W + 'updateFields')
    before = etree.tostring(root)
    with pytest.raises(DocxIntegrityError, match='DUPLICATE_PROPERTY'):
        set_update_fields(root, True)
    assert etree.tostring(root) == before
    parts = package()
    root = etree.fromstring(parts['word/settings.xml'])
    etree.SubElement(root, W + 'zoom')
    set_update_fields(root, True)
    parts['word/settings.xml'] = etree.tostring(root)
    with pytest.raises(DocxIntegrityError, match='SETTINGS_ORDER_INVALID'):
        validate_docx_integrity(parts)


@pytest.mark.parametrize('defect,code', [
    ('missing_document', 'DOCX_REQUIRED_PART_MISSING'),
    ('missing_relationship_part', 'DOCX_UNBOUND_RELATIONSHIP'),
    ('broken_relationship', 'DOCX_BROKEN_RELATIONSHIP'),
    ('duplicate_relationship', 'DOCX_DUPLICATE_RELATIONSHIP'),
    ('bad_content_type', 'DOCX_MAIN_CONTENT_TYPE_INVALID'),
    ('missing_type', 'DOCX_CONTENT_TYPE_MISSING'),
    ('unsafe_xml', 'DOCX_INVALID_PACKAGE'),
    ('section_order', 'DOCX_SECTION_PROPERTIES_INVALID'),
])
def test_invalid_package_is_not_published(tmp_path, defect, code):
    parts = package()
    if defect == 'missing_document':
        parts.pop('word/document.xml')
    elif defect == 'missing_relationship_part':
        parts.pop('word/_rels/document.xml.rels')
        parts['word/document.xml'] = parts['word/document.xml'].replace(b'<w:p>', f'<w:p xmlns:r="{R[1:-1]}"><w:hyperlink r:id="absent"/>'.encode())
    elif defect == 'broken_relationship':
        parts['word/_rels/document.xml.rels'] = parts['word/_rels/document.xml.rels'].replace(b'settings.xml', b'absent.xml')
    elif defect == 'duplicate_relationship':
        root = etree.fromstring(parts['word/_rels/document.xml.rels']); root.append(deepcopy(root[0])); parts['word/_rels/document.xml.rels'] = etree.tostring(root)
    elif defect == 'bad_content_type':
        parts['[Content_Types].xml'] = parts['[Content_Types].xml'].replace(b'wordprocessingml.document.main+xml', b'wordprocessingml.template.main+xml')
    elif defect == 'missing_type':
        parts['word/media/unregistered.image'] = b'synthetic'
    elif defect == 'unsafe_xml':
        parts['word/settings.xml'] = b'<!DOCTYPE x [<!ENTITY secret SYSTEM "file:///private">]><x/>'
    elif defect == 'section_order':
        parts['word/document.xml'] = parts['word/document.xml'].replace(b'<w:sectPr/>', b'<w:sectPr/><w:p/>')
    output = tmp_path / 'report.docx'
    with pytest.raises(DocxIntegrityError) as failure:
        write_docx(parts, output)
    assert code in failure.value.codes
    assert not output.exists() and not list(tmp_path.glob('*.pending'))


def test_actual_zip_duplicate_and_truncation_are_rejected(tmp_path):
    output = tmp_path / 'invalid.docx'
    with ZipFile(output, 'w') as archive:
        for name, data in package().items():
            archive.writestr(name, data)
        with pytest.warns(UserWarning, match='Duplicate name'):
            archive.writestr('word/settings.xml', package()['word/settings.xml'])
    with pytest.raises(DocxIntegrityError, match='DUPLICATE_PART'):
        validate_docx_integrity(output)
    output.write_bytes(output.read_bytes()[:-100])
    with pytest.raises(DocxIntegrityError, match='INVALID_PACKAGE'):
        validate_docx_integrity(output)


def test_atomic_publication_preserves_previous_valid_version_on_failure(tmp_path):
    target = tmp_path / 'report.docx'
    write_docx(package(), target)
    original = target.read_bytes()
    for error in (ValueError, KeyboardInterrupt):
        with pytest.raises(error):
            with staged_docx(package(), target, overwrite=True) as staged:
                assert target.read_bytes() == original
                assert staged.stat().st_mode & 0o777 == 0o600
                raise error('synthetic interrupted validation')
        assert target.read_bytes() == original
        assert list(tmp_path.iterdir()) == [target]


def test_concurrent_generation_is_exclusive_and_never_exposes_partial_file(tmp_path):
    target = tmp_path / 'report.docx'
    barrier = Barrier(2)
    def generate():
        try:
            with staged_docx(package(), target):
                assert not target.exists()
                barrier.wait(timeout=10)
            return 'published'
        except FileExistsError:
            return 'already_exists'
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: generate(), range(2))) == ['already_exists', 'published']
    assert validate_docx_integrity(target)['passed']
    assert list(tmp_path.iterdir()) == [target]


def test_validation_cannot_mutate_a_finished_document(tmp_path):
    target = tmp_path / 'report.docx'
    with pytest.raises(DocxIntegrityError, match='CHANGED_DURING_VALIDATION'):
        with staged_docx(package(), target) as staged:
            with ZipFile(staged, 'a') as archive:
                archive.comment = b'unexpected valid-zip mutation'
    assert not target.exists()


def test_targeted_revision_blocks_inherited_invalid_template_settings(tmp_path):
    from app.platforms.sas94.installation import revise_installation_introductions
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    from tests.test_sas94_installation import inputs
    target = tmp_path / 'revision.docx'
    with pytest.raises(DocxIntegrityError, match='SETTINGS_ORDER_INVALID'):
        revise_installation_introductions(inputs(tmp_path / 'source'), DEFAULT_TEMPLATE, target)
    assert not target.exists()


def test_generated_sas94_and_viya_use_same_gate_and_leave_templates_unchanged(tmp_path, package):
    from app.config import TEMPLATE_PATH
    from app.platforms.sas94.template import DEFAULT_TEMPLATE
    from app.platforms.sas94.report import generate_report
    from app.platforms.viya4.report import generate
    from app.platforms.viya4.collector import extract
    from tests.test_sas94_multihost_word import installation
    hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (DEFAULT_TEMPLATE, TEMPLATE_PATH)}
    bundle, manifest = installation(tmp_path / 'sources', 3)
    first, second, viya = (tmp_path / name for name in ('first.docx', 'second.docx', 'viya.docx'))
    for output in (first, second):
        report = generate_report(bundle, output, identity_manifest=manifest, identity_environment='TEST')
        assert report['validation']['document_validation']['download_allowed']
        assert validate_docx_integrity(output)['passed']
    data = extract(package())
    generate(data, {}, viya)
    assert data['report_validation']['document_integrity']['passed']
    with ZipFile(first) as a, ZipFile(second) as b:
        for name in ('word/document.xml', 'word/settings.xml'):
            assert a.read(name) == b.read(name)
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in hashes} == hashes
