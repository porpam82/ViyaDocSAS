"""Evidence-backed filling of the existing SAS94 cover, without a new design.

The controlled template supplies thirteen product paragraph prototypes. The
complete catalogue must fit with the identity block on one page. Registry entries describe components.
Neither licensing nor registry presence certifies a running installation.
"""
from copy import deepcopy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_paragraph, replace_range, highlight_phrases
from .template import DEFAULT_TEMPLATE, load_contract, normalize_field, section_for, requirement

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'w': W, 'wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
COVER_END = 46  # First explicit page break is in original paragraph 45.
PRODUCT_START, PRODUCT_END = 13, 26
DYNAMIC = {9, 11, 12, 28, 44, 45, *range(PRODUCT_START, PRODUCT_END)}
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
    """Historical import compatibility; product counts no longer raise this error."""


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

    def _products(self):
        # Reuse the complete environment catalogue, including verified renewals.
        from .licensing import supplied_products, cover_license_groups, LicenseData
        licence_model = LicenseData(self.resolver)
        cover_groups, selection = cover_license_groups(licence_model)
        self.licence_selection = selection
        supplied = supplied_products(self.resolver, model=licence_model, groups=cover_groups)
        self.has_supplied_products = bool(supplied)
        licensed = [r for r in supplied if r.get('status', 'confirmed') in self.accepted
                    and isinstance(r.get('name'), str) and r['name'].strip()]
        explicit = [f for f in self.resolver.facts if f.get('key') == 'cover.products[].name'
                    and f.get('status') in self.accepted and f.get('value')]
        if supplied:
            rows = [(r['name'], r) for r in licensed]
            basis = 'applicable commercial products by environment site'
            self.notes.append('Licensing identifies products/solutions; it does not prove activation, execution or installation success. '
                              'Registry components and SAS-session SETINIT products remain separate inventories.')
            if selection.get('status') == 'selected':
                self.notes.append('Cover licence source selected from the ' + selection['basis'] +
                                  '; complete commercial licence groups remain available in the licence chapter.')
            else:
                self.notes.append('Cover licence source could not be uniquely selected by physical role; '
                                  'the complete applicable commercial catalogue is retained for review.')
            if explicit or 'cover.products[].name' in self.resolver.manual:
                self.notes.append('A supplied-licence catalogue takes precedence over a manual or historical cover subset; '
                                  'all source names and their provenance are retained.')
        elif self.resolver.rows('licensed_products'):
            self.has_supplied_products = True
            return [self.missing('No verified commercial catalogue for this environment.')], 'unresolved applicability'
        elif explicit:
            rows = []
            for fact in explicit:
                values = fact['value'] if isinstance(fact['value'], list) else [fact['value']]
                rows.extend((str(value), fact) for value in values if isinstance(value, str) and value.strip())
            basis = 'explicit attributed cover product catalogue'
        else:
            registered = [r for r in self.resolver.rows('products')
                          if r.get('status', 'confirmed') in self.accepted and r.get('name')]
            rows = [(r['name'], r) for r in registered]
            session_names = any(r.get('evidence_class') == 'sas_session' for r in registered)
            basis = ('products/components named in supplied technical inventories' if session_names
                     else 'products/components named in the installation registry')
            if session_names:
                self.notes.append('Session product observations in the no-licence fallback are not supplied licence entitlements; '
                                  'their SAS-session evidence class remains attached to each name.')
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
        for record, (_, items) in zip(records, unique.values(), strict=True):
            record['fact_ids'] = list(dict.fromkeys([*record['fact_ids'], *(i for item in items for i in item.get('fact_ids', []))]))
        records = [r for r in records if r.get('value')]
        if supplied:
            if selection.get('status') == 'selected':
                for record in records:
                    record['licence_selection'] = {
                        'basis': selection['basis'],
                        'hosts': list(selection.get('hosts', [])),
                        'source_hosts': list(selection.get('source_hosts', []))
                    }
            for record in records:
                record.update(editable=False, edit_reason='The complete supplied-licence product catalogue is source-controlled; update the licence evidence.')
            if len(licensed) != len(supplied):
                records.append(self.missing('Some supplied-licence product names are unvalidated; a manual cover subset cannot replace them.'))
            return records, basis
        if not records:
            evidence = [f for f in self.resolver.facts if f.get('key') in {'sas.version', 'sas.release'}
                        and f.get('status') in self.accepted and re.search(r'9[.]?4', str(f.get('value', '')))]
            from .licensing import LicenseData
            evidence += [r for r in LicenseData(self.resolver).report_groups if r.get('status', 'confirmed') in self.accepted]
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
                'additional_product_paragraphs': max(0, len(self.products) - (PRODUCT_END - PRODUCT_START)),
                'pagination_policy': 'Keep every product and the fitted logo on page one. Verify the following table starts on page two.',
                'inventory_counts': {name: {'rows': len(self.resolver.rows(name)),
                    'distinct_names': len({r.get('name') for r in self.resolver.rows(name) if r.get('name')})}
                    for name in ('licensed_products', 'products', 'planned_components')},
                'analysed_sources': [{'path': s.get('path'), 'sha256': s.get('sha256'), 'parser': s.get('parser')}
                                     for s in sources],
                'notes': self.notes,
                'licence_selection': self.licence_selection,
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
        # One pass over facts, not one full scan per product/source record.
        fact_hosts = {f['id']: f.get('scope', {}).get('host') for f in self.resolver.facts if f.get('id')}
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
                record['source_hosts'] = sorted({fact_hosts[ident] for ident in record.get('fact_ids', [])
                                                if fact_hosts.get(ident)})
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



