"""Interpret verified Linux captures on the workstation, never execute commands."""
from copy import deepcopy
from pathlib import PurePosixPath
import re
import shlex
import time

from .original_files import parse_system


_SCALARS = {
    'hostname': ('uname', ['-n'], 'system.hostname'),
    'hostname_short': ('hostname', ['-s'], 'system.short_hostname'),
    'kernel': ('uname', ['-r'], 'system.kernel'),
    'architecture': ('uname', ['-m'], 'system.architecture'),
    'fqdn': ('hostname', ['-f'], 'system.fqdn'),
}


def command_argv(entry):
    command = entry['source'].get('command')
    if isinstance(command, str):
        command = [command]
    if not isinstance(command, list) or not command:
        return []
    try:
        return shlex.split(command[0], posix=True) if len(command) == 1 else command[:]
    except ValueError:
        return []


def _text(raw):
    try:
        value = raw.decode('utf-8').strip()
    except UnicodeError:
        return ''
    if len(value.encode('utf-8')) > 8192 or re.search(r'[\x00-\x1f\x7f]', value):
        return ''
    return value


def _successful(entry):
    return entry.get('status') == 'completed' and entry.get('exit_code') == 0


def _related(entry):
    return {'payload': entry['path'], **deepcopy(entry['source'])}


