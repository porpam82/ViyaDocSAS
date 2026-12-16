"""Environment commercial evidence. Keep the installation order and technical records intact."""
from collections import defaultdict
from datetime import date
from pathlib import Path
import re

from .capture_scope import same_capture
from .component_scope import retained_configuration
from .engagement import missing


def normalized(value):
    return ' '.join((value or '').split()).casefold()


def letter_index(resolver, catalog):
    """Preserve each line and date. Never derive letter rows from SETINIT."""
    from .report import ACCEPTED
    index = defaultdict(list)
    for product in resolver.rows('licensed_products'):
        ref = product.get('source') or {}
        key = ref.get('source_id')
        source = catalog.get(key, {})
        if (product.get('evidence_class') == 'supplied_license' and product.get('status') in ACCEPTED
                and isinstance(product.get('name'), str) and product['name'].strip() and re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
                and source.get('sha256') == ref['sha256']
                and source.get('path') == ref.get('path') and ref.get('line')
                and (ref.get('locator') or '').startswith('tletter')):
            index[key].append(product)
    return index


def signature(rows):
    return frozenset((normalized(p['name']), p.get('expiry_date')) for p in rows)


def local_letter(model, runtime, *, lsf_order=None):
    """A local renewal must agree with the verified installation and session."""
    from .licensing import platform_key, is_lsf_sid
    link = runtime.get('_installation') or runtime.get('_replacement_home')
    if not link or not runtime.get('platform'):
        return []
    host = runtime['scope']['host']
    roots = {Path(s['path']).parent / 'licenses' for s in link['site']['sources']
             if s.get('path', '').endswith('/install.properties')}
    candidates = defaultdict(list)
    for sid in model.resolver.rows('licenses'):
        ref = sid.get('source') or {}
        source = model.catalog.get(ref.get('source_id'), {})
        path = ref.get('path') or ''
        if (sid.get('evidence_class') != 'supplied_license' or sid.get('status') != 'confirmed'
                or is_lsf_sid(sid) != bool(lsf_order)
                or (sid.get('license_family') or 'SAS').upper() != ('LSF' if lsf_order else 'SAS')
                or (lsf_order and sid.get('order_number') != lsf_order)
                or not sid.get('order_number') or sid.get('site_number') != runtime['site_number']
                or platform_key(sid.get('platform')) != platform_key(runtime['platform'])
                or ref.get('hash_basis') != 'source_content' or not re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
                or source.get('sha256') != ref['sha256'] or source.get('path') != path
                or Path(path).parent not in roots or retained_configuration(path)
                or not model.resolver.same_host(source.get('collection_host'), host)
                or not same_capture(runtime, sid, model.catalog)):
            continue
        if runtime.get('_replacement_home') and not sid.get('site_name'):
            continue
        if (runtime.get('site_name') and sid.get('site_name')
                and normalized(runtime['site_name']) != normalized(sid['site_name'])):
            continue
        products = model.letters.get(ref['source_id'])
        if not products:
            continue
        expiry = sid.get('expiry_date')
        dates = {p.get('expiry_date') for p in products}
        # A SAS session cannot verify operational LSF validity. The sibling
        # comparison below uses dated commercial entries only.
        effective = expiry or (next(iter(dates)) if len(dates) == 1 else None)
        if not lsf_order and runtime.get('expiry_date') and effective != runtime['expiry_date']:
            continue
        candidates[sid['order_number'], signature(products), expiry, normalized(sid.get('site_name'))].append(sid)
    # No recency, path ordering or cross-machine tie-break.
    if len(candidates) > 1:
        return None
    return next(iter(candidates.values()), [])


def letter_rows(model, group):
    from .licensing import platform_key
    rows = []
    observations = group.get('_license_rows', [])
    inventories = set()
    for sid in observations:
        if sid.get('status') != 'confirmed':
            return []
        products = [p for p in model.letters.get(sid['source']['source_id'], [])
                    if p.get('site_number') == group.get('site_number')
                    and (not p.get('platform') or platform_key(p['platform']) == platform_key(group.get('platform')))]
        if products:
            inventories.add(signature(products))
            rows.extend(products)
    if (len(inventories) > 1 or len({normalized(r['site_name']) for r in observations if r.get('site_name')}) > 1
            or len({r['expiry_date'] for r in observations if r.get('expiry_date')}) > 1):
        group['_letter_conflict'] = True
        return []
    return rows


