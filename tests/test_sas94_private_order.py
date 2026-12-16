"""Private T05 fragment and disclosure controls. All inputs are synthetic."""
from dataclasses import replace
from hashlib import sha256
import json
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.confidentiality import validate_docx_confidentiality
from app.documents.text_ranges import replace_range, text_of
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.private_order import (
    FIELD, PrivateSOI, _screen, populate_private_field, resolve_private_soi, validate_key_scope,
)
from app.platforms.sas94.report import NS, Resolver
from app.platforms.sas94.software_order import SoftwareOrderData, _order_table
from app.platforms.sas94.template import DEFAULT_TEMPLATE
from tests.test_sas94_general_summary import sample

SYNTHETIC = 'TEST-ONLY-1234'
ROW = '<tr><td>SAS Installation Key:</td><td>' + SYNTHETIC + '</td></tr>'


def private_source(tmp_path, row=ROW):
    raw = ('<table><tr><td>Order Number:</td><td>ORDERA</td></tr>\n' + row +
           '\n<tr><td>Password:</td><td>OTHER_SECRET</td></tr></table>\n').encode()
    original = tmp_path / 'soi.html'
    original.write_bytes(raw)
    derivative = tmp_path / 'install_doc/ORDERA/soi.html'
    derivative.parent.mkdir(parents=True)
    derivative.write_bytes(_screen(raw))
    media = analyze_sources(derivative, client='Example', environment='TEST')
    bundle = consolidate([sample(), media])
    source = next(s for s in bundle['sources'] if s['path'].endswith('/soi.html'))
    assert SYNTHETIC not in json.dumps(bundle) and b'OTHER_SECRET' not in derivative.read_bytes()
    return Resolver(bundle, {}), PrivateSOI(original, 'Example', 'TEST', source['id'], sha256(raw).hexdigest())


def order_fragment(record):
    with ZipFile(DEFAULT_TEMPLATE) as z:
        root = etree.fromstring(z.read('word/document.xml'))
    body = root.find('w:body', NS)
    table = _order_table(root)
    body[:] = [table]
    paragraph, = [p for p in table.findall('.//w:p', NS) if text_of(p) == '{{' + FIELD + '}}']
    replace_range(paragraph, 0, len(text_of(paragraph)), record['value'])
    entry = dict(record, field=FIELD, paragraph_xpath=root.getroottree().getpath(paragraph),
                 rendered=record['value'])
    return {'word/document.xml': etree.tostring(root)}, [entry]


def test_document_only_key_and_unrelated_secrets(tmp_path, capsys):
    resolver, selected = private_source(tmp_path)
    value, resolver.private_order_record = resolve_private_soi(resolver, selected)
    assert value == SYNTHETIC
    model = SoftwareOrderData(resolver)
    parts, fields = order_fragment(model.resolve(FIELD))
    checks = populate_private_field(parts, fields, value)
    assert checks[0]['rendered'] == value and fields[0]['rendered'] != value
    assert parts['word/document.xml'].count(value.encode()) == 1
    assert b'OTHER_SECRET' not in parts['word/document.xml']
    assert validate_docx_confidentiality(parts)['passed']
    assert value not in json.dumps([model.page_mapping(), fields]) + str(capsys.readouterr())
    for xml in [b'<root>TEST-ONLY-1234</root>', b'<root><a>TEST-</a><b>ONLY-1234</b></root>',
                b'<root label="TEST-ONLY-1234"/>']:
        with pytest.raises(ValueError, match='scope'):
            validate_key_scope({**parts, 'docProps/custom.xml': xml}, value)
    with pytest.raises(ValueError):
        validate_docx_confidentiality({**parts, 'word/footer1.xml': b'<root>password=OTHER_SECRET</root>'})
    with pytest.raises(ValueError):
        validate_key_scope({'word/document.xml': parts['word/document.xml'].replace(
            b'SAS Installation Key:', b'Site Name:')}, value)


@pytest.mark.parametrize('change', ['client', 'environment', 'source_id', 'original_sha256',
                                    'order', 'derivative', 'source_hash', 'other_order'])
def test_private_binding_rejects_mismatch(tmp_path, change):
    resolver, selection = private_source(tmp_path)
    if change in {'order', 'other_order'}:
        installed = SoftwareOrderData(resolver).installed[0]
        if change == 'other_order':
            resolver.facts.append(dict(installed, value='ANOTHER'))
        else:
            installed['value'] = 'ANOTHER'
    elif change == 'derivative':
        next(s for s in resolver.bundle['sources'] if s['id'] == selection.source_id)['sha256'] = '0'*64
    elif change == 'source_hash':
        next(f for f in resolver.facts if f['source']['source_id'] == selection.source_id)['source']['sha256'] = '0'*64
    else:
        selection = replace(selection, **{change: 'unrelated'})
    with pytest.raises(ValueError, match='scope'):
        resolve_private_soi(resolver, selection)


def test_missing_or_duplicate_key_cannot_supply_a_value(tmp_path):
    resolver, selection = private_source(tmp_path, '')
    value, record = resolve_private_soi(resolver, selection)
    assert value is None and record['status'] == 'not_found'
    resolver, selection = private_source(tmp_path / 'install_doc', ROW + ROW)
    with pytest.raises(ValueError):
        resolve_private_soi(resolver, selection)
