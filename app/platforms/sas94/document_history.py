"""Original template page 6: document control, not SAS installation evidence."""
from copy import deepcopy
from datetime import date
import hashlib
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import table_span
from .parsers import safe_value
from .template import DEFAULT_TEMPLATE, load_contract

FIELDS = {
    'document.name': ('Document Name', 'SAS® 9.4 CustomerName - Environment - Post-Engagement Implementation Report v1.00; also the published filename stem.'),
    'document.author': ('Document Author', 'Explicit name supplied by the report owner; never a Linux/SAS account.'),
    'document.status': ('Status', 'Draft — for review, unless an explicit document-control status is supplied. Generation is not approval.'),
    'document.reviewers[].version': ('Reviewed version', 'Fixed report version 1.00, as requested by the document owner.'),
    'document.reviewers[].date': ('Review date', 'Default to the extraction month; highlight yellow for visual verification. This default is not proof of a completed review.'),
    'document.reviewers[].name': ('Reviewed By', 'Use the same name and source as Document Author, as requested by the document owner; this name mapping does not certify a completed review.'),
    'document.distribution[].version': ('Distributed version', 'Fixed report version 1.00, as requested by the document owner.'),
    'document.distribution[].date': ('Distribution date', 'Default to the extraction month; highlight yellow for visual verification. This default is not proof of delivery.'),
    'document.distribution[].recipient': ('Distributed To', 'Standard distribution list: SAS Project Team and (Customer) Project Team; no messages are sent.'),
}


def explicit_record(resolver, field):
    from .report import _source_record, ACCEPTED
    rule = FIELDS.get(field, ('', 'Explicit document-control input.'))[1]
    absent = {'value': None, 'status': 'not_found', 'method': 'unresolved',
              'sources': [], 'fact_ids': [], 'reason': rule}
    answer = resolver.manual.get(field)
    if answer is not None:
        if safe_value(answer) != answer:
            return dict(absent, reason='The answer or its attribution contains unsupported or sensitive content.')
        answer = answer if isinstance(answer, dict) else {'value': answer}
        if answer.get('value') not in (None, ''):
            return {'value': answer['value'], 'status': 'provided', 'method': 'manual', 'fact_ids': [],
                    'sources': [{'type': 'manual_answer', 'field': field,
                                 'provided_by': answer.get('provided_by', 'operator'),
                                 'provided_at': answer.get('provided_at', resolver.now),
                                 **answer.get('source', {})}], 'reason': rule}
    candidates = [f for f in resolver.facts if f.get('key') == field and f.get('status') in ACCEPTED
                  and f.get('evidence_class') in {'document_control', 'operator_assertion', 'manual_user', 'collection_execution'}
                  and f.get('value') not in (None, '')]
    values = {str(f['value']) for f in candidates}
    if len(values) > 1:
        return dict(absent, status='conflict', reason='Document-control records disagree; an explicit resolution is required.')
    if candidates:
        return _source_record(candidates[0]['value'], candidates, derivation=rule)
    conflicts = [f for f in resolver.facts if f.get('key') == field and f.get('status') == 'conflict']
    if conflicts:
        return dict(absent, status='conflict', sources=[f['source'] for f in conflicts],
                    reason='Conflicting document-control declarations; confirm the intended value.')
    return absent


def customer_record(resolver):
    for key in ('identity.report_name', 'identity.client'):
        record = resolver.pick(key)
        if record['status'] != 'not_found':
            return record
    return resolver.pick('identity.client')


def report_name(resolver):
    from .report import _source_record, _generated
    customer, environment = customer_record(resolver), resolver.pick('identity.environment')
    from .cover import environment_label
    # One normalization for both the displayed title and filesystem name.
    clean = lambda value: re.sub(r'\s+', ' ', re.sub(r'[\x00-\x1f/\\:*?"<>|]', '-', str(value))).strip(' .')
    value = f"SAS® 9.4 {clean(customer.get('value') or 'To be confirmed')} - {clean(environment_label(environment['value'], suffix=False)) if environment.get('value') else 'To be confirmed'} - Post-Engagement Implementation Report v1.00"
    if customer.get('value') is None or environment.get('value') is None:
        return _generated(value, 'Document name includes explicit missing-identity placeholders; verify the customer and environment.')
    return _source_record(value, [customer, environment], derivation=FIELDS['document.name'][1])


def report_filename(resolver):
    name = report_name(resolver).get('value')
    if not name:
        raise ValueError('A customer and environment are required for the report filename.')
    if len((name + '.docx').encode('utf-8')) > 255:
        raise ValueError('The report filename is too long; supply a shorter report customer/environment label.')
    return name + '.docx'


