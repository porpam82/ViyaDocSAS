"""Evidence-backed filling of the existing SAS94 cover, without a new design.

The controlled template retains thirteen original product paragraphs. Product
catalogues describe named solutions; registry entries describe components.
Neither licensing nor registry presence certifies a running installation.
"""
from copy import deepcopy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_paragraph, replace_range, highlight_phrases
from .template import DEFAULT_TEMPLATE, load_contract, normalize_field, section_for, requirement

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'w': W}
COVER_END = 46  # First explicit page break is in original paragraph 45.
PRODUCT_START, PRODUCT_END = 13, 26
DYNAMIC = {9, 11, 28, 44, 45, *range(PRODUCT_START, PRODUCT_END)}
MONTHS = ('January February March April May June July August September October November December').split()
MISSING = 'To be confirmed'
DEPLOYMENT_TYPES = {'Single Machine Deployment', 'Multi-Machine Deployment'}
ASSETS = Path(__file__).with_name('assets')


def environment_label(value, *, suffix=True):
    value = str(value).strip()
    if value.casefold().endswith(' environment'):
        value = value[:-12].rstrip()
    aliases = {'prod': 'Production', 'production': 'Production', 'produção': 'Production',
               'preprod': 'Pre-production', 'pre-prod': 'Pre-production', 'pre-production': 'Pre-production',
               'preproducao': 'Pre-production', 'pré-produção': 'Pre-production',
               'dev': 'Development', 'test': 'Test', 'qa': 'QA'}
    value = aliases.get(value.casefold(), value)
    return value + ' Environment' if suffix else value


def cover_printable(value):
    from .report import _printable
    return MISSING if value is None else _printable(value)


def missing(reason='No sufficient evidence was supplied for this field.'):
    from .report import _missing
    return _missing(reason)


class CoverCapacityError(ValueError):
    """Do not silently truncate a catalogue or spill into the next page."""


