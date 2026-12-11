"""Bounded proof that captured source files do not alter controller selection.

This consumes complete typed Collector projections. It does not parse or run
shell code, infer missing files from an inventory, or use live process presence
as proof of service membership.
"""
from collections import defaultdict
import posixpath
import re
import shlex

from .library_locations import literal_path


VARIABLE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))')
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
SHELL_STATE = {'IFS', 'CDPATH', 'PATH', 'ENV', 'BASH_ENV', 'SHELLOPTS',
               'BASHOPTS', 'GLOBIGNORE', 'FIGNORE', 'FUNCNEST',
               'POSIXLY_CORRECT', 'BASH_COMPAT'}
MAX_DEPTH = 12
MAX_ROWS = 20000
PID_HOSTNAME_TRANSFORM = 'kernel_hostname_first_label_v1'


def _captured_short_hostname(model, controller, evidence):
    """Use original same-capture kernel/short outputs, never a host label."""
    expected = {'system.hostname': ['uname', '-n'],
                'system.short_hostname': ['hostname', '-s']}
    records = {}
    for key, argv in expected.items():
        candidates = []
        for fact in model.r.facts:
            if (fact.get('key') != key or fact.get('evidence_class') != 'live_system'
                    or evidence.capture(fact) != controller.capture):
                continue
            source = fact.get('source', {})
            catalog = evidence.catalog[source['source_id']][0]
            if (any(record.get('lifecycle') in {'reference', 'historical_candidate', 'payload'}
                    or record.get('evidence_class') == 'reference_configuration'
                    or str(record.get('rule', '')).startswith('lifecycle_')
                    for record in (fact, source, catalog))
                    or source.get('command') != catalog.get('command')):
                return None
            command = source.get('command')
            try:
                words = shlex.split(command) if isinstance(command, str) else (
                    shlex.split(command[0]) if isinstance(command, list) and len(command) == 1 else command)
            except ValueError:
                return None
            value = fact.get('value')
            if (fact.get('status') != 'confirmed' or not isinstance(words, list)
                    or len(words) != len(argv) or posixpath.basename(words[0]) != argv[0]
                    or words[1:] != argv[1:] or not isinstance(value, str)
                    or len(value) > 253 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', value)):
                return None
            candidates.append(fact)
        if not candidates or len({fact['value'] for fact in candidates}) != 1:
            return None
        records[key] = candidates
    short = records['system.short_hostname'][0]['value']
    if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}', short)
            or records['system.hostname'][0]['value'].split('.', 1)[0] != short):
        return None
    return short, [fact for values in records.values() for fact in values]


def pid_filename_binding(proof):
    """One consistent source-backed PID basename, including a bounded derivation."""
    def identity(row):
        source = row.get('source', {})
        return tuple(source.get(key) for key in ('source_id', 'sha256', 'line'))
    resolutions = defaultdict(set)
    for row in proof:
        if row.get('kind') == 'pid_filename_resolution':
            resolutions[identity(row)].add(row.get('literal_filename'))
    values = []
    for row in proof:
        if row.get('kind') != 'assignment' or row.get('name') != 'SERVER_PID_FILE_NAME':
            continue
        value = row.get('literal_filename')
        if value is None and len(resolutions[identity(row)]) == 1:
            value = next(iter(resolutions[identity(row)]))
        if (not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', value)
                or value in {'.', '..'}):
            return {}
        values.append(value)
    return {'SERVER_PID_FILE_NAME': values[0]} if values and len(set(values)) == 1 else {}


