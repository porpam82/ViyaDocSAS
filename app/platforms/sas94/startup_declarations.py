"""Qualify configured controller paths from captured, bounded source projections.

No shell is executed. Unsupported source effects, predicates and mutations do
not establish membership; known transient health paths remain distinct from
configuration and from observed runtime execution.
"""
from collections import defaultdict
from fnmatch import fnmatchcase
from pathlib import PurePosixPath
import re

from .component_scope import retained_configuration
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
    return (absolute(path) and PurePosixPath(path).name in CONTROLLERS and not retained_configuration(path)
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
        self.guard_observations = defaultdict(list)
        for fact in model.r.facts:
            if fact.get('key') == 'sas.startup.guard_observation':
                capture = self.capture(fact)
                source = fact.get('source', {})
                if capture is not None:
                    self.guard_observations[capture, source.get('path'), source.get('sha256'), _line(fact)].append(fact)
            if fact.get('key') != 'inventory.collection_files':
                continue
            capture = self.capture(fact)
            value = fact.get('value')
            if (capture is None or fact.get('evidence_class') != 'collection_inventory'
                    or fact.get('status') not in model.scope.accepted | {'inferred'}
                    or not isinstance(value, dict) or not absolute(value.get('path'))
                    or value.get('status') not in {'completed', 'partial'}
                    or value.get('lifecycle') in {'reference', 'historical_candidate', 'payload'}
                    or retained_configuration(value['path'])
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
                or any(reference.get(key) != source.get(key) for key in ('path', 'sha256', 'collected_at', 'sanitized_from'))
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

    def script_record(self, row, script):
        """Bind visible actions/accounts to the one verified copy of the observed script."""
        capture = self.capture(row)
        if not capture or list(capture) != script.get('declaration_capture'):
            return False
        ref = row['source']
        digest = script.get('observed_script_sha256')
        if 'sanitized_from' not in ref:
            return ref['sha256'] == digest
        inventory = self.file(capture, ref['path'], digest)
        if not inventory:
            return False
        value = inventory['value']
        return (value.get('content_status') == 'sanitized'
                and ref['sanitized_from'] == {'sha256': digest, 'bytes': value['bytes']}
                and ref['sha256'] == value['sanitized_content']['sha256'])

    def guard(self, controller, row, path):
        """An exact captured predicate observation cannot fill another guard."""
        observed = self.guard_observations.get((controller.capture, controller.path,
                    row.get('source', {}).get('sha256'), _line(row)), [])
        if not observed:
            return False, None, []
        results = set()
        for fact in observed:
            value = fact.get('value')
            source = fact.get('source', {})
            catalog = self.catalog[source['source_id']][0]
            if (fact.get('status') != 'confirmed'
                    or fact.get('evidence_class') != 'filesystem_observation'
                    or not isinstance(value, dict)
                    or value.get('schema') != 'startup-guard-observation-v1'
                    or value.get('path') != path or value.get('test') != row.get('test')
                    or value.get('negated') is not row.get('negated', False)
                    or type(value.get('test_result')) is not bool
                    or type(value.get('absence_verified')) is not bool
                    or any(value.get(flag) is not True for flag in
                           ('parent_chain_searchable', 'symlink_free', 'probe_completed'))
                    or value.get('observer') != 'collector_account' or value.get('content_read') is not False
                    or any(record.get('lifecycle') in {'reference', 'historical_candidate', 'payload'}
                           or str(record.get('rule', '')).startswith('lifecycle_')
                           for record in (fact, source, catalog))):
                return True, None, observed
            if value['absence_verified'] and (value['test_result'] or any(
                    capture == controller.capture and (candidate == path or candidate.startswith(path.rstrip('/')+'/'))
                    for capture, candidate in self.files)):
                return True, None, observed
            # A permission failure for the Collector's account is not proof
            # that a differently configured service account would fail it.
            if (value['test'] in {'-x', '-r'} and not value['test_result']
                    and not value['absence_verified']):
                return True, None, observed
            results.add(value['test_result'])
        return True, next(iter(results)) if len(results) == 1 else None, observed


def actual_controller_available(model, host):
    """Distinguish an observed controller from an absent controller.

    Availability only suppresses the owner-authorized reference fallback. It
    never proves a configured member, source safety or complete list coverage.
    Legacy source-only claims may establish availability through their exact
    captured source association even when the modern graph was not collected.
    """
    evidence = _Evidence(model, host)

    def current(*records):
        return all(record.get('lifecycle') not in {'reference', 'historical_candidate', 'payload'}
                   and record.get('evidence_class') != 'reference_configuration'
                   and not str(record.get('rule', '')).startswith('lifecycle_')
                   for record in records)

    observed = set()
    for fact in model.r.facts:
        value = fact.get('value')
        if fact.get('key') != 'inventory.collection_files' or not isinstance(value, dict):
            continue
        path = value.get('path')
        capture = evidence.capture(fact)
        if capture is None or not _controller_path(path):
            continue
        observed.add((capture, path))
        source = fact.get('source') or {}
        catalog = evidence.catalog[source['source_id']][0]
        if evidence.file(capture, path) and current(fact, value, source, catalog):
            return True

    classes = {'startup_statements': {'literal_source_not_executed'},
               'startup_services': {'recorded_configuration', 'literal_source_not_executed'},
               'startup_assessments': {'collection_execution'}}
    for category, allowed in classes.items():
        accepted = model.scope.accepted | ({'inferred'} if category == 'startup_assessments' else set())
        for row in model.r.inventory.get(category, []):
            source = row.get('source') or {}
            path = source.get('path')
            if (row.get('status') not in accepted or row.get('evidence_class') not in allowed
                    or not _controller_path(path)):
                continue
            capture = evidence.capture(row)
            if capture is None:
                continue
            catalog = evidence.catalog[source['source_id']][0]
            if not current(row, source, catalog):
                continue
            # Explicitly missing, unreadable or historical file observations
            # cannot be bypassed by treating this as a source-only legacy input.
            # A valid current observation would already have returned above.
            # Do not re-interpret rejected observation metadata as legacy absence.
            if (capture, path) in observed:
                continue
            return True
    return False


class _Controller:
    def __init__(self, path, capture, rows, inventory):
        self.path, self.capture, self.rows, self.inventory = path, capture, rows, inventory
        self.contexts = defaultdict(list)
        self.functions = defaultdict(list)
        self.valid = False
        self.failure_kind = 'unproven_controller_graph'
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
        prefix = [row for row in self.contexts[''] if _line(row) < _line(self.entry)]
        if any(row.get('kind') in {'unresolved_effect', 'flow_termination', 'selection_mutation'} or (
                row.get('kind') == 'call_or_control' and row.get('text') not in {'then', 'else', 'do'})
               for row in prefix):
            if any(row.get('kind') == 'external_source_or_eval' for row in prefix):
                self.failure_kind = 'unproven_startup_source_effects'
            return
        for row in prefix:
            if row.get('kind') == 'platform_guard':
                platform = self.expand('$OSTYPE', [('', _line(row))])
                if not platform or platform[0] not in row.get('allowed_types', []):
                    return
        self.valid = True

    def opaque_variables(self):
        """Names whose only declarations remain unavailable to every expander.

        Ignoring an opaque scalar's reassignment must never turn its omitted
        value into a path, condition, list, PID parameter or readiness macro.
        Keep the latter semantic inputs protected even when their ordinary
        scalar projection is deliberately unavailable.
        """
        kinds = defaultdict(set)
        protected = {'SERVER_PID_FILE_NAME', 'MATCH', 'st', 'SERVER_PID',
                     'CHKLOG', 'MATCH_TIME'}
        for row in self.rows:
            name = row.get('variable')
            if isinstance(name, str):
                kinds[name].add(row.get('kind'))
            protected.update(row[key] for key in ('result_variable', 'iterator', 'list_variable')
                             if isinstance(row.get(key), str))
            protected.update(row.get('written_variables', []))
            macros = row.get('macro_lines')
            if isinstance(macros, dict):
                protected.update(macros)
            if row.get('kind') == 'readonly_command_binding' and isinstance(row.get('name'), str):
                protected.add(row['name'])
            if row.get('kind') == 'pid_hostname_binding' and isinstance(row.get('name'), str):
                protected.add(row['name'])
        from .startup_source_effects import SHELL_STATE
        return {name for name, writes in kinds.items() if writes == {'nonselection_assignment'}} - protected - SHELL_STATE

    def definitions(self, frames):
        """Use only unambiguous declarations preceding each declared call.

        Conflicts and unresolved writes before a call invalidate a variable.
        Later writes cannot supply or retroactively invalidate that earlier call.
        This deliberately does not execute shell assignments or side effects.
        """
        definitions = defaultdict(list)
        blocked = set()
        global_cutoff = min([_line(self.entry), *[line for context, line in frames if context == '']])
        for context, cutoff in [('', global_cutoff), *[(context, line) for context, line in frames if context]]:
            context_rows = self.contexts[context]
            for row in context_rows:
                if _line(row) >= cutoff:
                    continue
                kind = row.get('kind')
                name = row.get('variable')
                if kind in {'instance_enumeration', 'runtime_status_guard', 'runtime_status_readiness'}:
                    blocked.add(row.get('result_variable'))
                    blocked.update(row.get('written_variables', []))
                elif kind in {'list_initialization', 'list_member_declaration', 'list_no_match_guard'}:
                    blocked.add(row.get('result_variable'))
                elif kind in {'assignment_unresolved', 'nonselection_assignment', 'selection_mutation', 'runtime_timestamp_assignment',
                              'runtime_log_assignment', 'runtime_scalar_assignment'}:
                    blocked.add(name)
                elif kind == 'assignment':
                    expression = row.get('expression')
                    if (not isinstance(name, str) or not NAME.fullmatch(name)
                            or row.get('unconditional') is not True
                            or not isinstance(expression, str) or not EXPRESSION.fullmatch(expression)):
                        blocked.add(name)
                    else:
                        definitions[name].append((expression, row, _line(row) < cutoff))
                elif kind == 'platform_choice_assignment':
                    options = definitions.get('OSTYPE', [])
                    platform = {value for value, _, _ in options if re.fullmatch(r'[A-Za-z0-9_-]+', value)}
                    if (not options or len(platform) != 1 or 'OSTYPE' in blocked
                            or len(platform) != len({value for value, _, _ in options})
                            or row.get('runtime_executed') is not False
                            or not isinstance(row.get('platform'), str) or not re.fullmatch(r'[A-Za-z0-9_-]+', row['platform'])
                            or type(row.get('end_line')) is not int or not _line(row) < row['end_line'] < cutoff
                            or not set(self.condition_scope(context, _line(row))).issubset(self.condition_scope(context, cutoff))
                            or not isinstance(name, str) or (name != 'PIDFILE' and not re.fullmatch(r'[A-Z][A-Z0-9_]*_CMD', name))):
                        blocked.add(name)
                    else:
                        key = 'yes_expression' if next(iter(platform)) == row.get('platform') else 'no_expression'
                        expression = row.get(key)
                        if not isinstance(expression, str) or not EXPRESSION.fullmatch(expression):
                            blocked.add(name)
                        else:
                            definitions[name].append((expression, {**row, 'selection_evidence':[item for _, item, _ in options]}, True))
        for name, choices in definitions.items():
            if len({value for value, _, _ in choices}) != 1:
                blocked.add(name)
        return definitions, blocked

    def condition_scope(self, context, line):
        """Lexical conditions enclosing a statement; no condition is executed."""
        active = []
        for row in self.contexts[context]:
            if _line(row) >= line:
                break
            kind, text = row.get('kind'), row.get('text', '').rstrip(';')
            if kind in {'file_guard','condition','list_condition','runtime_condition','instance_loop','instance_case'} or (
                    kind == 'control' and text in {'if','for','while','until','case'}):
                active.append((_line(row), False))
            elif kind == 'call_or_control' and text == 'else' and active:
                active[-1] = (active[-1][0], True)
            elif kind == 'control' and text in {'fi','done','esac'} and active:
                active.pop()
        return tuple(active)

    def expand(self, expression, frames, bindings=None):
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
            if bindings and name in bindings:
                return replace(value[:match.start()] + bindings[name] + value[match.end():], seen)
            if name in seen or name in blocked:
                return None
            choices = [(text, row) for text, row, before in definitions.get(name, []) if before]
            if not choices:
                return None
            expanded = replace(choices[0][0], (*seen, name))
            if expanded is None:
                return None
            used.extend(row for _, row in choices)
            used.extend(item for _, row in choices for item in row.get('selection_evidence', []))
            return replace(value[:match.start()] + expanded + value[match.end():], seen)

        result = replace(expression)
        return (result, used) if result is not None else None

    def iterations(self, loop, frames, evidence):
        """Resolve the bounded generated instance-list grammar from a capture.

        Lists require supported branch guards at every enumeration/member write.
        No shell expansion or command execution occurs.
        """
        iterator, variable = loop.get('iterator'), loop.get('list_variable')
        if not all(isinstance(v, str) and NAME.fullmatch(v) for v in (iterator, variable)):
            return []
        globals_ = [row for row in self.contexts[''] if _line(row) < _line(self.entry)]
        active, contexts = [], {}
        for row in globals_:
            kind, text = row.get('kind'), row.get('text', '')
            if kind in {'instance_loop', 'file_guard', 'condition', 'list_condition'} or (
                    kind == 'control' and text in {'if', 'for', 'while', 'until', 'case'}):
                active.append([row])
            elif kind == 'control' and text.rstrip(';') in {'fi', 'done', 'esac'} and active:
                active.pop()
            elif kind == 'call_or_control' and text == 'else' and active:
                active[-1].append(row)
            contexts[id(row)] = [list(group) for group in active]

        def qualified(row, bound, seen):
            proof = []
            for group in contexts[id(row)]:
                condition = group[0]
                if condition.get('kind') == 'list_condition':
                    members = declaration(condition.get('list_variable'), seen)
                    state = bool(members) if members is not None else None
                    if state is not None and not condition.get('nonempty'):
                        state = not state
                    sources = [source for values in (members or {}).values() for source in values]
                else:
                    state, sources = self.condition(condition, [('', _line(row))], evidence, bound)
                if state is not None and any(item.get('text') == 'else' for item in group):
                    state = not state
                if state is not True:
                    return None
                proof.extend([*group, *sources])
            return proof

        def declaration(name, seen=()):
            if not isinstance(name, str) or name in seen or len(seen) >= MAX_DEPTH:
                return None
            seen = (*seen, name)
            writes = [row for row in globals_ if row.get('result_variable', row.get('variable')) == name]
            if any(row.get('kind') not in {'instance_enumeration', 'list_initialization', 'list_member_declaration', 'list_no_match_guard'} for row in writes):
                return None
            enumerations = [row for row in writes if row.get('kind') == 'instance_enumeration']
            members = [row for row in writes if row.get('kind') == 'list_member_declaration']
            initializers = [row for row in writes if row.get('kind') == 'list_initialization']
            if (any(contexts[id(row)] for row in initializers)
                    or len(initializers) > 1 or (initializers and any(
                        _line(initializers[0]) > _line(row) for row in [*enumerations, *members]))):
                return None
            if len(enumerations) == 1 and not members:
                enumeration = enumerations[0]
                proof = qualified(enumeration, {}, seen)
                pattern = enumeration.get('pattern')
                directory = self.expand(enumeration.get('directory_expression'), [('', _line(enumeration))])
                if (proof is None or not directory or not absolute(directory[0]) or not isinstance(pattern, str)
                        or not re.fullmatch(r'[A-Za-z0-9_.?*-]+', pattern)):
                    return None
                candidates = set()
                prefix = directory[0].rstrip('/') + '/'
                for capture, path in evidence.files:
                    if capture == self.capture and path.startswith(prefix) and evidence.file(capture, path):
                        candidate = path[len(prefix):].split('/', 1)[0]
                        if re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', candidate) and fnmatchcase(candidate, pattern):
                            candidates.add(candidate)
                return {candidate:[*writes, *proof, *directory[1]] for candidate in sorted(candidates)[:MAX_REFERENCES]}
            if enumerations or not members or not initializers:
                return None
            results = {}
            for member in members:
                loops = [group[0] for group in contexts[id(member)] if group[0].get('kind') == 'instance_loop']
                if len(loops) != 1:
                    return None
                current = loops[0]
                origin = declaration(current.get('list_variable'), seen)
                if origin is None:
                    return None
                expression = member.get('member_expression', '')
                if expression.startswith('$') and expression[1:] != current.get('iterator'):
                    return None
                for candidate, sources in origin.items():
                    if not expression.startswith('$') and expression != candidate:
                        continue
                    proof = qualified(member, {current['iterator']:candidate}, seen)
                    if proof is not None:
                        results.setdefault(candidate, []).extend([member, *initializers, *sources, *proof])
            return results

        result = declaration(variable)
        return [(iterator, name, [loop, *proof]) for name, proof in (result or {}).items()]

    def external(self, contexts):
        rows = [row for context in {'', *contexts} for row in self.contexts[context]
                if row.get('kind') in {'source_reference', 'external_source_or_eval'}]
        if self.assessment.get('external_source_or_eval') is True and not rows:
            rows.append(self.assessment)
        return rows

    def output_helper(self, expression, frames):
        helper = self.expand(expression, frames)
        if not helper or helper[0] not in self.functions:
            return None
        body = self.contexts[helper[0]]
        if not any(row.get('kind') == 'output_only' for row in body) or any(
                row.get('kind') not in {'function', 'block', 'output_only'} for row in body):
            return None
        return [*helper[1], *body]

    def condition(self, row, frames, evidence, bindings=None):
        """Prove supported configuration guards from this captured evidence."""
        if type(row.get('configured_success_outcome')) is bool:
            return row['configured_success_outcome'], row.get('successful_start_evidence', [])
        kind = row.get('kind')
        if kind == 'instance_loop':
            return (True if bindings and row.get('iterator') in bindings else None), []
        if kind == 'instance_case':
            selector, pattern = row.get('selector'), row.get('pattern')
            if (bindings and selector in bindings and isinstance(pattern, str)
                    and re.fullmatch(r'[A-Za-z0-9_]+\*', pattern)):
                return bindings[selector].startswith(pattern[:-1]), []
            return None, []
        if kind == 'list_condition':
            candidate_loop = {'iterator':'_CAPTURED_INSTANCE', 'list_variable':row.get('list_variable')}
            values = self.iterations(candidate_loop, frames, evidence)
            if values:
                return row.get('nonempty') is True, [source for _, _, proof in values for source in proof]
            return None, []
        if kind == 'file_guard':
            expanded = self.expand(row.get('path_expression'), frames, bindings)
            if not expanded:
                return None, []
            captured = evidence.file(self.capture, expanded[0])
            observed, observation, observation_proof = evidence.guard(self, row, expanded[0])
            value = None
            if captured is None:
                # Reading an exact descendant file establishes the traversed
                # directory's existence and search permission at capture time.
                descendants = [evidence.file(capture, path) for capture, path in evidence.files
                               if capture == self.capture and path.startswith(expanded[0].rstrip('/') + '/')]
                descendants = [item for item in descendants if item]
                if descendants and row.get('test') in {'-x', '-d'}:
                    value = True
                    expanded[1].append(descendants[0])
                # Absence from a partial inventory is not an absent file.
            else:
                test = row.get('test')
                value = (True if test in {'-f', '-r'} else
                         True if test == '-x' and captured['value'].get('executable_by_collector') is True else None)
            if observed:
                if observation is None or value is not None and value != observation:
                    return None, [*expanded[1], *observation_proof]
                value = observation
            if value is not None and row.get('negated'):
                value = not value
            return value, [*expanded[1], *([captured] if captured else []), *observation_proof]
        if kind == 'condition' and row.get('operator') in {'=', '!='}:
            expanded = self.expand(row.get('left_expression'), frames, bindings)
            if expanded:
                same = expanded[0] == row.get('right_literal')
                return same if row.get('operator') == '=' else not same, expanded[1]
        return None, []


def declared_startup_rows(model, host):
    """Return proved configured members with field evidence from one capture.

    No original file is read here. The caller retains separate overall coverage
    status because a qualified member is not proof of a complete service list.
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
        else:
            model.issues.append({'section':'services','host':host,'kind':controller.failure_kind,
                'source':rows[0].get('source'),'reason':'The captured controller has unsupported, conflicting or unreachable startup selection.'})
    results = []
    traversed = [0]

    def qualified_pid_guards(controller, guards, frames, bound, path, proof):
        from .startup_source_effects import pid_filename_binding, controller_pid_hostname_bindings
        from .service_readonly_effects import component_root
        if guards and set(controller.functions) & {'cat', 'head', 'kill', 'echo', 'test'}:
            return False
        for guard in guards:
            replacements = dict(bound or {})
            replacements.update(pid_filename_binding(proof))
            hostname_bindings, hostname_proof = controller_pid_hostname_bindings(controller, evidence, frames)
            replacements.update(hostname_bindings)
            pid_path = controller.expand(guard.get('path_expression'), frames, replacements)
            if not pid_path or not absolute(pid_path[0]) or not PurePosixPath(pid_path[0]).is_relative_to(component_root(path)):
                return False
            if guard.get('log_helper'):
                helper_proof = controller.output_helper(guard['log_helper'], frames)
                if helper_proof is None:
                    return False
                proof.extend(helper_proof)
            proof.extend([guard, *pid_path[1]])
            proof.extend(hostname_proof)
        return True

    def walk(controller, function, ancestry, frames, chain, inherited_external, inherited_conditions, visited, bindings=None, outcome=None):
        if outcome is None:
            outcome = {}
        outcome['effects_safe'] = False
        outcome['inherited_mutation'] = False
        if len(ancestry) >= MAX_DEPTH or (controller.path, function) in visited or traversed[0] >= MAX_ROWS:
            return
        body = controller.contexts[function]
        if any(row.get('kind') == 'projection_gap' for row in body):
            return
        definition = controller.functions.get(function, [])
        if len(definition) != 1:
            return
        outcome['effects_safe'] = True
        ancestor_definitions, ancestor_blocked = controller.definitions(frames)
        protected = {name for name, choices in ancestor_definitions.items() if any(before for _, _, before in choices)} | ancestor_blocked
        protected.difference_update(controller.opaque_variables())
        protected.update(bindings or {})
        protected |= {'PATH','IFS','CDPATH','ENV','BASH_ENV','SHELLOPTS','BASHOPTS','GLOBIGNORE','FIGNORE','FUNCNEST','POSIXLY_CORRECT','BASH_COMPAT'}
        external = [*inherited_external, *controller.external([function])]
        chain = [*chain, *definition]
        controls, pid_guards, status_guards = [], [], []
        pending_pid_writes = set()
        last_start = []
        last_script = None
        for row in body:
            traversed[0] += 1
            kind, text = row.get('kind'), row.get('text', '')
            if kind in {'assignment','platform_choice_assignment','assignment_unresolved','nonselection_assignment','selection_mutation','runtime_timestamp_assignment',
                        'runtime_log_assignment','runtime_scalar_assignment'} and row.get('variable') in protected:
                outcome['effects_safe'] = False
                outcome['inherited_mutation'] = True
                model.issues.append({'section':'services','host':host,'kind':'unproven_controller_mutation',
                    'source':row.get('source'),'reason':'A reached helper may change an inherited controller selection value.'})
                return False
            if kind == 'condition' and row.get('left_expression') == '$?' and last_start and row.get('right_literal') == '0' and row.get('operator') in {'-eq', '-ne'}:
                row = {**row, 'configured_success_outcome':row['operator'] == '-eq',
                       'successful_start_evidence':last_start}
            if kind in {'condition', 'runtime_condition', 'file_guard', 'list_condition', 'instance_loop', 'instance_case'} or (kind == 'control' and text in {'if', 'for', 'while', 'until', 'case'}):
                last_start = []
            if kind in {'assignment', 'platform_choice_assignment', 'assignment_unresolved', 'nonselection_assignment', 'selection_mutation', 'runtime_timestamp_assignment', 'unresolved_effect', 'output_only', 'output_helper_call', 'no_op',
                        'source_reference', 'external_source_or_eval', 'list_initialization',
                        'list_member_declaration', 'instance_enumeration'}:
                last_start = []
                last_script = None
            if kind in {'unresolved_effect', 'output_helper_call'}:
                branch_states = []
                for group in controls:
                    state, _ = controller.condition(group[0], [*frames, (function, _line(row))], evidence, bindings)
                    if state is not None and any(item.get('text') == 'else' for item in group):
                        state = not state
                    branch_states.append(state)
                if False not in branch_states:
                    helper_proof = controller.output_helper(row.get('target_expression'), [*frames, (function, _line(row))]) if kind == 'output_helper_call' else None
                    if helper_proof is None:
                        outcome['effects_safe'] = False
                        model.issues.append({'section':'services','host':host,'kind':'unproven_controller_effect',
                            'source':row.get('source'),'reason':'An unsupported controller operation may alter later membership or paths.'})
                        return False
                    chain.extend([row, *helper_proof])
            if kind == 'output_only' and 'echo' in controller.functions:
                outcome['effects_safe'] = False
                return False
            from .service_readonly_effects import OBSERVATIONS, associated_script, qualify_observation
            if kind in OBSERVATIONS:
                current_frames = [*frames, (function, _line(row))]
                states = []
                for group in controls:
                    state, _ = controller.condition(group[0], current_frames, evidence, bindings)
                    if state is not None and any(item.get('text') == 'else' for item in group):
                        state = not state
                    states.append(state)
                if False in states:
                    continue
                script = associated_script(controller, function, frames, evidence, bindings)
                if not qualify_observation(controller, row, current_frames, bindings, script):
                    outcome['effects_safe'] = False
                    model.issues.append({'section':'services','host':host,'kind':'unproven_service_observation',
                        'source':row.get('source'),'reason':'A bounded observation is not bound to this service or its literal command settings.'})
                    return False
                chain.append(row)
                last_start = []
                last_script = None
                continue
            if kind == 'runtime_pid_diagnostic':
                current_frames = [*frames, (function, _line(row))]
                if (not last_start or not last_script or any(item.get('kind') != 'command_reference' for item in last_start)
                        or not qualified_pid_guards(controller, [row], current_frames, bindings,
                                                    last_script[0], last_script[1])):
                    outcome['effects_safe'] = False
                    model.issues.append({'section':'services','host':host,'kind':'unproven_service_pid_diagnostic',
                        'source':row.get('source'),'reason':'Post-start PID diagnostics are not bound to the preceding configured service.'})
                    return False
                chain.extend([row, *last_script[1]])
                # Logging-only health diagnostics cannot establish return
                # success or preserve the preceding command's exit status.
                last_start = []
                continue
            if kind == 'runtime_status_guard':
                if (row.get('contract') != 'same_script_online_probe_v1'
                        or row.get('result_variable') != 'CMDSTAT'
                        or 'CMDSTAT' in protected or 'CMDSTAT' in (bindings or {})
                        or set(controller.functions) & {'echo', 'test'}):
                    outcome['effects_safe'] = False
                    return False
                status_guards.append(row)
                last_start = []
                continue
            if kind == 'runtime_status_readiness':
                current_frames = [*frames, (function, _line(row))]
                branch_states = []
                for group in controls:
                    state, _ = controller.condition(group[0], current_frames, evidence, bindings)
                    if state is not None and any(item.get('text') == 'else' for item in group):
                        state = not state
                    branch_states.append(state)
                if False in branch_states:
                    continue
                if None in branch_states:
                    outcome['effects_safe'] = False
                    return False
                expanded = controller.expand(row.get('path_expression'), current_frames, bindings)
                writes = row.get('written_variables')
                success_branch = any(group[0].get('configured_success_outcome') is False
                                     and any(item.get('text') == 'else' for item in group)
                                     and last_script and group[0].get('successful_start_evidence') == [last_script[2]]
                                     for group in controls)
                if (row.get('contract') != 'same_script_online_probe_v1'
                        or row.get('success_exit_status') != 0
                        or writes != ['CMDSTAT','RETRY_SERIES','MATCH','st']
                        or set(writes).intersection(protected | set(bindings or {}))
                        or set(controller.functions) & {'echo','sleep','test'}
                        or not last_script or not expanded or expanded[0] != last_script[0]
                        or not success_branch):
                    outcome['effects_safe'] = False
                    model.issues.append({'section':'services','host':host,'kind':'unproven_service_status_readiness',
                        'source':row.get('source'),'reason':'The bounded status readiness block is not bound to the preceding start or changes caller selection.'})
                    return False
                outcome['successful_return'] = True
                outcome['return_evidence'] = [row, *expanded[1], *last_script[1]]
                return False
            if kind == 'runtime_pid_guard':
                pid_guards.append(row)
                writes = {'pid'} | ({'IS_UP'} if row.get('variant') == 'state' else set())
                pending_pid_writes.update(writes.intersection(protected | set(bindings or {})))
                if pending_pid_writes:
                    outcome['effects_safe'] = False
                    outcome['inherited_mutation'] = True
                last_start = []
                continue
            if kind in {'file_guard', 'condition', 'runtime_condition', 'list_condition', 'instance_loop', 'instance_case'}:
                controls.append([row])
            elif kind == 'control':
                if text in {'if', 'for', 'while', 'until', 'case'}:
                    controls.append([row])
                elif text.rstrip(';') in {'fi', 'done', 'esac'} and controls:
                    controls.pop()
            elif kind == 'call_or_control' and text == 'else' and controls:
                controls[-1].append(row)
            elif kind in {'flow_termination', 'return_status'} or (kind == 'call_or_control' and text.rstrip(';').startswith('return ')):
                states = []
                for group in controls:
                    state, _ = controller.condition(group[0], [*frames, (function, _line(row))], evidence, bindings)
                    if state is not None and any(item.get('text') == 'else' for item in group):
                        state = not state
                    states.append(state)
                if False not in states:
                    if text in {'break', 'continue'}:
                        # A helper's unscoped break/continue can alter its
                        # caller's loop. Only the complete effects scan may
                        # qualify a transfer confined to a helper-local loop.
                        outcome['effects_safe'] = False
                        return False
                    # An unconditional or potentially active return makes
                    # subsequent calls unproven. A known-false return does not.
                    if None not in states and kind == 'flow_termination' and text == 'return':
                        outcome['successful_return'] = row.get('exit_status') == 0
                        outcome['return_evidence'] = [row]
                    elif None in states:
                        # An uncertain return does not prove that later helper
                        # operations cannot run and change caller selection.
                        outcome['effects_safe'] = False
                    return text in {'exit', 'exec'}
            elif kind in {'call_or_control', 'command_reference'}:
                active = [item for group in controls for item in group]
                if any(item.get('kind') == 'control' and item.get('text') in {'for', 'while', 'until', 'case'} for item in active):
                    continue
                loops = [item for item in active if item.get('kind') == 'instance_loop']
                variants = [(dict(bindings or {}), [])]
                if loops:
                    # Nested and re-bound iterators need further source review.
                    if len(loops) != 1 or loops[0].get('iterator') in (bindings or {}):
                        continue
                    variants = [(dict(bindings or {}, **{key: value}), proof)
                                for key, value, proof in controller.iterations(
                                    loops[0], [*frames, (function, _line(row))], evidence)]
                for bound, instance_proof in variants:
                    conditions = [*inherited_conditions, *active]
                    current_frames = [*frames, (function, _line(row))]
                    qualification = []
                    applicable = True
                    for group in controls:
                        state, proof = controller.condition(group[0], current_frames, evidence, bound)
                        if state is not None and any(item.get('text') == 'else' for item in group):
                            state = not state
                        qualification.extend(proof)
                        if state is not True:
                            applicable = False
                            if state is None:
                                model.issues.append({'section':'services','host':host,
                                    'kind':'unproven_startup_branch','source':group[0].get('source'),
                                    'reason':'Controller membership requires a supported, source-backed configuration condition.'})
                            break
                    if not applicable:
                        if (state is None and kind == 'call_or_control'
                                and text.rstrip(';') not in {'then', 'else', 'do'}):
                            outcome['effects_safe'] = False
                            return False
                        continue
                    if external:
                        from .startup_source_effects import qualify_controller_sources
                        source_safe, source_proof = qualify_controller_sources(
                            model, host, controller, evidence, current_frames)
                        if not source_safe:
                            outcome['effects_safe'] = False
                            model.issues.append({'section':'services','host':host,
                                'kind':'unproven_startup_source_effects','source':row.get('source'),
                                'reason':'External source effects prevent proving this controller membership.'})
                            continue
                        qualification.extend(source_proof)
                    next_visited = visited | {(controller.path, function)}
                    if kind == 'call_or_control':
                        target = text.rstrip(';')
                        if NAME.fullmatch(target) and target in controller.functions:
                            previous_count = len(results)
                            child_outcome = {}
                            if walk(controller, target, [*ancestry, function], current_frames,
                                    [*chain, row, *active, *instance_proof, *qualification], external, conditions, next_visited, bound, child_outcome):
                                return True
                            last_start = []
                            return_success = False
                            return_proof = []
                            selection_effects_safe = child_outcome.get('effects_safe') is True
                            if len(results) > previous_count:
                                if selection_effects_safe and child_outcome.get('successful_return'):
                                    return_success = True
                                    return_proof = child_outcome.get('return_evidence', [])
                                else:
                                    from .service_startup_success import qualify_helper_selection_effects, qualify_helper_success
                                    qualified_scripts = [cells['script'] for _, cells in results[previous_count:]]
                                    successful, proof = qualify_helper_success(controller, target, current_frames, evidence, qualified_scripts)
                                    if successful:
                                        return_success, return_proof = True, proof
                                        # A recognized readiness return path cannot
                                        # restore caller globals changed by the helper.
                                        selection_effects_safe = (
                                            not child_outcome.get('inherited_mutation')
                                            and qualify_helper_selection_effects(controller, current_frames, proof))
                                        if not selection_effects_safe:
                                            child_outcome['inherited_mutation'] = True
                                            model.issues.append({'section':'services','host':host,'kind':'unproven_controller_mutation',
                                                'source':row.get('source'),'reason':'The recognized readiness path changes an inherited controller value; return success does not restore that value.'})
                            if (not selection_effects_safe and not child_outcome.get('inherited_mutation')
                                    and len(results) > previous_count):
                                from .service_readonly_effects import qualify_helper_effects
                                selection_effects_safe = qualify_helper_effects(
                                    controller, target, current_frames, evidence, bound,
                                    [cells['script'] for _, cells in results[previous_count:]])
                            if not selection_effects_safe:
                                outcome['effects_safe'] = False
                                outcome['inherited_mutation'] = child_outcome.get('inherited_mutation') is True
                                return False
                            if return_success:
                                last_start = [row, *return_proof]
                        elif target not in {'then', 'do', 'else'}:
                            last_start = []
                            outcome['effects_safe'] = False
                            model.issues.append({'section':'services','host':host,'kind':'unproven_controller_effect',
                                'source':row.get('source'),'reason':'An unrecognized controller command may alter later startup selection.'})
                            return False
                        continue
                    parts = text.split()
                    if len(parts) != 2:
                        continue
                    path_result = controller.expand(parts[0], current_frames, bound)
                    action_result = controller.expand(parts[1], current_frames, bound)
                    if path_result is None or action_result is None or action_result[0] != 'start':
                        continue
                    if pending_pid_writes.intersection({item.get('variable') for item in [*path_result[1], *action_result[1]]}):
                        continue
                    path = path_result[0]
                    if not absolute(path):
                        continue
                    if bound:
                        guards = [item for item in conditions if item.get('kind') == 'file_guard'
                                  and item.get('test') in {'-x', '-f'} and item.get('negated') is False]
                        if not any(controller.expand(item.get('path_expression'), current_frames, bound)
                                   and controller.expand(item['path_expression'], current_frames, bound)[0] == path
                                   for item in guards):
                            continue
                    inventory = evidence.file(controller.capture, path)
                    if inventory is None:
                        continue
                    proof = [*chain, row, *active, *instance_proof, *qualification, *path_result[1], *action_result[1], inventory]
                    if any(not (expanded := controller.expand(guard.get('path_expression'), current_frames, bound))
                           or expanded[0] != path for guard in status_guards):
                        outcome['effects_safe'] = False
                        return False
                    proof.extend(status_guards)
                    status_guards = []
                    if not qualified_pid_guards(controller, pid_guards, current_frames, bound, path, proof):
                        model.issues.append({'section':'services','host':host,'kind':'unproven_service_pid_guard',
                            'source':row.get('source'),'reason':'PID/probe control is not bound to this exact configured service.'})
                        continue
                    pid_guards = []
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
                    external_labels = []
                    for item in external:
                        expression = item.get('path_expression')
                        description = expression if isinstance(expression, str) and EXPRESSION.fullmatch(expression) else 'external source or eval'
                        location = f'{PurePosixPath(item["source"]["path"]).name}:{_line(item)}'
                        entry = f'{description} ({location})'
                        if entry not in external_labels:
                            external_labels.append(entry)
                    reason = ('Reached controller start path qualified by supported literal conditions and same-capture file observations. '
                              'Configured startup membership is established; scripts were not executed and runtime health is not claimed.')
                    sources = [*proof, *external]
                    cells = {key: rec(value, sources, reason) for key, value in
                             [('type', label), ('script', path), ('operands', 'start')]}
                    for cell in cells.values():
                        # Coverage of shell flow is separate from the values in
                        # these columns: the component label, exact observed file
                        # and literal invocation argument are individually sourced.
                        # Keep unresolved membership in evidence, never in a label.
                        cell.update(status='confirmed', highlight=False, mapping_basis='static_declared_reference',
                                    condition_evaluated=True, runtime_tested=False, flow_resolved=True,
                                    membership_established=True, effective_value_verified=False, complete=False,
                                    membership_basis='configured_successful_start_path', runtime_executed=False,
                                    external_source_evidence=[item['source'] for item in external],
                                    external_source_declarations=external_labels,
                                    declared_conditions=[{key:item[key] for key in
                                        ('kind', 'source', 'test', 'path_expression', 'negated',
                                         'left_expression', 'operator', 'right_literal') if key in item}
                                        for item in conditions])
                    cells['type']['display_value'] = label
                    cells['script']['existence_verified'] = True
                    cells['script']['observed_script_sha256'] = inventory['value']['sha256']
                    cells['script']['declaration_capture'] = list(controller.capture)
                    cells['script']['configuration_level'] = str(PurePosixPath(controller.path).parent)
                    cells['run_as'] = missing('A declared controller reference does not establish the service execution account.')
                    cells['depends_on'] = missing('Declared call order and guards do not establish service dependencies.')
                    results.append((controller.capture, cells))
                    last_script = path, proof, row
                    last_start = [row]
                    if pending_pid_writes:
                        # The already qualified invocation remains a configured
                        # member, but its helper cannot restore caller globals
                        # changed by a possible PID-state path.
                        return False
                    if len(results) >= MAX_REFERENCES:
                        return
        if pid_guards or status_guards:
            outcome['effects_safe'] = False
        if last_start:
            outcome['successful_return'] = True
            outcome['return_evidence'] = last_start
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
    return list(merged.values())