def cover_boundary(nodes):
    """Return the original first table after a possibly expanded cover."""
    boundary = next((i for i, n in enumerate(nodes) if n.tag == f'{{{W}}}tbl'), None)
    if boundary is None or boundary < COVER_END or any(n.tag != f'{{{W}}}p' for n in nodes[:boundary]):
        raise ValueError('Cover boundary not recognised; no changes made.')
    return boundary


def prepare_cover(nodes, resolver, *, version=None, logo=None):
    """Reuse original lines and append unlimited same-style product paragraphs.

    ``nodes`` is the original logical template sequence. One slice insertion
    preserves linear growth; node origins remain independent from physical XML
    positions so the rest of the report retains its template contract.
    """
    if len(nodes) < COVER_END or any(n.tag != f'{{{W}}}p' for n in nodes[:COVER_END]):
        raise ValueError('The cover does not match the supported template contract.')
    model = CoverData(resolver, version=version, logo=logo)
    model.node_origins = {node: index for index, node in enumerate(nodes[:COVER_END])}
    model.product_indices = {}
    products = list(nodes[PRODUCT_START:PRODUCT_END])
    additions = []
    for _ in range(max(0, len(model.products) - len(products))):
        clone = deepcopy(products[0])
        # A paragraph clone must not duplicate Word navigation/comment identities.
        for element in clone.iter():
            for key in list(element.attrib):
                if etree.QName(key).localname in {'paraId', 'textId'}:
                    del element.attrib[key]
        for mark in list(clone.xpath('.//w:bookmarkStart | .//w:bookmarkEnd', namespaces=NS)):
            mark.getparent().remove(mark)
        model.node_origins[clone] = PRODUCT_START
        additions.append(clone)
    products.extend(additions)
    nodes[PRODUCT_END:PRODUCT_END] = additions
    for offset, paragraph in enumerate(products):
        replace_paragraph(paragraph, '{{cover.products[].name}}' if offset < len(model.products) else '')
        model.product_indices[paragraph] = offset
    model.cover_end = COVER_END + len(additions)
    resolver.cover_data = model
    return model


def cover_context(model, node):
    origin = model.node_origins.get(node)
    if origin is None:
        return {}
    return {'cover': True, 'cover_origin': origin,
            'cover_index': PRODUCT_START + model.product_indices[node] if node in model.product_indices else origin}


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


