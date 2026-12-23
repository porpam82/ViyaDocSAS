"""Original template page 9, order sites with attributed field-level fallbacks."""
from collections import Counter, defaultdict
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
    'site_name': 'One identified order site. Prefer its optional mail and commercial name before the SID or verified session.',
    'technical_support_site_number': 'Technical support identifier only, scoped to this site and order.',
    'contracts_site_number': 'Explicit contract-site identifier from an attributed order/site answer or matching commercial evidence; never SID SITE or plan SiteID.',
    'expiration_date': 'Commercial site expiry, then matching SID or eligible SAS session, displayed as DDMMMYYYY.',
    'operating_system': 'Licensed platform from the same technical site. Expand recognised codes.',
    'internal_reference': 'Explicit matching commercial release reference, otherwise installed SAS release and media ship_event matched to this licence order, using registry.xml and order.xml.',
    'products[].name': 'Explicit licensed products by order, site, platform and family. SETINIT only fills absent SAS product lists.',
}
PLATFORMS = {'LIN X64': 'Linux for x64', 'LINUX X86-64': 'Linux for x64',
             'LINUX_X86-64': 'Linux for x64', 'LINUX FOR X64': 'Linux for x64',
             'WX64': 'Microsoft Windows for x64', 'WINDOWS X64': 'Microsoft Windows for x64'}


def platform_key(value):
    key = (value or '').replace('®', '').upper()
    if key == 'WX64_WKS':
        return 'MICROSOFT WINDOWS WORKSTATION FOR X64'
    return PLATFORMS.get(key, key).upper()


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


def without_foundation(resolver, host):
    """Return evidence of absence only for a current, host-bound inventory."""
    from .registry_details import MARKER
    from .report import ACCEPTED
    if not host:
        return []
    products = [p for p in resolver.rows('products', host)
                if p.get('status') in ACCEPTED and p.get('evidence_class') == 'installation_registry']
    if not products or any(p.get('derivation') != MARKER or p.get('product_id') == 'base'
                           or p.get('name') == 'Base SAS' for p in products):
        return []
    paths = {'sas.root', 'sas.root_directory', 'configuration.SASROOT', 'sas.executable',
             'sas.paths.executable', 'sas.config_file', 'sas.paths.batch_config',
             'sas.paths.foundation_config', 'sas.paths.foundation_nls_config'}
    if any(resolver.same_host(f.get('scope', {}).get('host'), host)
           and f.get('evidence_class') not in {'planned_configuration', 'software_order'}
           and (f.get('status') == 'conflict' or f.get('status') in ACCEPTED and f.get('value'))
           for f in resolver.facts_by_key(paths)):
        return []
    return products


def is_lsf_sid(row):
    """Distinguish the distribution family only after validating a supplied row."""
    path = (row.get('source') or {}).get('path') or ''
    if row.get('evidence_class') != 'supplied_license':
        return False
    if row.get('license_family'):
        return row['license_family'].upper() == 'LSF'
    return bool(re.match(r'LSF[0-9]+_', Path(path).name, re.I))


def configured_license_records(raw):
    """Keep distinct feature records. A tletter date never dates a licence."""
    lines = raw.decode('ascii', 'replace').splitlines()
    # The independent SAS product letter cannot provide LSF feature validity.
    lines = lines[:next((i for i, line in enumerate(lines)
                         if re.fullmatch(r'\s*\$_Filename\s*=\s*tletter\.txt\s*', line, re.I)), len(lines))]
    families = {line.partition('=')[2].strip().upper() for line in lines
                if re.match(r'^\s*License_prod\s*=', line, re.I)}
    months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
    for line, text in enumerate(lines, 1):
        feature = re.fullmatch(r'\s*(FEATURE|INCREMENT)\s+([\w.+-]+)\s+([\w.-]+)\s+[0-9.]+\s+'
                               r'(permanent|\d{1,2}-[a-z]{3}-\d{4})\s*', text, re.I | re.ASCII)
        if feature:
            product, vendor, expiry = feature.group(2, 3, 4)
            if not (vendor.lower() in {'lsf', 'lsf_ld'} or
                    vendor.lower() == 'platform' and product.upper().startswith('LSF')):
                continue
            record = dict(kind=feature[1].upper(), family='LSF', product=product, vendor=vendor)
        elif families == {'LSF'}:
            if re.fullmatch(r'\s*License_prod\s*=\s*LSF\s*', text, re.I):
                yield dict(kind='License_prod', family='LSF', product='LSF'), line
                continue
            declared = re.fullmatch(r"[\s;]*EXPIRE\s*=\s*'(\d{1,2}[A-Z]{3}\d{4})'D\s*;?\s*", text, re.I)
            if not declared:
                continue
            record = dict(kind='EXPIRE', family='LSF')
            expiry = declared[1]
        else:
            continue
        if expiry.lower() == 'permanent':
            record['permanent'] = True
        else:
            value = expiry.upper().replace('-', '')
            try:
                record['expiry_date'] = date(int(value[-4:]), months.index(value[-7:-4])+1,
                                             int(value[:-7])).isoformat()
            except ValueError:
                continue
        yield record, line


