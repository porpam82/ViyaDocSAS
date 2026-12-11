import hashlib
import io
import struct
from zipfile import ZipFile

from lxml import etree
import olefile
import pytest

from app.platforms.viya4.collector import extract
from app.platforms.viya4.deployment import compile_deployment
from app.documents.ole import (O, R, W, ole_package, read_package, validate_html_object,
                               native_filename)
from app.documents.integrity import validate_docx_integrity
from app.platforms.viya4.report import generate, text_of
from app.platforms.viya4.validation import validate_report


@pytest.mark.parametrize('size', [0, 100, 3800, 4096, 10000, 8 * 1024 * 1024])
def test_native_file_is_exact_across_minifat_fat_and_difat_boundaries(size):
    payload = (b'HTML <title>test</title>\x00\xff\r\n' * (size // 26 + 1))[:size]
    package = ole_package(payload, 'deployment.html')
    with olefile.OleFileIO(io.BytesIO(package), raise_defects=olefile.DEFECT_INCORRECT) as container:
        assert container.listdir() == [['\1CompObj'], ['\1Ole'], ['\1Ole10Native']]
        assert not container.parsing_issues
    assert read_package(package) == ('deployment.html', payload)


def test_unicode_and_path_names_have_safe_native_names_and_unchanged_payload():
    payload = '<html>Relatório da instalação</html>'.encode()
    name = native_filename('../../Relatório da instalação.html')
    assert name == 'Relatorio da instalacao.html'
    assert read_package(ole_package(payload, name)) == (name, payload)


@pytest.mark.parametrize('declared_length', [0, 1, 4096])
def test_rejects_invalid_windows_package_filename_length(tmp_path, declared_length):
    """v19 wrote zero here; extraction succeeded but Windows saw an empty name.

    Windows Package reads an explicit DWORD after the two names and flag WORDs.
    Reference: Wine packager PersistStorage_Load and Apache POI Ole10Native.
    """
    path = tmp_path/'invalid-name.bin'
    path.write_bytes(ole_package(b'<html>intact payload</html>', 'deployment.html'))
    with olefile.OleFileIO(path, write_mode=True) as container:
        native = bytearray(container.openstream('\1Ole10Native').read())
        offset = native.index(0, 6) + 1  # label
        offset = native.index(0, offset) + 1  # source filename
        struct.pack_into('<I', native, offset + 4, declared_length)
        container.write_stream('\1Ole10Native', bytes(native))
    with pytest.raises(AssertionError, match='filename length'):
        read_package(path.read_bytes())


def test_oversized_attachment_is_rejected_before_packaging(monkeypatch):
    monkeypatch.setattr('app.documents.ole.MAX_HTML_BYTES', 100)
    with pytest.raises(ValueError, match='25 MB'):
        ole_package(b'a' * 101, 'large.html')


def attached_report(package, tmp_path):
    original = tmp_path/'original-deployment.html'
    payload = b'<!doctype html><html><body>EXACT_ATTACHMENT_CONTENT<script>example()</script></body></html>'
    original.write_bytes(payload)
    data = extract(package())
    data['deployment'] = compile_deployment(data, original)
    path = tmp_path/'report.docx'
    generate(data, {}, path)
    return path, original, payload, data


def test_new_report_keeps_evidence_reference_without_embedding_original(package, tmp_path):
    path, original, payload, data = attached_report(package, tmp_path)
    assert original.read_bytes() == payload
    assert validate_report(path, data)['passed']
    with ZipFile(path) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
        assert data['embedded_attachments'] == []
        assert not any('/embeddings/' in name for name in archive.namelist())
        assert not root.findall('.//'+O+'OLEObject')
        assert 'EXACT_ATTACHMENT_CONTENT' not in text_of(root)
        assert b'EXACT_ATTACHMENT_CONTENT' not in b''.join(archive.read(n) for n in archive.namelist())
        assert str(original) not in text_of(root)
        assert '[INSERT https://github.com/sassoftware/viya4-ark.git REPORT HERE]' not in text_of(root)
        digest = hashlib.sha256(payload).hexdigest()
        assert digest in text_of(root)
        assert data['report_evidence'][0]['sha256'] == digest
        assert 'Original file retained separately; not embedded.' in text_of(root)
    # References remain valid independently of source availability, but this
    # operation never deletes or overwrites the source itself.
    assert original.read_bytes() == payload


@pytest.mark.parametrize('corruption', ['payload', 'external-link', 'comment'])
def test_validator_rejects_original_payload_or_unsafe_relationship(package, tmp_path, corruption):
    path, _, payload, data = attached_report(package, tmp_path)
    with ZipFile(path) as archive:
        members = {n: archive.read(n) for n in archive.namelist()}
    if corruption == 'payload':
        members['word/embeddings/undeclared.bin'] = ole_package(payload, 'raw.html')
        content_types = etree.fromstring(members['[Content_Types].xml'])
        etree.SubElement(content_types,
                         '{http://schemas.openxmlformats.org/package/2006/content-types}Override',
                         PartName='/word/embeddings/undeclared.bin',
                         ContentType='application/vnd.openxmlformats-officedocument.oleObject')
        members['[Content_Types].xml'] = etree.tostring(content_types)
    elif corruption == 'comment':
        members['word/comments.xml'] = b'<comments>private review notes</comments>'
    else:
        rels = etree.fromstring(members['word/_rels/document.xml.rels'])
        etree.SubElement(rels, '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',
                         Id='injected', Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/oleObject',
                         Target='file:///private/raw.html', TargetMode='External')
        members['word/_rels/document.xml.rels'] = etree.tostring(rels)
    changed = tmp_path/'changed.docx'
    with ZipFile(changed, 'w') as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    assert validate_docx_integrity(changed)['passed']
    with pytest.raises(ValueError, match='confidentiality policy'):
        validate_report(changed, data)


def test_changed_source_hash_does_not_produce_a_false_evidence_reference(package, tmp_path):
    original = tmp_path/'changed.html'
    original.write_bytes(b'<html>before</html>')
    data = extract(package())
    data['deployment'] = compile_deployment(data, original)
    original.write_bytes(b'<html>after</html>')
    output = tmp_path/'new.docx'
    with pytest.raises(ValueError, match='original mudou'):
        generate(data, {}, output)
    assert not output.exists()
