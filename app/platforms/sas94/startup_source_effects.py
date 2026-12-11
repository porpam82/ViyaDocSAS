"""Bounded proof that captured source files do not alter controller selection.

This consumes complete typed Collector projections. It does not parse or run
shell code, infer missing files from an inventory, or use live process presence
as proof of service membership.
"""
from collections import defaultdict
import posixpath
import re

from .library_locations import literal_path


VARIABLE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))')
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
SHELL_STATE = {'IFS', 'CDPATH', 'PATH', 'ENV', 'BASH_ENV', 'SHELLOPTS',
               'BASHOPTS', 'GLOBIGNORE', 'FIGNORE', 'FUNCNEST',
               'POSIXLY_CORRECT', 'BASH_COMPAT'}
MAX_DEPTH = 12
MAX_ROWS = 20000


def qualify_controller_sources(model, host, controller, evidence, frames):
    """Return source evidence only when every relevant source is proved safe.

    A projected assignment to any controller-defined variable invalidates the
    proof, even if its apparent value is identical. Unknown/conditional code,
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
            path = expand(reference.get('path_expression'), quoted=False)
            proof.append(reference)
            visit(path)
    except (ValueError, KeyError, TypeError):
        return False, []
    return True, proof