def collection_month(resolver):
    from .report import _generated
    record = explicit_record(resolver, 'document.collection_date') if 'document.collection_date' in resolver.manual else {'value': None, 'sources': [], 'fact_ids': []}
    if record.get('value') is None:
        observed = [f for f in resolver.facts if f.get('key') == 'document.collection_date'
                    and f.get('status') in {'confirmed', 'provided'} and f.get('value')]
        packages = resolver.bundle.get('collection_packages', [])
        dates = [(f['value'], f['source']) for f in observed]
        dates += [(p['collected_utc'], {'type': 'collection_manifest', **p, 'locator': 'collected_utc'})
                  for p in packages if p.get('collected_utc')]
        if dates:
            record = {'value': max(str(v) for v, _ in dates), 'sources': [s for _, s in dates], 'fact_ids': []}
    try:
        collected = date.fromisoformat(str(record.get('value'))[:10])
    except ValueError:
        return dict(record, value=None, status='not_found', reason='A recorded extraction date or explicit document.collection_date is required; file modification and analysis dates are not substitutes.')
    months = ('January February March April May June July August September October November December').split()
    result = _generated(f'{months[collected.month-1]} {collected.year}', 'Extraction-month default requested by the document owner; verify visually.')
    result.update(sources=record['sources'], fact_ids=record.get('fact_ids', []), method='derived',
                  raw_collection_date=record['value'], highlight=True, validation_status='pending_visual_review')
    return result


def distribution_recipients(resolver):
    from .report import _generated
    customer = customer_record(resolver)
    sas = _generated('SAS Project Team', FIELDS['document.distribution[].recipient'][1])
    client = dict(customer, value=str(customer['value']) + ' Project Team' if customer.get('value') else None,
                  status='generated' if customer.get('value') else customer['status'],
                  method='derived', derivation='Customer name plus the user-requested Project Team suffix; designated recipient, not evidence of delivery.')
    return [sas, client]


def resolve_history(resolver, field):
    from .report import _generated
    if field == 'document.name':
        return report_name(resolver)
    if field == 'document.reviewers[].name':
        return dict(explicit_record(resolver, 'document.author'), method='derived',
                    mapped_from='document.author', derivation=FIELDS[field][1])
    if field.endswith('.version'):
        return _generated('1.00', FIELDS[field][1])
    if field.endswith('.date'):
        return collection_month(resolver)
    if field == 'document.distribution[].recipient':
        rows = distribution_recipients(resolver)
        result = _generated('\n'.join(r['value'] or 'To be confirmed' for r in rows), FIELDS[field][1])
        return dict(result, rows=rows, sources=[s for r in rows for s in r['sources']])
    record = explicit_record(resolver, field)
    if record['status'] == 'not_found' and field == 'document.status':
        return _generated('Draft — for review', FIELDS[field][1])
    return record


def distribution_rows(resolver):
    return [{'document.distribution[].recipient': recipient,
             'document.distribution[].version': resolve_history(resolver, 'document.distribution[].version'),
             'document.distribution[].date': resolve_history(resolver, 'document.distribution[].date')}
            for recipient in distribution_recipients(resolver)]


def prepare_document_name(table):
    """Parameterize only the name value cell, retaining its original runs/style."""
    from .report import NS
    cell = table.findall('w:tr', NS)[1].findall('w:tc', NS)[1]
    paragraphs = cell.findall('.//w:p', NS)
    if len(paragraphs) != 1:
        raise ValueError('Unexpected document-name structure.')
    paragraph = paragraphs[0]
    replace_range(paragraph, 0, len(text_of(paragraph)), '{{document.name}}')


def history_mapping(resolver):
    return {'schema': 'sas94-page-mapping-v1', 'template_page': 6, 'section_id': 'document-history',
            'section': '1 Document History', 'language': 'en', 'template_tables': ['T02', 'T03', 'T04'],
            'generated_at': resolver.now, 'client': resolver.bundle.get('client'),
            'environment': resolver.bundle.get('environment'),
            'filename': report_filename(resolver),
            'distribution_rows': distribution_rows(resolver),
            'collector_rule': 'Ask Document author once during initial collection dialogue. Store document.author as manual evidence and document.collection_date from the collection UTC start. Use the extraction month as a yellow default, version 1.00 and the standard project-team distribution list; these are document defaults, not completed-event evidence.',
            'fields': [{'field': key, 'element': element, 'rule': rule, 'record': resolve_history(resolver, key)}
                       for key, (element, rule) in FIELDS.items()]}


