"""Software Order table (original template page 7): evidence rules and revision.

The table is located by its original labels, not a physical page number or a
body index (both can vary with the number of servers in a generated report).
"""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import shlex
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import table_span
from .template import DEFAULT_TEMPLATE, load_contract

MISSING = 'To be confirmed'
CATALOG = Path(__file__).with_name('assets') / 'software-order-mapping.json'
LICENSE_COLUMNS = {
    'order_number': 'order_number', 'expiration_date': 'expiry_date',
    'site_name': 'site_name', 'technical_support_sites[].display': 'site_number',
    'operating_systems': 'platform',
}


def word_record(key, record):
    if key == 'software_order.order_date' and record.get('value') and record.get('method') != 'manual':
        value = re.sub(r'\b(\d{4})-(\d{2})-(\d{2})\b', r'\3/\2/\1', record['value'])
        return dict(record, value=value)
    return record


def catalog():
    return json.loads(CATALOG.read_text(encoding='utf-8'))


def missing(reason, *, status='not_found', candidates=None):
    return {'value': None, 'status': status, 'sources': [], 'fact_ids': [],
            'method': 'unresolved', 'reason': reason, 'candidates': candidates or []}


def report_orders(resolver, host=None):
    """Commercial scope includes product and configuration contributions, never SID activation."""
    from .licensing import deployment_orders
    from .report import ACCEPTED, _host
    # A machine can have several configured orders even without a current
    # COMMON record. Preserve ambiguity handling for unbound offline copies.
    installed = [f for f in deployment_orders(resolver, host)
                 if f['key'] != 'inventory.configured_order' or not _host(f)]
    seen = {(_host(f), f['source'].get('source_id'), f['value']) for f in installed}
    keys = {'inventory.registry_history_products', 'inventory.products', 'inventory.configured_order'}
    for fact in resolver.facts_by_key(keys):
        if host is not None and not resolver.same_host(_host(fact), host):
            continue
        if fact.get('status') not in ACCEPTED or not fact.get('source'):
            continue
        if fact['key'] == 'inventory.configured_order':
            if fact.get('evidence_class') == 'file_configuration' and _host(fact) and fact.get('value'):
                installed.append(fact)
            continue
        product = fact.get('value')
        if (not isinstance(product, dict) or fact.get('evidence_class') != 'installation_registry'
                or not product.get('product_id') or not fact['source'].get('path','').endswith('/registry.xml')
                or str(product.get('registry_status') or product.get('status')).lower() in {'failed','removed','uninstalled'}):
            continue
        for key in ('last_order', 'order_number', 'order'):
            number = product.get(key)
            if isinstance(number, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', number):
                # Retain all products in inventory. Cite each contributing registry once per order.
                ref = (_host(fact), fact['source'].get('source_id'), number)
                if ref not in seen:
                    installed.append(dict(fact, value=number, product_id=product['product_id']))
                    seen.add(ref)
    return installed


def preferred_media(facts):
    """For one order and field, prefer the retained Deployment Manager copy."""
    local = [f for f in facts if re.search(r'/SASDeploymentManager/[^/]+/order_data/[^/]+/order(_ext)?\.xml$',
                                          f['source'].get('path', ''))]
    return local or facts


def _order_time_date(fact):
    """Only the compact calendar prefix on the root order of order.xml."""
    ref = fact.get('source') or {}
    value = fact.get('value')
    if (Path(ref.get('path', '')).name != 'order.xml'
            or ref.get('locator') not in {'/order/@time', '/order[1]/@time'}
            or not isinstance(value, str) or not re.fullmatch(r'[0-9]{8,}(?:\.[0-9]+)?', value)):
        return None
    try:
        day = date(int(value[:4]), int(value[4:6]), int(value[6:8]))
    except ValueError:
        return None
    return day.strftime('%d/%m/%Y')


def _site_lines(records, column, orders):
    """Shorten only the display. Keep the order/site/platform records intact."""
    values = list(dict.fromkeys(r['value'] for r in records))
    multiple = len(orders | {r['license_context']['order_number'] for r in records}) > 1
    if len(values) == 1 and (column != 'site_number' or not multiple):
        return values[0]
    lines = []
    for record in records:
        context, value = record['license_context'], record['value']
        site = context['site_number']
        labels = []
        if multiple:
            labels.append(context['order_number'] or 'Order not identified')
        if column != 'site_number' or site != value:
            labels.append(site or 'Site not identified')
        lines.append((' / '.join(labels) + ': ' if labels else '') + value)
    return '\n'.join(dict.fromkeys(lines))


class SoftwareOrderData:
    def __init__(self, resolver):
        from .licensing import deployment_orders, is_lsf_sid, supplied_licenses
        self.resolver = resolver
        self.installed = report_orders(resolver)
        self.licenses = [row for row in supplied_licenses(resolver, deployment_orders(resolver))
                         if not is_lsf_sid(row)]
        if not self.installed:
            # Offline media can still supply an order. A copy in the current
            # SASHome may instead be a renewal with no installation history.
            homes = [Path(f['value']) for f in resolver.facts_by_key({'sas.home', 'sas.paths.home'})
                     if isinstance(f.get('value'), str) and f.get('value')]
            self.licenses = [row for row in self.licenses if not any(
                Path(row['source']['path']).is_relative_to(home) for home in homes)]
        self.orders = {f.get('value') for f in self.installed} or {
            r['order_number'] for r in self.licenses if r.get('order_number')}
        self.rules = {row['field']: row for row in catalog()['fields']}
        self.sources = {row['id']: row for row in resolver.bundle.get('sources', [])}

    def resolve(self, key):
        from .parsers import safe_value
        rule = self.rules.get(key)
        if rule is None:
            return missing('No reviewed Software Order mapping exists for this field.')
        if key == 'software_order.installation_key':
            if hasattr(self.resolver, 'private_order_record'):
                return deepcopy(self.resolver.private_order_record)
            return {'value': 'Withheld — confidential', 'status': 'withheld',
                    'sources': [], 'fact_ids': [], 'method': 'policy', 'reason': rule['rule']}
        observed = self._observed(key)
        if LICENSE_COLUMNS.get(key.removeprefix('software_order.')) in {'site_name', 'site_number', 'platform'}:
            return observed
        answer = self.resolver.manual.get(key)
        if answer is None:
            return observed
        if safe_value(answer) != answer:
            return missing('The answer or its attribution contains unsupported or sensitive content.')
        answer = answer if isinstance(answer, dict) else {'value': answer}
        decision = answer.get('decision')
        # Old provisional depot estimates yield to collected measurements. An
        # explicit review decision still uses the shared resolution/audit rules.
        if (key == 'software_order.depot_space_required' and answer.get('provisional') is True
                and decision not in {'observed', 'manual', 'unresolved'}):
            measured = observed if observed['status'] != 'not_found' else None
            if measured is None and self.commercial_record(key):
                measured = observed
            if measured is not None:
                return dict(measured, provisional_answer_superseded=True,
                            resolution={'type': 'provisional_answer_superseded',
                                        'rejected_manual': deepcopy(answer), 'answer_key': key})
        value = answer.get('value')
        if (decision not in {'observed', 'unresolved'} and value not in (None, '')
                and key.endswith(('site_number', 'order_date'))
                and str(value).strip() in {'0', '00', '000'}):
            return missing('A placeholder is not a confirmed commercial identifier.')
        result = self.resolver.manual_record(key, observed)
        if (decision not in {'observed', 'unresolved'} and value not in (None, '')
                and result.get('method') == 'manual' and result.get('status') == 'provided'):
            result.update(highlight=answer.get('provisional') is True,
                          validation_status='pending_visual_review' if answer.get('provisional') is True else 'operator_provided',
                          reason=answer.get('reason') or answer.get('note') or 'Explicit operator answer.')
        return result

    def _observed(self, key):
        """Resolve original evidence without applying or mutating manual answers."""
        from .report import ACCEPTED, _source_record
        rule = self.rules[key]
        if key == 'software_order.order_description':
            from .general_summary import SummaryData
            return SummaryData(self.resolver).order_field('order.description.v', None)
        if key == 'software_order.customer_representative':
            # This template slot now uses the collector's customer answer by
            # explicit report-owner instruction. A licence site name is not it.
            record = self.resolver.pick('identity.client')
            if record['status'] not in ACCEPTED:
                return missing('Supply or resolve the customer name entered in the collector.',
                               status=record['status'], candidates=record.get('candidates'))
            return dict(record, method='derived', derivation=rule['rule'])
        if key == 'software_order.depot_space_required':
            usage = self.depot_usage()
            if usage is not None:
                return usage
            # Preserve unresolved multi-order coverage without using capacity as usage.
            commercial = self.commercial_record(key)
            if commercial and commercial['status'] == 'not_found':
                return commercial
            return missing('No complete live Depot usage measurement.')
        suffix = key.removeprefix('software_order.')
        column = LICENSE_COLUMNS.get(suffix)
        if column in {'site_name', 'site_number', 'platform'}:
            from .licensing import LicenseData
            model = LicenseData(self.resolver)
            records = []
            for group in model.report_groups:
                field = {'site_number': 'technical_support_site_number', 'site_name': 'site_name',
                         'platform': 'operating_system'}[column]
                record = model.resolve(field, group)
                if not record.get('value'):
                    return record
                records.append(dict(record, license_context={k: group.get(k)
                                    for k in ('order_number', 'site_number', 'platform')}))
            if not records:
                return missing('No corroborated environment licence site.')
            return {'value': _site_lines(records, column, set()), 'status': 'confirmed',
                    'method': 'derived', 'derivation': rule['rule'], 'license_records': records,
                    'sources': [s for r in records for s in r['sources']],
                    'fact_ids': list(dict.fromkeys(i for r in records for i in r['fact_ids']))}
        if any(f['status'] == 'conflict' for f in self.installed):
            return missing('Resolve conflicting installation orders.', status='conflict', candidates=self.installed)
        if column == 'order_number' and self.installed:
            return _source_record('\n'.join(sorted(self.orders)), self.installed,
                                  derivation='Order recorded by the installation registry or configured objects.')
        expirations = self.order_expirations() if column == 'expiry_date' and self.installed else {}
        licenses = self.licenses
        commercial = {}
        if column and self.resolver.facts_by_key({'inventory.order_site_field'}):
            from .licensing import LicenseData, is_lsf_sid
            model = LicenseData(self.resolver)
            for group in model.media_groups:
                if is_lsf_sid(group) or group.get('order_number') not in self.orders:
                    continue
                identity = tuple(group.get(k) for k in ('order_number','site_number','platform'))
                fields = model._commercial(group, column)
                if fields:
                    commercial[identity] = fields[0]
        if column and (licenses or commercial or expirations):
            # Keep order/site associations. Different tiers may have different
            # licences; duplicate files must not lose their individual sources.
            groups = defaultdict(list)
            for row in licenses:
                identity = (row.get('order_number'), row.get('site_number'), row.get('platform'))
                groups[identity].append(row)
            for identity in commercial:
                groups.setdefault(identity, [])
            records = []
            for order, record in expirations.items():
                if not record.get('value'):
                    return record
                records.append(dict(record, license_context={'order_number': order, 'site_number': None}))
            for identity, rows in groups.items():
                if identity[0] in expirations:
                    continue
                if identity in commercial:
                    record = commercial[identity]
                    if not record.get('value'):
                        return record
                    record['license_context'] = dict(zip(('order_number', 'site_number', 'platform'), identity))
                    records.append(record)
                    continue
                values = list(dict.fromkeys(str(r[column]) for r in rows
                              if r.get('status', 'confirmed') in ACCEPTED and r.get(column) not in (None, '')))
                if len(values) != 1 or any(r.get('status', 'confirmed') not in ACCEPTED or not r.get(column) for r in rows):
                    return missing('A licence group has missing, conflicting or unvalidated observations for this field.',
                                   status='conflict' if len(values) > 1 else 'not_found')
                items = [dict(row, source=row.get('field_sources', {}).get(column) or row.get('source')) for row in rows]
                record = _source_record(values[0], items, derivation=rule['rule'])
                if record['status'] not in ACCEPTED:
                    return missing('The licence value has no usable field provenance or is unsafe.')
                record['license_context'] = dict(zip(('order_number', 'site_number', 'platform'), identity))
                records.append(record)
            # Matching order.xml observations corroborate a SID, without
            # converting a depot description or a remote plan into licence data.
            corroboration = {'order_number': {'order.number', 'software_order.order_number'},
                             'site_name': {'order.description.v'},
                             'site_number': {'order.sid.setnumid'}}.get(column, set())
            media = self.resolver.facts_by_key({'order.number'})
            for record in records:
                order = record['license_context']['order_number']
                matching = {f['source']['source_id'] for f in media if f.get('value') == order
                            and f.get('status') in ACCEPTED and f.get('evidence_class') == 'software_order'}
                for fact in self.resolver.facts_by_key(corroboration):
                    if (fact.get('status') in ACCEPTED
                            and (column == 'order_number' or fact.get('source', {}).get('source_id') in matching)
                            and fact.get('evidence_class') in {'software_order', 'installation_registry'}
                            and str(fact.get('value')) == record['value'] and fact.get('source')):
                        if fact['source'] not in record['sources']:
                            record['sources'].append(fact['source'])
                        if fact['id'] not in record['fact_ids']:
                            record['fact_ids'].append(fact['id'])
            values = list(dict.fromkeys(r['value'] for r in records))
            if expirations and len(self.orders) > 1:
                covered = {r['license_context']['order_number'] for r in records}
                if self.orders - covered:
                    return missing('Commercial expiration coverage is incomplete.', candidates=records)
                rendered = '\n'.join(
                    r['license_context']['order_number'] + (f" / {r['license_context']['site_number']}"
                    if r['license_context'].get('site_number') else '') + ': ' + r['value'] for r in records)
            elif column == 'order_number':
                rendered = '\n'.join(values)
            else:
                rendered = _site_lines(records, column, self.orders)
            return {'value': rendered, 'status': 'confirmed', 'method': 'derived', 'derivation': rule['rule'],
                    'sources': [s for r in records for s in r['sources']],
                    'fact_ids': list(dict.fromkeys(i for r in records for i in r['fact_ids'])),
                    'license_records': records}
        return self.commercial_record(key) or missing(rule['missing_action'])

    def order_expirations(self):
        from .report import ACCEPTED, _source_record
        from .order_email import _date
        records = {}
        for number in sorted(self.orders):
            ids = {f['source']['source_id'] for f in self.resolver.facts_by_key({'order.number'})
                   if f.get('value') == number and f['status'] in ACCEPTED and f['evidence_class'] == 'software_order'}
            rows = [f for f in self.resolver.facts_by_key({'software_order.expiration_date'})
                    if f['status'] in ACCEPTED and f.get('order_context', {}).get('order_number') == number
                    and self.sources.get(f['source']['source_id'], {}).get('parser') == 'sas_order_email'
                    and self.email_matches_order(f)]
            if not rows:
                rows = [f for f in self.resolver.facts_by_key({'order.expiration_date'})
                        if f['status'] in ACCEPTED and f['evidence_class'] == 'software_order'
                        and f['source']['source_id'] in ids]
            values = {_date(f['value']) for f in rows if isinstance(f['value'], str) and _date(f['value'])}
            if len(values) > 1:
                records[number] = missing('Commercial expiration dates disagree.', status='conflict', candidates=rows)
            elif values:
                records[number] = _source_record(values.pop(), rows)
        return records

    def email_matches_order(self, fact):
        from .report import ACCEPTED
        source = self.sources.get(fact.get('source', {}).get('source_id'), {})
        if source.get('parser') != 'sas_order_email':
            return True
        context = fact.get('order_context', {})
        licenses = [r for r in self.licenses if r.get('status') in ACCEPTED]
        if not context.get('order_number'):
            return False
        if any(f['status'] == 'conflict' for f in self.installed) or (self.orders and context['order_number'] not in self.orders):
            return False
        matched = [r for r in licenses if r.get('order_number') == context['order_number']]
        if not matched:
            return not licenses or any(f.get('value') == context['order_number'] for f in self.installed)
        sites = set(context.get('technical_support_sites', []))
        return not sites or sites.issubset({str(r.get('site_number')) for r in matched})

    def commercial_record(self, key):
        from .report import ACCEPTED, _source_record
        # Remaining commercial fields require explicitly named evidence. Never borrow
        # SiteID from a plan, Linux distribution data, file mtimes or du output.
        suffix = key.removeprefix('software_order.')
        keys = {key}  # An unlinked media file cannot establish the installed order.
        if suffix == 'order_date' and self.installed:
            from .order_email import _date
            numbers = self.resolver.facts_by_key({'order.number'})
            dates = self.resolver.facts_by_key({'order.date'})
            times = self.resolver.facts_by_key({'order.media_timestamp'})
            mail = [f for f in self.resolver.facts_by_key({key}) if f.get('status') in ACCEPTED
                    and f.get('evidence_class') == 'software_order' and self.email_matches_order(f)
                    and f.get('order_context', {}).get('order_number')
                    and isinstance(f.get('value'), str) and _date(f['value'])]
            records = []
            for number in sorted(self.orders):
                refs = [f for f in numbers if f.get('value') == number and f.get('status') in ACCEPTED
                        and f.get('evidence_class') == 'software_order']
                ids = {f['source']['source_id'] for f in refs}
                rows = [f for f in mail if f['order_context']['order_number'] == number]
                if not rows:
                    rows = [f for f in dates if f.get('status') in ACCEPTED
                       and f.get('evidence_class') == 'software_order' and f['source']['source_id'] in ids
                       and isinstance(f.get('value'), str) and _date(f['value'])]
                    rows = [f for f in rows if Path(f['source']['path']).name.lower() == 'soi.html'] or preferred_media(rows)
                basis = 'explicit_commercial_date'
                values = {_date(f['value']) for f in rows}
                if not rows:
                    rows = preferred_media([f for f in times if f.get('status') in ACCEPTED
                        and f.get('evidence_class') == 'software_order' and f['source']['source_id'] in ids
                        and _order_time_date(f)])
                    values = {_order_time_date(f) for f in rows}
                    basis = 'order_xml_time_fallback'
                if len(values) > 1:
                    return missing('Commercial dates disagree for the same order.', status='conflict', candidates=rows)
                if values:
                    value = next(iter(values))
                    used = {f['source']['source_id'] for f in rows}
                    evidence = rows + [f for f in refs if f['source']['source_id'] in used]
                    records.append(dict(_source_record(f'{number}: {value}' if len(self.orders)>1 else value, evidence),
                                        order_number=number, date_basis=basis))
            if records:
                result = _source_record('\n'.join(r['value'] for r in records), records,
                                        derivation=self.rules[key]['rule'])
                result['fact_ids'] = list(dict.fromkeys(i for r in records for i in r['fact_ids']))
                result['date_basis'] = {r['order_number']: r['date_basis'] for r in records}
                if len(records) < len(self.orders):
                    result['status'] = 'partial'
                return result
        if suffix == 'technical_support_sites[].display':
            keys.add('software_order.technical_support_site')
        allowed = {'software_order', 'operator_assertion', 'manual_user'}
        if suffix == 'order_number':
            allowed.add('installation_registry')
        candidates = [f for f in self.resolver.facts_by_key(keys) if f.get('evidence_class') in allowed and f.get('status') in ACCEPTED
                      and f.get('value') not in (None, '') and self.email_matches_order(f)]
        mail = [f for f in candidates if self.sources.get(f['source']['source_id'], {}).get('parser') == 'sas_order_email']
        orders = self.orders
        if mail and len(mail) == len(candidates) and orders - {f['order_context']['order_number'] for f in mail}:
            return missing('Order-mail evidence does not cover every licensed order; resolve the missing order context.')
        if suffix in {'site_number', 'contracts_site_number'}:
            candidates = [f for f in candidates if str(f['value']).strip() not in {'0', '00', '000'}]
        values = list(dict.fromkeys(str(f['value']) for f in candidates))
        if len(values) == 1 or (values and suffix == 'technical_support_sites[].display'):
            result = _source_record('\n'.join(values), candidates, derivation=self.rules[key]['rule'])
            if result['status'] in ACCEPTED:
                return result
        if len(values) > 1:
            return missing('Different values require explicit order/site attribution or an operator resolution.',
                           status='conflict', candidates=candidates)
        return None

    def _same_depot(self, rows):
        """Require the same measured path and matching order media on every owner."""
        identities = None
        for row in rows:
            source = row['source']
            command = source.get('command') or []
            if not isinstance(command, list) or not all(isinstance(arg, str) for arg in command):
                return []
            try:
                args = (shlex.split(command[0].removesuffix('; allocated size, no symbolic-link traversal'))
                        if len(command) == 1 else command)
            except ValueError:
                return []
            flag = '-sh' if row['key'].endswith('_human') else '-sk'
            if len(args) != 3 or args[:2] != ['du', flag] or not args[2].startswith('/'):
                return []
            roots = {}
            for fact in self.resolver.facts_by_key({'order.number'}):
                ref = fact.get('source', {})
                order = fact.get('value')
                if (fact.get('status') != 'confirmed' or fact.get('evidence_class') != 'software_order'
                        or order not in self.orders or not ref.get('source_id')
                        or not re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
                        or ref.get('hash_basis') != 'source_content'
                        or not row['scope'].get('source_group')
                        or fact['scope'].get('source_group') != (
                            row['scope']['source_group'] + ':' + str(Path(ref.get('path') or '').parent))
                        or ref.get('path') != f'{args[2]}/order_data/{order}/order.xml'):
                    continue
                origin = ref.get('sanitized_from') or ref
                roots[(ref['path'], origin['sha256'], ref['sha256'])] = fact
            if len(roots) != len({key[0] for key in roots}):
                return []
            if identities is None:
                identities = {key: [f] for key, f in roots.items()}
            elif roots.keys() != identities.keys():
                return []
            else:
                for key, fact in roots.items():
                    identities[key].append(fact)
        return [f for group in identities.values() for f in group]

    def depot_usage(self):
        """Use observed occupied space in this slot, never a minimum-size claim.

        Keep sources/hosts and decline distinct depot paths or measurements;
        a multi-tier report must not sum copies or choose an arbitrary depot.
        Offline copies and partial du output cannot measure the SAS host depot.
        """
        from .report import _source_record, ACCEPTED
        for key in ('sas.paths.depot_size_human', 'sas.paths.depot_size_bytes'):
            rows = [f for f in self.resolver.facts if f['key'] == key
                    and f.get('status') in ACCEPTED and f.get('evidence_class') == 'live_system'
                    and f.get('scope', {}).get('host')]
            values = []
            accepted = []
            for row in rows:
                value = row.get('value')
                if key.endswith('_human'):
                    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[0-9]+(?:\.[0-9]+)?[KMGTPEZY]?)', value):
                        continue
                    rendered = value
                else:
                    if not isinstance(value, dict) or value.get('complete') is not True:
                        continue
                    size = value.get('allocated_bytes')
                    if isinstance(size, bool) or not isinstance(size, (int, float)) or size < 0:
                        continue
                    rendered = '<0.01 GiB' if 0 < size < 0.01 * 1024**3 else f'{size / 1024**3:.2f} GiB'
                values.append(rendered)
                accepted.append(row)
            if not accepted:
                continue
            contexts = {(r['scope']['host'], json.dumps(r.get('source', {}).get('command'), sort_keys=True)) for r in accepted}
            media = self._same_depot(accepted) if len(contexts) > 1 else []
            captures = {row['scope'].get('source_group') for row in accepted}
            sizes = {f['value']['allocated_bytes'] for f in self.resolver.facts_by_key({'sas.paths.depot_size_bytes'})
                     if media and f['scope'].get('source_group') in captures and f.get('status') in ACCEPTED
                     and f.get('evidence_class') == 'live_system' and isinstance(f.get('value'), dict)
                     and f['value'].get('complete') is True and type(f['value'].get('allocated_bytes')) is int}
            if len(set(values)) != 1 or len(sizes) > 1 or (len(contexts) != 1 and not media):
                return missing('Multiple depot measurements require an explicit order/depot selection; sizes are not summed.',
                               status='conflict', candidates=[{'value':r['value'], 'source':r.get('source')} for r in accepted])
            return _source_record(values[0] + ' (occupied)', accepted + media,
                                  derivation=self.rules['software_order.depot_space_required']['rule'])
        return None

    def page_mapping(self):
        mapping = catalog()
        mapping.update(client=self.resolver.bundle.get('client'), environment=self.resolver.bundle.get('environment'),
                       generated_at=self.resolver.now)
        hidden = {'software_order.site_number', 'software_order.contracts_site_number'}
        mapping['fields'] = [{**rule, 'visible': rule['field'] not in hidden,
                              'record': self.resolve(rule['field'])} for rule in mapping['fields']]
        mapping['summary'] = dict(Counter(r['record']['status'] for r in mapping['fields']))
        mapping['sources_reviewed'] = self.resolver.bundle.get('sources', [])
        mapping['excluded_order_mail_sources'] = list({f['source']['source_id']: {
            'source': f['source'], 'order_context': f.get('order_context'),
            'reason': 'Mail order/site does not match the licensed order context.'}
            for f in self.resolver.facts if not self.email_matches_order(f)}.values())
        mapping['excluded_planning_observations'] = [
            {'key': f['key'], 'value': f['value'], 'status': f['status'], 'source': f['source']}
            for f in self.resolver.facts if f.get('evidence_class') in {'planned', 'planned_configuration'}
            and f.get('key') in {'software_order.order_number', 'software_order.site_number',
                                'software_order.technical_support_site', 'identity.customer_name',
                                'plan.OrderNumber', 'plan.TSSiteNumber', 'plan.SiteID'}]
        return mapping


