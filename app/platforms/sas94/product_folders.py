"""Literal template prose and section boundaries for Product Bundle folders."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of
from ...documents.word import body_child_spans
from .template import DEFAULT_TEMPLATE, load_contract


def catalog():
    data = json.loads((Path(__file__).with_name('assets') / 'product-folders-standard.json').read_text())
    if data['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Product folders original-template identity changed.')
    return data


def restore_intro(node):
    original = etree.fromstring(catalog()['paragraph_xml'].encode())
    node.clear(); node.attrib.update(original.attrib); node.extend(deepcopy(list(original)))


def mapping(resolver):
    hosts = []
    for host in resolver.hosts or [{'hostname': 'unidentified'}]:
        name = host.get('hostname') or host.get('fqdn')
        rows = resolver.row_items({'table': 12, 'kind': 'installation_folders'}, {'host': name})
        hosts.append({'host': name, 'rows': rows, 'product_folder_rows': len(rows)})
    return {'section_id': '4.1.2 SAS Product Bundle installation folders', 'language': 'en',
            'standard': catalog(), 'hosts': hosts,
            'collection': 'Existing host-bound registry.xml product displayname and location fields; no extra collector question.',
            'rule': 'Static text and section elements must match the original table-based template. Only evidenced dynamic cells and host identity vary. No additional prose without an explicit owner instruction.'}


def revise_product_folders(bundle, base_docx, output_docx):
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
    positions = [i for i in range(start + 1, len(nodes)) if text_of(nodes[i]).startswith('SAS Product Bundle installation folders (')]
    resolver = Resolver(bundle, {}); hosts = resolver.hosts or [{'hostname': 'unidentified'}]
    if len(positions) != len(hosts):
        raise ValueError('Product folder sections do not match source hosts.')
    changed = []; removed = []; prototypes = []; checks = []
    for index, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        if name != 'unidentified' and not any(h and '(' + h + '):' in text_of(nodes[index]) for h in [name, host.get('fqdn')]):
            raise ValueError('Product folder heading does not identify the expected host.')
        if text_of(nodes[index + 2]) or not nodes[index + 3].tag.endswith('}tbl'):
            raise ValueError('Unexpected original section structure.')
        following = next(i for i in range(index + 4, len(nodes)) if text_of(nodes[i]).startswith('SAS Product Hot Fixes installed ('))
        extra = nodes[index + 4:following]
        prefixes = ('SAS installation folder:', 'SAS Product installation folder:', 'SAS configuration folder:')
        if extra and (len(extra) != 3 or not all(n.tag.endswith('}p') and text_of(n).startswith(p) for n, p in zip(extra, prefixes))):
            raise ValueError('Unrecognized content between original sections; do not remove it automatically.')
        removed.extend(range(index + 4, following))
        restore_intro(nodes[index + 1]); changed.append(index + 1)
        prototypes.append(etree.fromstring(catalog()['paragraph_xml'].encode()))
        table = nodes[index + 3]; rows = table.findall('w:tr', NS)
        if [text_of(c) for c in rows[0].findall('w:tc', NS)] != ['SAS Product Bundle', 'Installation Folder']:
            raise ValueError('Unexpected original table headers.')
        prototypes.append(deepcopy(table))
        expected = resolver.row_items({'table': 12, 'kind': 'installation_folders'}, {'host': name})
        expected_values = [tuple(str(v.get('value') or 'To be confirmed') for v in r.values()) for r in expected]
        actual_values = [tuple(text_of(c).replace('Por confirmar', 'To be confirmed') for c in r.findall('w:tc', NS)) for r in rows[1:]]
        if Counter(actual_values) != Counter(expected_values or [('To be confirmed', 'To be confirmed')]):
            raise ValueError('Existing product/folder cells do not match the evidence; review their values first.')
        ordered = sorted(rows[1:], key=lambda r: tuple(text_of(c).casefold() for c in r.findall('w:tc', NS)))
        for row in rows[1:]:
            table.remove(row)
        for row in ordered:
            table.append(row)
        changed.append(index + 3)
        checks.append({'host': name, 'product_folder_rows': len(rows) - 1, 'all_cell_values_preserved': True,
                       'static_paragraph_exact_original': text_of(nodes[index + 1]) == text_of(etree.fromstring(catalog()['paragraph_xml'].encode()))})
    audit = _format_audit(prototypes, [nodes[i] for i in changed])
    serialized = etree.tostring(tree, encoding='UTF-8')
    oldspans = body_child_spans(before); newspans = body_child_spans(serialized); final = before
    for i in sorted(changed + removed, reverse=True):
        a, b = oldspans[i]; c, d = newspans[i]
        final = final[:a] + (b'' if i in removed else serialized[c:d]) + final[b:]
    etree.fromstring(final); finalspans = body_child_spans(final)
    retained = [i for i in range(len(oldspans)) if i not in removed]
    if len(retained) != len(finalspans):
        raise ValueError('Unexpected body structure change.')
    for i, (c, d) in zip(retained, finalspans):
        a, b = oldspans[i]
        if i not in changed and before[a:b] != final[c:d]:
            raise ValueError('Content outside Product Bundle folders changed.')
    parts['word/document.xml'] = final; output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'x', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return {'document': str(output.resolve()), 'page_mapping': mapping(resolver),
            'validation': {'status': 'passed', 'hosts': checks, 'changed_original_body_indices': changed,
                           'removed_original_body_indices': removed, 'other_body_xml_byte_identical': True,
                           'other_zip_members_byte_identical': True, 'formatting': audit,
                           'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}
