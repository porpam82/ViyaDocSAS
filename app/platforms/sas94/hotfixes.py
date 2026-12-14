"""Host-bound installed hotfix mapping and isolated revision of section 4.1.3."""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .engagement import missing
from .template import DEFAULT_TEMPLATE, load_contract

MISSING = 'To be confirmed'
CLASSES = {'installation_registry', 'formatted_registry'}


def combined(value, records, *, derivation=None):
    from .report import _source_record
    result = _source_record(value, records, derivation=derivation)
    result['fact_ids'] = list(dict.fromkeys(i for r in records for i in r.get('fact_ids', [])))
    return result


def catalog():
    data = json.loads((Path(__file__).with_name('assets') / 'hotfixes-standard.json').read_text())
    if data['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Hotfix standard text does not match the original template.')
    return data


class HotfixData:
    def __init__(self, resolver):
        self.r = resolver

    @staticmethod
    def same_registry(left, right):
        a, b = left.get('source', {}), right.get('source', {})
        same_id = bool(a.get('source_id') and a.get('source_id') == b.get('source_id'))
        # Old structured imports assigned IDs per projected record. New
        # captures share an ID, but neither form bypasses source coordinates.
        group = left.get('scope', {}).get('source_group')
        # Generated ViewRegistry output is identified by a command rather than
        # a file path, so its package source_group has no directory suffix.
        # Exact source identity, content hash and capture time still bind the
        # product and hotfix to the same output; a group alone is insufficient.
        return bool(group and group == right.get('scope', {}).get('source_group')
                    and left.get('scope', {}).get('host') == right.get('scope', {}).get('host')
                    and a.get('path') and a.get('path') == b.get('path')
                    and a.get('sha256') and a.get('sha256') == b.get('sha256')
                    and a.get('command') == b.get('command')
                    and (a.get('collected_at') or same_id)
                    and a.get('collected_at') == b.get('collected_at'))

    def product(self, row, host):
        """Join older Shell projections to their own registry product, never another tier."""
        from .report import ACCEPTED
        products = [p for p in self.r.rows('products', host)
                    if self.same_registry(p, row)
                    and p.get('product_id') == row.get('product_id')
                    and p.get('version') == row.get('version')
                    and (not row.get('platform') or p.get('platform') == row['platform'])]
        if any(p.get('status') not in ACCEPTED for p in products):
            return missing('The matching registry product requires validation.', 'conflict')
        names = {p['name'] for p in products if p.get('name')}
        direct = row.get('product_name') or row.get('product')
        if len(names) > 1 or (direct and names and direct not in names):
            return missing('Product names disagree within this registry identity.', 'conflict')
        if names:
            return combined(next(iter(names)), [self.r._row_value(p, 'name') for p in products if p.get('name')],
                                  derivation='Same registry source, host, product ID, version and recorded platform.')
        if direct:
            return self.r._first_row_value(row, ['product_name', 'product'])
        return missing('No readable product name in this registry; collect its matching product entry.')

    def entries(self, host):
        from .report import ACCEPTED
        result = []
        for row in self.r.rows('hotfixes', host):
            if row.get('evidence_class') not in CLASSES:
                continue
            if row.get('status') not in ACCEPTED:
                result.append({'product': missing('Unvalidated registry entry.', 'conflict'),
                               'number': missing('Unvalidated registry entry.', 'conflict'),
                               'source_record': row})
                continue
            number = self.r._first_row_value(row, ['hotfix_id', 'id'])
            if number.get('value') is None:
                number = missing('No individual hotfix ID; inspect the registry maintenance entry.')
            result.append({'product': self.product(row, host), 'number': number, 'source_record': row})
        return result

    def rows(self, host):
        groups = defaultdict(list)
        for i, entry in enumerate(self.entries(host)):
            # Keep every incomplete observation visible rather than silently dropping it.
            key = (entry['product'].get('value'), None if all(entry[k].get('value') for k in ('product', 'number')) else i)
            groups[key].append(entry)
        rows = []
        for (name, incomplete), entries in groups.items():
            if incomplete is not None:
                rows.append({'product': entries[0]['product'], 'hotfix_numbers': entries[0]['number']})
            else:
                numbers = sorted({str(e['number']['value']) for e in entries})
                rows.append({'product': combined(name, [e['product'] for e in entries]),
                             'hotfix_numbers': combined(', '.join(numbers), [e['number'] for e in entries],
                                 derivation='Distinct individual registry hotfix IDs for this host/product, sorted by ID.')})
        return sorted(rows, key=lambda r: ((r['product'].get('value') or MISSING).casefold(),
                                         r['hotfix_numbers'].get('value') or '')) or [
            {'product': missing('No host-bound installed hotfix evidence; collect registry.xml on this server.'),
             'hotfix_numbers': missing('Missing extraction is not proof that no hotfixes are installed.')}]

    def mapping(self):
        hosts = []
        for host in self.r.hosts or [{'hostname': 'unidentified'}]:
            name = host.get('hostname') or host.get('fqdn')
            entries = self.entries(name); rows = self.rows(name)
            hosts.append({'host': name, 'rows': rows, 'entries': entries,
                          'registry_observations': len(entries),
                          'distinct_hotfix_ids': len({e['number']['value'] for e in entries if e['number'].get('value')}),
                          'product_rows': len(rows),
                          'status': 'recorded' if entries and all(e[k].get('value') for e in entries for k in ('product', 'number')) else 'partial',
                          'field_statuses': dict(Counter(r[k]['status'] for r in rows for k in r))})
        return {'schema': 'sas94-page-mapping-v1', 'section_id': '4.1.3 SAS Product Hot Fixes installed',
                'language': 'en', 'generated_at': self.r.now, 'hosts': hosts, 'rule': catalog()['rule'],
                'standard_prose': {'source_template_sha256': catalog()['source_template_sha256'],
                                   'locator': 'word/document.xml body children 345 and 346'},
                'collection': 'Existing registry_xml / registry_xml_variant catalogue rules. Read the registry on every host. Join product displayname and maintenance id by source, host, product ID, version and platform. No additional question or SAS execution is required.',
                'limitations': ['Registry snapshots record installed hotfix identities; they do not establish application date, engagement timing or live operational state.',
                                'Downloaded hotfix containers, licence products and maintenance-release entries are not installed hotfix evidence.'],
                'source_catalog': self.r.bundle.get('sources', [])}


