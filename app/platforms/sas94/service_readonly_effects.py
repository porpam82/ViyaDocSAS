"""Bounded service bookkeeping effects; never execute probes or prove health."""
from pathlib import PurePosixPath
import re

from .key_configuration import absolute


OBSERVATIONS = {'runtime_output', 'runtime_log_assignment', 'runtime_log_match',
                'runtime_scalar_assignment', 'runtime_sleep'}
WRITES = {'runtime_log_assignment', 'runtime_scalar_assignment'}


def component_root(path):
    """Known vendor control layouts can keep PID/log files above bin/."""
    parent = PurePosixPath(path).parent
    if re.search(r'/Web/(?:WebAppServer/[^/]+/bin/tcruntime-ctl\.sh|'
                 r'WebServer/bin/httpdctl(?:\.sh)?|'
                 r'activemq/bin/activemq(?:\.sh)?|'
                 r'SASEnvironmentManager/(?:agent|server)-[^/]+/bin/hq-(?:agent|server)\.sh)$', path):
        return parent.parent
    return parent


def _line(row):
    return row.get('source', {}).get('line')


def associated_script(controller, function, frames, evidence, bindings):
    """Bind observations to an inventoried control file in this exact helper."""
    from .service_configuration import service_label
    paths = set()
    for row in controller.contexts.get(function, []):
        if row.get('kind') != 'command_reference':
            continue
        parts = row.get('text', '').split()
        if len(parts) != 2:
            return None
        local = [*frames, (function, _line(row))]
        path = controller.expand(parts[0], local, bindings)
        action = controller.expand(parts[1], local, bindings)
        if (not path or not service_label(path[0]) or not action or action[0] != 'start'
                or not evidence.file(controller.capture, path[0])):
            return None
        paths.add(path[0])
    return next(iter(paths)) if len(paths) == 1 else None


def command_binding(controller, name, frames):
    """Require one reached literal command setting, including platform arms."""
    cutoffs = {'': _line(controller.entry), **dict(frames)}
    annotations = [row for row in controller.rows if row.get('kind') == 'readonly_command_binding'
                   and row.get('name') == name and row.get('command') == name.lower()]
    writes = [row for row in controller.rows if row.get('variable') == name]
    accepted = []
    for row in annotations:
        context = row.get('function')
        if context not in cutoffs or _line(row) >= cutoffs[context]:
            continue
        anchor = row.get('platform_guard_line')
        if anchor is not None:
            guards = [item for item in controller.contexts[''] if item.get('kind') == 'platform_guard'
                      and _line(item) == anchor]
            platform = controller.expand('$OSTYPE', [('', anchor)])
            if (context or len(guards) != 1 or not platform or writes
                    or platform[0] not in row.get('platform_types', [])
                    or platform[0] not in guards[0].get('allowed_types', [])):
                continue
        else:
            matching = [item for item in writes if _line(item) == _line(row)
                        and item.get('function') == context
                        and item.get('kind') in {'assignment', 'assignment_unresolved'}]
            if len(matching) != 1 or len(writes) != 1:
                continue
            # Non-expanded command strings remain unavailable to path expansion.
            # Still require a top-level declaration outside every control block.
            if context or any(item.get('unconditional') is False for item in matching):
                continue
            depth = 0
            for item in controller.contexts[context]:
                if _line(item) >= _line(row):
                    break
                kind, text = item.get('kind'), item.get('text', '').rstrip(';')
                if kind in {'file_guard', 'condition', 'list_condition', 'runtime_condition', 'instance_loop', 'instance_case'} or (
                        kind == 'control' and text in {'if', 'for', 'while', 'until', 'case'}):
                    depth += 1
                elif kind == 'control' and text in {'fi', 'done', 'esac'}:
                    depth = max(0, depth - 1)
            if depth:
                continue
        accepted.append(row)
    return len(accepted) == 1


