#!/usr/bin/env python3
"""Read-only SAS 9.4 Linux evidence collection; Python 3.6+, standard library.

Copy this program and the two supplied .sas programs to the server. The
interactive workflow can launch a private local SAS batch session, using
credentials entered without echo. It never runs discovered installation
scripts, autoexec files, service controls or arbitrary shell commands.
"""
from __future__ import print_function

import argparse
import collections
import csv
import datetime
import errno
import getpass
import hashlib
import io
import json
import os
import platform
import re
import selectors
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import uuid
import warnings
import xml.etree.ElementTree as ET
import zipfile


VERSION = '3.0.0'
SCHEMA = 'sas94-collection-v1'
ROLES = ('metadata', 'compute', 'middle-tier', 'grid-controller', 'grid-node', 'visual-analytics', 'custom')
ROLE_MENU = collections.OrderedDict([
    ('1', ('Metadata Server', ('metadata',))),
    ('2', ('Compute Server', ('compute',))),
    ('3', ('Middle Tier Server', ('middle-tier',))),
    ('4', ('Single Server / All-in-One', ('metadata', 'compute', 'middle-tier'))),
    ('5', ('Grid Controller / Grid Master', ('grid-controller',))),
    ('6', ('Grid Node', ('grid-node',))),
    ('7', ('Metadata + Compute', ('metadata', 'compute'))),
    ('8', ('Compute + Middle Tier', ('compute', 'middle-tier'))),
    ('9', ('Other / Custom', ('custom',))),
    ('10', ('Visual Analytics / LASR', ('visual-analytics',))),
])
SECRET_KEY = re.compile(r'password|passwd|(?:^|[._-])pwd(?:$|[._-])|secret|token|credential|private.?key|installation.?key|authorization.?code|access.?key|connection.?string', re.I)
SECRET_VALUE = re.compile(r'\[REDACTED\]|(?:password|passwd|pwd|metapass|secret|token|credential|private.?key|access.?key)\s*[:=]|[a-z][a-z0-9+.-]*://[^/\s]*@|(?<![A-Za-z0-9_$])(?:jdbc|odbc):|[a-z][a-z0-9+.-]*://\S*[?#]|-----BEGIN .*PRIVATE KEY-----|\{sas00\d\}', re.I)
PLAIN_OPTIONS = set('config autoexec logconfigloc sasroot work utilloc memsize sortsize sumsize cpucount threads encoding locale metaserver metaport metarepository sslcalistloc sslcertloc sslprotocols'.split())
PLAN_PROPERTIES = set('CustomerName OrderNumber TSSiteNumber SiteID SasVersion MaintLevel ShipEvent Purpose DerivedPurpose Platform PlatformName PhysicalMachineName PhysicalMachineOS PhysicalMachineOSVersion CPUCount RAM DiskSpace HostName OperatingSystem OSVersion MachineName CPU Memory MachineType Name'.split())
GRID_SETTINGS = set('LSF_CLUSTER_NAME LSF_SERVER_HOSTS LSF_LIM_PORT LSF_RES_PORT LSB_MBD_PORT LSB_SBD_PORT LSF_CONFDIR LSF_SERVERDIR LSF_BINDIR LSB_SHAREDIR LSF_ENVDIR LSF_TOP'.split())
AUTH_SETTINGS = set('default_realm dns_lookup_kdc dns_lookup_realm kdc admin_server domains services id_provider auth_provider access_provider ldap_uri krb5_realm krb5_server ldap_search_base'.split())
SAFE_PATH = '/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin'


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def safe_value(value):
    """Conservative output filter, in addition to field-specific allowlists."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return [safe_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): safe_value(item) for key, item in value.items() if not SECRET_KEY.search(str(key))}
    value = str(value)
    if len(value) > 4096 or '\x00' in value or SECRET_VALUE.search(value):
        return None
    return value


def valid_label(value):
    if not value or len(value) > 160 or re.search(r'[\x00-\x1f]', value) or safe_value(value) is None:
        raise ValueError('Client/environment must be nonempty text without secrets or control characters.')
    return value


def checked_path(value, directory=None, allow_missing=False):
    """Reject relative paths and symbolic links, including all existing parents."""
    if not value or not os.path.isabs(value) or value.startswith('//') or '\x00' in value:
        raise ValueError('An absolute local path is required.')
    path = os.path.abspath(value)
    current = path
    target = None
    while True:
        try:
            info = os.lstat(current)
            if stat.S_ISLNK(info.st_mode):
                raise ValueError('Symbolic links are not followed; supply the canonical local path.')
            if current == path:
                target = info
        except FileNotFoundError:
            if not allow_missing:
                raise
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    if target is not None:
        if directory is True and not stat.S_ISDIR(target.st_mode):
            raise ValueError('A directory is required.')
        if directory is False and not stat.S_ISREG(target.st_mode):
            raise ValueError('A regular file is required.')
        access = os.R_OK | (os.X_OK if stat.S_ISDIR(target.st_mode) else 0)
        if not os.access(path, access):
            raise PermissionError('The path is not readable.')
    return path


def within(path, parent):
    return path == parent or path.startswith(parent.rstrip(os.sep) + os.sep)


def parse_roles(value):
    selected = []
    aliases = {'grid-master': 'grid-controller', 'mid': 'middle-tier', 'vaar': 'visual-analytics', 'va': 'visual-analytics'}
    for token in re.split(r'[,\s]+', value.strip().lower()):
        if not token:
            continue
        if token == '0':
            raise SystemExit(0)
        if token in ROLE_MENU:
            selected.extend(ROLE_MENU[token][1])
        elif token in ('all-in-one', 'single'):
            selected.extend(ROLE_MENU['4'][1])
        else:
            token = aliases.get(token, token)
            if token not in ROLES:
                raise ValueError('Unknown role: ' + token)
            selected.append(token)
    if not selected:
        raise ValueError('Select at least one server role.')
    return sorted(set(selected), key=ROLES.index)


def choose_roles(reader=input, writer=print):
    writer('SAS 9.4 Installation Report - Data Collector')
    writer('Select one or more roles, separated by commas (for example 1,2,3).')
    for number, (label, roles) in ROLE_MENU.items():
        writer(number + '. ' + label)
    writer('0. Exit')
    while True:
        try:
            return parse_roles(reader('Selection: '))
        except ValueError as exc:
            writer(str(exc))


def discover_paths():
    """Suggestions are existing readable paths, never installation assertions."""
    candidates = {
        'sas_home': [os.environ.get('SAS_HOME'), os.environ.get('SASHOME'), '/opt/sas/sasbin', '/opt/sas/SASHome', '/opt/SASHome', '/app/sas/SASHome'],
        'config_root': [os.environ.get('SAS_CONFIG'), '/opt/sas/sascfg/Lev1', '/opt/sas/config/Lev1', '/app/sas/config/Lev1'],
        'depot': [os.environ.get('SAS_DEPOT'), '/opt/sas/depot', '/app/sas/depot'],
        'plan': [os.environ.get('SAS_PLAN'), '/opt/sas/resources/planfile/plan.xml'],
        'logs': [], 'certificates': [], 'grid_config': [os.environ.get('LSF_ENVDIR')], 'sas_results': [],
    }
    found = {}
    for name, paths in candidates.items():
        found[name] = []
        for path in paths:
            if not path:
                continue
            try:
                path = checked_path(path, directory=(name != 'plan'))
                if path not in found[name]:
                    found[name].append(path)
            except (OSError, ValueError):
                pass
    for home in found['sas_home']:
        parent = os.path.dirname(home)
        for relative in ('sascfg', 'config'):
            container = os.path.join(parent, relative)
            try:
                checked_path(container, directory=True)
                for name in sorted(os.listdir(container))[:100]:
                    if re.fullmatch(r'Lev\d+', name):
                        path = checked_path(os.path.join(container, name), directory=True)
                        if path not in found['config_root']:
                            found['config_root'].append(path)
            except (OSError, ValueError):
                pass
    for depot in found['depot']:
        try:
            plan = checked_path(os.path.join(depot, 'plan.xml'), directory=False)
            if plan not in found['plan']:
                found['plan'].append(plan)
        except (OSError, ValueError):
            pass
    return found


def prompt_path(label, suggestions, directory=True, reader=input, writer=print):
    suggestion = suggestions[0] if suggestions else ''
    while True:
        value = reader('{} [{}] ("-" to skip): '.format(label, suggestion)).strip()
        if value == '-':
            return None
        value = value or suggestion
        if not value:
            return None
        try:
            return checked_path(os.path.expanduser(value), directory=directory)
        except (OSError, ValueError) as exc:
            writer('Path unavailable: ' + type(exc).__name__ + '. Enter another path or "-".')


def bounded_command(argv, timeout=6.0, max_bytes=1048576, input_bytes=None):
    """Fixed callers supply argv; no shell, bounded stdout/stderr and duration."""
    started = utc_now()
    executable = argv[0] if os.path.isabs(argv[0]) else shutil.which(argv[0], path=SAFE_PATH)
    record = {'command': list(argv), 'collected_utc': started, 'status': 'command_unavailable'}
    if not executable:
        return record, b''
    env = {key: value for key, value in os.environ.items()
           if key in ('HOME', 'USER', 'LOGNAME', 'LD_LIBRARY_PATH', 'KRB5CCNAME') or key.startswith(('LSF_', 'LSB_'))}
    env.update({'PATH': SAFE_PATH, 'LC_ALL': 'C', 'LANG': 'C', 'SYSTEMD_PAGER': 'cat', 'SYSTEMD_COLORS': '0'})
    process = None
    selector = selectors.DefaultSelector()
    output = bytearray()
    total = 0
    deadline = time.monotonic() + timeout
    try:
        process = subprocess.Popen([executable] + list(argv[1:]), stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
        input_position = 0
        if input_bytes is not None:
            # Write nonblocking so even a child that never reads stdin remains
            # subject to the same timeout as stdout/stderr collection.
            if len(input_bytes) > 65536:
                raise ValueError('Command stdin limit exceeded.')
            os.set_blocking(process.stdin.fileno(), False)
            selector.register(process.stdin, selectors.EVENT_WRITE, 'stdin')
        selector.register(process.stdout, selectors.EVENT_READ, 'stdout')
        selector.register(process.stderr, selectors.EVENT_READ, 'stderr')
        record['status'] = 'collected'
        stderr_bytes = 0
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                record['status'] = 'timeout'
                break
            for key, mask in selector.select(min(remaining, 0.2)):
                if key.data == 'stdin':
                    try:
                        written = os.write(key.fileobj.fileno(), input_bytes[input_position:input_position + 4096])
                        input_position += written
                    except BrokenPipeError:
                        input_position = len(input_bytes)
                    if input_position >= len(input_bytes):
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                    continue
                chunk = os.read(key.fileobj.fileno(), min(65536, max_bytes - total + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                total += len(chunk)
                if total > max_bytes:
                    record['status'] = 'output_limit'
                    break
                if key.data == 'stdout':
                    output.extend(chunk)
                else:
                    stderr_bytes += len(chunk)
            if record['status'] != 'collected':
                break
        if record['status'] != 'collected':
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=1)
        record.update({'return_code': process.returncode, 'stdout_bytes': len(output), 'stderr_bytes': stderr_bytes,
                       'stdout_sha256': digest(bytes(output))})
        if record['status'] == 'collected' and process.returncode != 0:
            record['status'] = 'command_failed'
        return record, bytes(output)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        record.update({'status': 'access_denied' if isinstance(exc, PermissionError) else 'failed', 'error_type': type(exc).__name__})
        return record, b''
    finally:
        selector.close()
        if process is not None:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=1)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            for pipe in (process.stdout, process.stderr, process.stdin):
                if pipe is not None:
                    pipe.close()


def strip_source_comments(text, sas=False):
    result, quote, block, statement, start = [], None, False, False, True
    i = 0
    while i < len(text):
        ch = text[i]
        pair = text[i:i + 2]
        if block:
            if pair == '*/':
                result.append('  '); i += 2; block = False; continue
            result.append(ch if ch in '\r\n' else ' ')
        elif statement:
            result.append(ch if ch in '\r\n' else ' ')
            if ch == ';':
                statement = False; start = True
        elif quote:
            result.append(ch)
            if ch == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    result.append(quote); i += 1
                else:
                    quote = None
        elif pair == '/*':
            result.append('  '); i += 2; block = True; continue
        elif sas and (pair == '%*' or (start and ch == '*')):
            statement = True; result.append(' ')
        else:
            result.append(ch)
            if ch in ('"', "'"):
                quote = ch
            if ch == ';':
                start = True
            elif not ch.isspace():
                start = False
        i += 1
    return ''.join(result)


def decode_property(value):
    def replace(match):
        token = match.group(1)
        if token.startswith('u') and len(token) == 5:
            return chr(int(token[1:], 16))
        return {'n': '\n', 'r': '\r', 't': '\t', 'f': '\f'}.get(token, token)
    return re.sub(r'\\(u[0-9a-fA-F]{4}|.)', replace, value)


def property_lines(text):
    pending, first = '', 0
    for number, raw in enumerate(text.splitlines(), 1):
        if not pending:
            first = number
        pending += raw.lstrip() if pending else raw
        slash_count = len(pending) - len(pending.rstrip('\\'))
        if slash_count % 2:
            pending = pending[:-1]
            continue
        value = pending.strip(); pending = ''
        if not value or value.startswith(('#', '!', ';')):
            continue
        match = re.match(r'([^\s=:]+)\s*(?:[=:]|\s)\s*(.*)$', value)
        if match:
            yield first, decode_property(match.group(1)), decode_property(match.group(2))


def allowed_setting(key):
    if SECRET_KEY.search(key):
        return False
    if key.lower() in PLAIN_OPTIONS or key in GRID_SETTINGS or key in AUTH_SETTINGS:
        return True
    if key in ('SAS_HOME', 'SAS_INSTALLATION_DATA', 'CUSTOMIZED_PLAN_PATH', 'MACHINE_SELECTION', 'CONFIGURATION_DIRECTORY', 'CONFIGURATION_LEVEL'):
        return True
    return bool(re.search(r'(?:^|[._-])(dir|directory|path|location|file|filename|port|hostname|protocol|retention|schedule)(?:$|[._-])|(?:service|group|server|component)\.name$|(?:^|\.)host\.name$|^os\.localhost\.|(?:authentication|dataserver)\.type$|\.service\.dependencies$|^(?:SSLProtocol|SSLCertificateFile|SSLCACertificateFile|ServerName|Listen)$', key, re.I))


def safe_arguments(text):
    try:
        words = shlex.split(text, comments=True)
    except ValueError:
        return {'executable': None, 'options': [], 'omitted_arguments': True}
    options = []
    executable = safe_value(words[0]) if words and not words[0].startswith('-') else None
    i = 1 if executable else 0
    omitted = False
    while i < len(words):
        token = words[i]; i += 1
        match = re.fullmatch(r'--?([A-Za-z][\w]*)(?:=(.*))?', token)
        if match and match.group(1).lower() in PLAIN_OPTIONS:
            value = match.group(2)
            if value is None and i < len(words) and not words[i].startswith('-'):
                value = words[i]; i += 1
            safe = safe_value(value)
            if safe is not None:
                options.append({'name': match.group(1).lower(), 'value': safe}); continue
        if re.fullmatch(r'-X(?:ms|mx|ss)\d+[kKmMgG]?', token):
            options.append({'name': 'jvm_memory', 'value': token}); continue
        omitted = True
    return {'executable': executable, 'options': options, 'omitted_arguments': omitted}


class HiddenInputUnavailable(ValueError):
    pass


def hidden_password(reader=None):
    """Never allow getpass to fall back to echoed input."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            return (reader or getpass.getpass)('Metadata password (hidden): ')
    except getpass.GetPassWarning:
        raise HiddenInputUnavailable('A terminal with hidden password input is required.')


