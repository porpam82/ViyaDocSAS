"""Project literal controller references, without evaluating Shell or membership.

The source graph is a graph of declarations. External sourcing, conditions and
omitted source remain unresolved even when a declared path can be matched to an
exact file observation in the same collection.
"""
from collections import defaultdict
from pathlib import PurePosixPath
import re

from .engagement import missing
from .key_configuration import absolute
from .remaining_data import rec


HASH = re.compile(r'[0-9a-f]{64}')
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
VARIABLE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))')
EXPRESSION = re.compile(r'[A-Za-z0-9_./${}:+-]+')
CONTROLLERS = {'sas.servers', 'sas.servers.pre', 'sas.servers.mid'}
MAX_ROWS = 20000
MAX_DEPTH = 16
MAX_REFERENCES = 512


def _line(row):
    value = (row.get('source') or {}).get('line')
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _controller_path(path):
    return (absolute(path) and PurePosixPath(path).name in CONTROLLERS
            and not {'templates', 'script_templates', 'examples'}.intersection(
                part.casefold() for part in PurePosixPath(path).parts))


class _Evidence:
    def __init__(self, model, host):
        self.model, self.host = model, host
        self.catalog = defaultdict(list)
        for source in model.r.bundle.get('sources', []):
            self.catalog[source.get('id')].append(source)
        self.packages = model.r.bundle.get('collection_packages', [])
        self.files = defaultdict(list)
        for fact in model.r.facts:
            if fact.get('key') != 'inventory.collection_files':
                continue
            capture = self.capture(fact)
            value = fact.get('value')
            if (capture is None or fact.get('evidence_class') != 'collection_inventory'
                    or fact.get('status') not in model.scope.accepted | {'inferred'}
                    or not isinstance(value, dict) or not absolute(value.get('path'))
                    or value.get('status') not in {'completed', 'partial'}
                    or value.get('lifecycle') in {'reference', 'historical_candidate', 'payload'}
                    or str(value.get('rule', '')).startswith('lifecycle_')
                    or not isinstance(value.get('bytes'), int) or isinstance(value['bytes'], bool)
                    or value['bytes'] < 0 or not HASH.fullmatch(value.get('sha256') or '')
                    or value.get('host') != capture[-1]
                    or value.get('collected_utc') != capture[-2]):
                continue
            # A partial content projection still observes the file path/hash.
            self.files[capture, value['path']].append({**fact, 'status': 'confirmed'})

    def capture(self, row):
        reference = row.get('source') or {}
        declared = self.catalog.get(reference.get('source_id'), [])
        scope = row.get('scope') or {}
        if len(declared) != 1 or not self.model.scope.belongs(scope.get('host'), self.host):
            return None
        source = declared[0]
        if (source.get('hash_basis') != 'source_content'
                or reference.get('hash_basis') != 'source_content'
                or not HASH.fullmatch(reference.get('sha256') or '')
                or not reference.get('collected_at') or not _line(row)
                or not self.model.scope.belongs(source.get('collection_host'), self.host)
                or any(reference.get(key) != source.get(key) for key in ('path', 'sha256', 'collected_at'))
                or scope.get('source_group') != source.get('source_group')):
            return None
        package = source.get('package') or {}
        matches = [item for item in self.packages
                   if item.get('path') == package.get('path') and item.get('sha256') == package.get('sha256')
                   and item.get('collected_utc') == source['collected_at']
                   and item.get('hostname') == source.get('collection_host')]
        if (len(matches) != 1 or not HASH.fullmatch(package.get('sha256') or '')
                or not package.get('path') or not matches[0].get('collection_id')):
            return None
        item = matches[0]
        expected_group = (item['collection_id'] if source.get('command') and source['path'].startswith('command:')
                          else item['collection_id'] + ':' + str(PurePosixPath(source['path']).parent))
        if source['source_group'] != expected_group:
            return None
        return (item['collection_id'], package['path'], package['sha256'], source['collected_at'], scope['host'])

    def file(self, capture, path, digest=None):
        rows = self.files.get((capture, path), [])
        if not rows or len({row['value']['sha256'] for row in rows}) != 1:
            return None
        if digest is not None and rows[0]['value']['sha256'] != digest:
            return None
        return rows[0]


