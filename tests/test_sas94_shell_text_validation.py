"""Filesystem and argument validation must not fork or admit control bytes."""
import os
from pathlib import Path
import subprocess


COLLECTOR = Path(__file__).resolve().parents[1] / 'collectors/sas94/collect_sas94.sh'


def function():
    text = COLLECTOR.read_text()
    return text[text.index('clean_text() {'):text.index('absolute_path() {')]


def test_text_validation_all_representable_bytes_and_length_boundaries():
    # NUL is not representable in a shell argument. Each other byte is checked
    # under the collector's C locale, including UTF-8 component bytes.
    samples = [bytes([n]) for n in range(1, 256)] + [b'', b'a' * 4096, b'a' * 4097,
               b'line\nline', b'$(touch /should-not-exist)', b'`id`', b'/x y/[*]']
    script = function().encode() + b'\nfor value do if clean_text "$value"; then printf "1\\n"; else printf "0\\n"; fi; done\n'
    result = subprocess.run([b'/bin/sh', b'-c', script, b'sh', *samples],
                            capture_output=True, check=True, env={**os.environ, 'LC_ALL': 'C'})
    expected = [bool(value) and len(value) <= 4096 and not any(b < 32 or b == 127 for b in value)
                for value in samples]
    assert [line == b'1' for line in result.stdout.splitlines()] == expected


def test_validation_does_not_require_external_grep_or_spawn_shell_text():
    script = function() + '\ngrep() { exit 91; }\n'
    script += 'clean_text "/fixture/normal path" || exit 3\n'
    script += 'clean_text "$(printf "x\\ny")" && exit 4\nexit 0\n'
    subprocess.run(['/bin/sh', '-c', script], env={**os.environ, 'LC_ALL': 'C'}, check=True)


def test_discovery_monotonic_clock_retains_fraction_without_date_process():
    library = COLLECTOR.parent / 'discovery_sas94.sh'
    script = '. "' + str(library) + '"\n'
    script += '''
DISCOVERY_CLOCK=proc
date() { exit 91; }
read() { dc_uptime=1234.09; dc_idle=0.00; }
discovery_clock || exit 2
[ "$dscan_now" -eq 123409 ] || exit 3
read() { dc_uptime=1234.bad; dc_idle=0.00; }
if discovery_clock; then exit 4; fi
exit 0
'''
    subprocess.run(['/bin/sh', '-c', script], check=True)