class CoverData:
    def __init__(self, resolver, *, version=None, logo=None):
        from .report import ACCEPTED, _source_record, _generated
        self.resolver = resolver
        self.missing, self.record, self.generated = missing, _source_record, _generated
        self.accepted = ACCEPTED
        self.version = version
        self.logo = logo
        self.notes = []
        self.products, self.product_basis = self._products()
        if len(self.products) > PRODUCT_END - PRODUCT_START:
            raise CoverCapacityError(
                f'The source {self.product_basis} identifies {len(self.products)} products; '
                f'the original cover has {PRODUCT_END - PRODUCT_START} lines. '
                'No product was truncated and no additional page was created. '
                'An evidenced cover catalogue or an explicit review of the space limit is required.')

    def _products(self):
        # An explicit, attributed cover catalogue can be collected upstream.
        explicit = [f for f in self.resolver.facts if f.get('key') == 'cover.products[].name'
                    and f.get('status') in self.accepted and f.get('value')]
        if explicit:
            rows = []
            for fact in explicit:
                values = fact['value'] if isinstance(fact['value'], list) else [fact['value']]
                rows.extend((str(value), fact) for value in values if isinstance(value, str) and value.strip())
            basis = 'explicit attributed cover product catalogue'
        else:
            licensed = [r for r in self.resolver.rows('licensed_products')
                        if r.get('status', 'confirmed') in self.accepted and r.get('name')]
            registered = [r for r in self.resolver.rows('products')
                          if r.get('status', 'confirmed') in self.accepted and r.get('name')]
            if licensed:
                rows = [(r['name'], r) for r in licensed]
                basis = 'products/solutions declared in supplied licence files'
                self.notes.append('Licensing identifies products/solutions; it does not prove activation, execution or installation success. '
                                  'Registry components remain in the technical inventory; they are not automatically solution names.')
            else:
                rows = [(r['name'], r) for r in registered]
                basis = 'products/components named in the installation registry'
        unique = {}
        for name, row in rows:
            if row.get('field_sources', {}).get('name'):
                row = dict(row, source=row['field_sources']['name'])
            name = ' '.join(name.split())
            ident = name.casefold()
            if ident not in unique:
                unique[ident] = (name, [])
            unique[ident][1].append(row)
        records = [self.record(name, items, derivation='Full source name; first-occurrence order, exact duplicates consolidated.')
                   for name, items in unique.values()]
        records = [r for r in records if r.get('value')]
        if not records:
            evidence = [f for f in self.resolver.facts if f.get('key') in {'sas.version', 'sas.release'}
                        and f.get('status') in self.accepted and re.search(r'9[.]?4', str(f.get('value', '')))]
            evidence += [r for r in self.resolver.rows('licenses') if r.get('status', 'confirmed') in self.accepted]
            records = [self.record('SAS 9.4', evidence, derivation='Only the SAS 9.4 family is documented.')] if evidence else [self.missing()]
            self.notes.append('No accepted product names exist in the supplied inventories. Supply SID product details, '
                              'registry.xml/DeploymentRegistry.txt or PROC PRODUCT_STATUS; parsing must retain names and provenance.')
            basis = 'product details missing'
        return records, basis

    def deployment_evidence(self):
        from .deployment import DeploymentData
        return DeploymentData(self.resolver).deployment_evidence()

    def resolve(self, field, index):
        r = self.resolver
        if field == 'cover.products[].name':
            return self.products[index - PRODUCT_START]
        if field == 'deployment.environment':
            record = r.pick('identity.environment')
            if record.get('value'):
                value = environment_label(record['value'])
                return dict(record, value=value, method='derived', derivation='Project environment label using the original cover format.')
            return dict(record, reason='Project environment is missing or conflicting.')
        if field in {'deployment.topology', 'deployment.operating_systems'}:
            from .deployment import DeploymentData
            return DeploymentData(r).resolve(field)
        if field == 'customer.name':
            for key in ('cover.prepared_for', 'identity.report_name', 'identity.client'):
                record = r.pick(key)
                if record.get('value') or record['status'] == 'conflict':
                    return dict(record, reason='Conflicting project identity declarations.') if record['status'] == 'conflict' else record
            return self.missing('Client identity not supplied by the project.')
        if field == 'customer.logo':
            return deepcopy(self.logo['record']) if self.logo else self.missing('Customer logo not obtained yet; use the official website recorded by the collector.')
        if field == 'document.version':
            record = r.resolve(field, {})
            value = str(self.version or record.get('value') or '1.0')
            if not re.fullmatch(r'v?[0-9]+[.][0-9]{1,2}', value):
                raise ValueError('Invalid cover version; use, for example, 1.01.')
            major, minor = value.lstrip('v').split('.')
            return self.generated(f'v{major}.{minor.zfill(2)}', 'Current generation version; original v1.00 format.')
        if field == 'document.date':
            now = datetime.fromisoformat(r.now.replace('Z', '+00:00'))
            return self.generated(f'{MONTHS[now.month - 1]} {now.year}',
                                  'UTC generation month/year; original English format, without copying the example date.')
        return None

    def diagnostics(self):
        sources = self.resolver.bundle.get('sources', [])
        return {'schema': 'sas94-cover-review-v1', 'product_basis': self.product_basis,
                'product_count': len(self.products), 'products': self.products,
                'inventory_counts': {name: {'rows': len(self.resolver.rows(name)),
                    'distinct_names': len({r.get('name') for r in self.resolver.rows(name) if r.get('name')})}
                    for name in ('licensed_products', 'products', 'planned_components')},
                'analysed_sources': [{'path': s.get('path'), 'sha256': s.get('sha256'), 'parser': s.get('parser')}
                                     for s in sources],
                'notes': self.notes,
                'deployment_analysis': self.deployment_evidence(),
                'missing': self.gaps()}

    def gaps(self):
        gaps = [] if self.logo else [{'element': 'Customer logo',
                 'reason': 'A sourced customer logo is not available.',
                 'required': 'Use identity.customer_website to obtain the logo at the report workstation, retaining URL and hashes.'}]
        record = self.resolve('deployment.topology', 11)
        if not record.get('value'):
            gaps.append({'element': 'Deployment', 'reason': record['reason'],
                         'required': 'Consolidate the remaining machine packages or confirm deployment.type for the complete environment.'})
        return gaps

    def page_mapping(self):
        """Resolve the page catalogue using the same rules as the rendered cover."""
        mapping = json.loads((ASSETS / 'page-01-mapping.json').read_text(encoding='utf-8'))
        contract = load_contract()
        for field in mapping['fields']:
            if field.get('static'):
                records = [{'value': field['value'], 'status': 'template_static', 'method': 'preserved',
                            'sources': [{'path': str(DEFAULT_TEMPLATE), 'sha256': contract['neutral_template_sha256'],
                                         'original_template_sha256': contract['source_template_sha256'],
                                         'locator': 'cover presentation only'}]}]
            elif field['field'] == 'cover.products[].name':
                records = deepcopy(self.products)
            elif field['field'] == 'customer.logo':
                records = [self.resolve('customer.logo', None)]
            else:
                records = [deepcopy(self.resolve(field['field'], field['index']))]
            for record in records:
                record['display'] = cover_printable(record.get('value'))
                record['source_hosts'] = sorted({f['scope']['host'] for f in self.resolver.facts
                    if f.get('id') in record.get('fact_ids', []) and f.get('scope', {}).get('host')})
            field['records'] = records
        mapping['generated_at'] = self.resolver.now
        mapping['customer_website'] = self.resolver.pick('identity.customer_website')
        used_sources = {s['source_id'] for field in mapping['fields'] for record in field['records']
                        for s in record.get('sources', []) if s.get('source_id')}
        mapping['source_catalog'] = [deepcopy(s) for s in self.resolver.bundle.get('sources', []) if s['id'] in used_sources]
        return mapping


