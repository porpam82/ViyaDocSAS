"""Bind commercial candidates to the installation being documented, before ranking."""
from collections import defaultdict
from pathlib import Path
import re

from .commercial_licences import local_letter, normalized
from .component_scope import retained_configuration


def verified(model, row):
    """A location or an order label alone cannot bind a source to a case."""
    ref = row.get('source') or {}
    source = model.catalog.get(ref.get('source_id'), {})
    if (row.get('status') != 'confirmed' or not row.get('site_number')
            or source.get('host_binding_conflict') or source.get('sha256') != ref.get('sha256')
            or not re.fullmatch('[a-f0-9]{64}', ref.get('sha256') or '')
            or source.get('path') != ref.get('path') or not ref.get('path')):
        return False
    return in_scope(model, row, source)


def in_scope(model, row, source):
    scope = row.get('scope') or {}
    for key in ('client', 'environment'):
        selected = normalized(model.resolver.bundle.get(key))
        if any(obj.get(key) and normalized(str(obj[key])) != selected
               for obj in (row, scope, source, row.get('order_context') or {})):
            return False
    return True


def applicable(model):
    """Select per host and site, retaining the original groups for review.

    SETINIT can supersede an installation site. An installation-only host
    can corroborate a site but cannot select a different generation for
    a site already bound by a session on another machine.
    """
    from .general_summary import SummaryData
    from .licensing import is_lsf_sid, platform_key, selected_sid
    from .report import _source_record

    resolver = model.resolver
    model.host_sites = {}
    model.host_groups = defaultdict(list)
    if any(resolver.pick('identity.' + k).get('status') == 'conflict' for k in ('client', 'environment')):
        return []
    home_dirs = {Path(f['value']) / 'licenses' for f in resolver.facts_by_key({'sas.home', 'sas.paths.home'})
                 if isinstance(f.get('value'), str)}
    hosts = [h['hostname'] for h in resolver.hosts if h.get('hostname')]
    sessions = defaultdict(list)
    for row in model.runtime:
        if not verified(model, row):
            continue
        owner = row.get('scope', {}).get('host')
        source = model.catalog[row['source']['source_id']]
        if source.get('collection_host') and not resolver.same_host(source['collection_host'], owner):
            continue
        for host in hosts:
            if resolver.same_host(owner, host):
                sessions[host].append(row)

    supplied = [row for row in resolver.rows('licenses') if row.get('evidence_class') == 'supplied_license'
                and verified(model, row) and not retained_configuration(row['source']['path'])]
    def key(row):
        return row.get('order_number'), row['site_number'], platform_key(row.get('platform'))
    def supplied_sas(row):
        return not is_lsf_sid(row) and row.get('platform')

    by_site = defaultdict(list)
    explicit = defaultdict(list)
    def bind(row):
        binding = model.catalog[row['source']['source_id']].get('host_binding') or {}
        if binding.get('status') in {'confirmed', 'manual'} and binding.get('host'):
            match = next((h for h in hosts if resolver.same_host(h, binding['host'])), None)
            if match or not hosts:
                explicit[match or binding['host']].append((row, row))

    for row in supplied:
        if not supplied_sas(row):
            continue
        by_site[row['site_number']].append(row)
        bind(row)
    # A qualified commercial block can describe a verified site even when
    # a SID is unavailable. It never establishes applicability on its own.
    blocks = {}
    for fact in resolver.facts_by_key({'inventory.order_site_field'}):
        fields = fact.get('value')
        if (not isinstance(fields, dict) or not fields.get('site_number') or not fields.get('order_number')
                or fields.get('family') != 'SAS' or not fields.get('platform')
                or fact.get('evidence_class') != 'software_order'):
            continue
        row = dict(fact, **{k: fields[k] for k in ('order_number', 'site_number', 'platform')})
        if not verified(model, row) or not in_scope(model, fields, {}):
            continue
        source = model.catalog[row['source']['source_id']]
        if source.get('parser') != 'sas_order_email' and Path(source['path']).name.lower() != 'soi.html':
            continue
        block = blocks.setdefault((key(row), source['id']), row)
        if fields.get('field') in ('site_name', 'expiry_date'):
            block[fields['field']] = fields['value']
    for (identity, _), row in blocks.items():
        if not any(key(r) == identity for r in supplied):
            by_site[row['site_number']].append(row)
        bind(row)
    for host in hosts:
        if not sessions[host]:
            for order in dict.fromkeys(r.get('order_number') for r in supplied if supplied_sas(r)):
                rows, proof = selected_sid(resolver, host, order)
                explicit[host].extend((r, proof) for r in rows if supplied_sas(r) and r in supplied)

    chosen = {}
    runtime_sites = {key(r)[1:] for rows in sessions.values() for r in rows}

    def add(host, rows, proof, session=None, local=False):
        first = rows[0]
        identity = key(first)
        group = chosen.setdefault(identity, dict(first, _license_rows=[], _fields={}, _bindings=[]))
        if local:
            group['_local'] = True
        if session and session.get('_installation'):
            group['_renewal'] = bool(first.get('order_number') and first['order_number'] != session['_installation']['order'])
            group['_installation'] = session['_installation']
        if session and session is not first:
            group.setdefault('_fallbacks', []).append(session)
        if proof and proof is not first:
            group['_bindings'].append(proof)
        for row in rows:
            if row not in group['_license_rows']:
                group['_license_rows'].append(row)
        model.host_groups[host].append(group)

    fallback = []
    for host, rows in sessions.items():
        # Distinct configured contexts may legitimately have distinct sites.
        # Conflicting observations for a single context have no recency rule.
        seen = defaultdict(set)
        for session in rows:
            for row in session['_license_rows']:
                scope = row.get('scope') or {}
                context = tuple(scope.get(k) for k in ('component', 'configuration_root', 'level'))
                seen[context].add((row['site_number'], key(row)[2], row.get('expiry_date'),
                                   normalized(row.get('site_name'))))
        if any(len(values) > 1 for values in seen.values()):
            from .engagement import missing
            model.host_sites[host] = missing('Conflicting runtime site observations.', 'conflict')
            continue
        for session in rows:
            site = session['site_number']
            local = local_letter(model, session)
            if local and all(r in supplied for r in local):
                if session.get('_replacement_home'):
                    session = dict(session, _installation=session['_replacement_home'])
                add(host, local, session, session, True)
                continue
            candidates = defaultdict(list)
            if local is not None and session.get('platform'):
                for row in by_site[site]:
                    if (key(row)[2] != key(session)[2]
                            or session.get('order_number') and session['order_number'] != row.get('order_number')
                            or any(row.get(k) and session.get(k) and normalized(row[k]) != normalized(session[k])
                                   for k in ('site_name', 'expiry_date'))):
                        continue
                    # A different order requires an independently matched identity and period.
                    link = session.get('_installation')
                    if (not link or row.get('order_number') != link['order']) and not all(
                            row.get(k) and session.get(k) for k in ('site_name', 'expiry_date')):
                        continue
                    # Never borrow a local letter from another host or bypass
                    # the same-home, same-capture checks above.
                    if Path(row['source']['path']).parent in home_dirs:
                        continue
                    candidates[key(row)].append(row)
            if len(candidates) == 1:
                add(host, next(iter(candidates.values())), session, session)
            else:
                fallback.append((host, session, local is not None and not candidates))
        if rows:
            model.host_sites[host] = _source_record(', '.join(dict.fromkeys(r['site_number'] for r in rows)), rows)

    # A peer may lack its own letter for the same runtime site. Only a
    # unique exact identity and validity match can suppress a duplicate
    # technical fallback. Keep each session and its provenance separately.
    for host, session, unambiguous in fallback:
        peers = [g for g in chosen.values() if unambiguous and g.get('order_number')
                 and session.get('order_number') in (None, g['order_number'])
                 and key(g)[1:] == key(session)[1:] and session.get('platform')
                 and all(session.get(k) and normalized(g.get(k)) == normalized(session[k])
                         for k in ('site_name', 'expiry_date'))]
        if len(peers) == 1:
            peers[0]['_bindings'].append(session)
            model.host_groups[host].append(peers[0])
        else:
            add(host, [session], session)

    for host in dict.fromkeys([*hosts, *explicit]):
        if sessions[host]:
            continue
        installed = SummaryData(resolver).installation_site(host)
        if installed['status'] == 'conflict':
            model.host_sites[host] = installed
            continue
        site = installed.get('value')
        if site:
            model.host_sites[host] = installed
        selections = defaultdict(list)
        for row, proof in explicit[host]:
            if not site or site == row['site_number']:
                selections[row['site_number']].append((row, proof))
        if site and not selections:
            from .capture_scope import same_capture
            roots = [s for s in installed['sources'] if s.get('path', '').endswith('/install.properties')]
            local = [r for r in by_site[site] if any(
                Path(r['source']['path']).parent == Path(s['path']).parent / 'licenses'
                and resolver.same_host(model.catalog[r['source']['source_id']].get('collection_host'), host)
                and same_capture(r, {'source': s}, model.catalog) for s in roots)]
            media = [r for r in by_site[site] if Path(r['source']['path']).parent not in home_dirs]
            selections[site] = [(r, installed) for r in (local or media)]
        for number, pairs in selections.items():
            identities = {key(r) for r, _ in pairs}
            platforms = {identity[2] for identity in identities}
            if len(platforms) != 1:
                continue
            site_platform = number, platforms.pop()
            if site_platform in runtime_sites:
                model.host_groups[host].extend(g for g in chosen.values() if key(g)[1:] == site_platform)
            elif len(identities) == 1:
                add(host, [r for r, _ in pairs], pairs[0][1])
        if not site and model.host_groups[host]:
            groups = model.host_groups[host]
            model.host_sites[host] = _source_record(', '.join(dict.fromkeys(g['site_number'] for g in groups)),
                                                    [item for g in groups for item in [*g['_license_rows'], *g['_bindings']]])

    groups = list(chosen.values())
    # Only peers of an applicable SAS commercial site can supply a joint
    # inventory. The configured LSF path remains independently evidenced.
    from .licensing import _license_key
    siblings = defaultdict(list)
    for row in supplied:
        if is_lsf_sid(row) and key(row) in chosen:
            primary = chosen[key(row)]
            if primary.get('_local') and not any(
                    row in (local_letter(model, session, lsf_order=row.get('order_number')) or [])
                    for session in primary.get('_fallbacks', [])):
                continue
            siblings[_license_key(row)].append(row)
    groups.extend(dict(rows[0], _license_rows=rows, _fields={}) for rows in siblings.values())
    return groups