def hide_site_rows(table, *, license_block=False, size=None):
    from .report import NS
    size_labels = {'Space Required for Software Depot', 'Software Depot space occupied', 'Software Depot Size'}
    for row in table.findall('w:tr', NS):
        label = text_of(row.find('w:tc', NS)).strip().rstrip(':')
        if label in size_labels:
            replacement = 'Software Depot Size'
            paragraph = row.find('w:tc/w:p', NS)
            start = text_of(paragraph).index(label)
            replace_range(paragraph, start, start+len(label), replacement)
        if label == 'Contracts Site Number' or (not license_block and label == 'Site Number'):
            table.remove(row)


def prepare_order_table(table, *, size=None):
    """Reuse the controlled Order Date formatting for the additional T05 field."""
    from .report import NS
    from .word_integrity import PARA_ID, TEXT_ID
    hide_site_rows(table, size=size)
    rows = {text_of(row.find('w:tc', NS)).strip().rstrip(':'): row
            for row in table.findall('w:tr', NS)}
    if 'Order Description' in rows:
        return
    row = deepcopy(rows['Order Date'])
    # New row and paragraphs have no prior Word identity. A copied textId
    # without its paraId violates MS-DOCX 2.6.2.4 even when the SDK accepts it.
    for node in row.iter():
        node.attrib.pop(PARA_ID, None)
        node.attrib.pop(TEXT_ID, None)
    for p, value in zip(row.findall('w:tc/w:p', NS),
                        ('Order Description:', '{{software_order.order_description}}'), strict=True):
        replace_range(p, 0, len(text_of(p)), value)
    rows['Order Date'].addnext(row)