class _Controller:
    def __init__(self, path, capture, rows, inventory):
        self.path, self.capture, self.rows, self.inventory = path, capture, rows, inventory
        self.contexts = defaultdict(list)
        self.functions = defaultdict(list)
        self.valid = False
        for row in rows:
            context = row.get('function')
            if not isinstance(context, str):
                return
            self.contexts[context].append(row)
            if row.get('kind') == 'function':
                self.functions[context].append(row)
        assessments = [row for row in rows if row.get('kind') == 'projection_assessment']
        entries = [row for row in rows if row.get('kind') == 'entry_dispatch']
        if (len(assessments) != 1 or assessments[0].get('structural_valid') is not True
                or len(entries) != 1 or entries[0].get('function') != ''
                or entries[0].get('target') != 'start_servers' or entries[0].get('action') != 'start'
                or any(len(items) != 1 or not NAME.fullmatch(name) for name, items in self.functions.items())
                or 'start_servers' not in self.functions
                or any(row.get('kind') == 'projection_gap' for row in self.contexts[''])):
            return
        self.assessment, self.entry = assessments[0], entries[0]
        self.valid = True

    def definitions(self, frames):
        """Use only unambiguous declarations preceding each declared call.

        Later conflicts and unresolved assignments also invalidate a variable;
        this deliberately does not simulate Shell assignment order or side effects.
        """
        definitions = defaultdict(list)
        blocked = set()
        for context, cutoff in [('', _line(self.entry)), *frames]:
            context_rows = self.contexts[context]
            for row in context_rows:
                kind = row.get('kind')
                name = row.get('variable')
                if kind == 'instance_enumeration':
                    blocked.add(row.get('result_variable'))
                elif kind == 'assignment_unresolved':
                    blocked.add(name)
                elif kind == 'assignment':
                    expression = row.get('expression')
                    if (not isinstance(name, str) or not NAME.fullmatch(name)
                            or row.get('unconditional') is not True
                            or not isinstance(expression, str) or not EXPRESSION.fullmatch(expression)):
                        blocked.add(name)
                    else:
                        definitions[name].append((expression, row, _line(row) < cutoff))
        for name, choices in definitions.items():
            if len({value for value, _, _ in choices}) != 1:
                blocked.add(name)
        return definitions, blocked

    def expand(self, expression, frames):
        if not isinstance(expression, str) or not EXPRESSION.fullmatch(expression):
            return None
        definitions, blocked = self.definitions(frames)
        used = []

        def replace(value, seen=()):
            if len(seen) >= MAX_DEPTH or len(value) > 4096:
                return None
            match = VARIABLE.search(value)
            if not match:
                return None if any(char in value for char in '${}') else value
            name = match[1] or match[2]
            if name in seen or name in blocked:
                return None
            choices = [(text, row) for text, row, before in definitions.get(name, []) if before]
            if not choices:
                return None
            expanded = replace(choices[0][0], (*seen, name))
            if expanded is None:
                return None
            used.extend(row for _, row in choices)
            return replace(value[:match.start()] + expanded + value[match.end():], seen)

        result = replace(expression)
        return (result, used) if result is not None else None

    def external(self, contexts):
        rows = [row for context in {'', *contexts} for row in self.contexts[context]
                if row.get('kind') in {'source_reference', 'external_source_or_eval'}]
        if self.assessment.get('external_source_or_eval') is True and not rows:
            rows.append(self.assessment)
        return rows


