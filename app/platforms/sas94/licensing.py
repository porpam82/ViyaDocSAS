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


def deployment_orders(resolver, host=None):
    """Registry first. A unique configured order can fill an absent registry."""
    from .report import ACCEPTED, _host
    installed, configured = [], []
    for fact in resolver.facts_by_key({'software_order.order_number', 'inventory.configured_order'}):
        owner = _host(fact)
        if host is not None and not resolver.same_host(owner, host):
            continue
        if fact.get('evidence_class') == 'installation_registry' and fact['key'] == 'software_order.order_number':
            target = installed
        elif fact['key'] == 'inventory.configured_order' and fact.get('evidence_class') == 'file_configuration':
            target = configured
        else:
            continue
        if fact.get('status') == 'conflict' or (fact.get('status') in ACCEPTED and fact.get('value') and fact.get('source')):
            target.append(fact)
    result = list(installed)
    for fact in configured:
        owner = _host(fact)
        local = [f for f in installed if not owner or resolver.same_host(owner, _host(f))]
        if local:
            if fact['status'] in ACCEPTED and any(f['value'] == fact['value'] for f in local):
                result.append(fact)
        elif any(f['value'] != fact['value'] for f in configured
                 if not owner or resolver.same_host(owner, _host(f))):
            result.append(dict(fact, status='conflict'))
        else:
            result.append(fact)
    return result


def is_lsf_sid(row):
    """Distinguish the distribution family only after validating a supplied row."""
    path = (row.get('source') or {}).get('path') or ''
    return (row.get('evidence_class') == 'supplied_license'
            and bool(re.match(r'LSF[0-9]+_', Path(path).name, re.I)))


def _license_key(row):
    key = tuple(row.get(k) for k in ('order_number', 'site_number', 'platform'))
    source = (row.get('source') or {}).get('source_id')
    if row.get('evidence_class') == 'sas_session':
        return key + ('runtime', row.get('scope', {}).get('host'), source)
    return key + ('LSF' if is_lsf_sid(row) else 'SAS',) + (() if all(key) else (source,))


def supplied_licenses(resolver, orders, rows=None):
    numbers = {f['value'] for f in orders}
    if any(f['status'] == 'conflict' for f in orders):
        return []
    if rows is None:
        rows = resolver.rows('licenses')
    return [r for r in rows if r.get('evidence_class') != 'sas_session'
            and (not numbers or r.get('order_number') in numbers)]


def supplied_products(resolver):
    orders = deployment_orders(resolver)
    products = resolver.rows('licensed_products')
    if not orders or not resolver.rows('licenses'):
        return products
    selected = {(r['source']['source_id'], r.get('site_number')) for r in supplied_licenses(resolver, orders)
                if (r.get('source') or {}).get('source_id')}
    return [r for r in products if ((r.get('source') or {}).get('source_id'), r.get('site_number')) in selected]


