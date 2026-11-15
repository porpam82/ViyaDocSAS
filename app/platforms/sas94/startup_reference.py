"""Map owner-approved controller structure onto the target host's observed files.

This is reference-based report mapping, never proof of executed Shell control
flow. References cannot contribute host paths, accounts, dependencies or members.
"""
from collections import defaultdict
from fnmatch import fnmatchcase
import re


VARIABLE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))')


def approval(model, host):
    return [f for f in model.r.facts
            if f.get('key') == 'report.startup_reference_confirmed'
            and f.get('evidence_class') in {'manual_user', 'operator_assertion'}
            and f.get('status') in model.scope.accepted
            and model.scope.belongs(f.get('scope', {}).get('host'), host)
            and isinstance(f.get('value'), dict)
            and isinstance(f['value'].get('source_ids'), list)
            and f['value'].get('membership_basis') == 'local_service_control_inventory']


def action_rules(model, approved):
    """Bounded literal substitution of selected observations, with source lines.

    Wildcards express a reference root/instance/directory only. They can match
    existing target control files; they never generate target filenames.
    """
    allowed = {s for f in approved for s in f['value']['source_ids'] if isinstance(s, str)}
    groups = defaultdict(list)
    for row in model.r.inventory.get('startup_reference_statements', []):
        sid = row.get('source', {}).get('source_id')
        if sid in allowed and row.get('status') in model.scope.accepted:
            groups[sid].append(row)
    rules = []
    for rows in groups.values():
        definitions = defaultdict(list)
        for row in rows:
            if row.get('kind') != 'assignment':
                continue
            key, sep, value = row.get('text', '').partition('=')
            if sep:
                definitions[key].append((value.strip('"\''), row))
        roots = {v for key in ('LEVELDIR', 'MYPATH') for v, _ in definitions[key] if v.startswith('/')}

        def expand(value, seen=(), evidence=()):
            if len(seen) > 12:
                return []
            match = VARIABLE.search(value)
            if not match:
                if '$' in value or not re.fullmatch(r'[A-Za-z0-9_./*:+-]+', value):
                    return []
                for root in sorted(roots, key=len, reverse=True):
                    if value.startswith(root + '/'):
                        value = '*' + value[len(root):]
                        break
                return [(value, list(evidence))]
            name = match[1] or match[2]
            if name in seen:
                return []
            choices = definitions.get(name, [])
            if not choices and (name.endswith('_DIR') or name.endswith('INSTANCE')):
                choices = [('*', None)]
            result = []
            for replacement, origin in choices[:16]:
                refs = evidence + ((origin,) if origin else ())
                result.extend(expand(value[:match.start()] + replacement + value[match.end():], seen + (name,), refs))
                if len(result) > 64:
                    return []
            return result

        for row in rows:
            if row.get('kind') != 'command_reference':
                continue
            parts = row.get('text', '').split()
            if len(parts) != 2:
                continue
            for action, action_sources in expand(parts[1]):
                if action not in {'start', 'stop', 'restart', 'status', 'reload'}:
                    continue
                for pattern, path_sources in expand(parts[0]):
                    # Require a concrete child script name; broad root matches
                    # and aggregate controllers must never enrich every row.
                    name = pattern.rsplit('/', 1)[-1]
                    if '*' in name or '/' not in pattern or name in {'sas.servers', 'sas.servers.pre', 'sas.servers.mid'}:
                        continue
                    rules.append((pattern, action, [row, *action_sources, *path_sources]))
    return rules


def operands(path, rules, approved):
    from .remaining_data import rec
    matches = [(action, sources) for pattern, action, sources in rules if fnmatchcase(path, pattern)]
    if not matches:
        return None
    actions = [a for a in ('start', 'stop', 'restart', 'status', 'reload') if any(a == v for v, _ in matches)]
    result = rec(', '.join(actions), [*approved, *(s for _, sources in matches for s in sources)],
                 'Owner-confirmed common controller structure matched to an existing target control file. '
                 'Only recorded child-script operands are mapped; no execution or complete supported-action claim.')
    result.update(mapping_basis='owner_confirmed_reference', runtime_tested=False)
    return result