def declared_startup_rows(model, host):
    """Return conditional, highlighted references from one captured source graph.

    No file is read here. Inventory qualifies path presence, not effective
    controller flow. The caller retains its incomplete-list placeholder.
    """
    statements = model.r.inventory.get('startup_statements', [])
    if len(statements) > MAX_ROWS:
        return []
    evidence = _Evidence(model, host)
    groups = defaultdict(list)
    for row in statements:
        capture = evidence.capture(row)
        path = (row.get('source') or {}).get('path')
        if capture is not None and _controller_path(path):
            groups[capture, path].append(row)
    controllers = {}
    captures_by_path = defaultdict(set)
    for capture, path in groups:
        captures_by_path[path].add(capture)
    for (capture, path), rows in groups.items():
        identities = {(row['source']['source_id'], row['source']['sha256']) for row in rows}
        if (len(captures_by_path[path]) != 1 or len(identities) != 1 or any(row.get('status') not in model.scope.accepted
                or row.get('evidence_class') != 'literal_source_not_executed' for row in rows)):
            continue
        digest = rows[0]['source']['sha256']
        inventory = evidence.file(capture, path, digest)
        if inventory is None:
            continue
        controller = _Controller(path, capture, sorted(rows, key=_line), inventory)
        if controller.valid:
            controllers[capture, path] = controller
    results = []
    traversed = [0]

    def walk(controller, function, ancestry, frames, chain, inherited_external, inherited_conditions, visited):
        if len(ancestry) >= MAX_DEPTH or (controller.path, function) in visited or traversed[0] >= MAX_ROWS:
            return
        body = controller.contexts[function]
        if any(row.get('kind') == 'projection_gap' for row in body):
            return
        definition = controller.functions.get(function, [])
        if len(definition) != 1:
            return
        external = [*inherited_external, *controller.external([function])]
        chain = [*chain, *definition]
        controls = []
        for row in body:
            traversed[0] += 1
            kind, text = row.get('kind'), row.get('text', '')
            if kind in {'file_guard', 'condition'}:
                controls.append([row])
            elif kind == 'control':
                if text in {'if', 'for', 'while', 'until', 'case'}:
                    controls.append([row])
                elif text.rstrip(';') in {'fi', 'done', 'esac'} and controls:
                    controls.pop()
            elif kind == 'call_or_control' and text == 'else' and controls:
                controls[-1].append(row)
            elif kind in {'call_or_control', 'command_reference'}:
                active = [item for group in controls for item in group]
                if any(item.get('kind') == 'control' and item.get('text') in {'for', 'while', 'until', 'case'} for item in active):
                    continue
                conditions = [*inherited_conditions, *active]
                current_frames = [*frames, (function, _line(row))]
                next_visited = visited | {(controller.path, function)}
                if kind == 'call_or_control':
                    target = text.rstrip(';')
                    if NAME.fullmatch(target) and target in controller.functions:
                        walk(controller, target, [*ancestry, function], current_frames,
                             [*chain, row, *active], external, conditions, next_visited)
                    continue
                parts = text.split()
                if len(parts) != 2:
                    continue
                path_result = controller.expand(parts[0], current_frames)
                action_result = controller.expand(parts[1], current_frames)
                if path_result is None or action_result is None or action_result[0] != 'start':
                    continue
                path = path_result[0]
                if not absolute(path):
                    continue
                inventory = evidence.file(controller.capture, path)
                if inventory is None:
                    continue
                proof = [*chain, row, *active, *path_result[1], *action_result[1], inventory]
                name = PurePosixPath(path).name
                if name in CONTROLLERS:
                    # A companion is a separately invoked script: caller-local
                    # variables are not inherited as effective Shell state.
                    if (PurePosixPath(controller.path).name != 'sas.servers'
                            or name not in {'sas.servers.pre', 'sas.servers.mid'}
                            or PurePosixPath(path).parent != PurePosixPath(controller.path).parent):
                        continue
                    companion = controllers.get((controller.capture, path))
                    if companion is not None:
                        walk(companion, 'start_servers', [*ancestry, function], [],
                             [*proof, companion.assessment, companion.entry], external, conditions, next_visited)
                    continue
                from .service_configuration import service_label
                label = service_label(path) or name
                limitations = 'declared conditional reference; ' + ('flow unresolved' if external else 'conditions not evaluated')
                external_labels = []
                for item in external:
                    expression = item.get('path_expression')
                    description = expression if isinstance(expression, str) and EXPRESSION.fullmatch(expression) else 'external source or eval'
                    location = f'{PurePosixPath(item["source"]["path"]).name}:{_line(item)}'
                    entry = f'{description} ({location})'
                    if entry not in external_labels:
                        external_labels.append(entry)
                reason = ('Literal controller declarations matched to an inventoried file in the same capture. '
                          'Conditions, external effects and omitted Shell flow were not evaluated; '
                          'this is not startup membership, an effective variable value or runtime state.')
                sources = [*proof, *external]
                cells = {key: rec(value, sources, reason) for key, value in
                         [('type', label), ('script', path), ('operands', 'start')]}
                for cell in cells.values():
                    cell.update(status='inferred', highlight=True, mapping_basis='static_declared_reference',
                                condition_evaluated=False, runtime_tested=False, flow_resolved=False,
                                membership_established=False, effective_value_verified=False, complete=False,
                                external_source_evidence=[item['source'] for item in external],
                                external_source_declarations=external_labels,
                                declared_conditions=[{key:item[key] for key in
                                    ('kind', 'source', 'test', 'path_expression', 'negated',
                                     'left_expression', 'operator', 'right_literal') if key in item}
                                    for item in conditions])
                cells['type']['display_value'] = label + '\n' + limitations
                if external_labels:
                    cells['type']['display_value'] += '\nExternal: ' + '; '.join(external_labels)
                cells['script']['observed_script_sha256'] = inventory['value']['sha256']
                cells['script']['declaration_capture'] = list(controller.capture)
                cells['run_as'] = missing('A declared controller reference does not establish the service execution account.')
                cells['depends_on'] = missing('Declared call order and guards do not establish service dependencies.')
                results.append((controller.capture, cells))
                if len(results) >= MAX_REFERENCES:
                    return

    for controller in controllers.values():
        if PurePosixPath(controller.path).name == 'sas.servers':
            walk(controller, 'start_servers', [], [],
                 [controller.inventory, controller.assessment, controller.entry], [], [], set())
        if len(results) >= MAX_REFERENCES or traversed[0] >= MAX_ROWS:
            break
    # The report's general row de-duplicator joins source lists, not caveats.
    # Resolve this projection conservatively before passing rows to that layer.
    captures_by_child = defaultdict(set)
    for capture, cells in results:
        captures_by_child[cells['script']['value']].add(capture)
    merged = {}
    for capture, cells in results[:MAX_REFERENCES]:
        path = cells['script']['value']
        if len(captures_by_child[path]) != 1:
            continue
        if path not in merged:
            merged[path] = cells
            continue
        previous = merged[path]
        for field in ('type', 'script', 'operands'):
            for name in ('sources', 'fact_ids', 'external_source_evidence',
                         'external_source_declarations', 'declared_conditions'):
                values = previous[field].setdefault(name, [])
                values.extend(value for value in cells[field].get(name, []) if value not in values)
    for cells in merged.values():
        external_labels = cells['type']['external_source_declarations']
        unresolved = bool(cells['type']['external_source_evidence'])
        cells['type']['display_value'] = cells['type']['value'] + '\ndeclared conditional reference; ' + (
            'flow unresolved' if unresolved else 'conditions not evaluated')
        if external_labels:
            cells['type']['display_value'] += '\nExternal: ' + '; '.join(external_labels)
    return list(merged.values())