def _license_key(row):
    key = tuple(row.get(k) for k in ('order_number', 'site_number', 'platform'))
    source = (row.get('source') or {}).get('source_id')
    if row.get('evidence_class') == 'sas_session':
        scope = row.get('scope') or {}
        return key + ('runtime', scope.get('host'), source, scope.get('component'),
                      scope.get('configuration_root'), scope.get('level'))
    if is_lsf_sid(row):
        ref = row['source']
        digest = (ref.get('sanitized_from') or ref).get('sha256')
        return key + ('LSF', digest if ref.get('hash_basis') == 'source_content' and digest else source)
    return key + ('SAS',) + (() if all(key) else (source,))


def supplied_licenses(resolver, orders, rows=None):
    numbers = {f['value'] for f in orders}
    if any(f['status'] == 'conflict' for f in orders):
        return []
    if rows is None:
        rows = resolver.rows('licenses')
    return [r for r in rows if r.get('evidence_class') != 'sas_session'
            and (not numbers or r.get('order_number') in numbers)]


def selected_sid(resolver, host, order):
    """Require the installation's literal path and the same machine's verified file."""
    from .capture_scope import same_capture
    from .installation_distribution import DistributionData
    data = DistributionData(resolver)
    selection = data.pick({'sas.sid_file', 'configuration.SAS_INSTALLATION_DATA'}, host,
                          {'file_configuration', 'recorded_configuration', 'manual_user', 'operator_assertion'})
    path = selection.get('value')
    if not isinstance(path, str) or not path.startswith('/') or '..' in Path(path).parts:
        return [], selection
    sources = {s['id']: s for s in resolver.bundle.get('sources', [])}
    matched = []
    for row in resolver.rows('licenses'):
        ref = row.get('source') or {}
        src = sources.get(ref.get('source_id'))
        if (src and src.get('path') == ref.get('path') == path and resolver.same_host(src.get('collection_host'), host)
                and src.get('hash_basis') == ref.get('hash_basis') == 'source_content'
                and any(same_capture(row, {'source': s}, sources) for s in selection['sources'])
                and ref.get('sha256') == src.get('sha256')
                and re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
                and row.get('evidence_class') == 'supplied_license' and row.get('status') in data.accepted
                and row.get('order_number') == order and row.get('site_number')):
            matched.append(row)
    return matched, selection


def _declared_host_roles(resolver):
    """Return physical roles declared for each host.

    ``identity.roles`` is a Collector menu/context value and is deliberately
    excluded here.  Only the explicit host role declaration is used for the
    cover licence selection.  The full licence inventory remains available to
    all other report consumers.
    """
    roles = defaultdict(set)
    accepted = {'confirmed', 'observed', 'provided', 'manual', 'collected',
                'validated', 'configured', 'recorded', 'ok'}
    for fact in resolver.facts:
        if fact.get('key') != 'collection.roles' or fact.get('status') not in accepted:
            continue
        if fact.get('evidence_class') not in {'manual_user', 'operator_assertion',
                                              'document_control'}:
            continue
        host = fact.get('scope', {}).get('host') or fact.get('host')
        if not host:
            continue
        value = fact.get('value')
        values = value if isinstance(value, list) else re.split(r'[,;]', str(value))
        roles[host].update(str(item).strip().casefold() for item in values if str(item).strip())
    return roles