def mapping_markdown(mapping):
    def cell(value):
        return str(value).replace('|', '\\|').replace('\n', '<br>')
    website = mapping.get('customer_website', {}).get('value') or 'To be confirmed'
    source_catalog = {s['id']: s for s in mapping.get('source_catalog', [])}
    lines = ['# Page 01 — Cover source mapping', '',
             'Presentation comes from the template. Installation values come only from the sources below.', '',
             'Official customer website: ' + cell(website), '',
             '| Element | Value | Actual source / locator | Status | Collection / next action |',
             '|---|---|---|---|---|']
    for field in mapping['fields']:
        for record in field['records']:
            sources = []
            for source in record.get('sources', []):
                path = source.get('path') or source.get('type') or 'report_generation'
                origin = source_catalog.get(source.get('source_id'), {}).get('origin', {})
                if isinstance(origin, dict) and origin.get('source_url'):
                    path += ' — obtained from ' + origin['source_url']
                locator = source.get('locator') or source.get('description') or ''
                line = f":{source['line']}" if source.get('line') else ''
                sources.append(f'{path}{line} — {locator}')
            lines.append('| ' + ' | '.join(cell(value) for value in
                (field['element'], record['display'], '<br>'.join(sources) or record.get('reason', 'No source'),
                 record['status'], field['collector'])) + ' |')
    lines += ['', 'Full source hashes, fact IDs, source hosts, timestamps and evidence classes are retained in Page_01_Mapping.json.',
              'A missing deployment is an unresolved field, not a third deployment classification.', '']
    return '\n'.join(lines)



def prepare_cover(nodes, resolver, *, version=None, logo=None):
    """Reuse every original product line and leave unused lines in place."""
    if len(nodes) < COVER_END or any(n.tag != f'{{{W}}}p' for n in nodes[:COVER_END]):
        raise ValueError('The cover does not match the supported template contract.')
    model = CoverData(resolver, version=version, logo=logo)
    for offset, paragraph in enumerate(nodes[PRODUCT_START:PRODUCT_END]):
        replace_paragraph(paragraph, '{{cover.products[].name}}' if offset < len(model.products) else '')
    resolver.cover_data = model
    return model


