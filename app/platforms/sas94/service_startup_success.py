"""Recognize one generated same-service readiness success path without execution."""
from pathlib import PurePosixPath
import re

from .key_configuration import absolute


CONTRACT = 'sas_pid_log_success_path_v1'
PARAMETERS = ('SLOGNAME', 'LOGDIR', 'SERVER_UP', 'SERVER_PID_FILE', 'SCONTEXT')
PROBE_WRITES = {'MATCH', 'st', 'SERVER_PID', 'CHKLOG', 'MATCH_TIME'}


def _line(row):
    return row.get('source', {}).get('line')


def _status_condition(row, operator, value):
    return (row.get('kind') == 'condition' and row.get('left_expression') == '$?'
            and row.get('operator') == operator and row.get('right_literal') == value)


def _return(row, status):
    return (row.get('kind') == 'flow_termination' and row.get('text') == 'return'
            and row.get('exit_status') == status)


def _control(row, text):
    return row.get('kind') in {'control', 'call_or_control'} and row.get('text', '').rstrip(';') == text


def qualify_helper_selection_effects(controller, frames, success_proof):
    """Check caller state separately from the recognized return-success path.

    The exact probe grammar writes these shell globals, including the loop
    iterator and command-substitution targets. Those writes are not local just
    because the probe was recognized. None may overwrite an inherited value
    used to qualify subsequent caller selection. Only a completed success proof
    can authorize this bounded effect check.
    """
    probes = [row for row in success_proof if row.get('kind') == 'readiness_success_contract'
              and row.get('contract') == CONTRACT and row.get('complete_probe_source') is True]
    if len(probes) != 1:
        return False
    definitions, blocked = controller.definitions(frames)
    inherited = {name for name, choices in definitions.items() if any(before for _, _, before in choices)} | blocked
    return not inherited.intersection(set(PARAMETERS) | PROBE_WRITES)