def restore_paragraph(node, original_index):
    prototype = etree.fromstring(catalog()['paragraphs'][str(original_index)].encode())
    node.clear(); node.attrib.update(prototype.attrib); node.extend(deepcopy(list(prototype)))


def fill_table(rows):
    from .report import NS, TAG
    table = etree.fromstring(catalog()['table_xml'].encode())
    proto = table.findall('w:tr', NS)[1]; position = table.index(proto); table.remove(proto)
    for i, values in enumerate(rows):
        row = deepcopy(proto)
        for mark in row.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS):
            mark.getparent().remove(mark)
        for p in row.findall('.//w:p', NS):
            for match in reversed(list(TAG.finditer(text_of(p)))):
                value = values[match[1].rsplit('.', 1)[-1]].get('value') or MISSING
                replace_range(p, match.start(), match.end(), str(value).replace('{{', '{ {').replace('}}', '} }'))
            highlight_phrases(p, MISSING)
        table.insert(position + i, row)
    return table


def revise_hotfixes(bundle, base_docx, output_docx):
    from .report import Resolver, NS, _format_audit
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']:
        raise ValueError('Invalid evidence bundle.')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    contract = load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('Controlled template changed.')
    with ZipFile(base_docx) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    for name, digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('Original formatting resource differs: ' + name)
    before = parts['word/document.xml']; tree = etree.fromstring(before)
    body = tree.find('w:body', NS); nodes = list(body)
    start = next(i for i, n in enumerate(nodes) if text_of(n).strip() == 'Configuration Details')
    positions = [i for i in range(start + 1, len(nodes))
                 if nodes[i].tag.endswith('}p') and text_of(nodes[i]).startswith('SAS Product Hot Fixes installed (')]
    model = HotfixData(Resolver(bundle, {})); hosts = model.r.hosts or [{'hostname': 'unidentified'}]
    if len(positions) != len(hosts):
        raise ValueError('Hotfix section count does not match source hosts.')
    changes = []; prototypes = []
    hosts = model.r.chapter_hosts([text_of(nodes[i]) for i in positions])
    for index, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        if name != 'unidentified' and not any(h and '(' + h + '):' in text_of(nodes[index]) for h in [name, host.get('fqdn')]):
            raise ValueError('Hotfix heading does not identify the expected host.')
        if not nodes[index + 4].tag.endswith('}tbl') or not text_of(nodes[index + 5]).startswith('Key Configuration Files ('):
            raise ValueError('Unexpected hotfix section layout.')
        if [text_of(c) for c in nodes[index + 4].findall('w:tr', NS)[0].findall('w:tc', NS)] != ['SAS Product', 'Hot fix Numbers']:
            raise ValueError('Unexpected hotfix table headers.')
        for offset, original in [(1, 345), (2, 346)]:
            restore_paragraph(nodes[index + offset], original); changes.append(index + offset)
            prototypes.append(etree.fromstring(catalog()['paragraphs'][str(original)].encode()))
        table = fill_table(model.rows(name)); body.replace(nodes[index + 4], table); nodes[index + 4] = table
        changes.append(index + 4); prototypes.append(etree.fromstring(catalog()['table_xml'].encode()))
    audit = _format_audit(prototypes, [nodes[i] for i in changes])
    serialized = etree.tostring(tree, encoding='UTF-8')
    oldspans = body_child_spans(before); newspans = body_child_spans(serialized); final = before
    for i in sorted(changes, reverse=True):
        a, b = oldspans[i]; c, d = newspans[i]; final = final[:a] + serialized[c:d] + final[b:]
    etree.fromstring(final); finalspans = body_child_spans(final)
    if len(oldspans) != len(finalspans) or any(before[a:b] != final[c:d] for i, ((a, b), (c, d)) in enumerate(zip(oldspans, finalspans)) if i not in changes):
        raise ValueError('XML outside the hotfix section changed.')
    parts['word/document.xml'] = final; output.parent.mkdir(parents=True, exist_ok=True)
    from ...documents.integrity import write_docx
    write_docx(parts, output)
    return {'document': str(output.resolve()), 'page_mapping': model.mapping(),
            'validation': {'status': 'passed', 'changed_body_indices': changes,
                           'other_body_xml_byte_identical': True, 'other_zip_members_byte_identical': True,
                           'formatting': audit, 'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}


def mapping_markdown(mapping):
    cell = lambda v: str(v).replace('|', '\\|').replace('\n', '<br>')
    lines = ['# SAS Product Hot Fixes installed — mapping', '', mapping['rule'], '', mapping['collection'], '']
    for host in mapping['hosts']:
        lines += ['## ' + host['host'], '', '| SAS Product | Hot fix Numbers | Sources |', '|---|---|---|']
        for row in host['rows']:
            sources = list({(s.get('path', ''), s.get('locator', ''), s.get('line')) for r in row.values() for s in r.get('sources', [])})
            source_text = '; '.join(f'{p}: {loc}, line {line or "not recorded"}' for p, loc, line in sorted(sources, key=str))
            lines.append('| ' + ' | '.join(map(cell, (row['product'].get('value') or MISSING, row['hotfix_numbers'].get('value') or MISSING, source_text))) + ' |')
        lines += ['', f"Status: {host['status']}; registry observations: {host['registry_observations']}; distinct hotfix IDs: {host['distinct_hotfix_ids']}.", '']
    return '\n'.join(lines + mapping['limitations'] + [''])