def restore_cover_typography(paragraph, index):
    """Restore run ownership/tabs retained in the original reference design.

    Neutralisation kept rPr but flattened mixed text into the first run and
    removed tabs. These coordinates are part of this hash-locked template,
    not a choice of new styles. Concatenated text is unchanged.
    """
    if index not in {9, 28, 44, 45}:
        return
    before = text_of(paragraph)
    runs = paragraph.findall('w:r', NS)
    def assign(run, value, tab=False):
        for node in list(run):
            if node.tag in {f'{{{W}}}t', f'{{{W}}}tab'}:
                run.remove(node)
        if tab:
            etree.SubElement(run, f'{{{W}}}tab')
        if value:
            node = etree.SubElement(run, f'{{{W}}}t')
            node.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
            node.text = value
    if index == 9 and before.endswith(' Environment'):
        assign(runs[0], before[:-len(' Environment')])
        assign(runs[1], ' ')
        assign(runs[2], 'Environment')
    elif index == 28 and before.startswith('Prepared for: '):
        assign(runs[0], 'Prepared for:')
        assign(runs[1], ' ')
        assign(runs[2], before[len('Prepared for: '):])
        assign(runs[3], '')
    elif index == 44 and before.startswith('Version: '):
        assign(runs[0], 'Version: ')
        assign(runs[1], before[len('Version: '):], tab=True)
    elif index == 45 and before.startswith('Date: '):
        assign(runs[0], 'Date: ')
        assign(runs[1], '', tab=True)
        assign(runs[2], '', tab=True)
        assign(runs[3], before[len('Date: '):])
    if text_of(paragraph) != before:
        raise ValueError('Restoring formatting changed the cover text.')


def translate_missing_logo(parts, tree, logo=None):
    """Translate only the known neutral placeholder; never overwrite a real logo.

    It is a cover-owned resource. Refuse shared media to preserve other pages.
    """
    rels = etree.fromstring(parts['word/_rels/document.xml.rels'])
    target = next((r.get('Target') for r in rels if r.get('Id') == 'rId11'), None)
    if target != 'media/image4.png':
        raise ValueError('Unexpected customer-logo resource; review its ownership before replacement.')
    name = 'word/' + target
    with ZipFile(DEFAULT_TEMPLATE) as z:
        neutral_image = z.read(name)
    placeholder = (ASSETS / 'customer-logo-missing-en.png').read_bytes()
    replacement = logo['bytes'] if logo else placeholder
    if parts.get(name) not in (neutral_image, placeholder, replacement):
        raise ValueError('The customer image differs from the known placeholder; supply its provenance before revising the cover.')
    ids = {r.get('Id') for r in rels if r.get('Target') == target}
    body = tree.find('w:body', NS)
    for node in list(body)[COVER_END:]:
        if any(value in ids for element in node.iter() for value in element.attrib.values()):
            raise ValueError('The missing-logo image is also used beyond the cover.')
    for relname, data in parts.items():
        if relname.endswith('.rels') and relname != 'word/_rels/document.xml.rels':
            if any(r.get('Target', '').endswith('image4.png') for r in etree.fromstring(data)):
                raise ValueError('The customer-logo resource is shared with another DOCX part.')
    for node in list(body)[:COVER_END]:
        for element in node.iter():
            if element.get('name') == 'customer.logo':
                element.set('descr', logo['record']['value'] if logo else 'To be confirmed — Approved customer logo not supplied.')
    changed = parts[name] != replacement
    parts[name] = replacement
    return [name] if changed else []


