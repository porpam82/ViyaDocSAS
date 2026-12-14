"""Actual CFB/MSG and MIME parsing with synthetic mail, never client mail."""
from copy import deepcopy
from email.message import EmailMessage
import json
import struct
from zipfile import ZipFile

from lxml import etree

import pytest

from app.documents.ole import _compound_file
from app.platforms.sas94.evidence import analyze_sources, consolidate
from app.platforms.sas94.report import Resolver, generate_report, NS
from app.platforms.sas94.software_order import SoftwareOrderData, revise_software_order, _order_table
from app.documents.text_ranges import text_of
from tests.test_sas94_software_order import bundle, depot_fact


BODY = '''SAS Software Order

Order Summary

Order Number: TEST01
SAS Installation Key: PRIVATE_ORDER_KEY_123
Space Required for SAS Software Depot: 18.7GB
Date: October 07, 2026
License Expiration Date: January 01, 2027
________________________________
Information for Tech Support Site 12345678:
Site Name: Example Site
Do not export https://example.invalid/?token=PRIVATE_LINK_123
'''


def mail_bytes(body=BODY, kind='msg'):
    if kind == 'msg':
        # Reuse the existing three-stream CFB fixture writer and rename its
        # directory entries. The middle/left/right ordering stays valid.
        raw = bytearray(_compound_file([
            ('\1CompObj', body.encode('utf-16-le')),
            ('\1Ole', 'Date: Wed, 21 Oct 2026 09:00:00 +0000'.encode('utf-16-le')),
            ('\1Ole10Native', b'PRIVATE_HTML_NOT_READ')]))
        directory = (struct.unpack_from('<I', raw, 48)[0] + 1) * 512
        for index, name in enumerate(('__substg1.0_1000001F', '__substg1.0_007D001F', '__substg1.0_10130102'), 1):
            encoded = (name + '\0').encode('utf-16-le')
            offset = directory + index * 128
            raw[offset:offset + 64] = encoded.ljust(64, b'\0')
            struct.pack_into('<H', raw, offset + 64, len(encoded))
        return bytes(raw)
    msg = EmailMessage()
    msg['Date'] = 'Wed, 21 Oct 2026 09:00:00 +0000'
    msg.set_content(body)
    msg.add_attachment(b'PRIVATE_ATTACHMENT_NOT_READ', maintype='application', subtype='octet-stream', filename='private.bin')
    return msg.as_bytes()


def input_mail(tmp_path, body=BODY, kind='msg'):
    path = tmp_path / ('order.' + kind)
    path.write_bytes(mail_bytes(body, kind))
    return analyze_sources(path, client='Example Customer', environment='TEST')


@pytest.mark.parametrize('kind', ['msg', 'eml'])
def test_selected_mail_fields_have_body_provenance_without_secrets(tmp_path, kind):
    data = input_mail(tmp_path, kind=kind)
    assert data['sources'][0]['status'] == 'parsed'
    model = SoftwareOrderData(Resolver(data, {}))
    date = model.resolve('software_order.order_date')
    assert date['value'] == '2026-10-07'  # not the transport header Date
    assert date['sources'][0]['line'] == 8
    assert '/Order Summary/Date;' in date['sources'][0]['locator']
    assert date['sources'][0]['sha256']
    assert model.commercial_record('software_order.depot_space_required')['value'] == '18.7GB'
    assert model.resolve('software_order.depot_space_required')['value'] is None
    assert model.resolve('software_order.site_number')['value'] is None
    assert model.resolve('software_order.contracts_site_number')['value'] is None
    serialized = json.dumps(data) + json.dumps(model.page_mapping())
    assert 'PRIVATE_' not in serialized


