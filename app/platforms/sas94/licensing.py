"""Original template page 9: supplied licences, grouped by order/site/platform."""
from collections import Counter
from copy import deepcopy
from datetime import date
import hashlib
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .document_history import customer_record, explicit_record
from .engagement import EngagementData, missing
from .template import DEFAULT_TEMPLATE, load_contract, normalize_field

MISSING = 'To be confirmed'
FIELDS = {
    'site_name': 'SID SITEINFO NAME; retain the licensed site name, not the customer/project label.',
    'technical_support_site_number': 'SID SITEINFO SITE; never substitute a contract-site identifier.',
    'contracts_site_number': 'Explicit contract-site identifier from an attributed order/site answer or matching commercial evidence; never SID SITE or plan SiteID.',
    'expiration_date': 'SID EXPIRE, displayed as DDMMMYYYY with English month abbreviations.',
    'operating_system': 'SID OSNAME licensed platform; expand recognised codes, without substituting the measured Linux distribution.',
    'internal_reference': 'Installed SAS release and media ship_event matched to this licence order, using registry.xml and order.xml.',
    'products[].name': 'Names in this SID tletter.txt / collected supplied-licence product inventory; retain source order and deduplicate within this order/site/platform only.',
}
PLATFORMS = {'LIN X64': 'Linux for x64', 'LINUX X86-64': 'Linux for x64',
             'LINUX_X86-64': 'Linux for x64', 'LINUX FOR X64': 'Linux for x64',
             'WX64': 'Microsoft Windows for x64', 'WINDOWS X64': 'Microsoft Windows for x64'}