def controller_pid_hostname_bindings(controller, evidence, frames):
    """Resolve exact generated kernel-hostname declarations for PID paths only."""
    if set(controller.functions).intersection({'hostname', 'uname'}):
        return {}, []
    captured = _captured_short_hostname(evidence.model, controller, evidence)
    if not captured:
        return {}, []
    _, facts = captured
    hostname = next(row['value'] for row in facts if row.get('key') == 'system.hostname')
    result, proof = {}, []
    cutoff = min([controller.entry['source']['line'], *[line for context, line in frames if not context]])
    for name in ('SHOSTNAMEUNX', 'SHOSTNAMEZOS'):
        annotations = [row for row in controller.rows if row.get('kind') == 'pid_hostname_binding' and row.get('name') == name]
        writes = [row for row in controller.rows if row.get('variable') == name]
        if (len(annotations) != 1 or len(writes) != 1
                or annotations[0].get('function') != '' or annotations[0].get('unconditional') is not True
                or annotations[0].get('runtime_executed') is not False
                or annotations[0].get('transform') != 'kernel_hostname_v1'
                or annotations[0]['source']['line'] >= cutoff
                or writes[0].get('kind') != 'nonselection_assignment'
                or writes[0].get('function') != ''
                or writes[0]['source']['line'] != annotations[0]['source']['line']):
            continue
        result[name] = hostname
        proof.extend([annotations[0], writes[0]])
    return result, [*proof, *facts] if result else []