def revise_cover(bundle, base_docx, output_docx, *, version=None, logo=None):
    """Create a new Word revision, retaining every non-cover ZIP member byte.

    The tail of document.xml is copied verbatim from the first table onwards;
    it is not re-rendered, re-numbered or passed through another resolver.
    """
    from .evidence import validate_bundle
    from .report import Resolver, TAG, _printable, _xml, _format_audit
    if not validate_bundle(bundle)['passed']:
        raise ValueError('The evidence package failed validation.')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    contract = load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('The controlled template has changed.')
    with ZipFile(base_docx) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    with ZipFile(DEFAULT_TEMPLATE) as z:
        neutral = etree.fromstring(z.read('word/document.xml'))
        for name, digest in contract['immutable_parts'].items():
            if hashlib.sha256(parts[name]).hexdigest() != digest:
                raise ValueError('The base report does not retain the original resources: ' + name)
    original_xml = parts['word/document.xml']
    tree = etree.fromstring(original_xml)
    body, template_body = tree.find('w:body', NS), neutral.find('w:body', NS)
    nodes = list(body)
    if nodes[COVER_END].tag != f'{{{W}}}tbl' or b'<w:tbl>' not in original_xml:
        raise ValueError('Cover boundary not recognised; no changes made.')
    for i in DYNAMIC:
        body.replace(nodes[i], deepcopy(template_body[i]))
    resolver = Resolver(bundle, {})
    model = prepare_cover(list(body), resolver, version=version, logo=logo)
    changed_media = translate_missing_logo(parts, tree, logo)
    entries = []
    for index, paragraph in enumerate(list(body)[:COVER_END]):
        before = text_of(paragraph)
        for match in reversed(list(TAG.finditer(before))):
            field = match.group(1)
            record = model.resolve(field, index)
            if record is None:
                raise ValueError('Unexpected cover field: ' + field)
            value = cover_printable(record.get('value')).replace('{{', '{ {').replace('}}', '} }')
            replace_range(paragraph, match.start(), match.end(), value)
            entries.append({'field': field, 'normalized_field': normalize_field(field),
                'section': section_for(field), 'location': f'body-origin-{index}',
                'rendered': value, 'required': requirement(field)['required'], **record})
        restore_cover_typography(paragraph, index)
        highlight_phrases(paragraph, MISSING)
    format_result = _format_audit([neutral], [tree])
    after = _xml(tree)
    original_prefix, original_tail = original_xml.split(b'<w:tbl>', 1)
    new_prefix = after.split(b'<w:tbl>', 1)[0]
    result_xml = new_prefix + b'<w:tbl>' + original_tail
    result_tree = etree.fromstring(result_xml)
    for i in range(COVER_END):
        if i not in DYNAMIC and etree.tostring(nodes[i]) != etree.tostring(result_tree.find('w:body', NS)[i]):
            raise ValueError('A static cover element was changed.')
    source_map = {s['id']: s for s in bundle['sources']}
    for entry in entries:
        for source in entry.get('sources', []):
            if entry['status'] == 'confirmed':
                if (source.get('source_id') not in source_map or source.get('sha256') != source_map[source['source_id']]['sha256']
                        or not (source.get('locator') or source.get('line') or source.get('command'))):
                    raise ValueError('Invalid source for a populated cover field.')
    parts['word/document.xml'] = result_xml
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'x', ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    validation = {'status': 'passed', 'non_cover_document_xml_byte_identical': True,
        'non_cover_zip_members_byte_identical': True, 'static_cover_elements_unchanged': True,
        'cover_media_updated': changed_media,
        'source_template_sha256': contract['source_template_sha256'],
        'neutral_template_sha256': contract['neutral_template_sha256'],
        'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'non_cover_tail_sha256': hashlib.sha256(original_tail).hexdigest(),
        'formatting': format_result, 'physical_pagination': 'Requires separate Word/PDF rendering validation; XML does not prove pagination.'}
    return {'document': str(output.resolve()), 'substitutions': entries,
            'diagnostics': model.diagnostics(), 'page_mapping': model.page_mapping(),
            'validation': validation, 'generated_at': resolver.now}


def diagnostic_markdown(result):
    mapping = result['page_mapping']
    text = '# SAS 9.4 cover review\n\n'
    text += '| Element | Applied rule | Status |\n|---|---|---|\n'
    for field in mapping['fields']:
        status = ', '.join(dict.fromkeys(record['status'] for record in field['records']))
        text += f"| {field['element']} | {field['rule']} | {status} |\n"
    text += '\n## Evidence and gaps\n\n'
    for note in result['diagnostics']['notes']:
        text += '- ' + note + '\n'
    for gap in result['diagnostics']['missing']:
        text += f"- {gap['element']}: {gap['reason']} Required: {gap['required']}\n"
    text += ('\nPage_01_Mapping.json records the actual values, source files, hashes, locators, hosts, '
             'timestamps and collection rules. Page_01_Mapping.md is the readable index.\n\n'
             'Content from the first table after the cover is retained byte for byte. '
             'The cover-only image slot receives a sourced customer logo or an English missing-image placeholder without moving or resizing it. '
             'Other ZIP resources are unchanged. Templates and previous deliveries are untouched. '
             'Physical pagination requires a renderer with the original fonts or identified metric-compatible substitutes.\n')
    return text