def qualify_observation(controller, row, frames, bindings, script):
    """Recognize only selected command effects; their values stay unknown."""
    kind = row.get('kind')
    if kind not in OBSERVATIONS or row.get('runtime_executed') is not False:
        return False
    commands = set()
    path = row.get('path_expression')
    if kind == 'runtime_scalar_assignment':
        return row.get('variable') == 'rc' and row.get('operation') == 'last_exit_status'
    if kind == 'runtime_sleep':
        return row.get('variable') == 'st' and 'sleep' not in controller.functions
    if kind == 'runtime_output':
        if row.get('contract') != 'service_timestamp_output_v1':
            return False
        commands = {'echo', 'date', 'basename'}
    elif kind == 'runtime_log_match':
        if (row.get('contract') != 'server_startup_log_match_v1'
                or not all(command_binding(controller, name, frames) for name in ('GREP', 'TAIL'))):
            return False
        commands = {'tail', 'grep'}
    elif kind == 'runtime_log_assignment':
        variable, operation = row.get('variable'), row.get('operation')
        if operation == 'log_line_count' and variable == 'MYMARK':
            commands = {'cat', 'wc'}
        elif operation == 'next_log_line' and variable == 'MYMARK' and path == '':
            commands = {'expr'}
        elif operation == 'log_size_record' and variable in {'ROLLMARK', 'ROLLCHK'}:
            commands = {'ls'}
        elif operation == 'log_size_field' and variable in {'ROLLMARK', 'ROLLCHK'} and path == '':
            commands = {'echo', 'tr', 'cut'}
        else:
            return False
    if commands.intersection(controller.functions) or not script:
        return False
    if path:
        expanded = controller.expand(path, frames, bindings)
        if (not expanded or not absolute(expanded[0])
                or not PurePosixPath(expanded[0]).is_relative_to(component_root(script))
                or PurePosixPath(expanded[0]) == component_root(script)):
            return False
    elif kind != 'runtime_log_assignment' or row.get('operation') not in {'next_log_line', 'log_size_field'}:
        return False
    return True


def qualify_atypical_effect_call(controller, target, frames, evidence, bindings, script, protected):
    """Exact vendor PID/log helper effects, with no return-success inference."""
    from .startup_source_effects import pid_filename_binding, qualify_controller_sources
    probes = [row for row in controller.contexts.get(target, [])
              if row.get('kind') == 'readiness_effects_contract']
    if len(probes) != 1:
        return False
    probe = probes[0]
    writes = ['CHKLOG', 'MATCH', 'st', 'pid']
    if (probe.get('contract') != 'sas_atypical_pid_log_effects_v1'
            or probe.get('written_variables') != writes
            or probe.get('complete_probe_source') is not True
            or probe.get('runtime_executed') is not False or probe.get('logs_read') is not False
            or evidence.capture(probe) != controller.capture
            or not evidence.file(controller.capture, controller.path, probe['source']['sha256'])
            or _line(controller.functions[target][0]) != _line(probe)
            or set(writes).intersection(protected)
            or set(controller.functions).intersection({'cat','kill','grep','sleep','test'})
            or not command_binding(controller, 'GREP', frames)):
        return False
    parent, cutoff = frames[-1]
    selected = {}
    for name in ('LOGDIR', 'SERVER_PID_FILE'):
        assignments = [row for row in controller.contexts[parent]
                       if row.get('kind') == 'assignment' and row.get('variable') == name
                       and _line(row) < cutoff]
        if len(assignments) != 1:
            return False
        selected[name] = assignments[0].get('expression')
    commands = [row for row in controller.contexts[parent] if row.get('kind') == 'command_reference']
    if len(commands) != 1:
        return False
    prefix = re.fullmatch(r'\$(?:\{([A-Z][A-Z0-9_]*_DIR)\}|([A-Z][A-Z0-9_]*_DIR))/[^/]+',
                          commands[0]['text'].split()[0])
    if not prefix:
        return False
    stem = (prefix[1] or prefix[2]).removesuffix('_DIR')
    if selected['LOGDIR'] not in {'$'+stem+'_LOGS', '${'+stem+'_LOGS}'}:
        return False
    source_safe, proof = qualify_controller_sources(evidence.model, evidence.host, controller, evidence, frames)
    replacements = {**(bindings or {}), **pid_filename_binding(proof)}
    pid = controller.expand(selected['SERVER_PID_FILE'], frames, replacements)
    logs = controller.expand(selected['LOGDIR'], frames, bindings)
    return bool(source_safe and pid and absolute(pid[0])
                and PurePosixPath(pid[0]).parent == component_root(script)
                and logs and absolute(logs[0]))