def cover_license_groups(model):
    """Select licence groups for the cover according to the physical tier.

    Grid environments use the explicitly declared Grid Worker/Grid Node host.
    Non-Grid multi-tier environments use the Compute host.  A single-tier
    installation uses its only Compute host.  Grid Control is never used as a
    tie-breaker.  If the role evidence cannot select one host, the complete
    applicable catalogue is retained and the selection is marked unresolved.
    """
    resolver = model.resolver
    roles = _declared_host_roles(resolver)
    ordered_hosts = [h.get('hostname') or h.get('fqdn') for h in resolver.hosts]

    def matching_hosts(names):
        result = []
        for host in ordered_hosts:
            if not host:
                continue
            declared = set()
            for candidate, candidate_roles in roles.items():
                if resolver.same_host(host, candidate):
                    declared.update(candidate_roles)
            if declared & names:
                result.append(host)
        return result

    workers = matching_hosts({'grid-execution', 'grid-node', 'grid-worker'})
    computes = matching_hosts({'compute'})
    if workers:
        selected_hosts = workers
        basis = 'Grid Worker/Grid Node physical role'
    elif len(computes) == 1:
        selected_hosts = computes
        basis = 'Compute physical role'
    elif len(ordered_hosts) == 1 and computes:
        selected_hosts = computes
        basis = 'Single-tier Compute physical role'
    else:
        return list(model.report_groups), {
            'status': 'unresolved',
            'basis': 'No unique Grid Worker, Compute or Single-tier physical role',
            'hosts': [],
            'fallback': 'complete applicable commercial catalogue'
        }

    selected = []
    selected_hosts_set = set(selected_hosts)
    catalog = model.catalog

    def row_host(row):
        source = catalog.get((row.get('source') or {}).get('source_id'), {})
        return source.get('collection_host') or (row.get('scope') or {}).get('host')

    for host in selected_hosts:
        for group in model.host_groups.get(host, []):
            if group in model.report_groups and group not in selected:
                # The report group is shared by all corroborating hosts.  The
                # cover receives a detached group containing only the selected
                # physical-tier rows, so product provenance cannot silently
                # remain attached to the Grid Control or another host.
                rows = [row for row in group.get('_license_rows', [])
                        if any(resolver.same_host(row_host(row), candidate)
                               for candidate in selected_hosts_set)]
                if rows:
                    cover_group = dict(group, _license_rows=rows, _fields={})
                    for key in ('_letter', '_letter_conflict', '_commercial_siblings', '_bindings'):
                        cover_group.pop(key, None)
                    selected.append(cover_group)
    if not selected:
        return list(model.report_groups), {
            'status': 'unresolved',
            'basis': basis,
            'hosts': selected_hosts,
            'fallback': 'complete applicable commercial catalogue',
            'reason': 'No applicable licence group was host-bound to the selected physical role.'
        }
    return selected, {'status': 'selected', 'basis': basis, 'hosts': selected_hosts,
                      'source_hosts': sorted({row_host(row) for group in selected
                                              for row in group.get('_license_rows', []) if row_host(row)})}


def supplied_products(resolver, *, model=None, groups=None):
    """The commercial catalogue used in the selected report context.

    With no ``groups`` argument this preserves the complete catalogue used by
    licence tables and validation.  The cover passes the role-selected groups.
    """
    model = model or LicenseData(resolver)
    if groups is None:
        groups = model.report_groups
    result = []
    for group in groups:
        records = model.products(group)
        for product in records:
            if product.get('value') or product.get('status') == 'conflict' or len(records) > 1:
                result.append(dict(product, name=product.get('value'), site_number=group.get('site_number'),
                                   evidence_class=next(iter(product.get('evidence_classes', [])), None)))
    return result