class LicenseData:
    def __init__(self, resolver):
        self.resolver = resolver
        grouped = {}
        for row in resolver.rows('licenses'):
            key = tuple(row.get(k) for k in ('order_number', 'site_number', 'platform'))
            if not all(key):
                key += (row.get('source', {}).get('source_id'),)
            grouped.setdefault(key, []).append(row)
        self.groups = [dict(rows[0], _license_rows=rows) for rows in grouped.values()]

    def group(self, row):
        if row.get('_license_rows'):
            return row
        return next((g for g in self.groups if all(g.get(k) == row.get(k) for k in
                                                 ('order_number', 'site_number', 'platform'))), row)

    def value(self, row, column):
        from .report import ACCEPTED, _source_record
        rows = self.group(row).get('_license_rows', [row])
        if any(r.get('status', 'confirmed') not in ACCEPTED or r.get(column) in (None, '') for r in rows):
            return missing('The licence field is missing or unvalidated in at least one supplied observation.')
        values = {str(r[column]) for r in rows}
        if len(values) != 1:
            return missing('Supplied files disagree for the same order/site/platform; resolve the renewal or source selection.', 'conflict')
        return _source_record(next(iter(values)), [dict(r, source=r.get('field_sources', {}).get(column) or r.get('source')) for r in rows])

    def products(self, row):
        from .report import ACCEPTED, _source_record
        group = self.group(row)
        observations = group.get('_license_rows', [row])
        if len({r.get('expiry_date') for r in observations}) > 1 or any(r.get('status', 'confirmed') not in ACCEPTED for r in observations):
            return [missing('Conflicting licence observations/renewals require source selection before combining product lists.', 'conflict')]
        sources = {r.get('source', {}).get('source_id') for r in group.get('_license_rows', [row])}
        selected = [p for p in self.resolver.rows('licensed_products')
                    if p.get('source', {}).get('source_id') in sources and p.get('site_number') == row.get('site_number')]
        unique = {}
        for product in selected:
            if product.get('status', 'confirmed') not in ACCEPTED or not product.get('name'):
                continue
            name = str(product['name']).strip()
            unique.setdefault(name.casefold(), (name, []))[1].append(dict(product,
                source=product.get('field_sources', {}).get('name') or product.get('source')))
        result = [_source_record(name, rows, derivation=FIELDS['products[].name']) for name, rows in unique.values()]
        if len(selected) and any(p.get('status', 'confirmed') not in ACCEPTED or not p.get('name') for p in selected):
            result.append(missing('At least one supplied product observation could not be validated.'))
        return result or [missing('No licensed-product names were supplied for this licence source/site.')]

    def contracts(self, row):
        from .report import ACCEPTED, _source_record
        order, site = row.get('order_number'), row.get('site_number')
        answer_key = f'licenses[{order}/{site}].contracts_site_number'
        if answer_key in self.resolver.manual:
            record = explicit_record(self.resolver, answer_key)
        elif len(self.groups) == 1 and 'software_order.contracts_site_number' in self.resolver.manual:
            record = explicit_record(self.resolver, 'software_order.contracts_site_number')
        else:
            candidates = [f for f in self.resolver.facts if f.get('key') in
                          {'software_order.contracts_site_number', 'licensing.contracts_site_number'}
                          and f.get('status') in ACCEPTED and f.get('evidence_class') in {'software_order', 'manual_user', 'operator_assertion'}
                          and f.get('order_context', {}).get('order_number') == order
                          and (f.get('order_context', {}).get('technical_support_sites') == [site]
                               or f.get('order_context', {}).get('site_number') == site)]
            values = {str(f['value']) for f in candidates if f.get('value')}
            record = _source_record(next(iter(values)), candidates) if len(values) == 1 else missing(FIELDS['contracts_site_number'], 'conflict' if len(values) > 1 else 'not_found')
        if record.get('value') is not None and (not re.fullmatch(r'\d{3,20}', str(record['value'])) or not str(record['value']).strip('0')):
            return missing('A real contract-site identifier is required; zero/placeholder values are not accepted.')
        return record

    def internal_reference(self, row):
        from .report import Resolver, ACCEPTED
        order = row.get('order_number')
        registry = [f for f in self.resolver.facts if f.get('key') == 'software_order.order_number'
                    and f.get('evidence_class') == 'installation_registry' and f.get('status') in ACCEPTED
                    and f.get('value') == order and order]
        source_ids = {f['source']['source_id'] for f in registry}
        facts = [f for f in self.resolver.facts if f.get('key', '').startswith('order.') or
                 (f.get('key') in {'sas.release', 'software_order.order_number'} and f.get('source', {}).get('source_id') in source_ids)]
        model = EngagementData(Resolver(dict(self.resolver.bundle, facts=facts), {}))
        release, revision = model.installed_release(), model.media_revision()
        return {'value': f"{release.get('value') or MISSING}, Rev. {revision.get('value') or MISSING}",
                'status': 'generated' if release.get('value') and revision.get('value') else 'partial',
                'method': 'derived', 'sources': release['sources'] + revision['sources'],
                'fact_ids': list(dict.fromkeys(release['fact_ids'] + revision['fact_ids'])),
                'dynamic_fields': {'sas.release': release, 'sas.revision': revision},
                'order_number': order, 'reason': FIELDS['internal_reference']}

    def resolve(self, suffix, row):
        if suffix == 'products[].name':
            records = self.products(row)
            return {'value': '\n'.join(r.get('value') or MISSING for r in records), 'rows': records,
                    'status': 'confirmed' if all(r.get('value') for r in records) else 'partial',
                    'method': 'derived', 'sources': [s for r in records for s in r['sources']],
                    'fact_ids': list(dict.fromkeys(i for r in records for i in r['fact_ids']))}
        if suffix == 'contracts_site_number':
            return self.contracts(row)
        if suffix == 'internal_reference':
            return self.internal_reference(row)
        column = {'site_name':'site_name', 'technical_support_site_number':'site_number',
                  'expiration_date':'expiry_date', 'operating_system':'platform'}.get(suffix)
        if column is None:
            return missing('No reviewed licence mapping exists for this field.')
        record = self.value(row, column)
        value = record.get('value')
        if value is not None and suffix == 'expiration_date':
            try:
                expires = date.fromisoformat(value)
                months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
                record = dict(record, raw_value=value, value=f'{expires.day:02d}{months[expires.month-1]}{expires.year}', method='derived')
            except ValueError:
                return missing('The supplied licence expiration could not be interpreted as a calendar date.')
        if value is not None and suffix == 'operating_system':
            record = dict(record, raw_value=value, value=PLATFORMS.get(value.upper(), value), method='derived', derivation=FIELDS[suffix])
        return record

    def summary(self):
        from .cover import environment_label
        customer, environment = customer_record(self.resolver), self.resolver.pick('identity.environment')
        platforms = [self.resolve('operating_system', row) for row in self.groups] or [missing('No licence platform supplied.')]
        platform = ', '.join(dict.fromkeys(str(r.get('value') or MISSING) for r in platforms))
        value = f"{customer.get('value') or MISSING} has licensed the following SAS® Software for the {environment_label(environment['value']) if environment.get('value') else MISSING} on {platform} servers:"
        return {'value': value, 'status': 'generated' if customer.get('value') and environment.get('value') and all(r.get('value') for r in platforms) else 'partial',
                'method': 'template_standard', 'sources': [{'type':'template_standard', 'path':'SAS 9.4 Installation Report - TEMPLATE.docx',
                            'sha256':load_contract()['source_template_sha256'], 'locator':'w:body child 162 (zero-based); licensing introduction'},
                           *[s for r in [customer, environment, *platforms] for s in r['sources']]],
                'fact_ids': list(dict.fromkeys(i for r in [customer, environment, *platforms] for i in r.get('fact_ids', []))),
                'dynamic_fields': {'customer':customer, 'environment':environment, 'licensed_platforms':platforms},
                'reason': 'Original standard introduction with supplied licence platforms; no original example installation values are reused.'}

    def mapping(self):
        fields = [{'field':'licensing.summary', 'rule':'Original standard introduction; customer/environment from collector and licensed platform from SID.', 'record':self.summary()}]
        for row in self.groups or [{}]:
            for suffix, rule in FIELDS.items():
                fields.append({'field':f"licenses[{row.get('order_number')}/{row.get('site_number')}].{suffix}",
                               'order_number':row.get('order_number'), 'technical_support_site':row.get('site_number'),
                               'rule':rule, 'record':self.resolve(suffix,row)})
        return {'schema':'sas94-page-mapping-v1', 'template_page':9, 'section_id':'licensed-software-components',
                'language':'en', 'generated_at':self.resolver.now, 'fields':fields,
                'summary':dict(Counter(f['record']['status'] for f in fields)),
                'sources_reviewed':self.resolver.bundle.get('sources', []),
                'collection_rule':'Existing SID/tletter, registry.xml and order.xml projections suffice. Contracts Site Number requires explicit commercial evidence or an attributed order/site answer.',
                'limits':'Supplied licences describe licensed products/platforms; they do not measure installation, activation, physical hardware or current contractual rights.'}


