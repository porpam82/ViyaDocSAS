"""Run the installed, trusted SAS text parser on verified private source bytes.

Configuration text is stdin, never shell input or a program. Only the selected
facts leave this helper; parser diagnostics cannot disclose original content.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile


CONFIG_PARSER_MODES = frozenset({
    'cfg', 'properties', 'response', 'xml', 'registry_text', 'registry_history',
    'registry_xml_history', 'sid', 'sas', 'pam', 'grid', 'httpd', 'postgresql',
    'pg_hba', 'pg_ident', 'limits', 'nsswitch', 'shell_env', 'startup',
    'service_control', 'java_wrapper', 'none', 'commercial', 'order_summary',
})
SYSTEM_FILE_MODES = frozenset({'os', 'cpu', 'memory', 'interfaces', 'manufacturer', 'model'})
SYSTEM_PARSER_MODES = frozenset({'os', 'cpu', 'memory', 'interfaces', 'scalar', 'lscpu', 'df',
                               'ip', 'processes', 'passwd', 'group', 'account_groups', 'service',
                               'depot', 'depot_human', 'lsid', 'bhosts', 'bqueues', 'pm_version', 'pm_status'})
PARSER_MODES = CONFIG_PARSER_MODES | {'command:stdout', 'sas:runtime', 'sas:metadata', 'lsf_license'} | {
    'system:' + mode for mode in SYSTEM_FILE_MODES}
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
PARSER_TIMEOUT = 30
# Configuration, command and large Metadata parsing share this bounded
# ten-minute budget; individual parser invocations retain their own limits.
PACKAGE_PARSE_TIMEOUT = 600
PARSER_ROOT = Path(__file__).resolve().parents[3] / 'collectors' / 'sas94'
# POSIX sh measures -f in 512-byte blocks. The Python read also enforces 16 MiB.
# exec makes the AWK process itself the process killed on a timeout.
PARSER_COMMAND = 'ulimit -c 0 && ulimit -f 32768 && exec "$1" -v "mode=$2" -f "$3" -f "$4"'


def parse_original(raw, entry, *, timeout=PARSER_TIMEOUT):
    mode = entry['parser']
    if mode not in CONFIG_PARSER_MODES:
        raise ValueError('Unsupported original file parser')
    if mode == 'none':
        return b''
    return _run_parser(raw, entry, 'parse_sas94_files.awk', mode, timeout=timeout)


def parse_system(raw, entry, mode, *, timeout=PARSER_TIMEOUT, variables=None, auxiliary=None):
    if mode not in SYSTEM_PARSER_MODES:
        raise ValueError('Unsupported system file parser')
    return _run_parser(raw, entry, 'parse_sas94_system.awk', mode, timeout=timeout,
                       variables=variables, auxiliary=auxiliary)


def _run_parser(raw, entry, script, mode, *, timeout, variables=None, auxiliary=None):
    if timeout <= 0:
        raise ValueError('Original file package parsing time limit')
    awk = shutil.which('awk', path='/usr/bin:/bin')
    primitives, parser = (PARSER_ROOT / name for name in
                          ('sas94_json.awk', script))
    if not awk or not primitives.is_file() or not parser.is_file():
        raise ValueError('Trusted original file parser is unavailable')
    source = entry['source']
    command = source.get('command')
    identity = source['file'] if 'file' in source else (command[0] if isinstance(command, list) else command)
    environment = {
        'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
        'S94_SOURCE': identity, 'S94_SOURCE_KIND': 'file' if 'file' in source else 'command',
        'S94_SOURCE_SHA': source.get('sha256') or '',
        'S94_HOST': entry.get('host') or '',
        'S94_COLLECTED_AT': source['collected_utc'],
        'S94_SOURCE_BYTES': str(len(raw)),
    }
    if mode in {'commercial', 'order_summary'}:
        path = Path(identity)
        folder, names = (('order_data', {'order.xml', 'order_ext.xml'}) if mode == 'commercial'
                         else ('install_doc', {'soi.html', 'ordersummary.html'}))
        if path.parent.parent.name != folder or path.name not in names:
            raise ValueError('Commercial parser requires a matching media path')
        environment['S94_EXPECTED_ORDER'] = path.parent.name
    variables, auxiliary = variables or {}, auxiliary or {}
    if (set(variables) - {'S94_KEY', 'S94_VALUE', 'S94_STATUS', 'S94_CLASS', 'S94_LOCATOR'}
            or set(auxiliary) - {'S94_LINKS_FILE', 'S94_PROCESS_LINKS'}):
        raise ValueError('Unsupported trusted parser variable')
    environment.update(variables)
    try:
        with tempfile.TemporaryDirectory(prefix='sas94-parse-') as private:
            for number, (variable, content) in enumerate(auxiliary.items()):
                aux_path = Path(private) / ('source-' + str(number))
                with aux_path.open('xb') as stream:
                    stream.write(content)
                aux_path.chmod(0o600)
                environment[variable] = str(aux_path)
            with tempfile.TemporaryFile(dir=private) as output:
                result = subprocess.run(
                    ['/bin/sh', '-c', PARSER_COMMAND, 'sas94-parser', awk, mode,
                     str(primitives), str(parser)],
                    input=raw, stdout=output, stderr=subprocess.DEVNULL,
                    env=environment, cwd=private, timeout=min(timeout, PARSER_TIMEOUT),
                    check=False,
                )
                if result.returncode:
                    raise ValueError('Original file parser failed; no original content imported')
                output.seek(0)
                parsed = output.read(MAX_OUTPUT_BYTES + 1)
                if len(parsed) > MAX_OUTPUT_BYTES:
                    raise ValueError('Original file parser output byte limit')
                return parsed
    except subprocess.TimeoutExpired:
        raise ValueError('Original file parser timed out; no original content imported') from None
    except OSError:
        raise ValueError('Original file parser could not run') from None
