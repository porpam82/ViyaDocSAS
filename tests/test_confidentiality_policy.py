import copy
import hashlib
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.confidentiality import (POLICY_VERSION, evidence_record,
    sanitize_docx, validate_docx_confidentiality)
from app.redaction import OMITTED, redact, sanitize_source_text, sanitize_value
from app.platforms.viya4.collector import extract
from app.platforms.viya4.report import generate


@pytest.mark.parametrize('source', [
    'apiVersion: v1\nkind: Secret\nmetadata:\n  name: service\ndata:\n  arbitrary: NEVER_EXPORT_K8S\n',
    'patches:\n- target:\n    kind: Secret\n  patch: |\n    - op: replace\n      path: /data/arbitrary\n      value: NEVER_EXPORT_K8S\n',
    'patchesStrategicMerge:\n- |\n  kind: Secret\n  stringData:\n    arbitrary: NEVER_EXPORT_K8S\n',
    '[{"op":"replace","path":"/data/arbitrary","value":"NEVER_EXPORT_K8S"}]',
    'kind: Secret\ndata: [broken: NEVER_EXPORT_K8S',
    'kind: Secret\ndata: &shared {arbitrary: NEVER_EXPORT_K8S}\ncopy: *shared',
    'kind: List\nitems:\n- kind: Secret\n  data:\n    arbitrary: NEVER_EXPORT_K8S\n- kind: ConfigMap\n  data:\n    visible: safe\n',
])
def test_nested_secret_projection_removes_arbitrary_payloads(source):
    safe = sanitize_source_text(source)
    assert 'NEVER_EXPORT_K8S' not in safe
    assert redact(safe) == safe


@pytest.mark.parametrize('source', [
    '-metapass {SAS002}NEVER_EXPORT_SAS',
    'sas.password="NEVER_EXPORT_SAS with spaces"',
    '-set SAS_PASSWORD NEVER_EXPORT_SAS',
    'Authorization: Bearer NEVER_EXPORT_SAS',
    '<configuration><Property Name="Password" Value="NEVER_EXPORT_SAS" /></configuration>',
    '<configuration><Password>NEVER_EXPORT_SAS</Password></configuration>',
    'https://person:NEVER_EXPORT_SAS@host.example/path',
    'https://host.example/path?access_token=NEVER_EXPORT_SAS&visible=yes',
    '-----BEGIN PRIVATE KEY-----\nNEVER_EXPORT_SAS\n-----END PRIVATE KEY-----',
])
def test_sas_and_common_secret_text(source):
    safe = redact(source)
    assert 'NEVER_EXPORT_SAS' not in safe
    assert redact(safe) == safe


def test_projection_does_not_mutate_evidence_and_preserves_useful_metadata():
    raw = {'kind': 'Secret', 'metadata': {'name': 'connection', 'namespace': 'test'},
           'data': {'arbitrary': 'SECRET_DATA'}, 'nested': {'db.password': 'OTHER_SECRET'}}
    before = copy.deepcopy(raw)
    projected = sanitize_value(raw)
    assert raw == before
    assert projected['metadata'] == raw['metadata']
    assert 'SECRET_DATA' not in json.dumps(projected)
    assert 'OTHER_SECRET' not in json.dumps(projected)
    assert sanitize_source_text('\n'.join('  ' * i + 'nested:' for i in range(80)), format_hint='yaml') == OMITTED


def package_parts():
    return {
        '[Content_Types].xml': b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/word/embeddings/raw.bin" ContentType="application/vnd.openxmlformats-officedocument.oleObject"/></Types>',
        'word/document.xml': b'''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body><w:p><w:r><w:t>password=</w:t></w:r><w:r><w:t>SECRET_SPLIT</w:t></w:r></w:p><w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>HIDDEN_PRIVATE_NOTE</w:t></w:r><w:object/><w:altChunk r:id="raw"/></w:p></w:body></w:document>''',
        'word/_rels/document.xml.rels': b'''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="raw" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/oleObject" Target="embeddings/raw.bin"/><Relationship Id="link" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.org/?token=SECRET_LINK" TargetMode="External"/></Relationships>''',
        'word/embeddings/raw.bin': b'RAW_COLLECTION',
        'word/comments.xml': b'<comments>CONFIDENTIAL_COMMENT</comments>',
        'customXml/item1.xml': b'<original>RAW_SOURCE_COPY</original>',
        'word/media/diagram.svg': b'<svg xmlns="http://www.w3.org/2000/svg"><script>SECRET_SCRIPT</script><foreignObject>SECRET_FOREIGN_OBJECT</foreignObject><text onload="SECRET_HANDLER">Safe topology</text></svg>',
        'docProps/core.xml': b'<core><creator>PRIVATE_AUTHOR</creator><description>password=SECRET_PROPERTY</description></core>',
    }


def test_all_document_parts_are_projected_and_gate_rejects_unprocessed_package():
    parts = package_parts()
    with pytest.raises(ValueError, match='confidentiality policy'):
        validate_docx_confidentiality(parts)
    audit = sanitize_docx(parts, source_records=[{'name': '/private/customer/raw.html', 'sha256': 'a' * 64}])
    payload = b'\n'.join(parts.values())
    for secret in (b'SECRET_SPLIT', b'HIDDEN_PRIVATE_NOTE', b'RAW_COLLECTION', b'CONFIDENTIAL_COMMENT', b'RAW_SOURCE_COPY', b'PRIVATE_AUTHOR', b'SECRET_PROPERTY', b'SECRET_LINK', b'SECRET_SCRIPT', b'SECRET_FOREIGN_OBJECT', b'SECRET_HANDLER'):
        assert secret not in payload
    assert audit['policy'] == POLICY_VERSION and not audit['originals_embedded']
    assert audit['sources'][0]['sha256'] == 'a' * 64
    assert '/private/' not in json.dumps(audit)
    assert validate_docx_confidentiality(parts)['passed']


def test_gate_rejects_malformed_xml_entities_and_unknown_binary():
    for parts in ({'word/document.xml': b'<broken'},
                  {'word/document.xml': b'<!DOCTYPE x [<!ENTITY leak SYSTEM "file:///etc/passwd">]><x>&leak;</x>'},
                  {'word/original.tar': b'original'}):
        with pytest.raises(ValueError):
            validate_docx_confidentiality(parts)


def test_new_word_omits_structured_secret_and_keeps_original_package(package, tmp_path):
    source = package(extra={'assets/kustomization.yaml': 'namespace: viya-test\npatches:\n- target:\n    kind: Secret\n  patch: |\n    - op: replace\n      path: /data/arbitrary\n      value: FINAL_WORD_SENTINEL\n'})
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    data = extract(source)
    output = tmp_path / 'safe.docx'
    generate(data, {'engagement.issues_encountered': {'value': 'Connection password=WORD_NOTE_SENTINEL'}}, output)
    with ZipFile(output) as archive:
        payload = b'\n'.join(archive.read(name) for name in archive.namelist())
        assert b'FINAL_WORD_SENTINEL' not in payload
        assert b'WORD_NOTE_SENTINEL' not in payload
        assert not any('/embeddings/' in name for name in archive.namelist())
        assert digest.encode() in payload
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    assert validate_docx_confidentiality(output)['passed']


def test_evidence_missing_date_is_not_replaced_with_generation_time():
    record = evidence_record({'sha256': 'b' * 64, 'date': 'secret arbitrary text'})
    assert record['collected_at'] is None
    assert record['source_id'] == 'sha256:' + 'b' * 64