def sas_quote(value):
    """Single-quoted SAS literals also prevent &/% macro interpolation."""
    if not isinstance(value, str) or len(value) > 4096 or re.search(r'[\x00-\x1f\x7f]', value):
        raise ValueError('Invalid SAS literal.')
    return "'" + value.replace("'", "''") + "'"


def prompt_output(value, reader=input, writer=print):
    while True:
        selected = value or reader('Output directory [{}]: '.format(os.getcwd())).strip() or os.getcwd()
        try:
            path = checked_path(os.path.expanduser(selected), directory=True, allow_missing=True)
            ancestor = path
            while not os.path.exists(ancestor):
                ancestor = os.path.dirname(ancestor)
            if not os.access(ancestor, os.W_OK | os.X_OK):
                raise PermissionError('Output parent is not writable.')
            return path
        except (OSError, ValueError):
            if value:
                raise
            writer('Output directory unavailable. Enter a writable absolute path.')


def sas_suggestions(args):
    """Bounded discovery of installed SAS executables/configs, never execution."""
    executables, configs = [], []
    candidates = [shutil.which('sas')]
    for home in args.sas_home:
        candidates.extend(os.path.join(home, relative) for relative in ('SASFoundation/9.4/sas', 'sas'))
        for relative in ('SASFoundation/9.4/sasv9.cfg', 'SASFoundation/9.4/nls/en/sasv9.cfg'):
            path = os.path.join(home, relative)
            if os.path.isfile(path):
                configs.append(path)
    for candidate in candidates:
        if not candidate:
            continue
        try:
            path = checked_path(os.path.realpath(candidate), directory=False)
            if os.access(path, os.X_OK) and path not in executables:
                executables.append(path)
        except (OSError, ValueError):
            pass
    queue = collections.deque((path, 0) for path in args.config_root)
    count = 0
    while queue and count < 1500:
        path, depth = queue.popleft()
        try:
            checked_path(path, directory=True)
            with os.scandir(path) as iterator:
                for entry in iterator:
                    count += 1
                    if count >= 1500:
                        break
                    if entry.is_symlink():
                        continue
                    if entry.is_file(follow_symlinks=False) and entry.name in ('sasv9.cfg', 'sasv9_usermods.cfg'):
                        configs.append(entry.path)
                    elif entry.is_dir(follow_symlinks=False) and depth < 3 and entry.name.lower() not in ('logs', 'data', 'work', 'temp', 'backup'):
                        queue.append((entry.path, depth + 1))
        except (OSError, ValueError):
            pass
    clean = []
    for path in configs:
        try:
            path = checked_path(path, directory=False)
            if path not in clean:
                clean.append(path)
        except (OSError, ValueError):
            pass
    # Prefer a batch-server context; a usermods fragment is not a full config.
    full = [p for p in clean if os.path.basename(p) == 'sasv9.cfg']
    full.sort(key=lambda p: ('BatchServer' not in p, 'WorkspaceServer' not in p, p))
    values = collections.defaultdict(set)
    for path in clean[:100]:
        try:
            with open(path, 'rb') as stream:
                data = stream.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                continue
            for item in safe_arguments(strip_source_comments(data.decode('utf-8', errors='replace')))['options']:
                if item['name'] in ('metaserver', 'metaport', 'metarepository') and item['value']:
                    values[item['name']].add(item['value'])
        except (OSError, ValueError):
            pass
    metadata = {key: next(iter(value)) for key, value in values.items() if len(value) == 1}
    return executables, full, metadata


def configure_sas(args, reader=input, writer=print, secret_reader=None):
    executables, configs, metadata = sas_suggestions(args)
    if not args.sas_executable:
        args.sas_executable = prompt_path('SAS executable', executables, directory=False, reader=reader, writer=writer)
    if not args.sas_executable:
        writer('No local SAS executable selected. Linux collection will continue; SAS queries will be marked not run.')
        return
    while True:
        try:
            args.sas_executable = checked_path(os.path.realpath(args.sas_executable), directory=False)
            if not os.access(args.sas_executable, os.X_OK):
                raise PermissionError('SAS is not executable.')
            break
        except (OSError, ValueError):
            writer('Select an existing executable SAS file.')
            args.sas_executable = prompt_path('SAS executable', [], directory=False, reader=reader, writer=writer)
            if not args.sas_executable:
                return
    if not args.sas_config:
        args.sas_config = prompt_path('SAS configuration file ("-" uses SAS defaults)', configs, directory=False, reader=reader, writer=writer)
    writer('The collector will create a local batch session; it will not run installation autoexec files.')
    while True:
        host = args.metadata_host or reader('Metadata server [{}] ("-" skips metadata): '.format(metadata.get('metaserver', ''))).strip() or metadata.get('metaserver', '')
        if host == '-' or not host:
            args.metadata_host = None
            return
        if re.fullmatch(r'[A-Za-z0-9_.:-]+', host) and len(host) <= 253:
            args.metadata_host = host
            break
        writer('Enter a hostname or IP address, without a URL, port or credentials.')
        args.metadata_host = None
    while True:
        value = args.metadata_port or reader('Metadata port [{}]: '.format(metadata.get('metaport', '8561'))).strip() or metadata.get('metaport', '8561')
        try:
            args.metadata_port = int(value)
            if 1 <= args.metadata_port <= 65535:
                break
        except ValueError:
            pass
        writer('Enter a port from 1 to 65535.')
        args.metadata_port = None
    while not args.metadata_repository:
        value = reader('Metadata repository [{}] (confirm the correct repository): '.format(metadata.get('metarepository', 'Foundation'))).strip() or metadata.get('metarepository', 'Foundation')
        sas_quote(value)
        args.metadata_repository = value
    while not args.metadata_user:
        value = reader('Metadata user: ').strip()
        sas_quote(value)
        args.metadata_user = value
    while not args.metadata_password:
        value = hidden_password(secret_reader)
        sas_quote(value)
        if value:
            args.metadata_password = value
        else:
            writer('Enter the password for the selected Metadata user.')


SAS_RESULT_FILES = {
    'runtime': ('runtime-context.csv', 'runtime-options.csv', 'runtime-libraries.csv',
                'runtime-status.csv', 'product-status.log', 'setinit.log'),
    'metadata': ('metadata-context.csv', 'metadata-objects.csv', 'metadata-attributes.csv',
                 'metadata-associations.csv', 'metadata-status.csv'),
}


def _private_write(path, data):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(data)


def _stop_sas(process):
    if process is None or getattr(process, '_sas_stopped', False):
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=5)
    process._sas_stopped = True


def _sas_workspace_limit(root, args):
    size, count = 0, 0
    for base, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            path = os.path.join(base, name)
            info = os.lstat(path)
            count += 1
            if stat.S_ISLNK(info.st_mode):
                return 'unsafe_generated_link'
            size += info.st_size
            if count > args.max_files or size > args.max_total_bytes:
                return 'session_output_limit'
    return None