def qualify_helper_effects(controller, function, frames, evidence, bindings, qualified_scripts):
    """Scan the whole helper, including code after uncertain returns.

    This proves only that a subsequent unconditional sibling's selection was
    not changed. It never provides an exit status or readiness-success proof.
    Every body statement must have an understood effect, even on an unknown
    path. Sources, eval, arbitrary calls and process termination are barriers.
    """
    from .startup_source_effects import SHELL_STATE
    script = associated_script(controller, function, frames, evidence, bindings)
    if not script or script not in {item.get('value') for item in qualified_scripts}:
        return False
    definitions, blocked = controller.definitions(frames)
    protected = ({name for name, values in definitions.items() if values}
                 | blocked | set(bindings or {})) - controller.opaque_variables()
    protected |= SHELL_STATE
    body = controller.contexts[function]
    if set(controller.functions).intersection({'echo', 'test', 'sleep', 'return'}):
        return False
    controls = []
    for row in body:
        kind, text = row.get('kind'), row.get('text', '').rstrip(';')
        local = [*frames, (function, _line(row))]
        if kind in {'file_guard', 'condition', 'runtime_condition', 'list_condition', 'instance_case'}:
            controls.append('condition')
        elif kind == 'instance_loop':
            controls.append('loop')
        elif kind == 'control' and text in {'fi', 'done', 'esac'}:
            if not controls:
                return False
            controls.pop()
        if kind in {'assignment', 'assignment_unresolved', 'nonselection_assignment', *WRITES}:
            if row.get('variable') in protected:
                return False
            if kind in WRITES and not qualify_observation(controller, row, local, bindings, script):
                return False
        elif kind in OBSERVATIONS:
            if not qualify_observation(controller, row, local, bindings, script):
                return False
        elif kind == 'instance_loop':
            if row.get('iterator') in protected:
                return False
        elif kind == 'runtime_pid_guard':
            from .startup_source_effects import pid_filename_binding, qualify_controller_sources
            if ({'pid', 'IS_UP'}.intersection(protected)
                    or set(controller.functions).intersection({'cat','head','kill','echo','test'})):
                return False
            source_safe, proof = qualify_controller_sources(evidence.model, evidence.host, controller, evidence, local)
            replacements = {**(bindings or {}), **pid_filename_binding(proof)}
            pid = controller.expand(row.get('path_expression'), local, replacements)
            if (not source_safe or not pid or not absolute(pid[0])
                    or not PurePosixPath(pid[0]).is_relative_to(component_root(script))
                    or row.get('log_helper') and controller.output_helper(row['log_helper'], local) is None):
                return False
        elif kind in {'function', 'block', 'output_only', 'no_op', 'file_guard', 'condition',
                      'runtime_condition', 'list_condition', 'instance_case', 'case_separator'}:
            continue
        elif kind == 'control' and text in {'fi', 'done', 'esac'}:
            continue
        elif kind == 'call_or_control' and text in {'then', 'do', 'else'}:
            continue
        elif kind == 'call_or_control' and text in controller.functions:
            if not qualify_atypical_effect_call(controller, text, local, evidence, bindings, script, protected):
                return False
        elif kind == 'flow_termination' and text == 'return':
            continue
        elif kind == 'flow_termination' and text in {'break', 'continue'}:
            levels = row.get('loop_levels')
            if type(levels) is not int or not 1 <= levels <= controls.count('loop'):
                return False
        elif kind == 'command_reference':
            continue  # associated_script checked every exact path/action above.
        else:
            return False
    return True