def test_occupied_size_precedes_commercial_capacity_and_provisional_answer(tmp_path):
    licensed = bundle(tmp_path / 'sid')
    data = consolidate([licensed, input_mail(tmp_path)])
    data['facts'].append(depot_fact(data, '22G'))
    answers = {'software_order.depot_space_required':{'value':'20GB','provisional':True}}
    record = SoftwareOrderData(Resolver(data, answers)).resolve('software_order.depot_space_required')
    assert record['value'] == '22G (occupied)'
    assert record['provisional_answer_superseded'] is True
    assert record['status'] == 'confirmed' and not record.get('highlight')
    assert record['sources'][0]['command'] == ['du -sh /sas/depot']


@pytest.mark.parametrize('body', [BODY.replace('TEST01', 'OTHER01'), BODY.replace('12345678', '87654321')])
def test_wrong_order_or_technical_site_does_not_fill_commercial_fields(tmp_path, body):
    data = consolidate([bundle(tmp_path / 'sid'), input_mail(tmp_path, body)])
    model = SoftwareOrderData(Resolver(data, {}))
    assert model.resolve('software_order.order_date')['value'] is None
    assert model.resolve('software_order.depot_space_required')['value'] is None
    assert model.page_mapping()['excluded_order_mail_sources']


def test_partial_multiorder_mail_does_not_claim_full_coverage(tmp_path):
    data = consolidate([bundle(tmp_path / 'sid'), input_mail(tmp_path)])
    other = deepcopy(data['inventories']['licenses'][0])
    other.update(order_number='OTHER01', site_number='87654321')
    data['inventories']['licenses'].append(other)
    assert SoftwareOrderData(Resolver(data, {})).resolve('software_order.order_date')['value'] is None


def test_ambiguous_order_or_invalid_date_is_not_silently_used(tmp_path):
    bad = input_mail(tmp_path, BODY.replace('TEST01', 'TEST01\nOrder Number: OTHER01'))
    assert bad['sources'][0]['status'] == 'parser_error'
    data = input_mail(tmp_path, BODY.replace('October 07, 2026', '10/07/2026'))
    assert SoftwareOrderData(Resolver(data, {})).resolve('software_order.order_date')['value'] is None
    assert any(e['kind'] == 'order_email_field_unavailable' for e in data['events'])


def test_explicit_key_request_renders_original_value_only_in_document(tmp_path):
    data = consolidate([bundle(tmp_path / 'sid'), input_mail(tmp_path)])
    base, output = tmp_path / 'base.docx', tmp_path / 'included.docx'
    generate_report(data, base)
    result = revise_software_order(data, base, output, installation_key_email=tmp_path / 'order.msg')
    with ZipFile(output) as archive:
        table = _order_table(etree.fromstring(archive.read('word/document.xml')))
        cells = [r.findall('w:tc', NS) for r in table.findall('w:tr', NS)]
        target = next(c[1] for c in cells if text_of(c[0]) == 'SAS Installation Key:')
        assert text_of(target) == 'PRIVATE_ORDER_KEY_123'
    assert 'PRIVATE_ORDER_KEY_123' not in json.dumps(result) + json.dumps(data)
    field = next(f for f in result['page_mapping']['fields'] if f['field'] == 'software_order.installation_key')
    assert field['record']['status'] == 'confirmed'
    assert field['record']['value_storage'] == 'document_only'
    assert field['record']['sources'][0]['line'] == 6


@pytest.mark.parametrize('mismatch', ['order', 'site', 'changed_file'])
def test_explicit_key_request_rejects_wrong_context_or_changed_original(tmp_path, mismatch):
    body = BODY.replace('TEST01','OTHER01') if mismatch == 'order' else BODY.replace('12345678','87654321') if mismatch == 'site' else BODY
    data = consolidate([bundle(tmp_path / 'sid'), input_mail(tmp_path, body)])
    base, output = tmp_path / 'base.docx', tmp_path / 'included.docx'
    generate_report(data, base)
    if mismatch == 'changed_file':
        path = tmp_path / 'order.msg'
        path.write_bytes(path.read_bytes() + b'changed')
    with pytest.raises(ValueError):
        revise_software_order(data, base, output, installation_key_email=tmp_path / 'order.msg')
    assert not output.exists()