def licensing_bounds(tree):
    from .report import NS
    nodes = list(tree.find('w:body', NS))
    starts = [i for i,n in enumerate(nodes) if text_of(n) == 'Licensed Software Components']
    if len(starts) != 1:
        raise ValueError('Expected exactly one Licensed Software Components heading.')
    start = starts[0]
    end = next((i for i in range(start+1,len(nodes)) if text_of(nodes[i]) == 'Deployed Physical Architecture'), None)
    if end is None:
        raise ValueError('The licence section has no recognised end boundary.')
    return start,end


def revise_licenses(bundle, base_docx, output_docx, *, manual_answers=None):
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
    with ZipFile(DEFAULT_TEMPLATE) as z:
        template = etree.fromstring(z.read('word/document.xml'))
    with ZipFile(base_docx) as z:
        parts = {n:z.read(n) for n in z.namelist()}
    for name,digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('Original formatting resource differs: '+name)
    original = parts['word/document.xml']; tree = etree.fromstring(original)
    body = tree.find('w:body',NS); reference = list(template.find('w:body',NS))
    start,end = licensing_bounds(tree); a,b = licensing_bounds(template)
    heading = next(i for i in range(a,b) if text_of(reference[i]).startswith('Information for Tech Support site -'))
    last_table = max(i for i in range(a,b) if reference[i].tag == '{'+NS['w']+'}tbl')
    model = LicenseData(Resolver(bundle,manual_answers))
    replacements = [deepcopy(n) for n in reference[a:heading]]
    # Retain the live section bookmark instead of copying a template bookmark ID.
    replacements[0] = deepcopy(body[start])

    def fill(node,row,product=None):
        paragraphs = [node] if node.tag == '{'+NS['w']+'}p' else node.findall('.//w:p',NS)
        for p in paragraphs:
            for m in reversed(list(TAG.finditer(text_of(p)))):
                key = normalize_field(m[1])
                record = model.summary() if key == 'licensing.summary' else product if product is not None and key.endswith('products[].name') else model.resolve(key.removeprefix('licenses[].'),row)
                value = str(record.get('value') or MISSING).replace('{{','{ {').replace('}}','} }')
                replace_range(p,m.start(),m.end(),value)
            highlight_phrases(p,MISSING)

    for node in replacements:
        fill(node,{})
    for index,row in enumerate(model.groups or [{}]):
        title,table = deepcopy(reference[heading]),deepcopy(reference[heading+1])
        if index:
            for node in (title,table):
                for mark in list(node.xpath('.//w:bookmarkStart | .//w:bookmarkEnd',namespaces=NS)):
                    mark.getparent().remove(mark)
        product_row = next(r for r in table.findall('w:tr',NS) if 'products[].name' in text_of(r))
        position = table.index(product_row)
        for offset,product in enumerate(model.products(row)):
            clone = deepcopy(product_row); fill(clone,row,product); table.insert(position+offset,clone)
        table.remove(product_row)
        fill(title,row); fill(table,row)
        replacements.extend([title,table])
    replacements.extend(deepcopy(n) for n in reference[last_table+1:b])
    formatting = _format_audit(reference[a:b],replacements)
    old_spans = body_child_spans(original); lo,hi = old_spans[start][0],old_spans[end-1][1]
    for node in list(body)[start:end]:
        body.remove(node)
    for offset,node in enumerate(replacements):
        body.insert(start+offset,node)
    serialized = etree.tostring(tree,encoding='UTF-8'); spans = body_child_spans(serialized)
    parts['word/document.xml'] = original[:lo]+serialized[spans[start][0]:spans[start+len(replacements)-1][1]]+original[hi:]
    etree.fromstring(parts['word/document.xml'])
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for name,content in parts.items(): z.writestr(name,content)
    return {'document':str(output.resolve()), 'page_mapping':model.mapping(), 'validation':{
        'status':'passed', 'outside_licensing_xml_byte_identical':True, 'other_zip_members_byte_identical':True,
        'formatting':formatting, 'base_document_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest(), 'physical_pagination':'Requires independent rendering validation.'}}


def mapping_markdown(mapping):
    cell = lambda value: str(value).replace('|','\\|').replace('\n','<br>')
    lines = ['# Licensed Software Components — original template page 9','',
             '| Field | Value / status | Source | Rule |','|---|---|---|---|']
    for field in mapping['fields']:
        record = field['record']
        sources = '; '.join(f"{s.get('path',s.get('type'))}, {s.get('locator','')}, line {s.get('line') or 'not recorded'}" for s in record['sources'])
        lines.append('| '+' | '.join(map(cell,(field['field'],f"{record.get('value') or MISSING} ({record['status']})",sources,field['rule'])))+' |')
    return '\n'.join(lines+['',mapping['collection_rule'],'',mapping['limits'],''])