def _order_table(tree):
    from .report import NS
    tables = [t for t in tree.find('w:body', NS).findall('w:tbl', NS)
              if text_of(t.find('w:tr/w:tc', NS)) == 'SAS Software Order']
    if len(tables) != 1:
        raise ValueError('Expected exactly one SAS Software Order table; no changes made.')
    return tables[0]


def revise_software_order(bundle, base_docx, output_docx, *, manual_answers=None, installation_key_email=None):
    """Revise only T05; copy all bytes before/after it and every other ZIP part."""
    from .evidence import validate_bundle
    from .report import NS, TAG, Resolver, _format_audit
    if not validate_bundle(bundle)['passed']:
        raise ValueError('The evidence package failed validation.')
    output = Path(output_docx)
    if output.exists():
        raise FileExistsError(output)
    contract = load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest() != contract['neutral_template_sha256']:
        raise ValueError('The controlled template has changed.')
    with ZipFile(DEFAULT_TEMPLATE) as z:
        template = etree.fromstring(z.read('word/document.xml'))
    with ZipFile(base_docx) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    for name, digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[name]).hexdigest() != digest:
            raise ValueError('The base report does not retain the original resource: ' + name)
    original = parts['word/document.xml']
    tree = etree.fromstring(original)
    target, prototype = _order_table(tree), _order_table(template)
    table_index = list(tree.find('w:body', NS).findall('w:tbl', NS)).index(target)
    start, end = table_span(original, table_index)
    model = SoftwareOrderData(Resolver(bundle, manual_answers))
    mapping = model.page_mapping()
    records = {f['field']: f['record'] for f in mapping['fields']}
    hide_site_rows(target, size=records['software_order.depot_space_required'])
    prepare_order_table(prototype, size=records['software_order.depot_space_required'])
    if not any(text_of(tr.find('w:tc', NS)) == 'Order Description:' for tr in target.findall('w:tr', NS)):
        row = next(tr for tr in prototype.findall('w:tr', NS) if 'software_order.order_description' in text_of(tr))
        target.insert(prototype.index(row), deepcopy(row))
    if len(target.findall('w:tr', NS)) == len(prototype.findall('w:tr', NS))-1:
        row = next(tr for tr in prototype.findall('w:tr', NS) if 'software_order.depot_space_required' in text_of(tr))
        target.insert(prototype.index(row), deepcopy(row))
    document_key = None
    if installation_key_email is not None:
        from .evidence import _check_local_path, MAX_FILE_BYTES
        from .order_email import installation_key_for_document
        source_path = _check_local_path(installation_key_email)
        with source_path.open('rb') as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError('Order e-mail exceeds the supported source size')
        source = next((s for s in bundle['sources'] if s.get('parser') == 'sas_order_email'
                       and Path(s['path']).absolute() == source_path
                       and s.get('sha256') == hashlib.sha256(raw).hexdigest()), None)
        if source is None:
            raise ValueError('Selected order e-mail must match a parsed source and its recorded hash')
        document_key, context, reference = installation_key_for_document(raw, source_path.name)
        expected = model.resolve('software_order.order_number')
        if (expected.get('value') != context['order_number'] or not model.email_matches_order(
                {'source': {'source_id': source['id']}, 'order_context': context})):
            raise ValueError('Selected e-mail does not match the single order/site in this report')
        record = records['software_order.installation_key']
        record.update(value='Included in document', status='confirmed', method='automatic',
                      value_storage='document_only', order_context=context,
                      sources=[{'source_id': source['id'], 'path': source['path'],
                                'sha256': source['sha256'], **reference}],
                      reason='Explicit report-owner request to render the selected e-mail Installation Key; value is not repeated in diagnostics.')
        mapping['summary'] = dict(Counter(f['record']['status'] for f in mapping['fields']))
    rows, originals = target.findall('w:tr', NS), prototype.findall('w:tr', NS)
    if len(rows) != len(originals):
        raise ValueError('Software Order row structure differs from the original template.')
    for row, reference in zip(rows, originals):
        cells, source_cells = row.findall('w:tc', NS), reference.findall('w:tc', NS)
        if len(cells) != 2 or text_of(cells[0]) != text_of(source_cells[0]):
            raise ValueError('Software Order labels differ from the original template.')
        if not TAG.search(text_of(source_cells[1])):
            continue
        cell = deepcopy(source_cells[1])
        row.replace(cells[1], cell)
        for paragraph in cell.findall('.//w:p', NS):
            before = text_of(paragraph)
            for match in reversed(list(TAG.finditer(before))):
                record = word_record(match[1], records[match[1]])
                value = str(record['value']) if record['value'] is not None else MISSING
                if match[1] == 'software_order.installation_key' and document_key is not None:
                    value = document_key
                replace_range(paragraph, match.start(), match.end(), value.replace('{{', '{ {').replace('}}', '} }'))
                if record.get('highlight'):
                    highlight_phrases(paragraph, value)
            highlight_phrases(paragraph, MISSING)
    formatting = _format_audit([prototype], [target])
    serialized = etree.tostring(tree, encoding='UTF-8')
    new_start, new_end = table_span(serialized, table_index)
    parts['word/document.xml'] = original[:start] + serialized[new_start:new_end] + original[end:]
    etree.fromstring(parts['word/document.xml'])  # Validate the byte-preserving splice.
    output.parent.mkdir(parents=True, exist_ok=True)
    from .word_integrity import write_docx
    if document_key:
        from .private_order import validate_key_scope
        from ...documents.confidentiality import validate_docx_confidentiality
        validate_key_scope(parts, document_key)
        validate_docx_confidentiality(parts)
    write_docx(parts, output)
    return {'document': str(output.resolve()), 'page_mapping': mapping, 'validation': {
        'status': 'passed', 'outside_order_table_xml_byte_identical': True,
        'other_zip_members_byte_identical': True, 'formatting': formatting,
        'original_template_sha256': contract['source_template_sha256'],
        'base_document_sha256': hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'physical_pagination': 'Requires separate rendering validation.'}}


