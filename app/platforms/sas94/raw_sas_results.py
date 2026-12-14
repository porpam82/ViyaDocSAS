"""Interpret verified SAS query outputs on the analysis machine.

Only the bundled AWK parser runs. CSV/SAS log bytes are private inputs, never
programs, command arguments or diagnostic messages. Groups retain the original
host output paths, per-file hashes and invocation provenance after parsing.
"""
import hashlib
import json
from copy import deepcopy
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import subprocess
import tempfile
import time


RESULT_NAMES = {
    'runtime': frozenset({'runtime-context.csv', 'runtime-options.csv',
                          'runtime-libraries.csv', 'runtime-status.csv',
                          'product-status.log', 'setinit.log'}),
    'metadata': frozenset({'metadata-context.csv', 'metadata-objects.csv',
                           'metadata-attributes.csv', 'metadata-associations.csv',
                           'metadata-status.csv'}),
}
PARSER_MODES = frozenset('sas:' + phase for phase in RESULT_NAMES)
PARSER_ROOT = Path(__file__).resolve().parents[3] / 'collectors' / 'sas94'
PARSER_TIMEOUT = 120
PACKAGE_PARSE_TIMEOUT = 600
MAX_GROUPS = 128
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_OUTPUT_BYTES = 128 * 1024 * 1024
MAX_TOTAL_OUTPUT_BYTES = 256 * 1024 * 1024
# A component carries its relationships and their source coordinates. Match
# the collection reader's record capacity after provenance has been expanded.
MAX_RECORD_BYTES = 1024 * 1024
MAX_FACTS = 500000
GROUP_NAME = re.compile(r'gerados/sas-(runtime|metadata)/resultado-[0-9]{4}/([^/]+)\Z')
# Shift only fixed wrapper arguments. Discovered bytes and paths are never
# interpolated into shell code; exec ensures timeout kills the parser process.
PARSER_COMMAND = ('ulimit -c 0 && ulimit -f "$1" && shift && '
                  'parser=$1; mode=$2; primitives=$3; grammar=$4; shift 4; '
                  'exec "$parser" -v "mode=$mode" -v salvage=1 '
                  '-f "$primitives" -f "$grammar" "$@"')


def _event(phase, status, detail, group, entry, *, validation=False):
    source = entry.get('source', {})
    return {'probe': 'sas_' + phase + ('_validation' if validation else '_parser'),
            'status': status, 'detail': detail, 'source': group,
            'host': entry.get('host'), 'collected_utc': source.get('collected_utc')}


def _original_path(value):
    return (isinstance(value, str) and value.startswith('/') and len(value) <= 4096
            and not re.search(r'[\x00-\x1f\x7f\\]', value)
            and all(part not in {'', '.', '..'} for part in value.split('/')[1:]))


def _analysis_parser(mode, private):
    """Extend only the bundled product-name predicate. Never rewrite log bytes."""
    parser = PARSER_ROOT / 'parse_sas94_results.awk'
    if mode != 'runtime':
        return parser
    grammar = parser.read_text()
    predicate = r'name !~ /^[A-Za-z0-9][A-Za-z0-9 .,\/&()_+:-]*$/'
    if grammar.count(predicate) != 1:
        return parser
    local = Path(private) / 'runtime.awk'
    local.write_text(grammar.replace(predicate, '(' + predicate + ' && name != "SAS/SHARE*NET")'))
    return local


