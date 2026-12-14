"""Evidence-backed installation folders and literal original template prose.

The installed-product inventory is deliberately broader than this presentation:
an update can be installed without an independently recorded folder. Omitting
that optional folder row must never remove the installed-product observation.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of
from ...documents.word import body_child_spans
from .template import DEFAULT_TEMPLATE, load_contract


def normalized_installation_path(value):
    """Normalize spelling only; never resolve links or invent an absolute base.

The original template permits explicitly recorded partial registry paths.
Parent components are retained because resolving ``..`` across a symbolic link
without filesystem evidence can change the destination.
"""
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if (any(ord(char) < 32 for char in value)
            or value.casefold() in {'to be confirmed', 'por confirmar', 'unknown',
                                   'none', 'null', 'n/a', 'not applicable'}
            or re.search(r'\$\{|\$[A-Za-z_]|@[^/@]+@|%[A-Za-z_][A-Za-z0-9_]*%|[<>]', value)
            or re.search(r'\[(?:redacted|withheld)', value, re.I)
            or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*://', value)):
        return None
    if re.match(r'^[A-Za-z]:[/\\]', value) or value.startswith('\\\\'):
        return str(PureWindowsPath(value))
    if '\\' in value or not (value.startswith('/') or '/' in value):
        return None
    return str(PurePosixPath(re.sub(r'/+', '/', value)))


EMPTY_FOLDERS = 'No independent installation folders were verified for the recorded products.'


class ProductFolderData:
    """One folder presentation contract shared by generation and its mapping."""

    def __init__(self, resolver):
        self.r = resolver

    @staticmethod
    def _required(row):
        # An optional inventory member is not mandatory merely because the
        # template column itself is required. Only an explicit requirement can
        # keep a missing product-specific location in the technical table.
        return row.get('installation_location_required') is True

    @staticmethod
    def _legacy_keys(host, product, location):
        """Preserve edits made before presentation filtering/deduplication.

        These are the exact generic row identities previously published by the
        Word renderer. They are aliases only; new identities do not depend on
        observed values changing after an explicit manual answer.
        """
        from .report import _printable
        prefix = 'servers[].installation_folders.item.'
        values = {prefix + 'product_bundle': product, prefix + 'installation_folder': location}
        known = {key: record['value'] for key, record in values.items() if record.get('value') is not None}
        sources = [source for record in values.values() for source in record.get('sources', [])]
        coordinates = sorted({(source.get('relative_path') or source.get('path') or '',
                               source.get('locator') or '', _printable(source.get('command') or ''))
                              for source in sources})
        keys = []
        for rule in load_contract()['table_rules']:
            if rule['kind'] != 'installation_folders':
                continue
            identity = {'template_family': 'installation_folders', 'template_table': rule['table'],
                        'host': host, 'license_site': None, 'known_values': known,
                        'source_coordinates': coordinates}
            keys.append(hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20])
        return keys

    def _manual_location(self, key, location, aliases, field):
        """An existing optional-row answer is resolved before row eligibility."""
        from .report import _missing
        selected = [alias for alias in dict.fromkeys(aliases) if alias in self.r.manual]
        if key in self.r.manual or len(selected) <= 1:
            record = self.r.manual_record(key, location, field=field, aliases=selected)
            if key in self.r.manual and selected:
                record = dict(record, superseded_alias_resolutions=[
                    {'answer_key': alias, 'record': self.r.manual_record(alias, location, field=field)}
                    for alias in selected])
        else:
            decisions = [self.r.manual_record(alias, location, field=field) for alias in selected]
            signatures = {(json.dumps(item.get('value'), sort_keys=True), item.get('status') == 'conflict')
                          for item in decisions}
            if len(signatures) > 1:
                record = dict(_missing('Conflicting historical answers require an explicit row resolution.'),
                              status='conflict', highlight=True, sources=location.get('sources', []),
                              fact_ids=location.get('fact_ids', []),
                              resolution={'type': 'conflicting_historical_row_answers', 'previous': deepcopy(location),
                                          'answers': list(zip(selected, decisions))})
            else:
                record = self._combined(decisions)
                record['historical_answer_resolutions'] = list(zip(selected, decisions))
        return dict(record, answer_key=key, answer_key_aliases=list(dict.fromkeys(aliases)))

    def entries(self, host):
        from .report import ACCEPTED, _missing, scoped_answer_key
        result = []
        prepared = []
        groups = {}
        field = 'servers[' + host + '].installation_folders.item.installation_folder'
        for row in self.r.rows('products', host):
            product = self.r._row_value(row, 'name')
            location = self.r._row_value(row, 'installation_path')
            identity = [host, 'installation_folders', row.get('product_id') or product.get('value'),
                        product.get('value'), row.get('version'), row.get('installation_variant'),
                        normalized_installation_path(location.get('value')) or location.get('value')]
            key = scoped_answer_key(field, identity)
            entry = {'row': row, 'product': product, 'location': location, 'key': key}
            prepared.append(entry)
            groups.setdefault(key, []).append(entry)
        for entry in prepared:
            row, product, location, key = (entry[name] for name in ('row', 'product', 'location', 'key'))
            group = groups[key]
            grouped_product = self._combined([item['product'] for item in group])
            grouped_location = self._combined([item['location'] for item in group])
            normalized_group_path = normalized_installation_path(grouped_location.get('value'))
            if normalized_group_path:
                grouped_location['value'] = normalized_group_path
            legacy_ids = [value for item in group for value in
                          self._legacy_keys(host, item['product'], item['location'])]
            legacy_ids += self._legacy_keys(host, grouped_product, grouped_location)
            aliases = [field + '@row:' + value for value in legacy_ids]
            product_field = field.rsplit('.', 1)[0] + '.product_bundle'
            product_key = product_field + '@row:' + key.split('@row:', 1)[1]
            product = self._manual_location(product_key, product,
                [product_field + '@row:' + value for value in legacy_ids], product_field)
            location = self._manual_location(key, location, aliases, field)
            normalized = normalized_installation_path(location.get('value'))
            reason = None
            if row.get('independent_installation_directory') is False and location.get('method') != 'manual':
                reason = 'no_independent_installation_directory'
            elif product.get('value') is None or product.get('status') not in ACCEPTED:
                reason = 'unresolved_product_identity'
            elif location.get('status') not in ACCEPTED or normalized is None:
                reason = 'no_reliable_installation_location'
            required = self._required(row)
            if reason:
                # Keep the actual evidence and reason in the mapping, rather
                # than putting diagnostic text into the Installation Folder.
                if required:
                    location = dict(_missing('Required installation location is unresolved.'),
                                    sources=location.get('sources', []),
                                    fact_ids=location.get('fact_ids', []),
                                    answer_key=key, answer_key_aliases=aliases,
                                    candidate_record=location, highlight=True,
                                    requirement='mandatory_installation_location')
                result.append({'product': product, 'location': location,
                               'required': required, 'visible': required,
                               'reason': reason, 'source_record': row})
                continue
            if normalized != location['value']:
                location = dict(location, value=normalized, raw_value=location['value'],
                                method='derived', derivation='Lexical path normalization; no filesystem or base-directory inference.')
            result.append({'product': product, 'location': location,
                           'required': required, 'visible': True, 'reason': None,
                           'source_record': row})
        return result

    @staticmethod
    def _combined(records):
        record = deepcopy(records[0])
        record['sources'] = []
        record['fact_ids'] = []
        for original in records:
            for source in original.get('sources', []):
                if source not in record['sources']:
                    record['sources'].append(source)
            for fact in original.get('fact_ids', []):
                if fact not in record['fact_ids']:
                    record['fact_ids'].append(fact)
            for audit in original.get('naming_audit', []):
                if audit not in record.setdefault('naming_audit', []):
                    record['naming_audit'].append(deepcopy(audit))
        aliases = list(dict.fromkeys(alias for original in records
                                    for alias in original.get('answer_key_aliases', [])))
        if aliases:
            record['answer_key_aliases'] = aliases
        resolutions = [deepcopy(original['resolution']) for original in records if original.get('resolution')]
        if resolutions:
            record['supporting_resolutions'] = resolutions
        return record

    def rows(self, host):
        from .report import _missing
        from .product_names import normalize_product_record
        observed = self.entries(host)
        if not observed:
            # No inventory is a collection gap, not proof that this server has
            # no product directories. Only known optional members may vanish.
            gap = dict(_missing('No host-bound installed-product inventory was supplied.'),
                       highlight=True, requirement='mandatory_product_inventory')
            return [{'product_bundle': deepcopy(gap), 'installation_folder': deepcopy(gap)}]
        groups = {}
        for index, entry in enumerate(observed):
            if not entry['visible']:
                continue
            # Resolve persisted edits using the original identity before applying
            # presentation aliases. The installed/licensed inventories stay raw.
            entry = dict(entry, product=normalize_product_record(entry['product']))
            source = entry['source_record']
            product = entry['product'].get('value')
            location = entry['location'].get('value')
            # Registry target-platform codes are not independent installation
            # variants when they resolve to the same product and folder.
            # Preserve explicitly declared installed variants and versions.
            identity = source.get('product_id') or product
            variant = (source.get('version'), source.get('installation_variant'))
            key = (identity, product, location, variant) if product and location else ('unresolved', index)
            groups.setdefault(key, []).append(entry)
        rows = []
        for entries in groups.values():
            product = self._combined([entry['product'] for entry in entries])
            location = self._combined([entry['location'] for entry in entries])
            source_rows = [entry['source_record'] for entry in entries]
            for record in (product, location):
                record['supporting_product_records'] = source_rows
                record['presentation_rule'] = 'same_host_product_normalized_folder_and_installed_variant'
            rows.append({'product_bundle': product, 'installation_folder': location})
        return sorted(rows, key=lambda row: (
            str(row['product_bundle'].get('value') or '').casefold(),
            str(row['installation_folder'].get('value') or '').casefold(),
            str(row['product_bundle'].get('value') or ''),
            str(row['installation_folder'].get('value') or '')))

    def row_items(self, host):
        return [{'servers[].installation_folders.item.' + key: record
                 for key, record in row.items()} for row in self.rows(host)]

    def mapping(self):
        hosts = []
        for host in self.r.hosts or [{'hostname': 'unidentified'}]:
            name = host.get('hostname') or host.get('fqdn')
            entries = self.entries(name)
            rows = self.row_items(name)
            hosts.append({'host': name, 'rows': rows, 'product_folder_rows': len(rows),
                          'product_observations': len(entries),
                          'inventory_status': 'observed' if entries else 'missing_required_inventory',
                          'omitted_optional': [entry for entry in entries if not entry['visible']],
                          'mandatory_gaps': [entry for entry in entries if entry['required'] and entry['reason']],
                          'entries': entries})
        return {'section_id': '4.1.2 SAS Product Bundle installation folders', 'language': 'en',
                'standard': catalog(), 'hosts': hosts,
                'collection': 'Host-bound registry product displayname and location, including proven current-registry input joins.',
                'rule': 'Keep literal template prose; show reliably established product locations once per host/product/folder/installed variant. Omit optional unresolved rows while retaining all inventory evidence and diagnostics. Explicit mandatory location gaps remain visible.'}


def catalog():
    data = json.loads((Path(__file__).with_name('assets') / 'product-folders-standard.json').read_text())
    if data['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Product folders original-template identity changed.')
    return data


def restore_intro(node):
    original = etree.fromstring(catalog()['paragraph_xml'].encode())
    node.clear(); node.attrib.update(original.attrib); node.extend(deepcopy(list(original)))


def mapping(resolver):
    return ProductFolderData(resolver).mapping()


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
    hosts = resolver.chapter_hosts([text_of(nodes[i]) for i in positions])
    for index, host in zip(positions, hosts):
        name = host.get('hostname') or host.get('fqdn')
        if name != 'unidentified' and not any(h and '(' + h + '):' in text_of(nodes[index]) for h in [name, host.get('fqdn')]):
            raise ValueError('Product folder heading does not identify the expected host.')
        if (not text_of(nodes[index + 2]) and nodes[index + 3].tag.endswith('}p')
                and text_of(nodes[index + 3]) == EMPTY_FOLDERS
                and text_of(nodes[index + 4]).startswith('SAS Product Hot Fixes installed (')
                and not resolver.row_items({'table': 12, 'kind': 'installation_folders'}, {'host': name})):
            checks.append({'host': name, 'product_folder_rows': 0, 'all_cell_values_preserved': True})
            continue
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
    from ...documents.integrity import write_docx
    write_docx(parts, output)
    return {'document': str(output.resolve()), 'page_mapping': mapping(resolver),
            'validation': {'status': 'passed', 'hosts': checks, 'changed_original_body_indices': changed,
                           'removed_original_body_indices': removed, 'other_body_xml_byte_identical': True,
                           'other_zip_members_byte_identical': True, 'formatting': audit,
                           'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
                           'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}