def mapping_markdown(mapping):
    lines = ['# Original template page 6 — Document History', '',
             'Scope is identified by section and table labels. Generated-document page numbers can differ.', '',
             '| Field | Value | Status | Source / rule |', '|---|---|---|---|']
    for field in mapping['fields']:
        r = field['record']
        values = [field['element'], r['value'] if r['value'] is not None else 'To be confirmed',
                  r['status'], field['rule']]
        lines.append('| ' + ' | '.join(str(v).replace('|', '\\|').replace('\n', '<br>') for v in values) + ' |')
    lines += ['', mapping['collector_rule'], '',
              'Missing fields and extraction-month defaults remain yellow. Version 1.00 and the project-team list are requested defaults; they do not certify review or delivery. Actual source paths, hashes and attribution are retained in Page_06_Mapping.json.', '']
    return '\n'.join(lines)


def revise_document_history(bundle, base_docx, output_docx, *, manual_answers=None):
    from .evidence import validate_bundle
    from .report import NS, TAG, Resolver, _format_audit
    if not validate_bundle(bundle)['passed']:
        raise ValueError('Evidence validation failed.')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    contract = load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('The controlled template has changed.')
    with ZipFile(base_docx) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    with ZipFile(DEFAULT_TEMPLATE) as z:
        original = etree.fromstring(z.read('word/document.xml'))
    for name, digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('A required original resource differs: ' + name)
    xml = parts['word/document.xml']
    tree = etree.fromstring(xml)
    tables = tree.find('w:body', NS).findall('w:tbl', NS)
    prototypes = original.find('w:body', NS).findall('w:tbl', NS)
    resolver = Resolver(bundle, manual_answers)
    mapping = history_mapping(resolver)
    # Locate the three original tables by their exact header labels.
    headers = [('Document Details', ''), ('Version', 'Date ', 'Reviewed By'), ('Version', 'Date ', 'Distributed To')]
    changed = []
    for index, header in zip((1, 2, 3), headers):
        matches = [(i, t) for i, t in enumerate(tables)
                   if tuple(text_of(c) for c in t.findall('w:tr', NS)[0].findall('w:tc', NS)) == header]
        if len(matches) != 1:
            raise ValueError('Document History table identification is ambiguous.')
        position, table = matches[0]
        prototype = deepcopy(prototypes[index])
        if index == 1:
            prepare_document_name(prototype)
        rows, originals = table.findall('w:tr', NS), prototype.findall('w:tr', NS)
        if index == 3 and len(rows) in {2, 3}:
            if len(rows) == 2:
                table.append(deepcopy(originals[1]))
            rows = table.findall('w:tr', NS)
            originals = [originals[0], originals[1], originals[1]]
        elif len(rows) != len(originals):
            raise ValueError('Existing history has additional rows; preserve and review their record attribution before replacement.')
        for row_number, (row, ref) in enumerate(zip(rows, originals)):
            cells, source_cells = row.findall('w:tc', NS), ref.findall('w:tc', NS)
            if len(cells) != len(source_cells):
                raise ValueError('Document History cell structure differs from the template.')
            for cell, source_cell in zip(cells, source_cells):
                if not TAG.search(text_of(source_cell)):
                    continue
                replacement = deepcopy(source_cell)
                row.replace(cell, replacement)
                for paragraph in replacement.findall('.//w:p', NS):
                    text = text_of(paragraph)
                    for match in reversed(list(TAG.finditer(text))):
                        record = (distribution_rows(resolver)[row_number-1][match[1]] if index == 3 and row_number
                                  else resolve_history(resolver, match[1]))
                        value = str(record['value']) if record['value'] is not None else 'To be confirmed'
                        replace_range(paragraph, match.start(), match.end(), value.replace('{{', '{ {').replace('}}', '} }'))
                        if record.get('highlight'):
                            highlight_phrases(paragraph, value)
                    highlight_phrases(paragraph, 'To be confirmed')
        _format_audit([prototype], [table])
        changed.append(position)
    serialized = etree.tostring(tree, encoding='UTF-8')
    for index in sorted(changed, reverse=True):
        start, end = table_span(xml, index)
        a, b = table_span(serialized, index)
        xml = xml[:start] + serialized[a:b] + xml[end:]
    etree.fromstring(xml)
    parts['word/document.xml'] = xml
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'x', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return {'document': str(output.resolve()), 'page_mapping': mapping, 'validation': {
        'status': 'passed', 'changed_tables': ['T02', 'T03', 'T04'],
        'outside_history_tables_byte_identical': True, 'other_zip_members_byte_identical': True,
        'original_formatting_checked': True, 'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'pagination': 'Requires separate rendering; template page 6 is identified by its Document History section.'}}