def mapping_markdown(mapping):
    def cell(value):
        return str(value).replace('|', '\\|').replace('\n', '<br>')
    lines = ['# Software Order Information — original template page 7', '',
             '| Field | Value / status | Evidence | Collection / missing action |', '|---|---|---|---|']
    for field in mapping['fields']:
        record = field['record']
        state = record['status'] + ('; provisional — verify' if record.get('highlight') else '')
        sources = '; '.join(f"{s.get('path', s.get('type'))}, {s.get('locator', '')}, line {s.get('line') or 'not recorded'}"
                            for s in record.get('sources', [])) or record.get('reason', '')
        lines.append('| ' + ' | '.join(map(cell, [field['element'],
            f"{record['value'] if record['value'] is not None else MISSING} ({state})",
            sources, field['collection'] + ' ' + field['missing_action']])) + ' |')
    lines += ['', '## Interpretation', '', *('- ' + note for note in mapping['notes']), '',
              'All timestamps, source hashes, field locators and licence contexts are retained in Software_Order_Mapping.json. '
              'A missing source timestamp remains null; report generation time is not a collection timestamp.', '']
    if mapping.get('excluded_planning_observations'):
        lines += ['## Excluded plan evidence', '',
                  'These planned observations do not populate this table. Conflicts require review of the plan supplied for the environment.', '',
                  '| Field | Planned value | Source state | Source |', '|---|---|---|---|']
        for item in mapping['excluded_planning_observations']:
            source = item['source']
            lines.append('| ' + ' | '.join(map(cell, [item['key'], item['value'], item['status'],
                          source.get('path', '') + ', ' + source.get('locator', '')])) + ' |')
        lines.append('')
    return '\n'.join(lines)