class LicenseData:
    def __init__(self, resolver):
        self.resolver = resolver
        grouped = {}
        for row in resolver.rows('licenses'):
            key = _license_key(row)
            grouped.setdefault(key, []).append(row)
        self.groups = [dict(rows[0], _license_rows=rows) for rows in grouped.values()]
        orders = deployment_orders(resolver)
        self.runtime = [g for g in self.groups if g.get('evidence_class') == 'sas_session'
                        and not without_foundation(resolver, g.get('scope', {}).get('host'))]
        # Preserve unfiltered technical and installation-order evidence separately.
        self.catalog = {s['id']: s for s in resolver.bundle.get('sources', [])}
        for runtime in self.runtime:
            link = self._installation(runtime)
            if link:
                runtime['_installation'] = link
        from .commercial_licences import combine_sites, letter_index
        self.letters = letter_index(resolver, self.catalog)
        from .environment_licences import applicable
        self.media_groups = self._order_sites([dict(g, _fields={}) for g in
                                                supplied_licenses(resolver, orders, self.groups)])
        commercial = combine_sites(self, self._order_sites(applicable(self)))
        self.report_groups = [g for g in commercial if not is_lsf_sid(g)]
        self.support_groups = self.report_groups

    def _installation(self, row):
        from .capture_scope import same_capture
        from .general_summary import SummaryData
        from .report import ACCEPTED
        host = row.get('scope', {}).get('host')
        if not host or row.get('status') not in ACCEPTED or not row.get('site_number'):
            return
        site = SummaryData(self.resolver).installation_site(host)
        homes = {Path(ref['path']).parent for ref in site['sources']
                 if ref.get('path', '').endswith('/install.properties')
                 and same_capture(row, {'source': ref}, self.catalog)}
        if len(homes) != 1:
            return
        installed = [f for f in deployment_orders(self.resolver, host)
                     if f['evidence_class'] == 'installation_registry']
        if (len({f['value'] for f in installed}) == 1
                and all(f['status'] in ACCEPTED and same_capture(row, f, self.catalog)
                        and Path(f['source'].get('path', '')).parent.parent in homes for f in installed)
                and row.get('order_number') in (None, installed[0]['value'])):
            link = dict(order=installed[0]['value'], site=site, registry=installed)
            if site['value'] == row['site_number']:
                return link
            # A replacement site requires an independently matching current
            # session and local SID. The previous installation site alone
            # cannot establish the replacement or the release association.
            if row.get('site_name') and row.get('expiry_date'):
                row['_replacement_home'] = link

    def _order_sites(self, result):
        from .report import ACCEPTED

        def matches(group, fields):
            return (group.get('order_number') == fields.get('order_number')
                    and group.get('site_number') == fields.get('site_number')
                    and (not fields.get('platform') or platform_key(group.get('platform')) == platform_key(fields['platform']))
                    and (not fields.get('family') or fields['family'] == ('LSF' if is_lsf_sid(group) else 'SAS')))

        fields_by_site = self.resolver.facts_by_key({'inventory.order_site_field'})
        # An explicit site identity conflict disqualifies the whole block,
        # including its higher-priority products, before resolving any field.
        from .commercial_licences import normalized
        conflicting = set()
        for fact in fields_by_site:
            fields = fact.get('value')
            if not isinstance(fields, dict) or fields.get('field') != 'site_name' or not fields.get('value'):
                continue
            for group in result:
                if '_bindings' not in group or not matches(group, fields):
                    continue
                anchors = group.get('_fallbacks') or (group['_license_rows'] if group['_bindings'] else [])
                if any(r.get('site_name') and normalized(r['site_name']) != normalized(fields['value'])
                       for r in anchors):
                    conflicting.add((fact['source']['source_id'], id(group)))
        summary = self.resolver.facts_by_key({'software_order.expiration_date'})
        for fact in [*fields_by_site, *summary]:
            if fact.get('status') not in ACCEPTED or fact.get('evidence_class') != 'software_order':
                continue
            ref = fact.get('source') or {}
            source = self.catalog.get(ref.get('source_id'), {})
            if not ref.get('sha256') or source.get('sha256') != ref['sha256'] or source.get('path') != ref.get('path'):
                continue
            mail = source.get('parser') == 'sas_order_email'
            fields = fact['value']
            priority = 0 if mail else 2 if Path(source['path']).name.lower() == 'soi.html' else 3
            if fact['key'] == 'software_order.expiration_date':
                context = fact.get('order_context', {})
                sites = context.get('technical_support_sites', [])
                if not mail or len(sites) != 1:
                    continue
                scopes = {(f['value'].get('platform'), f['value'].get('family')) for f in fields_by_site
                          if f['source']['source_id'] == source['id'] and isinstance(f['value'], dict)}
                if len(scopes) > 1:
                    continue
                platform_name, family = next(iter(scopes), (None, None))
                fields = dict(platform=platform_name, family=family, order_number=context.get('order_number'),
                              site_number=sites[0], field='expiry_date', value=fact['value'])
                priority = 1
            if (not isinstance(fields, dict) or not fields.get('order_number') or not fields.get('site_number')
                    or fields.get('field') not in {'site_number','site_name','product','platform','expiry_date','internal_reference'}
                    or not fields.get('value')):
                continue
            from .environment_licences import in_scope
            if not in_scope(self, fact, source) or not in_scope(self, fields, {}):
                continue
            candidates = [g for g in result if matches(g, fields) and (source['id'], id(g)) not in conflicting]
            if not candidates:
                continue
            # A commercial block can name both SAS and LSF files. Only
            # identity, platform and release are shared across those families.
            files = fields.get('license_files', [])
            if files:
                candidates = [g for g in candidates if any(
                    Path(r['source']['path']).name in files
                    or r.get('evidence_class') == 'software_order' and r['source']['source_id'] == source['id']
                    for r in g['_license_rows'] + g.get('_media_rows', []))]
            if (len(candidates) == 2 and not files and not fields.get('family')
                    and len({is_lsf_sid(g) for g in candidates}) == 2):
                primary = next(g for g in candidates if not is_lsf_sid(g))
                shared = primary.setdefault('_shared_fields', {}).setdefault(fields['field'], {})
                shared.setdefault(priority, []).append((fields['value'], fact))
            for group in candidates:
                if is_lsf_sid(group):
                    shared = files and fields['field'] in {'site_number', 'site_name', 'platform', 'internal_reference'}
                    explicit = fields.get('family') == 'LSF'
                    if not (shared or explicit):
                        continue
                peers = [g for g in candidates if is_lsf_sid(g) == is_lsf_sid(group)]
                if len(peers) == 1 and (len(candidates) == 1 or files or fields.get('family')):
                    bucket = group['_fields'].setdefault(fields['field'], {})
                    bucket.setdefault(priority, []).append((fields['value'], fact))
        return result

    @staticmethod
    def _commercial(row, column):
        from .report import _source_record
        groups = row.get('_fields', {}).get(column)
        if not groups:
            return []
        rows = groups[min(groups)]
        values = {}
        from .commercial_licences import normalized
        display = {}
        for value, fact in rows:
            key = normalized(value) if column == 'product' else value
            display.setdefault(key, value)
            values.setdefault(key, []).append(fact)
        if column == 'product':
            by_source = {}
            for value, fact in rows:
                by_source.setdefault(fact['source']['source_id'], set()).add(normalized(value))
            if any(names != set(values) for names in by_source.values()):
                return [missing('Commercial product lists disagree within this site.', 'conflict')]
        if len(values) > 1 and column != 'product':
            return [missing('Commercial observations disagree within this site.', 'conflict')]
        return [_source_record(display[value], facts, derivation='Matching commercial technical-site field.')
                for value, facts in values.items()]

    def lsf_location(self, host):
        """Configuration evidence only. A matching Process Manager path corroborates LSF."""
        from .capture_scope import same_capture
        from .component_scope import retained_configuration
        from .key_configuration import absolute
        from .report import _source_record
        files = {'configuration.LSF_LICENSE_FILE': 'lsf.conf', 'configuration.JS_LICENSE_FILE': 'js.conf'}
        catalog = {s['id']: s for s in self.resolver.bundle.get('sources', [])}
        lsf, js = [], []
        for fact in self.resolver.facts_by_key(files):
            ref = fact.get('source') or {}
            source = catalog.get(ref.get('source_id'), {})
            path = ref.get('path', '')
            if (fact.get('evidence_class') == 'file_configuration'
                    and self.resolver.same_host(fact.get('scope', {}).get('host'), host)
                    and self.resolver.same_host(source.get('collection_host'), host)
                    and re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
                    and Path(path).name == files[fact['key']] and not retained_configuration(path)
                    and source.get('path') == path and source.get('sha256') == ref.get('sha256')
                    and ref.get('hash_basis') == 'source_content' and ref.get('line')):
                (lsf if files[fact['key']] == 'lsf.conf' else js).append(fact)
        if not lsf:
            return missing('No local LSF licence configuration.')
        path = lsf[0]['value']
        if not absolute(path) or any(f['status'] != 'confirmed' or f['value'] != path for f in lsf):
            return missing('Unresolved LSF licence configuration.', 'conflict')
        refs = [f for f in js if f['status'] == 'confirmed' and f['value'] == path
                and any(same_capture(f, location, catalog) for location in lsf)]
        result = _source_record(path, [*lsf, *refs], derivation='Configured LSF licence path only.')
        records = []
        for fact in self.resolver.facts_by_key({'inventory.lsf_license_records'}):
            ref = fact.get('source') or {}
            source = catalog.get(ref.get('source_id'), {})
            if (fact.get('status') == 'confirmed' and fact.get('evidence_class') == 'file_configuration'
                    and self.resolver.same_host(fact.get('scope', {}).get('host'), host)
                    and self.resolver.same_host(source.get('collection_host'), host)
                    and source.get('path') == ref.get('path') == path and ref.get('line')
                    and source.get('sha256') == ref.get('sha256') and ref.get('hash_basis') == 'source_content'
                    and any(same_capture(fact, location, catalog) for location in lsf)):
                records.append(_source_record(fact['value'], fact))
        # A supplied file can be a copy, but matching site/order metadata is
        # insufficient. Compare original digests even when redactions differ.
        def original_hash(ref):
            return (ref.get('sanitized_from') or ref).get('sha256')
        hashes = {original_hash(s) for record in records for s in record['sources']}
        copies = [row['source'] for row in self.resolver.rows('licenses') if is_lsf_sid(row)
                  and row['source'].get('hash_basis') == 'source_content'
                  and original_hash(row['source']) in hashes
                  and any(same_capture(row, location, catalog) for location in lsf)]
        return dict(result, configured_records=records, matching_supplied_sources=copies)

    def describe_block(self, node, row):
        """Repeat the template heading and table for each commercial site."""
        if node.tag.endswith('}p'):
            from .report import keep_heading
            keep_heading(node)
        else:
            from .software_order import hide_site_rows
            hide_site_rows(node, license_block=True)

    def group(self, row):
        if row.get('_license_rows'):
            return row
        return next((g for g in self.groups if _license_key(g) == _license_key(row)), row)

    def value(self, row, column):
        from .report import ACCEPTED, _source_record
        rows = self.group(row).get('_license_rows', [row])
        if any(r.get('status', 'confirmed') not in ACCEPTED for r in rows):
            return missing('The licence observation is unvalidated.', 'conflict')
        rows = [r for r in rows if r.get(column) not in (None, '')]
        if not rows:
            return missing('No populated licence field for this group.')
        values = {str(r[column]) for r in rows}
        if len(values) != 1:
            return missing('Supplied files disagree for the same order/site/platform; resolve the renewal or source selection.', 'conflict')
        evidence = [dict(r, source=r.get('field_sources', {}).get(column) or r.get('source')) for r in rows]
        return _source_record(next(iter(values)), evidence + row.get('_bindings', []))

    def products(self, row):
        from .report import ACCEPTED, _source_record
        group = self.group(row)
        observations = group.get('_license_rows', [row])
        commercial = self._commercial(group, 'product')
        if commercial and (min(group['_fields']['product']) <= 2 or not group.get('_letter')):
            return commercial
        if group.get('_letter_conflict'):
            return [missing('Incompatible commercial letter inventories for the same site.', 'conflict')]
        if group.get('_letter'):
            from .commercial_licences import normalized
            names = {}
            for product in group['_letter']:
                name = ' '.join(product['name'].split())
                names.setdefault(normalized(name), (name, []))[1].append(dict(product,
                    source=product.get('field_sources', {}).get('name') or product['source']))
            result = [_source_record(name, rows, derivation='Commercial SID letter product.') for name, rows in names.values()]
            sources = {r['source']['source_id'] for r in observations}
            if any(p.get('source', {}).get('source_id') in sources and p.get('site_number') == row.get('site_number')
                   and p.get('evidence_class') in (None, '', 'supplied_license')
                   and (p.get('status') not in ACCEPTED or not isinstance(p.get('name'), str) or not p['name'].strip())
                   for p in self.resolver.rows('licensed_products')):
                result.append(missing('Incomplete commercial product evidence.'))
            return result
        if is_lsf_sid(group):
            if '_fields' in group:
                return [missing('No applicable commercial product inventory for this LSF licence.')]
            family = self.value(group, 'license_family')
            return [dict(family, value='LSF') if (family.get('value') or '').upper() == 'LSF'
                    else missing('No explicit LSF product declaration.')]
        if len({r['expiry_date'] for r in observations if r.get('expiry_date')}) > 1 or any(r.get('status', 'confirmed') not in ACCEPTED for r in observations):
            return [missing('Conflicting licence observations/renewals require source selection before combining product lists.', 'conflict')]
        runtime = [r for r in observations if r.get('evidence_class') == 'sas_session']
        if runtime:
            if len(observations) != 1:
                return [missing('Runtime licence product observations require one unchanged source/capture; supplied entitlements remain separate.')]
            records = self.runtime_products(runtime[0])
            return [r for r in records if not re.fullmatch(
                r'Available for conditional setinit|Unused OLAP Slot', r.get('value') or '', re.I)
                ] or [missing('No product rows in the verified SETINIT section.')]
        sources = {r.get('source', {}).get('source_id') for r in group.get('_license_rows', [row])}
        selected = [p for p in self.resolver.rows('licensed_products')
                    if p.get('evidence_class') in (None, '', 'supplied_license')
                    and p.get('source', {}).get('source_id') in sources and p.get('site_number') == row.get('site_number')]
        unique = {}
        for product in selected:
            if product.get('status', 'confirmed') not in ACCEPTED or not isinstance(product.get('name'), str) or not product['name'].strip():
                continue
            name = str(product['name']).strip()
            unique.setdefault(name.casefold(), (name, []))[1].append(dict(product,
                source=product.get('field_sources', {}).get('name') or product.get('source')))
        result = [_source_record(name, rows, derivation=FIELDS['products[].name']) for name, rows in unique.values()]
        if len(selected) and any(p.get('status', 'confirmed') not in ACCEPTED or not isinstance(p.get('name'), str) or not p['name'].strip() for p in selected):
            result.append(missing('At least one supplied product observation could not be validated.'))
        if not result and len(group.get('_fallbacks', [])) == 1:
            return self.products(group['_fallbacks'][0])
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
                or without_foundation(self.resolver, row.get('scope', {}).get('host'))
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
        link = row.get('_installation')
        order = link['order'] if link else row.get('order_number')
        registry = link['registry'] if link else [f for f in self.resolver.facts_by_key({'software_order.order_number'})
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
        if link:
            release['installation_site_binding'] = link['site']
            release['sources'].extend(link['site']['sources'])
            release['sources'].append(row.get('field_sources', {}).get('site_number') or row['source'])
            release['fact_ids'].extend(link['site']['fact_ids'])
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
            explicit = self._commercial(row, 'internal_reference')
            return explicit[0] if explicit else self.internal_reference(row)
        column = {'site_name':'site_name', 'technical_support_site_number':'site_number',
                  'expiration_date':'expiry_date', 'operating_system':'platform'}.get(suffix)
        if column is None:
            return missing('No reviewed licence mapping exists for this field.')
        commercial = self._commercial(row, column)
        if column == 'expiry_date' and commercial and row.get('_letter') and min(row['_fields'][column]) > 2:
            commercial = []
        if column == 'expiry_date' and not commercial and row.get('_letter_conflict'):
            return missing('Incompatible commercial letter periods for the same site.', 'conflict')
        if column == 'expiry_date' and not commercial and row.get('_letter'):
            from .commercial_licences import letter_expiration
            record = letter_expiration(row)
            if record.get('product_periods'):
                return record
            commercial = [record]
        if column == 'expiry_date' and is_lsf_sid(row) and not commercial:
            if (row.get('license_family') or '').upper() != 'LSF':
                return missing('The supplied filename cannot establish LSF validity.')
            sources = {r['source']['source_id'] for r in self.group(row).get('_license_rows', [row])}
            records = [f for f in self.resolver.facts_by_key({'inventory.lsf_license_records'})
                       if f['source']['source_id'] in sources and f.get('status') == 'confirmed'
                       and f.get('evidence_class') == 'file_configuration']
            if records and not any(f['value'].get('kind') == 'EXPIRE'
                                   and f['value'].get('expiry_date') == row.get('expiry_date') for f in records):
                return missing('No LSF expiration corroborated before the distribution letter.')
        record = commercial[0] if commercial else self.value(row, column)
        if not record.get('value') and record['status'] != 'conflict' and len(row.get('_fallbacks', [])) == 1:
            record = self.value(row['_fallbacks'][0], column)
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
        names = {}
        for record in platforms:
            label = record.get('value') or MISSING
            names.setdefault(platform_key(label), label)
        platform = ', '.join(names.values())
        value = f"{customer.get('value') or MISSING} has licensed the following SAS® Software for the {environment_label(environment['value']) if environment.get('value') else MISSING} on {platform} servers:"
        return {'value': value, 'status': 'generated' if customer.get('value') and environment.get('value') and all(r.get('value') for r in platforms) else 'partial',
                'method': 'template_standard', 'sources': [{'type':'template_standard', 'path':'SAS 9.4 Installation Report - TEMPLATE.docx',
                            'sha256':load_contract()['source_template_sha256'], 'locator':'w:body child 162 (zero-based); licensing introduction'},
                           *[s for r in [customer, environment, *platforms] for s in r['sources']]],
                'fact_ids': list(dict.fromkeys(i for r in [customer, environment, *platforms] for i in r.get('fact_ids', []))),
                'dynamic_fields': {'customer':customer, 'environment':environment, 'licensed_platforms':platforms},
                'reason': 'Original standard introduction with supplied licence platforms; no original example installation values are reused.'}

    def mapping(self):
        fields = [{'field':'licensing.summary', 'rule':'Original standard introduction; customer/environment from collector and licensed platforms from the corresponding site rows.', 'record':self.summary()}]
        for row in self.report_groups or [{}]:
            for suffix, rule in FIELDS.items():
                if suffix == 'contracts_site_number':
                    continue
                family = 'LSF/' if is_lsf_sid(row) else ''
                fields.append({'field':f"licenses[{family}{row.get('order_number')}/{row.get('site_number')}].{suffix}",
                               'order_number':row.get('order_number'), 'technical_support_site':row.get('site_number'),
                               'commercial_sid_sources': [r['source'] for r in row.get('_license_rows', []) +
                                                          row.get('_commercial_siblings', []) if r.get('evidence_class') == 'supplied_license'],
                               'rule':rule, 'record':self.resolve(suffix,row)})
        return {'schema':'sas94-page-mapping-v1', 'template_page':9, 'section_id':'licensed-software-components',
                'lsf_configuration': {h['hostname']: location for h in self.resolver.hosts if h.get('hostname')
                                      and (location := self.lsf_location(h['hostname']))['status'] != 'not_found'},
                'language':'en', 'generated_at':self.resolver.now, 'fields':fields,
                'summary':dict(Counter(f['record']['status'] for f in fields)),
                'sources_reviewed':self.resolver.bundle.get('sources', []),
                'collection_rule':'Match optional mail, SOI, local renewal and media letters, then eligible SETINIT by field. Separate technical records from commercial groups.',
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
    from .word_integrity import write_docx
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