def _session_status(family, paths):
    if not all(name in paths for name in SAS_RESULT_FILES[family]):
        return 'partial'
    try:
        with open(paths[family + '-status.csv'], encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        if family == 'runtime':
            # PRINTTO can return without a usable procedure log under some site
            # logging configurations. A successful status row is insufficient.
            expected = {'product-status.log': r'^\s*(?:Custom|Image) version information:\s*\S+',
                        'setinit.log': r'^\s*Site (?:name|number)\s*:\s*\S+'}
            for name, pattern in expected.items():
                with open(paths[name], encoding='utf-8-sig') as stream:
                    content = stream.read()
                if not re.search(pattern, content, re.M | re.I) or re.search(r'^\s*ERROR\b', content, re.M):
                    return 'partial'
            required = {'runtime_context_and_options', 'assigned_libraries', 'product_status_log_routing',
                        'product_status', 'licence_status_log_routing', 'licence_status'}
            if all(any(row.get('probe') == probe and row.get('status') == 'ok' and row.get('return_code') == '0' for row in rows) for probe in required):
                return 'completed'
        elif any(row.get('phase') == 'summary' and row.get('status') == 'completed_allowlisted_queries_review_rows'
                 and row.get('return_code') == '0' for row in rows):
            return 'completed'
    except (OSError, ValueError, UnicodeError, csv.Error):
        pass
    return 'partial'


def _sanitize_session_result(data, filename, password):
    """Sanitize decoded cells, so CSV quoting cannot conceal a credential."""
    if not password:
        return data, False
    variants = {password, password.replace("'", "''")}
    changed = False
    if filename.endswith('.csv'):
        target = io.StringIO(newline='')
        writer = csv.writer(target, lineterminator='\n')
        for row in csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')):
            cleaned = []
            for value in row:
                if any(secret in value for secret in variants):
                    value = '[REDACTED]'
                    changed = True
                cleaned.append(value)
            writer.writerow(cleaned)
        return target.getvalue().encode('utf-8'), changed
    for value in sorted(variants, key=len, reverse=True):
        secret = value.encode('utf-8')
        if secret in data:
            data = data.replace(secret, b'[REDACTED]')
            changed = True
    return data, changed


def run_sas_session(args, consume, scripts_dir=None):
    """Launch only our supplied collectors; publish selected, sanitized evidence.

    The input driver and raw logs are private transient files. Credentials are
    never passed through argv/environment, hashed as a public driver, or copied
    into the selected outputs. All scratch files are removed on normal failure,
    timeout and cancellation. The runtime is this new local batch session.
    """
    process = None
    password = getattr(args, 'metadata_password', None)
    result = {'status': 'not_run', 'runtime': 'not_run', 'metadata': 'not_run',
              'reason': 'executable_unavailable', 'scope': 'fresh_local_batch_session',
              'autoexec_executed': False, 'source_tracing_enabled': False}
    try:
        if sys.platform != 'linux' or not args.sas_executable:
            return result
        try:
            executable = checked_path(os.path.realpath(args.sas_executable), directory=False)
            if not os.access(executable, os.X_OK):
                return result
        except (OSError, ValueError):
            return result
        config = checked_path(args.sas_config, directory=False) if args.sas_config else None
        metadata = bool(args.metadata_host)
        if metadata and (not args.metadata_user or password is None or not args.metadata_repository):
            result['reason'] = 'metadata_connection_incomplete'
            return result
        root = checked_path(args.output_root, directory=True, allow_missing=True)
        os.makedirs(root, mode=0o700, exist_ok=True)
        scripts_dir = scripts_dir or os.path.dirname(os.path.abspath(__file__))
        programs = []
        for name in ('Collect-SAS94-Runtime.sas', 'Collect-SAS94-Metadata.sas'):
            if name.endswith('Metadata.sas') and not metadata:
                continue
            path = checked_path(os.path.join(scripts_dir, name), directory=False)
            with open(path, 'rb') as stream:
                data = stream.read(args.max_file_bytes + 1)
            if len(data) > args.max_file_bytes:
                raise ValueError('Supplied SAS program exceeds the file bound.')
            programs.append((name, data))
        result['programs'] = [{'name': name, 'sha256': digest(data)} for name, data in programs]
        with tempfile.TemporaryDirectory(prefix='.sas94-private-', dir=root) as private:
            os.chmod(private, 0o700)
            raw = os.path.join(private, 'raw')
            selected = os.path.join(private, 'selected')
            for name in ('raw', 'selected', 'work', 'sasuser'):
                os.mkdir(os.path.join(private, name), 0o700)
            # basic:INFO is the documented routing to the traditional SAS log.
            # Check startup overrides before SAS reads any credential statement:
            # site restrictions must fail closed rather than retain appenders.
            lines = ['options nosource nosource2 nomprint nomlogic nosymbolgen;',
                     'data _null_;',
                     "if lowcase(strip(getoption('LOGCONFIGLOC'))) ne 'basic:info' then abort abend 12;"]
            for option in ('source', 'source2', 'mprint', 'mlogic', 'symbolgen'):
                lines.append("if upcase(strip(getoption('%s','keyword'))) ne 'NO%s' then abort abend 12;" % (option, option.upper()))
            lines.extend(['run;', 'data _null_;', "call symputx('SAS94_OUTPUT_DIR', %s, 'G');" % sas_quote(raw)])
            if metadata:
                lines.append("call symputx('SAS94_METADATA_REPOSITORY', %s, 'G');" % sas_quote(args.metadata_repository))
            lines.append('run;')
            if metadata:
                lines.append('options metaserver=%s metaport=%d metarepository=%s metaprotocol=bridge metauser=%s metapass=%s;' %
                             (sas_quote(args.metadata_host), int(args.metadata_port), sas_quote(args.metadata_repository),
                              sas_quote(args.metadata_user), sas_quote(password)))
            for name, data in programs:
                path = os.path.join(private, name)
                _private_write(path, data)
                lines.append('%%include %s;' % sas_quote(path))
            lines.extend(["options metapass='' metauser='';", 'endsas;'])
            driver = os.path.join(private, 'driver.sas')
            _private_write(driver, ('\n'.join(lines) + '\n').encode('utf-8'))
            _private_write(os.path.join(private, 'empty-autoexec.sas'), b'/* Collector session: no installation autoexec. */\n')
            argv = [executable]
            if config:
                argv.extend(['-config', config])
            argv.extend(['-sysin', driver, '-autoexec', os.path.join(private, 'empty-autoexec.sas'),
                         '-initstmt', ';', '-termstmt', ';', '-noxcmd', '-noterminal',
                         '-nosource', '-nosource2', '-nomprint', '-nomlogic', '-nosymbolgen', '-encoding', 'UTF-8',
                         '-logconfigloc', 'basic:INFO',
                         '-log', os.path.join(private, 'batch.log'), '-altlog', '/dev/null',
                         '-print', os.path.join(private, 'batch.lst'), '-work', os.path.join(private, 'work'),
                         '-sasuser', os.path.join(private, 'sasuser')])
            environment = {key: value for key, value in os.environ.items()
                           if key in ('HOME', 'USER', 'LOGNAME', 'LD_LIBRARY_PATH', 'SASROOT', 'SAS_HOME', 'SASHOME')}
            environment.update({'PATH': SAFE_PATH, 'LANG': 'C', 'LC_ALL': 'C', 'TMPDIR': private})
            import resource
            reason = None
            with os.fdopen(os.open(os.path.join(private, 'process.out'), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as output:
                mask = os.umask(0o077)
                try:
                    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                               cwd=private, env=environment, start_new_session=True,
                                               preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)))
                finally:
                    os.umask(mask)
                deadline = time.monotonic() + args.sas_timeout
                try:
                    while process.poll() is None:
                        reason = _sas_workspace_limit(private, args)
                        if reason or time.monotonic() >= deadline:
                            reason = reason or 'timeout'
                            break
                        time.sleep(0.1)
                finally:
                    _stop_sas(process)
            result['return_code'] = process.returncode
            reason = reason or _sas_workspace_limit(private, args)
            paths_by_family = {'runtime': [], 'metadata': []}
            budget = args.max_total_bytes
            # Only fresh, immediate result directories produced by our programs.
            for directory in sorted(os.listdir(raw))[:min(args.max_files, 100)]:
                family = next((kind for kind in SAS_RESULT_FILES if directory.startswith(kind + '-')), None)
                if family is None or family == 'metadata' and not metadata:
                    continue
                source_dir = os.path.join(raw, directory)
                try:
                    checked_path(source_dir, directory=True)
                except (OSError, ValueError):
                    reason = reason or 'unsafe_generated_path'
                    continue
                target_dir = os.path.join(selected, directory)
                os.mkdir(target_dir, 0o700)
                paths = {}
                for name in SAS_RESULT_FILES[family]:
                    source = os.path.join(source_dir, name)
                    try:
                        checked_path(source, directory=False)
                        with open(source, 'rb') as stream:
                            data = stream.read(min(args.max_file_bytes, budget) + 1)
                        if len(data) > min(args.max_file_bytes, budget):
                            reason = reason or 'session_output_limit'
                            continue
                        budget -= len(data)
                        # SAS procedures log in session UTF-8; omit exact secret
                        # forms even if an unexpected child echoes them in data.
                        data, redacted = _sanitize_session_result(data, name, password)
                        if redacted:
                            result['redacted_files'] = result.get('redacted_files', 0) + 1
                        target = os.path.join(target_dir, name)
                        _private_write(target, data)
                        paths[name] = target
                    except (OSError, ValueError, csv.Error, UnicodeError):
                        continue
                paths_by_family[family].append(paths)
            for family, contexts in paths_by_family.items():
                if contexts:
                    result[family] = 'completed' if all(_session_status(family, paths) == 'completed' for paths in contexts) else 'partial'
                    # All files exist before import, including the context
                    # sidecar used to bind procedure-log session identity.
                    for paths in contexts:
                        for path in paths.values():
                            consume(path)
            complete = result['runtime'] == 'completed' and (not metadata or result['metadata'] == 'completed')
            result['status'] = 'completed' if complete and process.returncode == 0 and not reason else 'partial'
            result['reason'] = reason or ('completed_queries' if result['status'] == 'completed' else
                                          'sas_exit_nonzero' if process.returncode else 'missing_or_partial_query_outputs')
            result['configuration'] = config
            result['encoding'] = 'UTF-8 (collector batch override)'
            result['logging'] = 'basic:INFO (traditional log; startup override guarded before credentials)'
            return result
    except (OSError, ValueError) as exc:
        result.update(status='partial', reason='session_setup_or_io_failure', error_type=type(exc).__name__)
        return result
    finally:
        _stop_sas(process)
        args.metadata_password = None


