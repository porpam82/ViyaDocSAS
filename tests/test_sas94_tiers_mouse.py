"""Real terminal multi-selection and the same tier values in collected evidence."""
import fcntl
from itertools import combinations
import signal
import struct
import subprocess
import termios

import pytest

from tests.test_sas94_environment_menu import click, environment_dialogue, RESTORE
from tests.test_sas94_shell_entry import ROOT, interactive, make_fake_sas, package

READY = 'Selecione um ou varios tiers; Enter confirma.'


def dialogue(tmp_path, steps, **kwargs):
    adapted = []
    for prompt, action in steps:
        if prompt == 'SASHome (':
            adapted.append(('Diretoria de resultados [', b'\n'))
        adapted.append((prompt, action))
    return environment_dialogue(tmp_path, adapted, tier_test=True,
                                cli_args=('--environment', 'TEST'), **kwargs)


def test_mouse_selects_multiple_tiers_and_second_click_unmarks(tmp_path):
    code, text = dialogue(tmp_path, [
        (READY, click(6) + click(7) + click(11)),
        ('6 [x] Visual Analytics/VAAR', click(7)),
        ('2 [ ] Compute', click(14)),
        ('SASHome (', b'\x04')])
    assert code == 2  # EOF at the next, restored, normal prompt.
    screen = text.split('\x1b[16A\r')[-1].split(RESTORE)[0]
    assert '1 [x] Metadata' in screen and '6 [x] Visual Analytics/VAAR' in screen
    assert '2 [ ] Compute' in screen and screen.count('[x] ') == 2
    assert text.rindex(RESTORE) < text.index('SASHome (')


@pytest.mark.parametrize('keys,marked', [
    (b'1,2,3\r', ['1 [x] Metadata', '2 [x] Compute', '3 [x] Middle Tier']),
    (b'4,5,6\r', ['4 [x] Grid Control/Management', '5 [x] Grid Node', '6 [x] Visual Analytics/VAAR']),
    (b'7\r', ['7 [x] Single Machine (All in One)']),
    (b'\x1b[Bx\x1b[B ', ['2 [x] Compute', '3 [x] Middle Tier']),
])
def test_keyboard_numbers_arrows_space_and_x(tmp_path, keys, marked):
    steps = [(READY, keys)]
    if not keys.endswith(b'\r'):
        steps.append((marked[-1], b'\r'))
    code, text = dialogue(tmp_path, [*steps, ('SASHome (', b'\x04')])
    assert code == 2
    assert all(label in text for label in marked)


def test_empty_selection_does_not_confirm_and_can_cancel(tmp_path):
    code, text = dialogue(tmp_path, [(READY, click(14)), ('Escolha pelo menos um tier.', b'q')])
    assert code == 0 and RESTORE in text
    assert 'SASHome (' not in text


@pytest.mark.parametrize('cursor_row,top', [(1, 1), (5, 5), (24, 8)])
def test_tier_mouse_coordinates_follow_scrolling(tmp_path, cursor_row, top):
    code, text = dialogue(tmp_path, [
        (READY, click(12, top=top)), ('7 [x] Single Machine', click(14, top=top)),
        ('SASHome (', b'\x04')], cursor_row=cursor_row)
    assert code == 2 and '\x1b[?1000h' in text


@pytest.mark.parametrize('term,size,stty', [('dumb',(24,80),True), ('xterm',(19,80),True), ('xterm',(24,80),False)])
def test_plain_numeric_tiers_remain_available(tmp_path, term, size, stty):
    code, text = dialogue(tmp_path, [('Tiers deste servidor (', b'1,3,6\n'), ('SASHome (', b'\x04')],
                          term=term, size=size, stty=stty)
    assert code == 2 and '\x1b[?1000h' not in text


def test_zero_switches_to_numeric_multiselect(tmp_path):
    code, text = dialogue(tmp_path, [(READY, b'0'), ('Tiers deste servidor (', b'2,5\n'), ('SASHome (', b'\x04')])
    assert code == 2 and text.index(RESTORE) < text.index('Tiers deste servidor (')


def test_missing_cursor_report_still_allows_keyboard(tmp_path):
    code, text = dialogue(tmp_path, [(READY, b'2,6\r'), ('SASHome (', b'\x04')], cursor_reply=b'')
    assert code == 2 and '\x1b[?1000h' not in text


def test_resize_restores_terminal_and_uses_numeric_fallback(tmp_path):
    def resize(proc, slave):
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 10, 40, 0, 0))
    code, text = dialogue(tmp_path, [(READY, resize), ('Tiers deste servidor (', b'0\n')])
    assert code == 0 and RESTORE in text


def test_interrupt_restores_tier_mouse_and_terminal(tmp_path):
    code, text = dialogue(tmp_path, [(READY, lambda proc, slave: proc.send_signal(signal.SIGINT))])
    assert code == 130 and RESTORE in text


def test_every_tier_combination_can_be_toggled_without_losing_others():
    script = '. "$1"\n'
    expected = []
    for length in range(1, 8):
        for chosen in combinations(range(1, 8), length):
            script += 'ENV_MENU_SELECTED=\n'
            script += ''.join(f'tiers_menu_toggle {n}\n' for n in reversed(chosen))
            script += 'printf "%s\\n" "$ENV_MENU_SELECTED"\n'
            expected.append(','.join(map(str, chosen)))
            script += ''.join(f'tiers_menu_toggle {n}\n' for n in chosen)
            script += 'printf "%s\\n" "$ENV_MENU_SELECTED"\n'
            expected.append('')
    result = subprocess.run(['/bin/sh', '-c', script, 'tier-test', str(ROOT / 'collectors/sas94/select_tiers.sh')],
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 0 and result.stdout.splitlines() == expected


def test_both_inline_menus_restore_before_password_and_preserve_mixed_tiers(tmp_path):
    executable, trace = make_fake_sas(tmp_path)
    code, text, output, hidden = interactive(
        tmp_path, fake=executable, terminal='xterm-256color', environment_answer='4',
        roles='1,2,6', tier_menu_keys='1,2,6')
    assert code == 0 and hidden is True, text
    assert text.count('\x1b[?1000h') == 2
    assert text.rindex(RESTORE) < text.index('Password Metadata (oculta):')
    _, _, bundle = package(output)
    declared = next(f['value'] for f in bundle['facts'] if f['key'] == 'collection.roles')
    assert declared == 'metadata,compute,visual-analytics,vaar'
    assert not any(f['key'] == 'deployment.type' for f in bundle['facts'])
    assert (trace / 'metadata-argv.txt').exists() and (trace / 'runtime-argv.txt').exists()