def qualify_helper_success(controller, function, frames, evidence, qualified_scripts):
    """Prove the generated helper can map its own readiness success to return 0.

    The caller has already qualified an exact script invocation. This adds only
    the complete, known PID/log probe grammar and its direct return mapping. It
    neither executes a script, reads logs, verifies health, nor assumes success
    merely because a helper issued a start command.
    """
    probes = [row for row in controller.contexts.get('is_server_up', [])
              if row.get('kind') == 'readiness_success_contract']
    if len(probes) != 1:
        return False, []
    probe = probes[0]
    if (probe.get('contract') != CONTRACT or probe.get('complete_probe_source') is not True
            or probe.get('successful_path_only') is not True or probe.get('success_exit_status') != 1
            or evidence.capture(probe) != controller.capture
            or evidence.file(controller.capture, controller.path, probe['source']['sha256']) is None):
        return False, []
    for name, expected_line in (('is_server_up', _line(probe)),
                                ('check_match', probe.get('check_function_line'))):
        definitions = controller.functions.get(name, [])
        if len(definitions) != 1 or _line(definitions[0]) != expected_line:
            return False, []
    if set(controller.functions) & {'cat', 'sleep', 'awk', 'grep', 'date', 'tail', 'echo', 'test'}:
        return False, []
    macros = probe.get('macro_lines')
    if not isinstance(macros, dict) or set(macros) != {'GREP', 'TAIL', 'RETRY_SERIES', 'SCRIPT_TIME'}:
        return False, []
    macro_proof = []
    cutoffs = {'': _line(controller.entry), **dict(frames)}
    guarded_lines = set()
    for context in cutoffs:
        depth = 0
        for row in controller.contexts[context]:
            kind, text = row.get('kind'), row.get('text', '').rstrip(';')
            if kind in {'file_guard', 'condition', 'list_condition', 'instance_loop'} or (
                    kind == 'control' and text in {'if', 'for', 'while', 'until', 'case'}):
                depth += 1
            if depth:
                guarded_lines.add((context, _line(row)))
            if kind == 'control' and text in {'fi', 'done', 'esac'}:
                depth = max(0, depth-1)
    for name, line in macros.items():
        rows = [row for row in controller.rows if _line(row) == line
                and row.get('variable') == name
                and row.get('kind') in {'assignment', 'assignment_unresolved', 'nonselection_assignment', 'runtime_timestamp_assignment'}]
        writes = [row for row in controller.rows if row.get('variable') == name]
        if len(rows) != 1 or len(writes) != 1 or not isinstance(line, int):
            return False, []
        context = rows[0].get('function')
        if (context not in cutoffs or line >= cutoffs[context] or (context, line) in guarded_lines
                or context and name != 'SCRIPT_TIME'):
            return False, []
        # The literal scanner validates the macro value; the controller
        # projection establishes a top-level setting or the timestamp recorded
        # earlier in this exact reached ancestor, never a sibling helper.
        if rows[0].get('unconditional') is False:
            return False, []
        macro_proof.append(rows[0])

    body = controller.contexts.get(function, [])
    visible = [row for row in body if row.get('kind') not in {'function', 'block'}
               and not _control(row, 'then') and not _control(row, 'do')]
    candidates = [row for row in visible if row.get('kind') == 'command_reference']
    for command in candidates:
        parts = command.get('text', '').split()
        local_frames = [*frames, (function, _line(command))]
        if len(parts) != 2:
            continue
        path = controller.expand(parts[0], local_frames)
        action = controller.expand(parts[1], local_frames)
        if not path or not absolute(path[0]) or not action or action[0] != 'start':
            continue
        matching = [record for record in qualified_scripts
                    if record.get('value') == path[0]
                    and record.get('declaration_capture') == list(controller.capture)
                    and re.fullmatch(r'[0-9a-f]{64}', record.get('observed_script_sha256') or '')
                    and any(source.get('path') == controller.path and source.get('line') == _line(command)
                            and source.get('sha256') == command['source']['sha256']
                            for source in record.get('sources', []))]
        if not matching or not evidence.file(controller.capture, path[0], matching[0].get('observed_script_sha256')):
            continue
        tail = visible[visible.index(command)+1:]
        # Exact direct mapping: unsuccessful start -> 1; five parameters;
        # readiness 1 -> helper 0, otherwise helper 1. No unknown intervening
        # command or unconditional failure can be skipped over.
        if (len(tail) < 14 or not _status_condition(tail[0], '-ne', '0')
                or not _return(tail[1], 1) or not _control(tail[2], 'fi')):
            continue
        assignments = tail[3:8]
        if any(row.get('kind') != 'assignment' or row.get('variable') != name
               for row, name in zip(assignments, PARAMETERS)):
            continue
        call, condition, yes, alternative, no, end = tail[8:14]
        if (call.get('kind') != 'call_or_control' or call.get('text', '').rstrip(';') != 'is_server_up'
                or not _status_condition(condition, '-eq', '1') or not _return(yes, 0)
                or not _control(alternative, 'else') or not _return(no, 1) or not _control(end, 'fi')):
            continue
        settings = {row['variable']: row.get('expression') for row in assignments}
        prefix = re.fullmatch(r'\$(?:\{([A-Z][A-Z0-9_]*_DIR)\}|([A-Z][A-Z0-9_]*_DIR))/[^/]+', parts[0])
        if not prefix:
            continue
        stem = (prefix[1] or prefix[2]).removesuffix('_DIR')
        if (settings['LOGDIR'] not in {'$'+stem+'_LOGS', '${'+stem+'_LOGS}'}
                or settings['SERVER_UP'] not in {'$'+stem+'_UP', '${'+stem+'_UP}'}
                or settings['SCONTEXT'] not in {'$'+stem+'_CONTEXT', '${'+stem+'_CONTEXT}'}
                or not re.fullmatch(r'[A-Za-z0-9_.-]+', settings['SLOGNAME'] or '')):
            continue
        from .startup_source_effects import qualify_controller_sources
        safe, source_proof = qualify_controller_sources(evidence.model, evidence.host, controller, evidence, local_frames)
        if not safe:
            continue
        names = [row.get('literal_filename') for row in source_proof
                 if row.get('kind') == 'assignment' and row.get('name') == 'SERVER_PID_FILE_NAME']
        bindings = {}
        if names and all(isinstance(name, str) for name in names) and len(set(names)) == 1:
            bindings['SERVER_PID_FILE_NAME'] = names[0]
        pid = controller.expand(settings['SERVER_PID_FILE'], local_frames, bindings)
        logs = controller.expand(settings['LOGDIR'], local_frames)
        if (not pid or not absolute(pid[0]) or PurePosixPath(pid[0]).parent != PurePosixPath(path[0]).parent
                or not logs or not absolute(logs[0])):
            continue
        return True, [probe, *macro_proof, command, *tail[:14], *path[1], *action[1], *pid[1], *logs[1], *source_proof]
    return False, []