class Collector(object):
    def __init__(self, args):
        self.args = args
        self.hostname = socket.gethostname()
        self.started = utc_now()
        self.facts, self.events, self.sources, self.probes, self.files = [], [], [], [], []
        self.settings, self.certificates = [], []
        self.certificate_paths = set()
        self.bytes_read = 0
        self.scan_entries = 0
        self.command_deadline = time.monotonic() + args.command_budget
        self.scan_deadline = None
        self.read_paths = set()
        self.collection_id = 'sas94-' + re.sub(r'[^A-Za-z0-9_.-]', '_', self.hostname) + '-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:10]

    def event(self, name, status, **details):
        value = {'name': name, 'status': status, 'collected_utc': utc_now()}
        value.update(details)
        self.events.append(safe_value(value))

    def fact(self, key, value, source, status='confirmed', method='automatic', evidence_class=None, validation=None):
        safe = safe_value(value)
        if value is not None and safe is None:
            status = 'not_found'
            validation = {'status': 'omitted_sensitive_or_oversized_value'}
        record = {'key': key, 'value': safe, 'host': None if self.args.offline else self.hostname,
                  'status': status, 'method': method, 'source': dict(source),
                  'evidence_class': evidence_class or ('manual_user' if method == 'manual' else 'file_configuration'),
                  'validation': validation or {'status': 'observed' if status == 'confirmed' else status}}
        self.facts.append(record)
        return record

    def manual_source(self, field):
        return {'input': 'operator_argument_or_prompt', 'locator': field, 'collection_host': self.hostname, 'collected_utc': self.started}

    def read(self, path, virtual=False, limit=None):
        checked_path(path, directory=False)
        available = min(limit or self.args.max_file_bytes, self.args.max_total_bytes - self.bytes_read)
        before = os.stat(path)
        if not virtual and before.st_size > available:
            raise ValueError('file_or_total_byte_limit')
        if available <= 0:
            raise ValueError('total_byte_limit')
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        chunks, size = [], 0
        try:
            opened = os.fstat(fd)
            if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError('source_changed_before_read')
            checked_path(path, directory=False)
            while size < available:
                chunk = os.read(fd, min(65536, available - size))
                if not chunk:
                    break
                chunks.append(chunk); size += len(chunk); self.bytes_read += len(chunk)
            after = os.fstat(fd)
            checked_path(path, directory=False)
            named_after = os.stat(path)
            if (named_after.st_dev, named_after.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError('source_replaced_during_read')
            if virtual:
                if size == available:
                    raise ValueError('virtual_source_byte_limit')
            elif (opened.st_size, opened.st_mtime_ns, opened.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino) or size != after.st_size:
                raise ValueError('source_changed_or_limit')
        finally:
            os.close(fd)
        data = b''.join(chunks)
        source = {'file': path, 'sha256': digest(data), 'bytes': len(data), 'collection_host': self.hostname,
                  'collected_utc': utc_now(), 'mtime_utc': datetime.datetime.fromtimestamp(before.st_mtime, datetime.timezone.utc).isoformat()}
        self.sources.append(dict(source))
        return data, source

    def command(self, name, argv, input_bytes=None):
        remaining = self.command_deadline - time.monotonic()
        if remaining <= 0:
            record, data = {'command': argv, 'status': 'command_budget_exceeded', 'collected_utc': utc_now()}, b''
        else:
            record, data = bounded_command(argv, min(self.args.timeout, remaining), self.args.max_command_bytes, input_bytes)
        record['name'] = name
        self.probes.append(record)
        source = {'command': list(argv), 'sha256': record.get('stdout_sha256'), 'collected_utc': record['collected_utc'],
                  'collection_host': self.hostname, 'probe_status': record['status']}
        if record['status'] != 'collected':
            self.event(name, record['status'])
        return data.decode('utf-8', errors='replace'), source, record['status']

    def system(self):
        if self.args.offline:
            self.event('linux_queries', 'not_run', reason='offline_files_only')
            return
        source = {'command': ['python3', 'platform.uname/socket.gethostname'], 'collected_utc': utc_now(), 'collection_host': self.hostname}
        self.fact('system.hostname', self.hostname, source, evidence_class='live_system')
        self.fact('system.architecture', platform.machine(), source, evidence_class='live_system')
        self.fact('system.kernel', platform.release(), source, evidence_class='live_system')
        output, src, state = self.command('fqdn', ['hostname', '-f'])
        fqdn = output.strip()
        self.fact('system.fqdn', fqdn if state == 'collected' and re.fullmatch(r'[A-Za-z0-9_.-]+', fqdn) else None, src,
                  status='confirmed' if state == 'collected' and fqdn else 'not_found', evidence_class='live_system')
        os_observed = False
        for path in ('/etc/os-release', '/usr/lib/os-release'):
            try:
                data, src = self.read(path)
                values = {}
                for line in data.decode('utf-8', errors='replace').splitlines():
                    if '=' not in line:
                        continue
                    key, value = line.split('=', 1)
                    if key in ('ID', 'NAME', 'PRETTY_NAME', 'VERSION', 'VERSION_ID'):
                        values[key] = value.strip('"\'')
                for key, names in [('system.os', ('PRETTY_NAME', 'NAME', 'ID')), ('system.version', ('VERSION_ID', 'VERSION'))]:
                    value = next((values[name] for name in names if values.get(name)), None)
                    self.fact(key, value, dict(src, locator='/'.join(names)), status='confirmed' if value else 'not_found', evidence_class='live_system')
                os_observed = True; break
            except (OSError, ValueError):
                pass
        if not os_observed:
            self.fact('system.os', None, {'file': '/etc/os-release or /usr/lib/os-release', 'collected_utc': utc_now()}, status='not_found')
        for field, path in [('system.manufacturer', '/sys/devices/virtual/dmi/id/sys_vendor'), ('system.model', '/sys/devices/virtual/dmi/id/product_name')]:
            try:
                data, src = self.read(path, virtual=True)
                self.fact(field, data.decode('utf-8', errors='replace').strip(),
                          dict(src, locator='whole-file scalar', line=1), evidence_class='live_system')
            except (OSError, ValueError) as exc:
                self.fact(field, None, {'file': path, 'collected_utc': utc_now()}, status='not_found', validation={'status': type(exc).__name__})
        try:
            data, src = self.read('/proc/cpuinfo', virtual=True)
            cpus = []
            for block in data.decode('utf-8', errors='replace').split('\n\n'):
                cpu = dict((key.strip(), value.strip()) for key, value in (line.split(':', 1) for line in block.splitlines() if ':' in line))
                if cpu:
                    cpus.append(cpu)
            sockets = set(cpu['physical id'] for cpu in cpus if 'physical id' in cpu)
            cores = set((cpu.get('physical id'), cpu['core id']) for cpu in cpus if 'core id' in cpu)
            measures = [('system.cpu_count', len(sockets) or None, 'physical id'), ('system.cores', len(cores) or None, 'physical id/core id'),
                        ('system.logical_cpus', len(cpus) or os.cpu_count(), 'processor records'),
                        ('system.processor_model', next((cpu.get('model name') for cpu in cpus if cpu.get('model name')), None), 'model name'),
                        ('system.processor_mhz', next((cpu.get('cpu MHz') for cpu in cpus if cpu.get('cpu MHz')), None), 'cpu MHz')]
            for field, value, locator in measures:
                self.fact(field, value, dict(src, locator=locator), status='confirmed' if value is not None else 'not_found', evidence_class='live_system',
                          validation={'status': 'observed_guest_resources', 'note': 'CPU MHz is an observed sample, not a guaranteed fixed/rated frequency.'})
        except (OSError, ValueError) as exc:
            self.event('cpu', 'failed', error_type=type(exc).__name__)
        try:
            data, src = self.read('/proc/meminfo', virtual=True)
            match = re.search(rb'^MemTotal:\s+(\d+)\s+kB', data, re.M)
            self.fact('system.memory_bytes', int(match.group(1)) * 1024 if match else None, dict(src, locator='MemTotal'),
                      status='confirmed' if match else 'not_found', evidence_class='live_system')
        except (OSError, ValueError) as exc:
            self.event('memory', 'failed', error_type=type(exc).__name__)
        self.filesystems()
        self.network()
        self.processes_and_services()
        self.dependencies()

    def filesystems(self):
        output, src, state = self.command('filesystems', ['df', '-PT', '-B1'])
        rows = []
        if state == 'collected':
            for line in output.splitlines()[1:]:
                parts = line.split(None, 6)
                if len(parts) == 7 and all(value.isdigit() for value in parts[2:5]):
                    row = {'source': safe_value(parts[0]), 'filesystem_type': parts[1], 'size_bytes': int(parts[2]), 'used_bytes': int(parts[3]),
                           'available_bytes': int(parts[4]), 'mount_point': safe_value(parts[6])}
                    if row['source'] is not None and row['mount_point'] is not None:
                        rows.append(row)
        self.fact('system.filesystems', rows if state == 'collected' else None, src, status='confirmed' if state == 'collected' else 'not_found', evidence_class='live_system')

    def network(self):
        output, src, state = self.command('network_addresses', ['ip', '-j', 'address', 'show'])
        rows = []
        if state == 'collected':
            try:
                for item in json.loads(output):
                    rows.append({'interface': item.get('ifname'), 'state': item.get('operstate'), 'mac_address': item.get('address'),
                                 'addresses': [{key: address.get(key) for key in ('family', 'local', 'prefixlen', 'scope')} for address in item.get('addr_info', [])]})
            except (ValueError, TypeError, AttributeError):
                state = 'invalid_command_output'; self.event('network_addresses', state)
        if state != 'collected':
            output, src, state = self.command('network_addresses_legacy', ['ip', '-o', 'address', 'show'])
            for line in output.splitlines() if state == 'collected' else []:
                match = re.match(r'\d+:\s+(\S+)\s+(inet6?)\s+([^\s/]+)/(\d+)', line)
                if match:
                    rows.append({'interface': match[1], 'addresses': [{'family': match[2], 'local': match[3], 'prefixlen': int(match[4])}]})
        self.fact('system.interfaces', rows if state == 'collected' else None, src, status='confirmed' if state == 'collected' else 'not_found', evidence_class='live_system')
        output, src, state = self.command('listeners', ['ss', '-H', '-lntup'])
        rows = []
        for line in output.splitlines() if state == 'collected' else []:
            parts = line.split(None, 6)
            if len(parts) < 6:
                continue
            address, separator, port = parts[4].rpartition(':')
            if not separator:
                continue
            owners = [{'name': name, 'pid': int(pid)} for name, pid in re.findall(r'\("([^"\r\n]+)",pid=(\d+)', parts[6] if len(parts) == 7 else '')]
            rows.append({'protocol': parts[0], 'state': parts[1], 'address': address, 'port': port, 'processes': owners})
        self.fact('system.listeners', rows if state == 'collected' else None, src, status='confirmed' if state == 'collected' else 'not_found', evidence_class='live_system',
                  validation={'status': 'observed', 'note': 'OS listeners are not automatically SAS ports. Process owners may be hidden by permissions.'})

    def processes_and_services(self):
        output, src, state = self.command('processes', ['ps', '-eo', 'pid=,ppid=,user=,comm='])
        rows = []
        for line in output.splitlines() if state == 'collected' else []:
            parts = line.split(None, 3)
            if len(parts) == 4 and re.search(r'sas|java|httpd|postgres|lim$|res$|mbatchd|sbatchd', parts[3], re.I):
                row = {'pid': int(parts[0]), 'parent_pid': int(parts[1]), 'user': parts[2], 'name': parts[3]}
                try:
                    row['executable'] = safe_value(os.readlink('/proc/' + parts[0] + '/exe'))
                except OSError:
                    row['executable'] = None
                rows.append(row)
        self.fact('system.processes', rows if state == 'collected' else None, src, status='confirmed' if state == 'collected' else 'not_found', evidence_class='live_system')
        output, src, state = self.command('service_units', ['systemctl', 'list-units', '--all', '--type=service', '--no-pager', '--no-legend', '--plain'])
        units = []
        for line in output.splitlines() if state == 'collected' else []:
            parts = line.split()
            if parts and re.fullmatch(r'[A-Za-z0-9_.@:-]+\.service', parts[0]) and re.search(r'sas|lsf|(?:^|[-_.])(lim|res|mbatchd|sbatchd)(?:[-_.]|$)', parts[0], re.I):
                units.append(parts[0])
        output, configured_source, configured_state = self.command('configured_service_units', ['systemctl', 'list-unit-files', '--type=service', '--no-pager', '--no-legend'])
        for line in output.splitlines() if configured_state == 'collected' else []:
            parts = line.split()
            if parts and re.fullmatch(r'[A-Za-z0-9_.@:-]+\.service', parts[0]) and re.search(r'sas|lsf|(?:^|[-_.])(lim|res|mbatchd|sbatchd)(?:[-_.]|$)', parts[0], re.I):
                if parts[0] not in units:
                    units.append(parts[0])
        for unit in units[:64]:
            properties = 'Id,ActiveState,SubState,UnitFileState,User,Group,FragmentPath,Requires,Wants,After,ExecStart'
            text, source, result = self.command('service:' + unit, ['systemctl', 'show', unit, '--no-pager', '--property=' + properties])
            if result != 'collected':
                self.fact('sas.services', {'name': unit}, source, status='not_found'); continue
            values = dict(line.split('=', 1) for line in text.splitlines() if '=' in line)
            row = {key: values.get(key) for key in properties.split(',') if key != 'ExecStart'}
            executable = re.search(r'(?:^|[\s{;])path=([^;]+)', values.get('ExecStart', ''))
            arguments = re.search(r'argv\[\]=(.*?)(?:\s;|$)', values.get('ExecStart', ''))
            row['executable'] = safe_value(executable.group(1).strip()) if executable else None
            row['arguments'] = safe_arguments(arguments.group(1)) if arguments else {'options': [], 'omitted_arguments': bool(values.get('ExecStart'))}
            self.fact('sas.services', row, source, evidence_class='live_system')
        if len(units) > 64:
            self.event('service_units', 'truncated', limit=64)
        if not units:
            self.fact('sas.services', None, src, status='not_found', validation={'status': state, 'note': 'No visible matching systemd unit; SysV or other launch methods may exist.'})
        try:
            checked_path('/etc/init.d', directory=True)
            for name in sorted(os.listdir('/etc/init.d'))[:500]:
                if re.search(r'sas|lsf', name, re.I):
                    path = checked_path('/etc/init.d/' + name, directory=False)
                    self.fact('sas.services', {'init_script': path, 'name': name, 'state': 'not_queried'},
                              {'file': path, 'locator': 'filesystem entry only', 'collected_utc': utc_now()},
                              evidence_class='live_system', validation={'status': 'script_not_executed'})
        except (OSError, ValueError):
            pass
        self.accounts({row['user'] for row in rows if row.get('user')})

    def accounts(self, users):
        # Query selected identities, never shadow files, password hashes or an
        # unrestricted directory-user dump. NSS queries share the command budget.
        users = sorted({user for user in users | {'sas'} if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.@-]*\$?', user)})[:32]
        output, src, state = self.command('os_accounts', ['getent', 'passwd'] + users)
        accounts, gids = [], set()
        for line in output.splitlines() if state in ('collected', 'command_failed') else []:
            parts = line.split(':')
            if len(parts) == 7 and parts[2].isdigit() and parts[3].isdigit() and parts[0] in users:
                accounts.append({'name': parts[0], 'uid': int(parts[2]), 'gid': int(parts[3]), 'home': parts[5], 'shell': parts[6]})
                gids.add(parts[3])
        self.fact('system.accounts', accounts or None, src, status='confirmed' if accounts else 'not_found', evidence_class='live_system',
                  validation={'status': state, 'note': 'Selected OS identities; does not establish SAS metadata identities or effective access.'})
        requested = ['sas', 'sasusers', 'sasservers'] + sorted(gids)
        output, src, state = self.command('os_groups', ['getent', 'group'] + requested)
        groups = []
        for line in output.splitlines() if state in ('collected', 'command_failed') else []:
            parts = line.split(':')
            if len(parts) == 4 and parts[2].isdigit():
                groups.append({'name': parts[0], 'gid': int(parts[2]), 'members': [name for name in parts[3].split(',') if name]})
        self.fact('system.groups', groups or None, src, status='confirmed' if groups else 'not_found', evidence_class='live_system',
                  validation={'status': state, 'note': 'Selected OS groups, not a complete SAS authorization export.'})

    def dependencies(self):
        if shutil.which('rpm', path=SAFE_PATH):
            command = ['rpm', '-q', '--qf', '%{NAME}\t%{VERSION}-%{RELEASE}\t%{ARCH}\n', 'glibc', 'libstdc++', 'libaio', 'openssl', 'krb5-libs', 'pam']
        else:
            command = ['dpkg-query', '-W', '-f=${Package}\t${Version}\t${Architecture}\n', 'libc6', 'libstdc++6', 'libaio1', 'openssl', 'libkrb5-3', 'libpam0g']
        output, src, state = self.command('system_dependencies', command)
        rows = []
        if state in ('collected', 'command_failed'):
            for line in output.splitlines():
                parts = line.split('\t')
                if len(parts) == 3 and all(parts):
                    rows.append(dict(zip(('package', 'version', 'architecture'), parts)))
        self.fact('system.dependencies', rows or None, src, status='confirmed' if rows else 'not_found', evidence_class='live_system',
                  validation={'status': state, 'note': 'Selected package inventory, not certification of SAS support or ABI compatibility.'})

    def source_files(self):
        self.scan_deadline = time.monotonic() + self.args.scan_seconds
        roots = []
        for field in ('plan', 'config_root', 'sas_home', 'logs', 'certificates', 'grid_config', 'sas_results', 'depot'):
            for path in getattr(self.args, field) or []:
                if field == 'depot':
                    # Selected SID media lives in the depot root or sid_files.
                    # Do not recursively interpret the whole software depot.
                    candidate = os.path.join(path, 'sid_files')
                    try:
                        checked_path(candidate, directory=True)
                        roots.append((candidate, field, 0))
                    except (OSError, ValueError):
                        pass
                    roots.append((path, field, self.args.max_depth))
                    continue
                if field == 'sas_home':
                    for child in ('deploymntreg', 'SASDeploymentRegistry', 'SASFoundation/9.4'):
                        candidate = os.path.join(path, child)
                        try:
                            checked_path(candidate, directory=True)
                            depth = len(child.split('/'))
                            if depth <= self.args.max_depth:
                                roots.append((candidate, field, depth))
                        except (OSError, ValueError):
                            pass
                roots.append((path, field, 0))
        seen_dirs = set()
        queue = collections.deque(roots)
        while queue:
            if self.scan_entries >= self.args.max_files or time.monotonic() >= self.scan_deadline:
                self.event('file_scan', 'truncated', reason='entry_or_time_limit', remaining_directories=len(queue)); break
            path, field, depth = queue.popleft()
            try:
                checked_path(path)
                if os.path.isdir(path):
                    if path in seen_dirs:
                        continue
                    seen_dirs.add(path)
                    with os.scandir(path) as iterator:
                        entries = []
                        for entry in iterator:
                            self.scan_entries += 1
                            if self.scan_entries > self.args.max_files:
                                self.event('file_scan', 'truncated', reason='entry_limit'); break
                            entries.append(entry)
                    # Inspect registry/configuration ahead of unrelated files.
                    entries.sort(key=lambda entry: (entry.is_dir(follow_symlinks=False), 'registry' not in entry.name.lower(), entry.name))
                    for entry in entries:
                        if entry.is_symlink():
                            self.event('file_scan', 'skipped_link', path=entry.path); continue
                        if entry.is_dir(follow_symlinks=False):
                            if depth < self.args.max_depth:
                                queue.append((entry.path, field, depth + 1))
                            else:
                                self.event('file_scan', 'truncated', reason='depth_limit', path=entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            self.inspect_file(entry.path, field)
                else:
                    self.inspect_file(path, field)
            except (OSError, ValueError) as exc:
                self.event('source_path', 'access_denied' if isinstance(exc, PermissionError) else 'unavailable', path=path, error_type=type(exc).__name__)
        for path in self.args.depot or []:
            self.depot_size(path)
        for path in sorted(self.certificate_paths)[:100]:
            try:
                checked_path(path, directory=False)
                self.inspect_file(path, 'certificate_reference')
            except (OSError, ValueError) as exc:
                self.event('referenced_certificate', 'unavailable', path=path, error_type=type(exc).__name__)

    def inspect_file(self, path, ownership):
        if path in self.read_paths:
            return
        self.read_paths.add(path)
        name = os.path.basename(path)
        extension = os.path.splitext(name)[1].lower()
        if name.lower() == 'instructions.html' or extension in ('.key', '.p12', '.pfx', '.jks', '.kdb', '.stash'):
            return
        if extension not in ('.xml', '.cfg', '.conf', '.ini', '.properties', '.response', '.sas', '.sid', '.log', '.out', '.sh', '.service', '.crt', '.cer', '.pem', '.csv', '.txt') and not name.startswith(('lsb.', 'lsf.')):
            return
        try:
            info = os.stat(path, follow_symlinks=False)
            record = {'path': path, 'bytes': info.st_size, 'mtime_utc': datetime.datetime.fromtimestamp(info.st_mtime, datetime.timezone.utc).isoformat(), 'scope': ownership}
            self.files.append(record)
            if extension == '.sh':
                record['status'] = 'metadata_only_script_not_executed'; return
            data, source = self.read(path)
            record.update({'sha256': source['sha256'], 'status': 'parsed_allowlist'})
            if extension in ('.pem', '.crt', '.cer'):
                self.certificate(data, source); return
            if extension in ('.txt', '.sid', '.sas') and re.search(br'\bSITEINFO\b', data[:65536].replace(b'\x00', b''), re.I):
                self.supplied_license(data, source); return
            if extension in ('.log', '.out'):
                text = data.decode('utf-8', errors='replace')
                if ownership == 'sas_results' and name.lower() in ('setinit.log', 'product-status.log'):
                    self.sas_query_log(text, source, name.lower())
                counts = {level.lower(): len(re.findall(r'^\s*' + level + r'\b', text, re.M)) for level in ('ERROR', 'WARNING', 'FATAL')}
                self.fact('sas.installation_logs', {'path': path, 'bytes': len(data), 'severity_line_counts': counts}, source,
                          validation={'status': 'observed', 'note': 'Counts do not prove installation success. Raw log text omitted.'})
                self.fact('sas.log_locations', path, source)
                return
            if extension == '.csv' and ownership == 'sas_results':
                self.sas_csv(data, source); return
            if extension == '.xml':
                self.xml(data, source, ownership); return
            if extension == '.txt' and name.lower() == 'deploymentregistry.txt':
                self.registry_text(data, source); return
            if extension == '.txt':
                record['status'] = 'metadata_only_unrecognized_text'; return
            self.configuration(data, source, extension, ownership)
        except (OSError, ValueError, ET.ParseError, UnicodeError) as exc:
            self.event('source_file', 'access_denied' if isinstance(exc, PermissionError) else 'partial', path=path, error_type=type(exc).__name__)
            if 'record' in locals():
                record['status'] = 'not_parsed_' + type(exc).__name__

    def configuration(self, data, source, extension, ownership):
        text = data.decode('utf-8-sig')
        omitted = 0
        rows = []
        if extension in ('.cfg', '.sas'):
            text = strip_source_comments(text, sas=extension == '.sas')
        if extension == '.sas':
            for number, line in enumerate(text.splitlines(), 1):
                match = re.match(r'\s*%include\s+["\']([^"\']+)["\']\s*;', line, re.I)
                if match and safe_value(match[1]) is not None:
                    self.fact('sas.configuration', {'key': 'include', 'value': match[1], 'resolution': 'not_executed'}, dict(source, line=number, locator='%include literal'))
                match = re.match(r'\s*libname\s+(\w+)\s+(?:base\s+)?["\']([^"\']+)["\']\s*;', line, re.I)
                if match and safe_value(match[2]) is not None:
                    self.fact('sas.libraries', {'libref': match[1], 'engine': 'BASE', 'path': match[2], 'scope': 'literal_source_not_executed'}, dict(source, line=number, locator='LIBNAME literal'))
            return
        if extension in ('.response', '.properties', '.ini'):
            rows = list(property_lines(text))
        else:
            for number, line in enumerate(text.splitlines(), 1):
                line = line.strip()
                if not line or line.startswith(('#', ';', '!')):
                    continue
                match = re.match(r'-?([A-Za-z][\w.-]*)\s*(?:=|\s)\s*(.+)$', line)
                if match:
                    rows.append((number, match[1], match[2]))
        for number, key, value in rows:
            if extension == '.service' and key == 'ExecStart':
                self.fact('sas.services', {'unit_file': source['file'], 'configured_command': safe_arguments(value)}, dict(source, line=number, locator=key)); continue
            if extension == '.service' and key in ('User', 'Group', 'Requires', 'Wants', 'After', 'WorkingDirectory'):
                self.fact('sas.services', {'unit_file': source['file'], key: safe_value(value)}, dict(source, line=number, locator=key)); continue
            if not allowed_setting(key):
                omitted += 1; continue
            if extension == '.cfg':
                try:
                    parts = shlex.split(value, comments=True)
                except ValueError:
                    omitted += 1; continue
                if not parts:
                    continue
                value = parts[0]
                omitted += max(0, len(parts) - 1)
            elif extension in ('.conf', '.service'):
                try:
                    value = ' '.join(shlex.split(value, comments=True))
                except ValueError:
                    omitted += 1; continue
            value = value.strip().strip('"\'')
            if safe_value(value) is None or re.search(r'[\r\n]', value):
                omitted += 1; continue
            if re.search(r'(?:^|[._-])port(?:$|[._-])', key, re.I) and value and not re.fullmatch(r'\d+(?:-\d+)?|\$.*|&\w+\.?', value):
                omitted += 1; continue
            src = dict(source, line=number, locator=key)
            record = {'key': key, 'value': value}
            self.settings.append(dict(record, source=src))
            self.fact('sas.configuration', record, src)
            if key in GRID_SETTINGS:
                self.fact('sas.grid', record, src)
            if key in AUTH_SETTINGS or 'authentication' in key.lower():
                self.fact('security.authentication', record, src)
            if re.search(r'ssl|tls|certificate', key, re.I):
                self.fact('security.tls', record, src)
                if re.search(r'sslcalistloc|sslcertloc|^SSLCertificateFile$|^SSLCACertificateFile$', key, re.I) and os.path.isabs(value):
                    self.certificate_paths.add(value)
            if re.search(r'(?:^|[._-])port(?:$|[._-])', key, re.I):
                self.fact('sas.ports', record, src, validation={'status': 'configured_not_connectivity_test'})
        if omitted:
            self.event('configuration_omissions', 'information', file=source['file'], omitted_entries=omitted)

    def xml(self, data, source, ownership):
        # NUL removal also detects declaration tokens in UTF-16/32 XML.
        if re.search(br'<!\s*(?:DOCTYPE|ENTITY)\b', data.replace(b'\x00', b''), re.I):
            raise ValueError('DTD and entities are forbidden.')
        root = ET.fromstring(data)
        elements = list(root.iter())
        if len(elements) > 100000:
            raise ValueError('XML element limit exceeded.')
        if root.tag == 'Registry':
            machine = root.find("Key[@name='Machine']")
            if machine is None:
                raise ValueError('Registry machine branch missing.')
            for node in machine.findall("Key[@name='COMMON']/Value"):
                key, value = node.get('name'), node.get('data')
                if key in ('sashome', 'last_order', 'install_user') and safe_value(value) is not None:
                    self.fact({'sashome': 'sas.paths.home', 'last_order': 'sas.order', 'install_user': 'sas.installer_recorded'}[key], value,
                              dict(source, locator="/Registry/Key[@name='Machine']/Key[@name='COMMON']/Value[@name='%s']/@data" % key), evidence_class='installation_registry')
            for platform_node in machine.findall("Key[@name='INSTALL']/Key"):
                for product_node in platform_node.findall('Key'):
                    for version in product_node.findall('Key'):
                        path = "/Registry/Key[@name='Machine']/Key[@name='INSTALL']/Key[@name='%s']/Key[@name='%s']/Key[@name='%s']" % (platform_node.get('name'), product_node.get('name'), version.get('name'))
                        value = {'platform': platform_node.get('name'), 'product_id': product_node.get('name'), 'version': version.get('name')}
                        for node in version.findall('Value'):
                            if node.get('name') in ('displayname', 'location', 'order', 'status', 'timestamp', 'logfile'):
                                value[node.get('name')] = safe_value(node.get('data'))
                        self.fact('sas.products', value, dict(source, locator=path), evidence_class='installation_registry', validation={'status': 'recorded_status_not_interpreted'})
                        for item in version.findall("Key[@name='maintenance']/Key"):
                            values = {node.get('name'): node.get('data') for node in item.findall('Value') if node.get('name') in ('id', 'displayname', 'status')}
                            values.update({'product_id': product_node.get('name'), 'product_version': version.get('name'), 'sequence': item.get('name')})
                            self.fact('sas.hotfixes' if str(values.get('displayname', '')).lower().startswith('hotfix') else 'sas.maintenance', values,
                                      dict(source, locator=path + "/Key[@name='maintenance']/Key[@name='%s']" % item.get('name')), evidence_class='installation_registry')
            return
        if root.tag == 'Metadata' and root.find('Group') is not None:
            self.plan(root, source)
            return
        for index, node in enumerate(elements):
            name = node.tag.split('}')[-1]
            key = node.get('name', node.get('Name', node.get('PropertyName')))
            value = node.get('value', node.get('data', node.get('DefaultValue')))
            locator = 'element[%d]/%s' % (index, name)
            if ownership == 'plan' and key in PLAN_PROPERTIES and value is not None:
                self.fact('sas.plan', {'key': key, 'value': safe_value(value)}, dict(source, locator=locator + '/@DefaultValue'), evidence_class='planned_configuration')
            elif key is not None and value is not None and allowed_setting(key) and safe_value(value) is not None:
                self.fact('sas.configuration', {'key': key, 'value': value}, dict(source, locator=locator + '/@' + key))
            if name == 'Connector':
                values = {key: node.get(key) for key in ('port', 'protocol', 'address', 'redirectPort', 'scheme', 'secure', 'SSLEnabled', 'sslEnabledProtocols', 'clientAuth', 'certificateFile') if key in node.attrib}
                self.fact('security.tls', values, dict(source, locator=locator), validation={'status': 'configured_not_handshake_test'})
                if node.get('certificateFile') and os.path.isabs(node.get('certificateFile')):
                    self.certificate_paths.add(node.get('certificateFile'))
            if name.lower() == 'appender':
                for child in node.iter():
                    if child.get('name', '').lower() in ('file', 'filename', 'filenamepattern', 'filenameprefix', 'logfile'):
                        target = child.get('value', child.get('data'))
                        if safe_value(target) is not None:
                            self.fact('sas.log_locations', {'appender': node.get('name'), 'path': target}, dict(source, locator=locator + '/param/@value'))

    def plan(self, root, source):
        """Retain planned entities as plans, never as observed host hardware."""
        group = root.find('Group')
        def planned(key, value, locator):
            fact = self.fact(key, value, dict(source, locator=locator), evidence_class='planned_configuration',
                             validation={'status': 'recorded_plan', 'note': 'Planned definitions do not prove installation or physical host inventory.'})
            fact['host'] = None
        if group.get('Name'):
            planned('sas.plan', {'key': 'plan_name', 'value': group.get('Name')}, '/Metadata/Group/@Name')
        for index, node in enumerate(group.findall('./Properties/Property'), 1):
            if node.get('Name') in PLAN_PROPERTIES and node.get('DefaultValue'):
                planned('sas.plan', {'key': node.get('Name'), 'value': node.get('DefaultValue')},
                        '/Metadata/Group/Properties/Property[%d]/@DefaultValue' % index)
        for index, node in enumerate(group.findall('./Members/Machine'), 1):
            if not node.get('Id'):
                continue
            locator = '/Metadata/Group/Members/Machine[%d]' % index
            props = collections.defaultdict(list)
            for prop in node.findall('./Properties/Property'):
                if prop.get('Name') in PLAN_PROPERTIES and prop.get('DefaultValue'):
                    props[prop.get('Name')].append(prop.get('DefaultValue'))
            row = {'id': node.get('Id'), 'name': node.get('Name'), 'properties': dict(props),
                   'purposes': props.get('Purpose', []), 'platform': props.get('Platform', []),
                   'field_locators': {'id': locator + '/@Id', 'name': locator + '/@Name',
                                      'properties': locator + '/Properties', 'purposes': locator + '/Properties/Property[@Name="Purpose"]',
                                      'platform': locator + '/Properties/Property[@Name="Platform"]'}}
            planned('sas.planned_machines', row, locator)
            for number, deployed in enumerate(node.findall('./DeployedComponents/DeployedComponent'), 1):
                if not deployed.get('Id'):
                    continue
                child = locator + '/DeployedComponents/DeployedComponent[%d]' % number
                row = {'machine_id': node.get('Id'), 'machine_name': node.get('Name'), 'id': deployed.get('Id'),
                       'name': deployed.get('Name'), 'class_identifier': deployed.get('ClassIdentifier'),
                       'field_locators': {'machine_id': locator + '/@Id', 'machine_name': locator + '/@Name',
                                          'id': child + '/@Id', 'name': child + '/@Name', 'class_identifier': child + '/@ClassIdentifier'}}
                planned('sas.planned_deployments', row, child)
        for index, node in enumerate(group.findall('./Members/SoftwareComponent'), 1):
            if not node.get('Id'):
                continue
            locator = '/Metadata/Group/Members/SoftwareComponent[%d]' % index
            columns = {'id': 'Id', 'name': 'Name', 'product_name': 'ProductName',
                       'product_id': 'ProductIdentifier', 'version': 'SoftwareVersion'}
            row = {key: node.get(attribute) for key, attribute in columns.items()}
            row['field_locators'] = {key: locator + '/@' + attribute for key, attribute in columns.items()}
            planned('sas.planned_components', row, locator)

    def supplied_license(self, data, source):
        """Read selected SID labels/tletter summaries, never authorization data."""
        if data.startswith((b'\xff\xfe', b'\xfe\xff')):
            text, encoding = data.decode('utf-16'), 'utf-16'
        else:
            try:
                text, encoding = data.decode('utf-8-sig'), 'utf-8'
            except UnicodeDecodeError:
                text, encoding = data.decode('latin-1'), 'latin-1'
        def sas_date(value):
            match = re.fullmatch(r'(\d{1,2})([A-Za-z]{3})(\d{4})', value)
            if not match:
                return None
            months = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')
            try:
                return datetime.date(int(match[3]), months.index(match[2].upper()) + 1, int(match[1])).isoformat()
            except ValueError:
                return None
        selected = {
            'site_name': r"\bSITEINFO\s+NAME\s*=\s*'([^'\r\n]*)'",
            'site_number': r'\bSITEINFO\b[^;]{0,8192}?\bSITE\s*=\s*(\d+)',
            'platform': r"\bOSNAME\s*=\s*'([^'\r\n]*)'",
            'birthday': r"\bBIRTHDAY\s*=\s*'([0-9A-Za-z]+)'D",
            'expiry_date': r"\bEXPIRE\s*=\s*'([0-9A-Za-z]+)'D",
            'order_number': r'^Order\s*=\s*([A-Za-z0-9_-]+)\s*$',
            'sas_version': r'^Release\s*=\s*([0-9.A-Za-z_-]+)\s*$',
        }
        values, lines, conflicts = {}, {}, {}
        for field, pattern in selected.items():
            observations = []
            for match in re.finditer(pattern, text, re.M | re.I):
                value = sas_date(match[1]) if field in ('birthday', 'expiry_date') else safe_value(match[1])
                if value is not None:
                    observations.append((value, text.count('\n', 0, match.start()) + 1))
            distinct = set(value for value, _ in observations)
            if len(distinct) > 1:
                conflicts[field] = sorted(distinct)
            elif observations:
                values[field], lines[field] = observations[0]
        if not values.get('site_number') and not conflicts:
            self.event('supplied_license', 'not_parsed', file=source['file'], reason='no_supported_SID_site_identity')
            return
        products, stream, in_body, truncated = [], False, False, False
        for number, line in enumerate(text.splitlines(), 1):
            if line.startswith('$_Filename='):
                stream, in_body = line.split('=', 1)[1].strip().lower() == 'tletter.txt', False
            elif stream and line.startswith('$_Stream='):
                in_body = bool(re.fullmatch(r'[-\s]*BEGIN[-\s]*', line.split('=', 1)[1].strip().upper()))
            elif in_body:
                match = re.fullmatch(r'(.+?)\t+\s*(\d{1,2}[A-Za-z]{3}\d{4})\s*', line)
                if not match:
                    continue
                name, expiry = safe_value(match[1].strip()), sas_date(match[2])
                if not name or len(name) > 512 or not expiry or re.match(r'^(CPU|MODEL|SERIAL|PASSWORD|SETINIT|AUTHORIZATION)\b', name, re.I):
                    continue
                if len(products) >= 5000:
                    truncated = True; break
                products.append({'name': name, 'expiry_date': expiry, 'site_number': values.get('site_number'),
                                 'platform': values.get('platform'), 'line': number,
                                 'field_lines': {'name': number, 'expiry_date': number,
                                                 **{key: lines[key] for key in ('site_number', 'platform') if key in lines}}})
        values.update({'products': products, 'applied_to_host': None, 'field_lines': lines,
                       'interpretation': 'Supplied licence file; not proof of application, installed hardware/products or support entitlement.'})
        status = 'inferred' if conflicts or truncated else 'confirmed'
        validation = {'status': 'supplied_license_selected_fields', 'encoding': encoding,
                      'conflicts': conflicts, 'product_limit_reached': truncated, 'authorization_material_exported': False,
                      'licensed_product_summary_count': len(products), 'applied_to_host_known': False}
        fact = self.fact('sas.supplied_license', values, dict(source, locator='SID selected labels and tletter summaries'),
                         status=status, evidence_class='supplied_license', validation=validation)
        fact['host'] = None
        if conflicts or truncated:
            self.event('supplied_license', 'partial', file=source['file'], reason='conflicts_or_product_limit', fields=sorted(conflicts))

    def registry_text(self, data, source):
        text = data.decode('utf-8-sig')
        if not text.startswith('SAS Installed Software And Components'):
            return
        record, line_start = {}, None
        for number, line in enumerate(text.splitlines() + ['---'], 1):
            match = re.match(r'\s*(Host|Product|Version|Display Name|Display Version|Hot Fix Entry|SASHOME|MAINTENANCE):\s*(.*)$', line)
            if match:
                key, value = match.groups()
                if key in ('SASHOME', 'MAINTENANCE'):
                    self.fact('sas.paths.home' if key == 'SASHOME' else 'sas.maintenance', value, dict(source, line=number, locator=key), evidence_class='installation_registry')
                else:
                    if line_start is None:
                        line_start = number
                    if key == 'Hot Fix Entry':
                        record.setdefault('hotfixes', []).append(value)
                    else:
                        record[key] = value
            elif line.startswith('---') and record:
                value = {'platform': record.get('Host'), 'product_id': record.get('Product'), 'version': record.get('Version'), 'displayname': record.get('Display Name'), 'display_version': record.get('Display Version')}
                self.fact('sas.products', value, dict(source, line=line_start, locator='product record'), evidence_class='installation_registry', validation={'status': 'recorded', 'note': 'Host is a SAS platform code, not the physical hostname.'})
                for hotfix in record.get('hotfixes', []):
                    self.fact('sas.hotfixes', {'product_id': value['product_id'], 'product_version': value['version'], 'displayname': hotfix}, dict(source, line=line_start, locator='Hot Fix Entry'), evidence_class='installation_registry')
                record, line_start = {}, None

    def sas_csv(self, data, source):
        name = os.path.basename(source['file'])
        allowed = {'runtime-context.csv', 'runtime-options.csv', 'runtime-libraries.csv', 'runtime-status.csv', 'metadata-context.csv', 'metadata-objects.csv', 'metadata-attributes.csv', 'metadata-associations.csv', 'metadata-status.csv'}
        if name not in allowed:
            return
        permitted_columns = set('timestamp host source key value status libref engine path probe return_code detail query_type uri attribute association target_uri phase'.split())
        reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
        for number, row in enumerate(reader, 2):
            if number > 50001:
                self.event('sas_csv', 'truncated', file=source['file'], reason='row_limit'); break
            if any(SECRET_KEY.search(str(row.get(key, ''))) for key in ('key', 'attribute')):
                continue
            value = safe_value({key: item for key, item in row.items() if key in permitted_columns})
            field = 'sas.runtime' if name.startswith('runtime-') else 'sas.metadata'
            fact = self.fact(field, value, dict(source, line=number, locator='CSV row'), evidence_class='sas_session',
                             validation={'status': value.get('status') or 'recorded', 'note': 'Session host and timestamp are preserved in the row; collection does not authenticate a copied CSV.'})
            # A session may run on another host and copied rows need not be
            # local. Do not replace absent/unsafe session identity with this
            # collector's hostname, or restore values removed by safe_value.
            host = value.get('host')
            fact['host'] = host if host and re.fullmatch(r'[A-Za-z0-9_.-]+', host) else None
            if fact['host'] is None:
                self.event('sas_session_host', 'partial', file=source['file'], line=number, reason='session_host_not_established')
            if re.search(r'error|warning|partial|truncated|not_run', row.get('status', ''), re.I):
                self.event('sas_session_status', 'partial', file=source['file'], line=number, reported_status=row.get('status'))

    def session_identity(self, log_source):
        """A query log uses its recorded SAS session host, never this collector host."""
        path = os.path.join(os.path.dirname(log_source['file']), 'runtime-context.csv')
        try:
            data, source = self.read(path)
            rows = list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
            hosts = {row.get('host') for row in rows if row.get('host')}
            if len(hosts) == 1:
                host = next(iter(hosts))
                if safe_value(host) is not None and not re.search(r'[\r\n]', host):
                    return host, {'file': path, 'sha256': source['sha256'], 'locator': 'runtime-context.csv host column'}
        except (OSError, ValueError, UnicodeError, csv.Error):
            pass
        return None, {'file': path, 'status': 'session_host_not_established'}

    def sas_query_log(self, text, source, filename):
        host, binding = self.session_identity(source)
        error = bool(re.search(r'^\s*ERROR\b', text, re.M))
        status = 'inferred' if error else 'confirmed'
        validation = {'status': 'partial_query_log' if error else 'selected_query_log_fields', 'session_host_binding': binding,
                      'note': 'Recorded SAS session evidence; licence CPU/MODEL and raw authorization data are never hardware facts.'}
        if error:
            self.event('sas_query_log', 'partial', file=source['file'], reason='SAS_error_present')
        count = 0
        if filename == 'setinit.log':
            names = {'site name': 'site_name', 'site number': 'site_number', 'expiration': 'expiry_date',
                     'expiration date': 'expiry_date', 'operating system': 'platform', 'current version': 'current_version'}
            values, lines, conflicts = {}, {}, {}
            for number, line in enumerate(text.splitlines(), 1):
                match = re.match(r'^\s*(Site name|Site number|Expiration(?: date)?|Operating System|Current version)\s*:\s*(.+?)\s*$', line, re.I)
                if not match:
                    continue
                field = names[match[1].lower()]
                value = match[2].rstrip('.; ').strip('"\'')
                if safe_value(value) is None:
                    continue
                if field == 'site_number' and not value.isdigit():
                    continue
                if field == 'expiry_date' and not re.fullmatch(r'\d{1,2}[A-Za-z]{3}\d{4}|\d{4}-\d{2}-\d{2}', value):
                    continue
                if field in conflicts:
                    if value not in conflicts[field]:
                        conflicts[field].append(value)
                    continue
                if field in values and values[field] != value:
                    conflicts[field] = [values.pop(field), value]
                    lines.pop(field, None)
                    continue
                values.setdefault(field, value)
                lines.setdefault(field, number)
            if conflicts:
                self.event('sas_query_log', 'partial', file=source['file'], reason='conflicting_duplicate_labels', fields=sorted(conflicts))
                validation = dict(validation, status='conflicting_duplicate_labels', conflicts=conflicts)
                status = 'inferred'
            if values:
                # The labelled lines remain explicit for each selected field.
                values['field_lines'] = lines
                fact = self.fact('sas.license', values, dict(source, locator='selected SETINIT labels ' + json.dumps(lines, sort_keys=True)),
                                 status=status, evidence_class='sas_session', validation=validation)
                fact['host'] = host
                count = 1
        else:
            product, values, lines, conflicts = None, {}, {}, {}
            def emit_product():
                if product and any(key in values for key in ('custom_version', 'image_version')):
                    row = dict(values, product=product, kind='product_status', field_lines=dict(lines))
                    field_validation = dict(validation, conflicts=dict(conflicts)) if conflicts else validation
                    fact = self.fact('sas.runtime', row, dict(source, locator='PRODUCT_STATUS labels ' + json.dumps(lines, sort_keys=True)),
                                     status='inferred' if conflicts else status, evidence_class='sas_session', validation=field_validation)
                    fact['host'] = host
                    return 1
                return 0
            for number, line in enumerate(text.splitlines(), 1):
                heading = re.match(r'^\s*For\s+(.+?)\s*\.{3}\s*$', line)
                if heading:
                    count += emit_product()
                    product, values, lines, conflicts = safe_value(heading[1]), {}, {'product': number}, {}
                    continue
                match = re.match(r'^\s*(Custom|Image) version information:\s*(\S+)\s*$', line, re.I)
                if match and product and safe_value(match[2]) is not None:
                    key = match[1].lower() + '_version'
                    if key in conflicts:
                        if match[2] not in conflicts[key]:
                            conflicts[key].append(match[2])
                    elif key in values and values[key] != match[2]:
                        conflicts[key] = [values.pop(key), match[2]]
                        lines.pop(key, None)
                        self.event('sas_query_log', 'partial', file=source['file'], reason='conflicting_duplicate_version', field=key)
                    else:
                        values.setdefault(key, match[2]); lines.setdefault(key, number)
            count += emit_product()
        if not count:
            self.event('sas_query_log', 'not_parsed', file=source['file'], reason='no_supported_query_labels; provide original log to the controlled application importer for review')

    def certificate(self, data, source):
        blocks = re.findall(br'-----BEGIN CERTIFICATE-----\s+.*?-----END CERTIFICATE-----', data, re.S)
        encoding = 'PEM'
        if not blocks:
            if data[:1] == b'\x30' and len(data) <= 65536:
                blocks, encoding = [data], 'DER'
            else:
                self.event('certificate', 'not_parsed', file=source['file'], reason='no_public_certificate_block'); return
        if len(blocks) > 20:
            self.event('certificate', 'truncated', file=source['file'], reason='certificate_chain_limit')
        for index, block in enumerate(blocks[:20]):
            output, command_source, state = self.command('certificate_metadata', ['openssl', 'x509', '-inform', encoding, '-noout', '-subject', '-issuer', '-serial', '-dates', '-fingerprint', '-sha256'], block)
            if state != 'collected':
                continue
            values = {'certificate_block_sha256': digest(block), 'encoding': encoding, 'chain_index': index}
            for line in output.splitlines():
                if '=' in line:
                    key, value = line.split('=', 1)
                    if key.strip().lower() in ('subject', 'issuer', 'serial', 'notbefore', 'notafter', 'sha256 fingerprint'):
                        values[key.strip()] = safe_value(value.strip())
            certificate_source = dict(source, locator='%s CERTIFICATE block[%d]' % (encoding, index), command=command_source['command'])
            self.certificates.append({'value': values, 'source': certificate_source})
            self.fact('security.certificates', values, certificate_source, validation={'status': 'parsed_public_certificate', 'note': 'No private key material is exported; trust and live TLS handshakes are not tested.'})

    def depot_size(self, root):
        queue, seen = collections.deque([(root, 0)]), set()
        files, entries_seen, logical, allocated, complete = 0, 0, 0, 0, True
        deadline = time.monotonic() + self.args.scan_seconds
        while queue:
            path, depth = queue.popleft()
            if entries_seen >= self.args.max_files or time.monotonic() >= deadline:
                complete = False; break
            try:
                checked_path(path, directory=True)
                with os.scandir(path) as entries:
                    for entry in entries:
                        entries_seen += 1
                        if entries_seen > self.args.max_files or time.monotonic() >= deadline:
                            complete = False; break
                        if entry.is_symlink():
                            complete = False; continue
                        if entry.is_dir(follow_symlinks=False):
                            if depth < self.args.max_depth:
                                queue.append((entry.path, depth + 1))
                            else:
                                complete = False
                        elif entry.is_file(follow_symlinks=False):
                            info = entry.stat(follow_symlinks=False)
                            identity = (info.st_dev, info.st_ino)
                            if identity not in seen:
                                seen.add(identity); files += 1; logical += info.st_size; allocated += getattr(info, 'st_blocks', 0) * 512
            except (OSError, ValueError):
                complete = False
        source = {'file': root, 'command': ['python3', 'bounded os.scandir/stat; no symlink traversal'], 'collected_utc': utc_now(), 'collection_host': self.hostname}
        self.fact('sas.paths.depot_size_bytes', {'logical_bytes': logical, 'allocated_bytes': allocated, 'files': files, 'complete': complete}, source,
                  status='confirmed' if complete else 'inferred', evidence_class='live_system', validation={'status': 'complete' if complete else 'lower_bound_partial_scan'})
        if not complete:
            self.event('depot_size', 'truncated', path=root)

    def grid(self):
        applicable = bool(set(self.args.roles) & {'grid-controller', 'grid-node'})
        if not applicable:
            self.fact('sas.grid', None, self.manual_source('roles'), status='not_applicable', method='manual', validation={'status': 'outside_selected_role_scope_not_proof_of_absence'})
            return
        if self.args.offline:
            self.event('grid_runtime', 'not_run', reason='offline_files_only'); return
        for name, argv in [('grid_identity', ['lsid']), ('grid_hosts', ['bhosts', '-w']), ('grid_queues', ['bqueues', '-w'])]:
            location = shutil.which(argv[0], path=SAFE_PATH)
            if not location:
                bindir = os.environ.get('LSF_BINDIR')
                if bindir:
                    try:
                        location = checked_path(os.path.join(bindir, argv[0]), directory=False)
                    except (OSError, ValueError):
                        pass
            if location:
                argv[0] = location
            output, src, state = self.command(name, argv)
            rows = []
            if state == 'collected':
                if name == 'grid_identity':
                    for line in output.splitlines():
                        match = re.match(r'My (cluster name|master name) is\s+([A-Za-z0-9_.-]+)$', line.strip())
                        if match:
                            rows.append({'key': match[1], 'value': match[2]})
                        elif re.match(r'(?:Platform LSF|IBM Spectrum LSF|LSF)\s+\d', line.strip()):
                            rows.append({'key': 'LSF version header', 'value': safe_value(line.strip())})
                else:
                    lines = output.splitlines()
                    header = lines[0].split() if lines else []
                    if header and all(re.fullmatch(r'[A-Z_][A-Z0-9_/.-]*', item) for item in header):
                        for line in lines[1:1001]:
                            parts = line.split()
                            if len(parts) == len(header):
                                rows.append(dict(zip(header, parts)))
                if output.strip() and not rows:
                    state = 'unparsed_command_output'
                    self.event(name, state)
            self.fact('sas.grid', {'probe': name, 'records': rows} if state == 'collected' else None, src,
                      status='confirmed' if state == 'collected' else 'not_found', evidence_class='live_system',
                      validation={'status': state, 'note': 'Read-only LSF query; non-LSF Grid implementations require their vendor-specific evidence.'})

    def required_gaps(self):
        for key, label in [('sas_home', 'sas.paths.home'), ('config_root', 'sas.paths.config'), ('depot', 'sas.paths.depot'), ('plan', 'sas.paths.plan')]:
            values = getattr(self.args, key)
            if self.args.offline:
                # A copied input directory on an analyst workstation is not an
                # observed SAS installation path on the source server.
                self.fact('collection.input_roots.' + key, values or None, self.manual_source(key),
                          status='confirmed' if values else 'not_found', method='manual',
                          validation={'status': 'offline_input_location_not_installation_fact'})
                continue
            if not values:
                self.fact(label, None, self.manual_source(key), status='not_found', method='manual', validation={'status': 'not_supplied_or_detected'})
            for value in values:
                self.fact(label, value, self.manual_source(key), method='manual', validation={'status': 'existing_readable_path', 'note': 'Operator selected path; discovery is a suggestion, not proof of installation ownership.'})
        for role in self.args.roles:
            self.fact('collection.role', role, self.manual_source('roles'), method='manual', validation={'status': 'operator_declared'})
        needed = {'metadata': ['omaconfig.xml', 'MetadataServer configuration', 'metadata-*.csv from the configured SAS session'],
                  'compute': ['ObjectSpawner and Workspace configuration', 'runtime-*.csv and product-status.log from SAS'],
                  'middle-tier': ['Web Application Server server.xml', 'Web Server configuration and public certificates'],
                  'grid-controller': ['lsf.conf/lsb.hosts/lsb.queues or the actual Grid provider equivalent'],
                  'grid-node': ['Grid node configuration and registered cluster membership'],
                  'visual-analytics': ['LASR configuration, worker topology, assigned libraries and metadata'],
                  'custom': ['Describe the additional role and supply its read-only configuration evidence']}
        for role in self.args.roles:
            self.event('role_collection_scope', 'information', role=role, required_evidence=needed[role])

    def session_gaps(self):
        for key in ('sas.runtime', 'sas.metadata', 'sas.license'):
            if not any(row['key'] == key and row['value'] is not None for row in self.facts):
                self.fact(key, None, self.manual_source('sas_results'), status='not_found', validation={'status': 'requires_successful_SAS_query', 'note': 'Review the automatic SAS session result. A missing executable, failed connection or unsupported log remains a gap; existing query results may also be imported with --sas-results.'})

    def sas_session(self):
        if self.args.offline or not getattr(self.args, 'run_sas', False):
            return
        result = run_sas_session(self.args, lambda path: self.inspect_file(path, 'sas_results'))
        self.event('automatic_sas_session', 'information' if result['status'] == 'completed' else 'partial', result=result)
        self.fact('collection.sas_session', result, self.manual_source('automatic_sas_session'),
                  status='confirmed' if result['status'] == 'completed' else 'not_found',
                  evidence_class='collection_execution', validation={'status': result['status'],
                  'note': 'Runtime facts describe this fresh local UTF-8 batch session; autoexec and XCMD are disabled. Remote Metadata queries do not collect remote host hardware or Workspace execution.'})

    def role_checks(self):
        patterns = {'metadata': r'omaconfig\.xml$|/MetadataServer/',
                    'compute': r'/(?:ObjectSpawner|WorkspaceServer|PooledWorkspaceServer|StoredProcessServer|SASApp)/',
                    'middle-tier': r'/(?:Web|WebServer|WebAppServer)/|/server\.xml$|/httpd\.conf$',
                    'grid-controller': r'/(?:lsf\.conf|lsb\.hosts|lsb\.queues)$|/Grid/',
                    'grid-node': r'/(?:lsf\.conf|lsf\.cluster\.[^/]+)$|/Grid/',
                    'visual-analytics': r'/[^/]*(?:LASR|VisualAnalytics|autoload)[^/]*/',
                    'custom': None}
        checks = []
        for role in self.args.roles:
            matching = [row['path'] for row in self.files if patterns[role] and re.search(patterns[role], row['path'], re.I)]
            checks.append({'role': role, 'status': 'candidate_files_observed' if matching else 'requires_review' if role == 'custom' else 'not_found',
                           'candidate_files': matching, 'validation': 'Names select candidates only; content and metadata establish actual ownership/applicability.'})
        return checks

    def write(self):
        output_root = checked_path(self.args.output_root, directory=True, allow_missing=True)
        for key in ('sas_home', 'config_root', 'depot', 'plan', 'logs', 'certificates', 'grid_config', 'sas_results'):
            for path in getattr(self.args, key):
                if within(output_root, path) or output_root == os.path.dirname(path) and os.path.isfile(path):
                    raise ValueError('Output root must be outside every source path.')
        os.makedirs(output_root, mode=0o700, exist_ok=True)
        directory = os.path.join(output_root, self.collection_id)
        os.mkdir(directory, 0o700)
        # Subdirectories have fixed names; source filenames never control output paths.
        bad = [event for event in self.events if event['status'] not in ('information',)]
        validation = {'status': 'partial' if bad or any(fact['status'] in ('not_found', 'inferred', 'error') for fact in self.facts) else 'collected',
                      'mode': 'offline_files_only' if self.args.offline else 'live_linux_host', 'events': self.events,
                      'facts_by_status': dict(collections.Counter(fact['status'] for fact in self.facts)),
                      'limits': {key: getattr(self.args, key) for key in ('max_files', 'max_depth', 'max_file_bytes', 'max_total_bytes', 'max_command_bytes', 'timeout', 'command_budget', 'scan_seconds')},
                      'bytes_read': self.bytes_read,
                      'role_checks': self.role_checks(),
                      'limitations': ['Role selection and paths are operator declarations, not proof that every component is running.',
                                      'A VM exposes guest resources, not necessarily the physical hypervisor hardware.',
                                      'No service restart, installer, restore or active HTTP/TLS availability test was run. A requested SAS metadata query uses the operator-provided connection.',
                                      'Unknown/secret properties, raw logs, private keys and arbitrary commands are omitted.',
                                      'Copied files do not prove historical source ownership; offline file facts have no physical host binding.',
                                      'SAS session evidence and manual engagement/contract facts remain separate requirements.']}
        collection = {'schema': SCHEMA, 'collector_version': VERSION, 'collection_id': self.collection_id, 'client': self.args.client,
                      'environment': self.args.environment, 'hostname': self.hostname, 'roles': self.args.roles,
                      'collected_utc': self.started, 'completed_utc': utc_now(), 'mode': validation['mode'], 'facts': self.facts,
                      'validation': validation}
        payloads = {'collection.json': collection, 'system/probes.json': self.probes, 'sas_installation/files.json': self.files,
                    'sas_configuration/settings.json': self.settings, 'security/certificates.json': self.certificates,
                    'evidence/sources.json': self.sources, 'validation/report.json': validation}
        for name, value in payloads.items():
            path = os.path.join(directory, name)
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            with open(path, 'x', encoding='utf-8') as handle:
                json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True); handle.write('\n')
            os.chmod(path, 0o600)
        instructions = ('SAS 9.4 collection: {identity}\n\n'
                        'Review validation/report.json before interpreting completeness.\n'
                        'This package contains selected evidence, not raw configuration or log files.\n'
                        'Interactive collection automatically runs the two supplied SAS programs when\n'
                        'a local SAS executable is selected. Review automatic_sas_session in validation.\n'
                        'Runtime evidence describes a new local UTF-8 batch session with installation\n'
                        'autoexec disabled, not an existing remote Workspace session. Metadata access\n'
                        'is limited by the selected connection and account permissions.\n'
                        'Private launch files and raw batch logs are removed; they are not in this ZIP.\n'
                        'If SAS or metadata was unavailable, repeat the collector after correcting it.\n'
                        'Existing configured-session outputs can also be imported with --sas-results.\n'
                        'Do not modify this\n'
                        'sealed package after collection: its manifest checks the integrity of the bytes.\n'
                        'The collector performs no upload. Return this ZIP through the project channel.\n').format(identity=self.collection_id)
        with open(os.path.join(directory, 'README.txt'), 'x', encoding='utf-8') as handle:
            handle.write(instructions)
        names = sorted(list(payloads) + ['README.txt'])
        files = []
        for name in names:
            with open(os.path.join(directory, name), 'rb') as handle:
                data = handle.read()
            files.append({'path': name, 'bytes': len(data), 'sha256': digest(data)})
        manifest = {'schema': 'sas94-collection-manifest-v1', 'collection_id': self.collection_id, 'files': files, 'source_files_not_copied': True}
        with open(os.path.join(directory, 'manifest.json'), 'x', encoding='utf-8') as handle:
            json.dump(manifest, handle, indent=2, sort_keys=True); handle.write('\n')
        names.append('manifest.json')
        with open(os.path.join(directory, 'SHA256SUMS'), 'x', encoding='utf-8') as handle:
            for name in sorted(names):
                with open(os.path.join(directory, name), 'rb') as item:
                    handle.write(digest(item.read()) + '  ' + name + '\n')
        archive = directory + '.zip'
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as output:
            for name in sorted(names + ['SHA256SUMS']):
                output.write(os.path.join(directory, name), name)
        os.chmod(archive, 0o600)
        return {'directory': directory, 'archive': archive, 'status': validation['status'], 'mode': validation['mode'], 'facts': len(self.facts)}

    def run(self):
        if not self.args.offline and sys.platform != 'linux':
            raise ValueError('Live collection requires Linux; --offline only parses supplied files.')
        self.required_gaps()
        self.system()
        self.source_files()
        self.sas_session()
        self.session_gaps()
        self.grid()
        return self.write()


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', action='version', version=VERSION)
    parser.add_argument('--client', help='Client/project identity; never inferred from a hostname')
    parser.add_argument('--environment', help='DEV, TEST, PRE, PROD or explicit other/UNKNOWN identity')
    parser.add_argument('--roles', help='Comma-separated names or menu numbers; --help lists supported roles below')
    parser.add_argument('--non-interactive', action='store_true', help='Require explicit client, environment and roles; never prompt')
    parser.add_argument('--offline', action='store_true', help='Only inspect supplied files; no Linux/LSF probes, no physical source-host binding')
    parser.add_argument('--output-root', help='Output directory; the interactive workflow asks when omitted')
    execution = parser.add_mutually_exclusive_group()
    execution.add_argument('--run-sas', dest='run_sas', action='store_true', default=None, help='Run the supplied SAS queries (default in interactive live mode)')
    execution.add_argument('--skip-sas', dest='run_sas', action='store_false', help='Collect Linux/files only; do not launch SAS')
    parser.add_argument('--sas-executable', help='Local SAS executable; discovered/suggested interactively')
    parser.add_argument('--sas-config', help='Full SAS configuration file for the new batch session')
    parser.add_argument('--metadata-server', dest='metadata_host', help='Metadata hostname/IP; prompted interactively')
    parser.add_argument('--metadata-port', type=int, help='Metadata port; suggested interactively')
    parser.add_argument('--metadata-user', help='Metadata user; password is only accepted through hidden interactive input')
    parser.add_argument('--metadata-repository', help='Metadata repository, explicitly confirmed by the operator')
    parser.add_argument('--sas-timeout', type=float, default=900, help='Maximum seconds for the separate SAS batch session')
    for name, help_text in [('sas-home', 'SASHome installation directory'), ('config-root', 'Configuration level directory, e.g. Lev1'), ('depot', 'Software Depot directory'),
                            ('plan', 'Actual plan.xml file'), ('logs', 'Additional installation/configuration log directory'),
                            ('certificates', 'Additional public certificate directory; keys are never exported'), ('grid-config', 'Actual Grid/LSF configuration directory'),
                            ('sas-results', 'Directory produced by existing SAS runtime/metadata programs')]:
        parser.add_argument('--' + name, action='append', default=[], help=help_text + ' (repeatable)')
    parser.add_argument('--max-files', type=int, default=20000, help='Directory entry/file scan bound')
    parser.add_argument('--max-depth', type=int, default=8)
    parser.add_argument('--max-file-bytes', type=int, default=8 * 1024 * 1024)
    parser.add_argument('--max-total-bytes', type=int, default=128 * 1024 * 1024)
    parser.add_argument('--max-command-bytes', type=int, default=1024 * 1024)
    parser.add_argument('--timeout', type=float, default=6.0, help='Seconds per fixed read-only command')
    parser.add_argument('--command-budget', type=float, default=90.0, help='Total seconds for command probes')
    parser.add_argument('--scan-seconds', type=float, default=60.0, help='Seconds per bounded filesystem scan')
    parser.epilog = 'Roles: ' + ', '.join(ROLES) + '. Examples: --roles 1,2,3 or --roles metadata,compute,middle-tier.'
    return parser


def prepare_arguments(args, reader=input, writer=print, secret_reader=None):
    args.metadata_password = None
    if args.run_sas and args.offline:
        raise ValueError('Offline inspection cannot launch SAS.')
    if args.run_sas is None:
        args.run_sas = not args.non_interactive and not args.offline
    if args.non_interactive:
        if not args.client or not args.environment or not args.roles:
            raise ValueError('--non-interactive requires --client, --environment and --roles.')
        args.roles = parse_roles(args.roles)
        args.output_root = args.output_root or os.path.join(tempfile.gettempdir(), 'SAS94-collections')
        if args.run_sas and (not args.sas_executable or args.metadata_host):
            raise ValueError('Non-interactive SAS execution requires an executable and is runtime-only; use the interactive workflow for metadata credentials.')
    else:
        args.roles = parse_roles(args.roles) if args.roles else choose_roles(reader, writer)
        args.client = args.client or reader('Client / project: ').strip()
        args.environment = args.environment or reader('Environment (DEV/TEST/PRE/PROD/other; UNKNOWN if unconfirmed): ').strip()
        args.output_root = prompt_output(args.output_root, reader, writer)
        suggestions = discover_paths()
        for name, label in [('sas_home', 'SASHome path'), ('config_root', 'SAS configuration level'), ('depot', 'SAS Software Depot path'), ('plan', 'SAS Plan File path')]:
            if not getattr(args, name):
                value = prompt_path(label, suggestions[name], directory=name != 'plan', reader=reader, writer=writer)
                if value:
                    setattr(args, name, [value])
        for name, label in [('logs', 'Additional log directory'), ('certificates', 'Public certificate directory')]:
            if not getattr(args, name):
                value = prompt_path(label, suggestions[name], reader=reader, writer=writer)
                if value:
                    setattr(args, name, [value])
        if set(args.roles) & {'grid-controller', 'grid-node'} and not args.grid_config:
            value = prompt_path('Grid/LSF configuration directory', suggestions['grid_config'], reader=reader, writer=writer)
            if value:
                args.grid_config = [value]
    args.client = valid_label(args.client)
    args.environment = valid_label(args.environment)
    if not 0 < args.sas_timeout <= 86400:
        raise ValueError('SAS timeout must be between 0 and 86400 seconds.')
    for key in ('max_files', 'max_file_bytes', 'max_total_bytes', 'max_command_bytes', 'timeout', 'command_budget', 'scan_seconds'):
        if not 0 < getattr(args, key) <= (1073741824 if 'bytes' in key else 1000000):
            raise ValueError('Invalid bound: ' + key)
    if not 0 <= args.max_depth <= 32:
        raise ValueError('max-depth must be between 0 and 32.')
    for key in ('sas_home', 'config_root', 'depot', 'plan', 'logs', 'certificates', 'grid_config', 'sas_results'):
        setattr(args, key, [checked_path(path, directory=key != 'plan') for path in getattr(args, key)])
    args.output_root = checked_path(args.output_root, directory=True, allow_missing=True)
    for key in ('sas_home', 'config_root', 'depot', 'logs', 'certificates', 'grid_config', 'sas_results'):
        if any(within(args.output_root, path) for path in getattr(args, key)):
            raise ValueError('Output root must be outside every source directory.')
    if args.sas_config:
        args.sas_config = checked_path(args.sas_config, directory=False)
    if args.run_sas and not args.non_interactive:
        configure_sas(args, reader, writer, secret_reader)
    return args


def main(argv=None):
    parser = argument_parser()
    # Normal process termination must take the same cleanup path as Ctrl+C.
    previous_term = None
    if sys.platform == 'linux':
        previous_term = signal.getsignal(signal.SIGTERM)
        def terminate(signum, frame):
            raise KeyboardInterrupt()
        signal.signal(signal.SIGTERM, terminate)
    try:
        args = prepare_arguments(parser.parse_args(argv))
        try:
            result = Collector(args).run()
        finally:
            args.metadata_password = None
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except HiddenInputUnavailable:
        print('Password input could not be hidden. Run this command in an interactive terminal; the password was not read.', file=sys.stderr)
        return 2
    except (OSError, ValueError, EOFError) as exc:
        # Exceptions can contain source text or credentials; print type only.
        print('Collection could not start/finish: {}. Check readable absolute paths, required options and output permissions; no raw error content is exported.'.format(type(exc).__name__), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print('Collection interrupted. Any incomplete directory is not a sealed package.', file=sys.stderr)
        return 130
    finally:
        if previous_term is not None:
            signal.signal(signal.SIGTERM, previous_term)


if __name__ == '__main__':
    sys.exit(main())
