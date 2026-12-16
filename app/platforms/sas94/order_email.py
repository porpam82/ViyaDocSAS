"""Selected commercial fields from SAS order mail; no attachments or keys.

MSG uses the existing olefile dependency. Only its Unicode plain-body stream
is opened. EML uses the standard library and requires a plain-text body. Raw
mail, transport headers, links and recipient/contact details never leave here.
"""
from datetime import date
from email import policy
from email.parser import BytesParser
import io
import re

import olefile

MAX_BODY = 2 * 1024 * 1024
MSG_BODY = '__substg1.0_1000001F'


def _body(raw, filename):
    if filename.lower().endswith('.msg'):
        with olefile.OleFileIO(io.BytesIO(raw), raise_defects=olefile.DEFECT_INCORRECT) as msg:
            if not msg.exists(MSG_BODY) or msg.get_size(MSG_BODY) > MAX_BODY:
                raise ValueError('MSG requires a bounded Unicode plain-text body')
            return msg.openstream(MSG_BODY).read().decode('utf-16-le').rstrip('\x00'), 'msg:' + MSG_BODY
    message = BytesParser(policy=policy.default).parsebytes(raw)
    for index, part in enumerate(message.walk()):
        if index >= 1000:
            raise ValueError('Too many mail parts')
    body = message.get_body(preferencelist=('plain',))
    if body is None:
        raise ValueError('A plain-text order-mail body is required')
    content = body.get_payload(decode=True)
    if content is None or len(content) > MAX_BODY:
        raise ValueError('Mail body exceeds the selected-body limit')
    index = next(i for i, part in enumerate(message.walk()) if part is body)
    try:
        return content.decode(body.get_content_charset() or 'ascii'), f'eml:part[{index}]/text/plain'
    except LookupError as exc:
        raise ValueError('Unsupported mail charset') from exc


def _date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        match = re.fullmatch(r'([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4})', value)
        if not match:
            return None
        months = 'january february march april may june july august september october november december'.split()
        if match[1].lower() not in months:
            return None
        try:
            return date(int(match[3]), months.index(match[1].lower()) + 1, int(match[2])).isoformat()
        except ValueError:
            return None


def _summary(body):
    lines = body.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().casefold() in {'order summary', 'renewal order summary'}]
    if len(starts) != 1 or not re.search(r'(?i)SAS.*Software (?:Licen[cs]e Renewal )?Order', body):
        raise ValueError('Expected one SAS Software Order Summary')
    start = starts[0]
    # The summary ends at its next visual separator or the technical-site block.
    summary = []
    for index in range(start + 1, min(len(lines), start + 80)):
        line = lines[index].strip()
        if re.fullmatch(r'[_=-]{3,}', line) or re.match(r'(?i)Information for Tech Support Site\b', line):
            break
        label, separator, value = line.partition(':')
        if separator:
            summary.append((index + 1, label.strip(), value.strip()))
    orders = {value for _, label, value in summary if label.casefold() == 'order number'
              and re.fullmatch(r'[A-Za-z0-9-]{3,32}', value)}
    if len(orders) != 1:
        raise ValueError('Order-mail summary has no unambiguous order number')
    order = next(iter(orders))
    sites = [(i + 1, match[1]) for i, line in enumerate(lines)
             if (match := re.fullmatch(r'\s*Information for Tech Support Site\s+(\d+):\s*', line, re.I))]
    context = {'order_number': order, 'technical_support_sites': sorted({value for _, value in sites})}
    return summary, context, sites


def installation_key_for_document(raw, filename):
    """Read only on explicit document-generation request; never a fact export."""
    body, location = _body(raw, filename)
    summary, context, _ = _summary(body)
    matches = [(line, label, value) for line, label, value in summary
               if label.casefold() in {'sas installation key', 'installation key'}]
    if len(matches) != 1:
        raise ValueError('Expected exactly one Installation Key in the selected order summary')
    line, label, value = matches[0]
    if not value or len(value) > 512 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('Installation Key has unsupported text; no document generated')
    return value, context, {'line': line, 'locator': f'{location}/Order Summary/{label}; decoded-body-line:{line}'}


def parse_order_email(raw, out, filename):
    from .parsers import safe_value
    body, location = _body(raw, filename)
    summary, context, sites = _summary(body)
    out.source.update(mail_body_location=location, order_context=context,
                      raw_mail_exported=False, attachments_opened=False)
    selected = {
        'order number': 'order_number', 'date': 'order_date',
        'space required for sas software depot': 'depot_space_required',
        'license expiration date': 'expiration_date',
        'site number': 'site_number', 'contracts site number': 'contracts_site_number',
        'contract site number': 'contracts_site_number',
    }
    for line, label, value in summary:
        field = selected.get(label.casefold())
        if field is None:
            continue
        if field in {'order_date', 'expiration_date'}:
            value = _date(value)
        elif field == 'depot_space_required':
            value = value if re.fullmatch(r'\d+(?:\.\d+)?\s*(?:[KMGT]i?B)', value, re.I) else None
        elif field.endswith('site_number'):
            value = value if re.fullmatch(r'\d{3,20}', value) else None
        value = safe_value(value)
        if value is None:
            out.event('order_email_field_unavailable', line=line, field=field)
            continue
        out.fact('software_order.' + field, value, host=None, line=line,
                 locator=f'{location}/Order Summary/{label}; decoded-body-line:{line}',
                 evidence_class='software_order', order_context=context)
    from .commercial_sites import site_fields
    lines = body.splitlines()
    for line, site in sites:
        pairs = [('Technical Support Site Number', site, line)]
        for number in range(line, min(line + 128, len(lines))):
            text = lines[number].strip()
            if re.match(r'(?i)Information for Tech Support Site\b|^[_=-]{3,}$', text):
                break
            label, sep, value = text.partition(':')
            if sep:
                pairs.append((label, value.strip(), number + 1))
        for field, number in site_fields(context['order_number'], site, pairs):
            out.fact('inventory.order_site_field', field, host=None, line=number,
                     locator=f"{location}/Tech Support Site {site}/{field['field']}",
                     evidence_class='software_order', order_context=context)
        out.fact('software_order.technical_support_site', site, host=None, line=line,
                 locator=f'{location}/Information for Tech Support Site; decoded-body-line:{line}',
                 evidence_class='software_order', order_context=context)
    out.event('order_email_scope', detail='Only selected order-summary and technical-site labels are exported; mail Date headers, keys, links, contacts and attachments are excluded.')