class LicenseData:
    def __init__(self, resolver):
        self.resolver = resolver
        grouped = {}
        for row in resolver.rows('licenses'):
            key = _license_key(row)
            grouped.setdefault(key, []).append(row)
        self.groups = [dict(rows[0], _license_rows=rows) for rows in grouped.values()]
        self.report_groups = supplied_licenses(resolver, deployment_orders(resolver), self.groups)
        runtime = [g for g in self.groups if g.get('evidence_class') == 'sas_session']
        self.report_groups = runtime + self.report_groups

    def describe_block(self, node, row):
        """Keep SID entitlements and SETINIT observations visibly source-specific."""
        from .report import NS
        from .software_order import hide_site_rows
        hide_site_rows(node, license_block=True)
        kind = row.get('evidence_class')
        if kind not in {'sas_session', 'supplied_license'}:
            return
        runtime = kind == 'sas_session'
        if node.tag.endswith('}p'):
            prefix = 'Information for Tech Support site - '
            if text_of(node).startswith(prefix):
                label = 'Runtime products (PROC SETINIT)' if runtime else 'Supplied entitlement (SID)'
                if is_lsf_sid(row):
                    label = 'LSF ' + label
                if not runtime and any(g.get('evidence_class') == 'sas_session' for g in self.report_groups):
                    label = 'Supplementary — ' + label
                if runtime and len(self.resolver.hosts) > 1:
                    from .installation_distribution import DistributionData
                    host = row.get('scope', {}).get('host')
                    name = DistributionData(self.resolver).hostname(host).get('value') if host else None
                    if name:
                        label += ' — ' + name
                replace_range(node, 0, len(prefix), label + ' — Tech Support site ')
                from .report import keep_heading
                keep_heading(node)
            return
        # A session cannot supply the commercial order or contract reference.
        # Suppress common details only for a unique matching supplied group.
        if runtime:
            attributes = ('site_name', 'site_number', 'platform', 'expiry_date')
            identity = [self.value(row, k).get('value') for k in attributes]
            matching = [group for group in self.report_groups if group.get('evidence_class') == 'supplied_license'
                        and not is_lsf_sid(group) and all(identity) and [self.value(group,k).get('value') for k in attributes] == identity]
            for tr in node.findall('w:tr', NS):
                label = text_of(tr.find('w:tc', NS)).strip().rstrip(':')
                if (len(matching) == 1 and label in {'Site Name', 'Tech Support Site Number', 'Expiration Date', 'Operating System'}
                        or label == 'Internal Reference'):
                    node.remove(tr)

    def group(self, row):
        if row.get('_license_rows'):
            return row
        return next((g for g in self.groups if _license_key(g) == _license_key(row)), row)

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
        runtime = [r for r in observations if r.get('evidence_class') == 'sas_session']
        if runtime:
            if len(observations) != 1:
                return [missing('Runtime licence product observations require one unchanged source/capture; supplied entitlements remain separate.')]
            return self.runtime_products(runtime[0])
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

    def runtime_products(self, row):
        """Consume only the typed product section embedded in this SETINIT row."""
        from .report import _source_record
        source = row.get('source', {})
        projection = row.get('runtime_product_projection') or {}
        products = row.get('products')
        site_source = row.get('field_sources', {}).get('site_number', {})
        fail = lambda: [missing('No complete, source-bound SETINIT product section was collected for this runtime observation; a supplied SID is not a substitute.')]
        if (row.get('status') != 'confirmed' or row.get('evidence_class') != 'sas_session'
                or not row.get('reported_session_host')
                or row.get('scope', {}).get('host') != row['reported_session_host']
                or not row.get('scope', {}).get('source_group')
                or not source.get('source_id') or not source.get('collected_at')
                or not str(source.get('path', '')).endswith('/setinit.log')
                or not re.fullmatch(r'[0-9a-f]{64}', source.get('sha256') or '')
                or not isinstance(projection, dict)
                or projection.get('kind') != 'setinit_product_expiration_v1'
                or projection.get('complete') is not True
                or projection.get('closure') != 'end_of_file_and_successful_proc_status_required'
                or not row.get('site_number') or projection.get('site_number') != row['site_number']
                or not isinstance(products, list) or not 0 < len(products) <= 1024):
            return fail()
        start, site, header, end = (projection.get(key) for key in
                                    ('section_start_line', 'site_line', 'header_line', 'end_line'))
        if (any(type(value) is not int for value in (start, site, header, end))
                or not 0 < start < site < header < end or end - start > 8192
                or site_source.get('line') != site
                or any(site_source.get(key) != source.get(key) for key in
                       ('source_id', 'path', 'sha256', 'collected_at'))):
            return fail()
        selected, names, used_lines = [], set(), set()
        months = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')
        for product in products:
            if not isinstance(product, dict):
                return fail()
            name, expires, cpu = (product.get(key) for key in ('name', 'expiry_date', 'cpu'))
            lines = product.get('lines')
            if (not isinstance(name, str) or len(name) > 256
                    or (name != 'SAS/SHARE*NET' and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 .,/&()_+:-]*', name))
                    or name.casefold() in names or not isinstance(expires, str)
                    or not re.fullmatch(r'\d{2}[A-Z]{3}\d{4}', expires)
                    or not isinstance(cpu, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', cpu)
                    or product.get('site_number') != row['site_number']
                    or product.get('section_header_line') != header
                    or not isinstance(lines, list) or not lines
                    or any(type(line) is not int or not header < line <= end or line in used_lines for line in lines)
                    or sorted(set(lines)) != lines or len(used_lines) + len(lines) > 4096):
                return fail()
            try:
                expiration = date(int(expires[5:]), months.index(expires[2:5]) + 1, int(expires[:2]))
                if expiration.year < 1900:
                    return fail()
            except ValueError:
                return fail()
            names.add(name.casefold()); used_lines.update(lines)
            related = [site_source, {**source, 'line': header, 'locator': 'SETINIT Product expiration dates section'}]
            evidence = [{**row, 'source': {**source, 'line': line,
                         'locator': 'SETINIT product-expiration line ' + str(line),
                         'related_sources': related}} for line in lines]
            record = _source_record(name, evidence, derivation='Product named in this recorded SAS session SETINIT section; not proof of installation, use or supplied entitlement application.')
            if record.get('value') is None:
                return fail()
            record['runtime_product_details'] = {'expiry_date': expiration.isoformat(), 'cpu': cpu,
                                                'site_number': row['site_number'], 'section_header_line': header}
            selected.append(record)
        return selected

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

    def _release_capture(self, fact, receipt):
        from .registry_details import _capture
        capture, generated = _capture(fact), _capture(receipt)
        if (not capture or not generated or not self.resolver.same_host(capture[0], generated[0])
                or capture[1:-1] != generated[1:-1]):
            return False
        if capture[-1] == generated[-1]:
            return True
        # Verified original-mode output can carry the collection timestamp. The
        # receipt records generation time. Require the exact indexed output.
        check = fact.get('validation') or {}
        if (check.get('parser_location') != 'analysis_machine' or check.get('command_status') != 'completed'
                or check.get('command_exit_code') != 0 or not re.fullmatch(
                    r'gerados/registry-[0-9]{4,6}-current/DeploymentRegistry[.]txt', check.get('shell_payload') or '')):
            return False
        source = next((s for s in self.resolver.bundle.get('sources', [])
                       if s['id'] == fact['source']['source_id']), {})
        package = source.get('package') or {}
        return bool(package.get('sha256') and package.get('integrity_verified') and any(
            p.get('integrity_verified') and p.get('sha256') == package['sha256']
            and p.get('collected_utc') == capture[-1] and self.resolver.same_host(p.get('hostname'), capture[0])
            for p in self.resolver.bundle.get('collection_packages', [])))

    def internal_reference(self, row):
        from .report import Resolver, ACCEPTED
        from .registry_details import GENERATION_KEYS, _generation
        from pathlib import PurePosixPath
        order = row.get('order_number')
        registry = [f for f in self.resolver.facts_by_key({'software_order.order_number'})
                    if f.get('evidence_class') == 'installation_registry' and f.get('status') in ACCEPTED
                    and f.get('value') == order and order]
        # Current ViewRegistry output can supply maintenance while its recorded
        # XML input supplies the order. The existing generation receipt is the
        # only permitted bridge; same host or matching order alone is not one.
        bindings, releases = [], []
        generations = [f for f in self.resolver.facts_by_key(GENERATION_KEYS)
                       if _generation(f, (f.get('scope') or {}).get('source_group'))]
        for installed in registry:
            source, scope = installed.get('source') or {}, installed.get('scope') or {}
            candidates = [f for f in generations
                          if self.resolver.same_host(scope.get('host'), f['scope']['host'])
                          and source.get('hash_basis') == 'source_content'
                          and source.get('path') == f['value']['registry']
                          and source.get('sha256') == f['value']['registry_sha256']
                          and scope.get('source_group') == f['scope']['source_group'] + ':'
                              + str(PurePosixPath(f['value']['registry']).parent)]
            if len(candidates) != 1:
                continue
            receipt = candidates[0]
            matched = [f for f in self.resolver.facts_by_key({'sas.release'})
                       if f.get('status') in ACCEPTED | {'conflict'}
                       and f.get('evidence_class') in {'installation_registry', 'formatted_registry'}
                       and self._release_capture(f, receipt)
                       and f.get('source', {}).get('hash_basis') == 'source_content'
                       and f['source'].get('command') == receipt['source']['command']]
            if matched:
                releases.extend(matched)
                bindings.append({'order': installed, 'generation': receipt})
        linked_ids = {f['id'] for f in releases}
        source_scopes = {(f.get('source', {}).get('source_id'), (f.get('scope') or {}).get('host'))
                         for f in registry}
        facts = [f for f in self.resolver.facts if f.get('key', '').startswith('order.') or
                 (f.get('key') in {'sas.release', 'software_order.order_number'} and
                  ((f.get('source', {}).get('source_id'), (f.get('scope') or {}).get('host')) in source_scopes
                   or f.get('id') in linked_ids))]
        model = EngagementData(Resolver(dict(self.resolver.bundle, facts=facts), {}))
        release, revision = model.installed_release(), model.media_revision()
        conflicting = [f for f in facts if f.get('key') == 'sas.release' and f.get('status') == 'conflict']
        if conflicting:
            release = dict(missing('Current Registry maintenance observations conflict.', 'conflict'),
                           sources=[f['source'] for f in conflicting], fact_ids=[f['id'] for f in conflicting])
            revision = missing('Resolve conflicting installed maintenance before attributing the media revision.', 'conflict')
        if bindings:
            release['registry_generation_bindings'] = bindings
            for binding in bindings:
                for fact in binding.values():
                    if fact['source'] not in release['sources']:
                        release['sources'].append(fact['source'])
                    if fact['id'] not in release['fact_ids']:
                        release['fact_ids'].append(fact['id'])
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
        platforms = [self.resolve('operating_system', row) for row in self.report_groups] or [missing('No licence platform supplied.')]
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
        for row in self.report_groups or [{}]:
            for suffix, rule in FIELDS.items():
                if suffix == 'contracts_site_number':
                    continue
                family = 'LSF/' if is_lsf_sid(row) else ''
                fields.append({'field':f"licenses[{family}{row.get('order_number')}/{row.get('site_number')}].{suffix}",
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
    for index,row in enumerate(model.report_groups or [{}]):
        title,table = deepcopy(reference[heading]),deepcopy(reference[heading+1])
        for node in (title,table):
            model.describe_block(node,row)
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
    from ...documents.integrity import write_docx
    write_docx(parts, output)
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