def parse_system_sources(payloads, entries, *, timeout=120):
    """Return selected facts with all input identities, hashes and package paths."""
    from .shell_collection import _records

    deadline = time.monotonic() + timeout
    facts, events = [], []
    commands = [(name, entry, command_argv(entry)) for name, entry in sorted(entries.items())
                if entry['parser'] == 'command:stdout']

    def parse(name, entry, mode, *, raw=None, variables=None, auxiliary=None, related=()):
        try:
            rows = _records(parse_system(payloads[name] if raw is None else raw, entry, mode,
                                        timeout=deadline - time.monotonic(), variables=variables,
                                        auxiliary=auxiliary))
        except ValueError:
            # A bounded capture can expand into a larger aggregate JSON record
            # (for example thousands of mounts). Preserve the raw input and
            # continue with other captures and SAS groups instead of rejecting
            # the already verified package. Never expose parser text here.
            events.append({'probe': 'system_' + mode + '_parser', 'status': 'partial',
                           'detail': 'system_parser_failed_or_limited', 'source': name,
                           'host': entry.get('host'),
                           'collected_utc': entry['source']['collected_utc']})
            return []
        parsed = []
        for output_line, row in rows:
            parser_source = row.get('source', {})
            row['source'] = {**deepcopy(entry['source']),
                             'locator': parser_source.get('locator') or 'workstation system parser:' + mode}
            if parser_source.get('line'):
                row['source']['line'] = parser_source['line']
            if related:
                row['source']['related_sources'] = [_related(other) for other in related]
            row['validation'] = {'shell_payload': name,
                                 'shell_payload_line': parser_source.get('line', 1),
                                 'parser_location': 'analysis_machine', 'parser_output_line': output_line}
            parsed.append(row)
        return parsed

    def scalar(name, entry, key, *, successful=True):
        value = _text(payloads[name]) if successful else ''
        rows = parse(name, entry, 'scalar', variables={
            'S94_KEY': key, 'S94_VALUE': value, 'S94_CLASS': 'live_system',
            'S94_LOCATOR': 'whole captured output; interpreted on analysis machine',
            'S94_STATUS': 'confirmed' if value else 'not_found',
        })
        # Preserve the exact coordinate of a one-line identity capture. Do not
        # claim line 1 for outputs whose surrounding blank lines were stripped.
        if value and len(payloads[name].splitlines()) == 1:
            for row in rows:
                row['source']['line'] = 1
        return rows

    link_sources = [(name, entry) for name, entry, argv in commands
                    if entry.get('probe') == 'network_links' and _successful(entry)
                    and len(argv) == 4 and PurePosixPath(argv[0]).name == 'ip'
                    and argv[1:] == ['-o', 'link', 'show']]
    link_bytes = payloads[link_sources[0][0]] if link_sources else b''
    process_links, process_sources = [], []
    for name, entry, argv in commands:
        if (entry.get('probe') == 'process_executable' and _successful(entry) and len(argv) == 2
                and PurePosixPath(argv[0]).name == 'readlink'):
            match = re.fullmatch(r'/proc/([0-9]+)/exe', argv[1])
            executable = _text(payloads[name])
            if match and executable.startswith('/'):
                process_links.append(match[1] + '\t' + executable + '\n')
                process_sources.append(entry)
    for name, entry in sorted(entries.items()):
        if not entry['parser'].startswith('system:'):
            continue
        mode = entry['parser'].split(':', 1)[1]
        if mode in {'manufacturer', 'model'}:
            facts.extend(scalar(name, entry, 'system.' + mode))
        else:
            facts.extend(parse(name, entry, mode,
                               auxiliary={'S94_LINKS_FILE': link_bytes} if mode == 'interfaces' else None,
                               related=[e for _, e in link_sources] if mode == 'interfaces' else ()))

    accounts, groups, memberships = [], [], {}
    for name, entry, argv in commands:
        if not argv:
            continue
        probe, program, args = entry.get('probe'), PurePosixPath(argv[0]).name, argv[1:]
        if probe in _SCALARS:
            expected, expected_args, key = _SCALARS[probe]
            if program == expected and args == expected_args:
                facts.extend(scalar(name, entry, key, successful=_successful(entry)))
            continue
        if probe in {'os_account_uid', 'os_account_primary_group', 'os_account_all_groups'}:
            flag = {'os_account_uid': '-u', 'os_account_primary_group': '-g', 'os_account_all_groups': '-G'}[probe]
            if (program == 'id' and len(args) == 2 and args[0] == flag
                    and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.@-]*\$?', args[1])):
                account = memberships.setdefault(args[1], {})
                # Retain the first capture for each step; repeated discovery probes do not replace it.
                account.setdefault(flag, (name, entry))
            continue
        if not _successful(entry):
            continue
        mode = None
        if probe == 'cpu_platform' and program == 'lscpu' and not args:
            mode = 'lscpu'
        elif probe in {'filesystems', 'filesystems_posix'} and program == 'df' and args in [['-P', '-T', '-k'], ['-P', '-k']]:
            mode = 'df'
        elif probe == 'addresses' and program == 'ip' and args == ['-o', 'address', 'show']:
            facts.extend(parse(name, entry, 'ip', auxiliary={'S94_LINKS_FILE': link_bytes},
                               related=[e for _, e in link_sources]))
            continue
        elif probe == 'processes' and program == 'ps' and args == ['-eo', 'pid=,ppid=,user=,comm=']:
            facts.extend(parse(name, entry, 'processes',
                               auxiliary={'S94_PROCESS_LINKS': ''.join(process_links).encode('utf-8')},
                               related=process_sources))
            continue
        elif probe == 'os_account' and program == 'getent' and len(args) == 2 and args[0] == 'passwd':
            accounts.append((name, entry)); continue
        elif probe == 'os_group' and program == 'getent' and len(args) == 2 and args[0] == 'group':
            groups.append((name, entry)); continue
        elif probe == 'service' and program == 'systemctl' and len(args) >= 2 and args[0] == 'show' and re.fullmatch(r'[A-Za-z0-9_.@:-]+\.service', args[1]):
            mode = 'service'
        elif probe in {'depot_size', 'depot_size_kib', 'depot_size_human'} and program == 'du' and len(args) == 2 and args[0] in {'-sk', '-sh'}:
            mode = 'depot' if args[0] == '-sk' else 'depot_human'
        elif probe in {'lsid', 'bhosts', 'bqueues'} and program == probe and args == ([] if probe == 'lsid' else ['-w']):
            mode = probe
        elif program == 'jadmin' and (probe, args) in [('pm_version', ['-V']), ('pm_status', ['showstatus'])]:
            mode = probe
        if mode:
            facts.extend(parse(name, entry, mode))

    # One snapshot per selected account/group inventory avoids treating separate
    # getent calls as contradictory scalar observations of the entire inventory.
    for captures, mode in [(accounts, 'passwd'), (groups, 'group')]:
        if captures:
            name, entry = captures[0]
            raw = b'\n'.join(payloads[path].rstrip(b'\r\n') for path, _ in captures) + b'\n'
            facts.extend(parse(name, entry, mode, raw=raw, related=[e for _, e in captures[1:]]))
    for account, captures in memberships.items():
        ordered = [captures[flag] for flag in ('-u', '-g', '-G') if flag in captures]
        name, entry = ordered[0]
        values = {}
        for flag, (path, captured) in captures.items():
            # id -G may wrap its list; whitespace is normalized as input data.
            raw_value = payloads[path].decode('utf-8', errors='replace').strip()
            valid = bool(re.fullmatch(r'[0-9]+(?:\s+[0-9]+)*', raw_value))
            values[flag] = ' '.join(raw_value.split()) if _successful(captured) and valid else ''
        complete = all(values.get(flag) for flag in ('-u', '-g', '-G'))
        raw = ('account\t' + account + '\nuid\t' + values.get('-u', '') +
               '\nprimary_gid\t' + values.get('-g', '') + '\ngroup_ids\t' + values.get('-G', '') +
               '\ncomplete\t' + ('yes' if complete else 'no') + '\n').encode()
        facts.extend(parse(name, entry, 'account_groups', raw=raw, related=[e for _, e in ordered[1:]]))
    return facts, events
