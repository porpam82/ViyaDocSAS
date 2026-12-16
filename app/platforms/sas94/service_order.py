"""Scope startup membership and order report rows, without executing services."""
from .service_details import local_facts


def exclude(model, host, rows):
    """Apply an explicit host-specific review, retaining excluded evidence."""
    reviews = local_facts(model, host, 'report.startup_service_exclusions', manual=True)
    kept = []
    for row in rows:
        label = row['type'].get('value')
        matches = [f for f in reviews if isinstance(f.get('value'), list) and label in f['value']]
        if not matches:
            kept.append(row)
            continue
        model.issues.append({'section': 'services', 'host': host,
            'kind': 'operator_excluded_startup_member', 'service': label,
            'reason': 'Owner excluded this service from the startup table; technical inventory retained.',
            'excluded_row': row, 'sources': [f['source'] for f in matches]})
        # A later actual controller must not silently disagree with this review.
        if row['type'].get('mapping_basis') != 'owner_confirmed_reference' and row['type'].get('membership_status') != 'assumed':
            model.issues.append({'section': 'services', 'host': host, 'kind': 'membership_conflict',
                'service': label, 'reason': 'Startup evidence disagrees with an explicit exclusion; review the current controller.'})
    return kept


def order(model, host, rows):
    """Stable topological presentation order, never a runtime dependency test.

    Named dependencies order existing rows only. A sourced preferred sequence
    breaks ties but cannot override those edges or create new service rows.
    """
    preferences = local_facts(model, host, 'report.service_order', manual=True)
    sequences = [f['value'] for f in preferences if isinstance(f.get('value'), list)
                 and all(isinstance(v, str) for v in f['value'])]
    preferred = sequences[0] if sequences and all(s == sequences[0] for s in sequences) else []
    if sequences and not preferred:
        model.issues.append({'section': 'services', 'host': host, 'kind': 'order_conflict',
                             'reason': 'Conflicting preferred sequences; preserve input order for ties.'})
    labels = [r['type'].get('value') for r in rows]
    aliases = {'SAS Environment Manager Server': 'SAS Environment Manager Configuration',
               'SAS Web Server': 'SAS Web Server Configuration'}

    def targets(name):
        canonical = aliases.get(name, name)
        exact = [i for i, label in enumerate(labels) if label in {name, canonical}]
        if exact:
            return exact
        # A family label denotes the corresponding locally listed instances;
        # it does not establish a relationship between those instances.
        if name in {'SAS Web Application Server', 'SAS Cache Locator'}:
            return [i for i, label in enumerate(labels) if label and label.startswith(name + ': ')]
        return []

    edges = {i: set() for i in range(len(rows))}
    for i, row in enumerate(rows):
        dependency = row['depends_on']
        # Only an exact, local After relationship defines unit ordering.
        for unit in dependency.get('after_units', []):
            edges[i].update(j for j, candidate in enumerate(rows)
                            if unit in candidate['script'].get('service_units', []))
        # Do not treat arbitrary source prose/systemd units as service names.
        names = dependency.get('ordering_targets')
        if names is None:
            names = [] if dependency.get('dependency_assessment') == 'unknown' else dependency.get('display_value', '').splitlines()
        for name in names:
            matched = targets(name)
            level = row['script'].get('configuration_level')
            if level and dependency.get('mapping_basis') in {'sas94_documented_dependencies', 'startup_prerequisites'}:
                matched = [j for j in matched if rows[j]['script'].get('configuration_level') == level]
            if not matched:
                model.issues.append({'section': 'services', 'host': host, 'kind': 'unlisted_prerequisite',
                    'service': labels[i], 'prerequisite': name,
                    'reason': 'Named prerequisite has no row in this host startup table; no member or path invented.',
                    'sources': dependency.get('sources', [])})
            edges[i].update(matched)
        row['type']['presentation_order'] = {
            'basis': 'Named prerequisite rows first; sourced preferred sequence breaks ties. Not runtime validation.',
            'prerequisite_rows': [labels[j] for j in sorted(edges[i])],
            'remote_prerequisites': dependency.get('remote_prerequisites', []),
            'sources': [f['source'] for f in preferences] + dependency.get('sources', [])}
    pending = set(edges)
    ordered = []

    from .product_names import instance_key
    families = ('Metadata Server', 'OLAP Server', 'Object Spawner', 'CONNECT Spawner',
                'Information Retrieval Studio', 'JMS Broker', 'Cache Locator', 'DIP Job Runner',
                'Data Server', 'Web Server', 'Web Application Server', 'Environment Manager Server',
                'Environment Manager Configuration', 'Environment Manager Agent', 'Deployment Agent')

    def priority(i):
        label = labels[i] or ''
        rank = next((n for n, family in enumerate(families) if family in label), len(families))
        return (preferred.index(label) if label in preferred else len(preferred), rank,
                instance_key(label) if 'Web Application Server' in label else (), i)

    while pending:
        ready = [i for i in pending if not (edges[i] & pending)]
        if not ready:
            model.issues.append({'section': 'services', 'host': host, 'kind': 'dependency_cycle',
                'services': [labels[i] for i in sorted(pending)],
                'reason': 'Dependency cycle or blocked descendant; remaining rows retained in stable review order.'})
            ordered.extend(rows[i] for i in sorted(pending, key=priority))
            break
        i = min(ready, key=priority)
        pending.remove(i)
        ordered.append(rows[i])
    return ordered