def _fit_customer_logo(node, prototype, logo, max_height=None):
    """Center the unchanged PNG inside the original template anchor."""
    anchor = node.find(".//{*}docPr[@name='customer.logo']/..")
    if anchor is None:
        return
    frame = prototype.find(".//{*}docPr[@name='customer.logo']/..")
    extent = frame.find('{*}extent')
    width, height = (int(extent.get(axis)) for axis in ('cx', 'cy'))
    pixels_x, pixels_y = struct.unpack('>II', logo['bytes'][16:24])
    scale = min(width / pixels_x, min(height, max_height or height) / pixels_y)
    fitted = (max(1, round(pixels_x * scale)), max(1, round(pixels_y * scale)))
    for element in (anchor.find('{*}extent'), anchor.find('.//{*}pic/{*}spPr/{*}xfrm/{*}ext')):
        for axis, value in zip(('cx', 'cy'), fitted):
            element.set(axis, str(value))
    for axis, space in zip(('H', 'V'), (width - fitted[0], height - fitted[1])):
        path = '{*}position' + axis + '/{*}posOffset'
        if anchor.find(path) is None:
            continue
        anchor.find(path).text = str(int(frame.find(path).text) + space // 2)


def cover_flow(paragraph, index, *, dense=False):
    """Keep the original paragraph identities while collapsing unused slots."""
    w = '{'+W+'}'
    # Retain the banner and title position. Reclaim only empty spacer
    # paragraphs between the title, environment and product catalogue.
    if dense and index in {2, 3, 4, 7, 8, 10, 12} and not text_of(paragraph).strip():
        props = paragraph.find(w+'pPr')
        for old in props.findall(w+'spacing'):
            props.remove(old)
        props.insert(1, etree.Element(w+'spacing', {w+'line': '65', w+'lineRule': 'exact',
                                                   w+'before': '0', w+'after': '0'}))
        return
    if index < PRODUCT_START:
        return
    props = paragraph.find(w+'pPr')
    if props is None:
        return
    compact = index in {26,27} or 30 <= index < 44 or (index < PRODUCT_END and not text_of(paragraph).strip())
    if not compact and index not in {28,29,44,45}:
        return
    for tag in ('keepNext','spacing','jc'):
        for old in props.findall(w+tag):
            props.remove(old)
    position = int(props.find(w+'pStyle') is not None)
    if 28 <= index < 45:
        props.insert(position,etree.Element(w+'keepNext'))
        position += 1
    spacing = {'line':'1','lineRule':'exact','before':'0','after':'0'} if compact else {
        'line':'240','lineRule':'auto','before':'100','after':'60'}
    if dense and not compact:
        spacing.update(before='35', after='0')
    props.insert(position,etree.Element(w+'spacing',{w+k:v for k,v in spacing.items()}))
    if index in {28,29,44,45}:
        props.insert(len(props)-int(props.find(w+'rPr') is not None),etree.Element(w+'jc',{w+'val':'left'}))
    if index == 29:
        picture = paragraph.find(".//{*}docPr[@name='customer.logo']/..")
        if picture is not None:
            picture.tag = '{'+NS['wp']+'}inline'
            picture.attrib.clear()
            for child in list(picture):
                if etree.QName(child).localname not in {'extent','effectExtent','docPr','cNvGraphicFramePr','graphic'}:
                    picture.remove(child)


def cover_layout(nodes, boundary):
    # The unchanged product prototypes are 11 pt Arial Narrow. Reserve
    # additional lines for long names in the indented column. The measured
    # page check is authoritative when font substitution changes wrapping.
    end = PRODUCT_END + boundary - COVER_END
    lines = sum((len(text_of(n).strip()) + 54) // 55 for n in nodes[PRODUCT_START:end])
    dense = lines > PRODUCT_END - PRODUCT_START
    height = max(46, min(120, 450 - 12 * lines)) if dense else 120
    size = 22 if lines <= 25 else 20 if lines <= 29 else 19 if lines <= 33 else 18
    return dense, height * 12700, size


def product_size(paragraph, size):
    # Half-points. Preserve the template font, colour, weight and indent.
    for node in paragraph.xpath('.//w:sz | .//w:szCs', namespaces=NS):
        node.set('{'+W+'}val', str(size))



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
        prototype = etree.fromstring(z.read('word/document.xml'))
    placeholder = (ASSETS / 'customer-logo-missing-en.png').read_bytes()
    replacement = logo['bytes'] if logo else placeholder
    if parts.get(name) not in (neutral_image, placeholder, replacement):
        raise ValueError('The customer image differs from the known placeholder; supply its provenance before revising the cover.')
    ids = {r.get('Id') for r in rels if r.get('Target') == target}
    body = tree.find('w:body', NS)
    boundary = cover_boundary(list(body))
    for node in list(body)[boundary:]:
        if any(value in ids for element in node.iter() for value in element.attrib.values()):
            raise ValueError('The missing-logo image is also used beyond the cover.')
    for relname, data in parts.items():
        if relname.endswith('.rels') and relname != 'word/_rels/document.xml.rels':
            if any(r.get('Target', '').endswith('image4.png') for r in etree.fromstring(data)):
                raise ValueError('The customer-logo resource is shared with another DOCX part.')
    dense, height, size = cover_layout(body, boundary)
    for i,node in enumerate(list(body)[:boundary]):
        _fit_customer_logo(node, prototype, {'bytes': replacement}, height)
        origin = i if i < PRODUCT_START else max(PRODUCT_START, i - (boundary-COVER_END))
        cover_flow(node, origin, dense=dense)
        if PRODUCT_START <= origin < PRODUCT_END and text_of(node).strip():
            product_size(node, size)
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
    boundary = cover_boundary(nodes)
    if b'<w:tbl>' not in original_xml:
        raise ValueError('Cover boundary not recognised; no changes made.')
    extra = boundary - COVER_END
    # Restore the logical template sequence before re-expanding the product
    # list. An existing expanded cover can therefore grow or shrink repeatedly.
    cover_nodes = nodes[:PRODUCT_END] + nodes[PRODUCT_END + extra:boundary]
    def static_xml(paragraph, index, *, expected=False):
        snapshot = deepcopy(paragraph)
        dense, height, _ = cover_layout(body, cover_boundary(list(body)))
        if expected:
            _fit_customer_logo(snapshot, neutral, logo or {'bytes': (ASSETS / 'customer-logo-missing-en.png').read_bytes()}, height)
        cover_flow(snapshot,index,dense=dense)
        for element in snapshot.iter():
            if element.get('name') == 'customer.logo' and 'descr' in element.attrib:
                element.set('descr', 'cover-owned customer-logo description')
        return etree.tostring(snapshot)
    original_static = {i: deepcopy(cover_nodes[i]) for i in range(COVER_END) if i not in DYNAMIC}
    for i in (2, 3, 4, 7, 8, 10):
        for node in (original_static[i], cover_nodes[i]):
            props = node.find('w:pPr', NS)
            for space in props.findall('w:spacing', NS):
                props.remove(space)
    for i in DYNAMIC:
        replacement = deepcopy(template_body[i])
        # Retain the current paragraph identity; reintroducing a template ID
        # could collide with a repaired/cloned paragraph in the unchanged tail.
        for name in ('paraId', 'textId'):
            key = '{http://schemas.microsoft.com/office/word/2010/wordml}' + name
            if key in cover_nodes[i].attrib:
                replacement.set(key, cover_nodes[i].get(key))
            else:
                replacement.attrib.pop(key, None)
        cover_nodes[i] = replacement
    resolver = Resolver(bundle, {})
    model = prepare_cover(cover_nodes, resolver, version=version, logo=logo)
    body[:] = cover_nodes + nodes[boundary:]
    entries = []
    for physical_index, paragraph in enumerate(cover_nodes):
        context = cover_context(model, paragraph)
        index = context['cover_index']
        origin = context['cover_origin']
        before = text_of(paragraph)
        for match in reversed(list(TAG.finditer(before))):
            field = match.group(1)
            record = model.resolve(field, index)
            if record is None:
                raise ValueError('Unexpected cover field: ' + field)
            value = cover_printable(record.get('value')).replace('{{', '{ {').replace('}}', '} }')
            replace_range(paragraph, match.start(), match.end(), value)
            entries.append({'field': field, 'normalized_field': normalize_field(field),
                'section': section_for(field), 'location': f'body-origin-{origin}',
                'document_part': 'word/document.xml', 'paragraph_xpath': paragraph.getroottree().getpath(paragraph),
                'cover_product_index': model.product_indices.get(paragraph),
                'rendered': value, 'required': requirement(field)['required'], **record})
        restore_cover_typography(paragraph, origin)
        highlight_phrases(paragraph, MISSING)
    static_before = {i: static_xml(node, i, expected=True) for i,node in original_static.items()}
    changed_media = translate_missing_logo(parts, tree, logo)
    format_result = _format_audit([neutral], [tree])
    after = _xml(tree)
    original_prefix, original_tail = original_xml.split(b'<w:tbl>', 1)
    new_prefix = after.split(b'<w:tbl>', 1)[0]
    result_xml = new_prefix + b'<w:tbl>' + original_tail
    result_tree = etree.fromstring(result_xml)
    for paragraph, origin in model.node_origins.items():
        if origin in static_before and static_xml(paragraph, origin) != static_before[origin]:
            raise ValueError('A static cover element was changed.')
    from .document_validation import validate_cover_products
    cover_validation = validate_cover_products(result_tree, bundle)
    source_map = {s['id']: s for s in bundle['sources']}
    for entry in entries:
        for source in entry.get('sources', []):
            if entry['status'] == 'confirmed':
                if (source.get('source_id') not in source_map or source.get('sha256') != source_map[source['source_id']]['sha256']
                        or not (source.get('locator') or source.get('line') or source.get('command'))):
                    raise ValueError('Invalid source for a populated cover field.')
    parts['word/document.xml'] = result_xml
    # Preserve the reviewed body and its field caches in a cover-only revision.
    from .report import _prepare_page_field_updates
    before_settings = parts['word/settings.xml']
    page_fields = _prepare_page_field_updates(etree.Element(f'{{{W}}}document'), parts)
    page_fields['scope'] = 'Existing body field XML and caches retained; the cover revision does not measure pagination.'
    changed_page_parts = ['word/settings.xml'] if parts['word/settings.xml'] != before_settings else []
    from .word_integrity import paragraph_id_issues
    if paragraph_id_issues(parts):
        raise ValueError('Cover revision would retain or introduce invalid paragraph identities.')
    output.parent.mkdir(parents=True, exist_ok=True)
    from .word_integrity import write_docx
    write_docx(parts, output)
    validation = {'status': 'passed', 'non_cover_document_xml_byte_identical': True,
        'non_cover_zip_members_byte_identical': not changed_page_parts, 'static_cover_elements_unchanged': True,
        'page_update_parts': changed_page_parts,
        'cover_media_updated': changed_media,
        'source_template_sha256': contract['source_template_sha256'],
        'neutral_template_sha256': contract['neutral_template_sha256'],
        'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'non_cover_tail_sha256': hashlib.sha256(original_tail).hexdigest(),
        'cover_products': cover_validation, 'page_fields': page_fields,
        'formatting': format_result, 'physical_pagination': 'Verify the complete catalogue and identity block together on page one in the rendered document.'}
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
             'The cover-only image slot receives a sourced customer logo or an English missing-image placeholder fitted proportionally within the cover. '
             'Other ZIP resources are unchanged. Templates and previous deliveries are untouched. '
             'Physical pagination requires a renderer with the original fonts or identified metric-compatible substitutes.\n')
    return text