def _run(awk, mode, files, environment, private, remaining):
    if remaining <= 0:
        return None, b'', 'package_parse_time_limit'
    try:
        with tempfile.TemporaryFile(dir=private) as output:
            result = subprocess.run(
                ['/bin/sh', '-c', PARSER_COMMAND, 'sas94-query-parser',
                 str(MAX_OUTPUT_BYTES // 512 + 1), awk, mode,
                 str(PARSER_ROOT / 'sas94_json.awk'),
                 str(_analysis_parser(mode, private)), *files],
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL,
                env=environment, cwd=private, timeout=min(remaining, PARSER_TIMEOUT),
                check=False,
            )
            output.seek(0)
            raw = output.read(MAX_OUTPUT_BYTES + 1)
            if len(raw) > MAX_OUTPUT_BYTES or result.returncode == -25:
                return result.returncode, b'', 'parser_output_byte_limit'
            return result.returncode, raw, None
    except subprocess.TimeoutExpired:
        return None, b'', 'parser_timeout'
    except OSError:
        return None, b'', 'parser_unavailable'


def _remap(value, mapping):
    if isinstance(value, list):
        return [_remap(item, mapping) for item in value]
    if isinstance(value, dict):
        result = {key: _remap(item, mapping) for key, item in value.items()}
        if isinstance(value.get('file'), str) and value['file'] in mapping:
            entry = mapping[value['file']]
            result.update(file=entry['source']['output_file'],
                          sha256=entry.get('sha256'),
                          collected_utc=entry['source']['collected_utc'])
        return result
    if isinstance(value, str) and value in mapping:
        return mapping[value]['source']['output_file']
    return value


def _group_problem(payloads, entries, phase):
    identity = None
    for name, entry in entries.items():
        source = entry.get('source', {})
        raw = payloads.get(name)
        path = source.get('output_file')
        command = source.get('command')
        if (entry.get('parser') != 'sas:' + phase or not isinstance(raw, bytes)
                or len(raw) > MAX_FILE_BYTES or not _original_path(path)
                or PurePosixPath(path).name != PurePosixPath(name).name
                or not command or not isinstance(command, (str, list))
                or not isinstance(source.get('collected_utc'), str)
                or entry.get('status') not in {'completed', 'partial', 'failed', 'not_available'}
                or type(entry.get('exit_code')) is not int
                or not 0 <= entry['exit_code'] <= 255
                or (entry['status'] == 'completed') != (entry['exit_code'] == 0)):
            return 'invalid_query_group_metadata'
        if entry.get('sha256') is not None and entry['sha256'] != hashlib.sha256(raw).hexdigest():
            return 'query_source_hash_mismatch'
        current = (str(PurePosixPath(path).parent), command, entry.get('host'),
                   source.get('collected_utc'), entry.get('status'), entry.get('exit_code'))
        if identity is not None and identity != current:
            return 'mixed_query_execution_group'
        identity = current
    return None


def _local_fqdn(payloads, entries, host):
    """Use only validated, successful hostname captures from this collection host."""
    values = {}
    for name, entry in entries.items():
        if (entry.get('parser') != 'command:stdout' or entry.get('host') != host
                or entry.get('probe') not in {'fqdn', 'discovery_fqdn'}
                or entry.get('status') != 'completed' or entry.get('exit_code') != 0):
            continue
        command = entry['source'].get('command')
        if isinstance(command, str):
            command = [command]
        try:
            argv = shlex.split(command[0]) if len(command) == 1 else command
            raw = payloads[name]
            value = raw.decode('utf-8').strip()
        except (TypeError, ValueError, IndexError, KeyError, UnicodeError):
            continue
        if (len(argv) != 2 or PurePosixPath(argv[0]).name != 'hostname' or argv[1] != '-f'
                or not re.fullmatch(r'[A-Za-z0-9_.-]{1,253}', value)):
            continue
        if entry.get('sha256') is not None and entry['sha256'] != hashlib.sha256(raw).hexdigest():
            continue
        values.setdefault(value, []).append({'payload': name, **deepcopy(entry['source'])})
    if len(values) == 1:
        return next(iter(values.items()))
    return '', []


def _batch_has_errors(payloads, entries, phase, query_entry):
    """Use only the verified log belonging to the same invocation as this query."""
    name = 'gerados/sas-' + phase + '/batch.log'
    log = entries.get(name, {})
    source = log.get('source', {})
    query_source = query_entry['source']
    raw = payloads.get(name, b'')
    if (not isinstance(raw, bytes) or len(raw) > MAX_FILE_BYTES
            or log.get('host') != query_entry.get('host')
            or any(source.get(key) != query_source.get(key)
                   for key in ('command', 'cwd', 'collected_utc'))
            or not source.get('cwd')
            or source.get('output_file') != source['cwd'].rstrip('/') + '/batch.log'
            or (log.get('sha256') is not None
                and log['sha256'] != hashlib.sha256(raw).hexdigest())):
        return False
    return bool(re.search(rb'(?m)^[ \t]*ERROR(?:[ \t]+\d+-\d+)?:', raw))


def parse_sas_results(payloads, entries, *, timeout=PACKAGE_PARSE_TIMEOUT,
                      identity_entries=None, diagnostic_entries=None):
    """Return ``(facts, events)`` for verified index entries keyed by member path.

    Missing, malformed or failed query results remain partial. Recoverable
    parser facts are salvaged while input bytes stay in the original package.
    The caller still validates returned facts against its verified envelope.
    """
    facts, events, groups = [], [], {}
    deadline = time.monotonic() + max(0, min(timeout, PACKAGE_PARSE_TIMEOUT))
    for name, entry in entries.items():
        if entry.get('parser') not in PARSER_MODES:
            continue
        match = GROUP_NAME.fullmatch(name)
        if not match or match[2] not in RESULT_NAMES[match[1]]:
            events.append(_event('query', 'partial', 'invalid_query_member_name',
                                 'original_sas_query_results', entry))
            continue
        group = str(PurePosixPath(name).parent)
        groups.setdefault((group, match[1]), {})[name] = entry
    awk = shutil.which('awk', path='/usr/bin:/bin')
    available = awk and all((PARSER_ROOT / name).is_file()
                            for name in ('sas94_json.awk', 'parse_sas94_results.awk'))
    total_bytes = 0
    for number, ((group, phase), group_entries) in enumerate(sorted(groups.items())):
        first = next(iter(group_entries.values()))
        if number >= MAX_GROUPS:
            events.append(_event(phase, 'partial', 'query_group_limit', group, first))
            break
        if time.monotonic() >= deadline:
            events.append(_event(phase, 'partial', 'package_parse_time_limit', group, first))
            break
        problem = _group_problem(payloads, group_entries, phase)
        if problem or not available:
            events.append(_event(phase, 'partial' if problem else 'not_available',
                                 problem or 'trusted_query_parser_unavailable', group, first))
            continue
        source = first['source']
        environment = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
                       'S94_HOST': first.get('host') or '',
                       'S94_LOCAL_HOST': first.get('host') or '',
                       'S94_COLLECTED_AT': source['collected_utc']}
        fqdn, identity_sources = _local_fqdn(payloads, identity_entries or {}, first.get('host'))
        if fqdn:
            environment['S94_LOCAL_FQDN'] = fqdn
        try:
            with tempfile.TemporaryDirectory(prefix='sas94-query-') as private:
                mapping, files = {}, []
                for name, entry in sorted(group_entries.items()):
                    path = Path(private) / PurePosixPath(name).name
                    path.write_bytes(payloads[name])
                    path.chmod(0o600)
                    files.append(str(path)); mapping[str(path)] = entry
                batch_error = _batch_has_errors(payloads, diagnostic_entries or entries, phase, first)
                environment['S94_BATCH_ERROR'] = 'yes' if batch_error else 'no'
                code, _, error = _run(awk, phase + '_check', files, environment,
                                      private, deadline - time.monotonic())
                process_ok = first['status'] == 'completed' and first['exit_code'] == 0
                valid = code == 0 and not error and process_ok and not batch_error
                detail = ('expected_query_results_present' if valid else
                          error or 'query_errors_missing_status_or_unrecognized_logs')
                if code == 0 and not process_ok:
                    detail = 'batch_failed_with_some_query_results'
                if batch_error:
                    detail = 'sas_batch_log_contains_errors'
                events.append(_event(phase, 'completed' if valid else 'partial', detail,
                                     group, first, validation=True))
                modes = [phase] if phase == 'runtime' else [phase, 'endpoints', 'components']
                for mode in modes:
                    code, raw, error = _run(awk, mode, files, environment, private,
                                           deadline - time.monotonic())
                    if error or code != 0:
                        events.append(_event(phase, 'partial', error or 'query_parser_failed', group, first))
                        continue
                    parsed, rejected = [], False
                    for line_number, line in enumerate(raw.splitlines(), 1):
                        try:
                            if not line.strip():
                                continue
                            if len(line) > MAX_RECORD_BYTES:
                                raise ValueError('record limit')
                            row = json.loads(line)
                            primary = row.get('source', {}).get('file') if isinstance(row, dict) else None
                            if primary not in mapping:
                                raise ValueError('unmapped source')
                            entry = mapping[primary]
                            row = _remap(row, mapping)
                            command = entry['source']['command']
                            row['source']['command'] = command if isinstance(command, list) else [command]
                            if mode == 'components' and identity_sources:
                                row['source']['related_sources'] = deepcopy(identity_sources)
                            row['validation'] = {**row.get('validation', {}),
                                                 'shell_payload': entry['path'],
                                                 'shell_payload_line': row['source'].get('line', 1),
                                                 'parser_output_line': line_number,
                                                 'parser_location': 'analysis_machine',
                                                 'query_validation': 'completed' if valid else 'partial'}
                            encoded = json.dumps(row, ensure_ascii=False).encode()
                            if private.encode() in encoded or len(encoded) > MAX_RECORD_BYTES:
                                raise ValueError('unmapped or excessive source')
                            parsed.append((row, len(encoded)))
                        except (ValueError, TypeError, AttributeError, UnicodeError):
                            # One large relationship graph must not discard
                            # independent, complete components from this query.
                            rejected = True
                    if rejected:
                        events.append(_event(phase, 'partial', 'invalid_or_unmapped_parser_output', group, first))
                    for row, size in parsed:
                        if len(facts) >= MAX_FACTS or total_bytes + size > MAX_TOTAL_OUTPUT_BYTES:
                            events.append(_event(phase, 'partial', 'query_fact_output_limit', group, first))
                            return facts, events
                        facts.append(row); total_bytes += size
        except OSError:
            events.append(_event(phase, 'partial', 'private_query_workspace_unavailable', group, first))
    return facts, events