def qualify_controller_sources(model, host, controller, evidence, frames):
    """Return source evidence only when every relevant source is proved safe.

    A projected assignment to a controller selection variable invalidates the
    proof, even if its apparent value is identical. Permanently opaque scalar
    names stay unknown and cannot supply a controller path or condition.
    Unknown/conditional code,
    functions, eval and shell-state mutations are rejected by the Collector's
    independent completeness assessment. Sources are bound to the controller's
    exact package, host, capture time and observed file hash.
    """
    external = controller.external([context for context, _ in frames])
    if not external:
        return True, []
    grouped = defaultdict(list)
    for row in external:
        grouped[(row.get('function'), row.get('source', {}).get('line'))].append(row)
    references = []
    for rows in grouped.values():
        actual = [row for row in rows if row.get('kind') == 'source_reference']
        if len(actual) != 1 or any(row.get('kind') not in
                {'source_reference', 'external_source_or_eval'} for row in rows):
            return False, []
        references.append(actual[0])

    protected = set(SHELL_STATE)
    for row in controller.rows:
        protected.update(row[key] for key in ('variable', 'result_variable', 'iterator')
                         if isinstance(row.get(key), str))
        if row.get('kind') in {'readonly_command_binding','pid_hostname_binding'} and isinstance(row.get('name'), str):
            protected.add(row['name'])
    protected.difference_update(controller.opaque_variables())
    # A source cannot define any function; the complete Collector grammar
    # excludes definitions, aliases, traps and unknown shell commands entirely.
    selected = model.r.inventory.get('service_source_effects', [])
    if len(selected) > MAX_ROWS:
        return False, []
    sources = defaultdict(list)
    for row in selected:
        if evidence.capture(row) == controller.capture:
            sources[row.get('source', {}).get('path')].append(row)
    state, active, proof = {}, set(), []
    hostname_assignment = {}

    def expand(expression, quoted=True):
        if not isinstance(expression, str) or len(expression) > 4096:
            raise ValueError('Unsupported source path expression')

        def replace(match):
            name = match[1] or match[2]
            if name in state:
                value = state[name]
            else:
                result = controller.expand('$' + name, frames)
                if result is None:
                    raise ValueError('Unresolved source path variable')
                value, rows = result
                proof.extend(rows)
            if not isinstance(value, str):
                raise ValueError('Source path variable has no proved literal value')
            return value

        value = VARIABLE.sub(replace, expression)
        if not literal_path(value, absolute=True) or not quoted and re.search(r'\s', value):
            raise ValueError('Unresolved, relative or split source path')
        return posixpath.normpath(value)

    def presence(path, parent_rows):
        captured = evidence.file(controller.capture, path)
        observations = set()
        if captured:
            observations.add(True)
        for row in parent_rows:
            if row.get('kind') == 'presence' and type(row.get('present')) is bool:
                relative = row.get('expression')
                if relative != 'hadoop_env.sh':
                    continue
                owner = row.get('source', {}).get('path')
                if owner and posixpath.basename(owner) == 'level_env.sh' and (
                        posixpath.join(posixpath.dirname(owner), relative) == path):
                    observations.add(row['present'])
        if len(observations) != 1:
            raise ValueError('Source condition lacks an unambiguous file observation')
        if captured:
            proof.append(captured)
        return next(iter(observations))

    def visit(path):
        rows = sources.get(path, [])
        if path in active or len(active) >= MAX_DEPTH or not rows:
            raise ValueError('Missing, cyclic or excessive source chain')
        hashes = {row.get('source', {}).get('sha256') for row in rows}
        if len(hashes) != 1:
            raise ValueError('Conflicting source bytes')
        captured = evidence.file(controller.capture, path, next(iter(hashes)))
        checks = [row for row in rows if row.get('kind') == 'assessment']
        statements = [row for row in rows if row.get('kind') not in {'assessment', 'presence'}]
        if (captured is None or len(checks) != 1 or checks[0].get('complete') is not True
                or any(row.get('status') not in model.scope.accepted
                       or row.get('evidence_class') != 'literal_source_not_executed' for row in rows)
                or len({row['source']['line'] for row in statements}) != len(statements)):
            raise ValueError('Incomplete or conflicting source projection')
        active.add(path)
        proof.extend([captured, *rows])
        for row in sorted(statements, key=lambda item: item['source']['line']):
            kind = row.get('kind')
            if kind == 'assignment':
                name = row.get('name')
                if not isinstance(name, str) or not NAME.fullmatch(name) or name in protected:
                    raise ValueError('Source changes a protected controller variable')
                if name == 'SHOSTNAME':
                    hostname_assignment.clear()
                    if row.get('hostname_transform') == PID_HOSTNAME_TRANSFORM:
                        hostname_assignment['row'] = row
                expression = row.get('filename_expression')
                if name == 'SERVER_PID_FILE_NAME' and expression:
                    if (not isinstance(expression, str) or not re.fullmatch(
                            r'[A-Za-z0-9_.-]+\$(?:SHOSTNAME|\{SHOSTNAME\})[A-Za-z0-9_.-]+', expression)
                            or not hostname_assignment):
                        raise ValueError('Unsupported PID filename derivation')
                    observed = _captured_short_hostname(model, controller, evidence)
                    if observed is not None:
                        short, identity_proof = observed
                        filename = VARIABLE.sub(short, expression)
                        proof.extend([hostname_assignment['row'], *identity_proof,
                                      {**row, 'kind':'pid_filename_resolution',
                                       'literal_filename':filename, 'runtime_executed':False,
                                       'method':PID_HOSTNAME_TRANSFORM}])
                # Unknown irrelevant values stay unknown; only technical path
                # assignments may participate in later source edge resolution.
                expression = row.get('expression')
                try:
                    state[name] = expand(expression) if expression else None
                except ValueError:
                    state[name] = None
            elif kind in {'source', 'source_if_file'}:
                child = expand(row.get('expression'), row.get('expression_quoted') is True)
                if kind == 'source' or presence(child, rows):
                    visit(child)
                elif row.get('else_expression'):
                    visit(expand(row['else_expression'], row.get('else_expression_quoted') is True))
            else:
                raise ValueError('Unsupported source effect')
        active.remove(path)

    try:
        for reference in sorted(references, key=lambda row: row['source']['line']):
            # The existing controller projection accepts only its constrained
            # absolute/simple-variable path grammar. Whitespace cannot occur.
            if any(character in reference.get('text', '') for character in ("'", '\\')):
                raise ValueError('Controller source quoting requires explicit semantics')
            state.clear()
            hostname_assignment.clear()
            path = expand(reference.get('path_expression'), quoted=False)
            proof.append(reference)
            visit(path)
    except (ValueError, KeyError, TypeError):
        return False, []
    return True, proof