def combine_sites(model, groups):
    """Join commercial siblings only. Never change technical group membership."""
    from .licensing import is_lsf_sid, platform_key
    def key(row):
        return row.get('order_number'), row.get('site_number'), platform_key(row.get('platform'))
    for group in groups:
        group['_letter'] = letter_rows(model, group)
    removed = set()
    for lsf in groups:
        if not is_lsf_sid(lsf) or (lsf.get('license_family') or '').upper() != 'LSF' or not all(key(lsf)):
            continue
        peers = [g for g in groups if key(g) == key(lsf) and g.get('evidence_class') == 'supplied_license']
        sas_rows = [g for g in peers if not is_lsf_sid(g)]
        if len(peers) != 2 or len(sas_rows) != 1:
            continue
        sas = sas_rows[0]
        if not sas['_letter'] or not lsf['_letter']:
            continue
        names = {normalized(r['site_name']) for g in peers for r in g['_license_rows'] if r.get('site_name')}
        if len(names) > 1:
            continue
        joint = any(len({is_lsf_sid(g) for g in peers if any(
                    Path(r['source']['path']).name in f['value'].get('license_files', [])
                    for r in g['_license_rows'])}) == 2
                    for bucket in sas['_fields'].get('site_number', {}).values() for _, f in bucket)
        if not joint and (not names or not sas.get('site_name') or not lsf.get('site_name')):
            continue
        a, b = signature(sas['_letter']), signature(lsf['_letter'])
        dates = {d for _, d in a | b}
        if None in dates or {d for _, d in a} != {d for _, d in b}:
            continue
        commercial = {normalized(p.get('value')) for p in model._commercial(sas, 'product')}
        extra = {normalized(p.get('value')) for p in model._commercial(lsf, 'product')}
        if extra and extra != (commercial or {name for name, _ in a}):
            continue
        if a != b and (not joint or commercial != {name for name, _ in a | b}):
            # Only a joint commercial list can reconcile different letters.
            continue
        if any(len({d for name, d in a | b if name == n}) != 1 for n, _ in a | b):
            continue
        if any(g['_fields'].get('expiry_date') and
               any(p.get('value') not in dates for p in model._commercial(g, 'expiry_date')) for g in peers):
            continue
        # An unqualified site field is usable only after establishing a
        # single commercial group. A family-specific conflict stays visible.
        for column, priorities in sas.get('_shared_fields', {}).items():
            for priority, values in priorities.items():
                sas['_fields'].setdefault(column, {}).setdefault(priority, []).extend(values)
        sas['_letter'].extend(lsf['_letter'])
        sas['_commercial_siblings'] = lsf['_license_rows']
        removed.add(id(lsf))
    return [g for g in groups if id(g) not in removed]


def letter_expiration(group):
    from .report import _source_record
    products = group.get('_letter')
    if not products:
        return None
    periods = defaultdict(dict)
    observations = []
    for product in products:
        value = product.get('expiry_date')
        try:
            date.fromisoformat(value)
        except (ValueError, TypeError):
            return missing('Incomplete commercial validity evidence.')
        periods[value].setdefault(normalized(product['name']), product['name'])
        observations.append(dict(product, source=product.get('field_sources', {}).get('expiry_date') or product['source']))
    if sum(map(len, periods.values())) != len(set().union(*periods.values())):
        return missing('Conflicting letter dates for the same product.', 'conflict')
    if len(periods) == 1:
        return _source_record(next(iter(periods)), observations, derivation='Commercial tletter product expiration.')
    # The single existing cell retains the product-to-date association.
    values = []
    for value, names in periods.items():
        d = date.fromisoformat(value)
        month = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()[d.month-1]
        values.append(f"{d.day:02d}{month}{d.year} — " + ', '.join(names.values()))
    return dict(_source_record('\n'.join(values), observations, derivation='Distinct commercial product dates.'),
                product_periods=True)
