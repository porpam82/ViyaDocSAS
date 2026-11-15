"""Exercise the actual shell entrypoint with terminal keyboard/mouse events."""
import fcntl
import os
import pty
import select
import signal
import struct
import subprocess
import termios
import time

import pytest

from tests import test_sas94_shell_entry as entry


READY = 'Selecione apenas um ambiente. Nenhum esta marcado ainda.'
RESTORE = '\x1b[?1000l\x1b[?1006l\x1b[?1049l'


def finish_steps(value):
    return [('Ambiente selecionado: [x] ' + value, b''),
            ('Referência da recolha [', b'\n'),
            ('Diretoria de resultados [', b'\n'), ('Opção (', b'0\n')]


def environment_dialogue(tmp_path, steps, *, term='xterm-256color', size=(24, 80), stty=True):
    path = entry.tools_path(tmp_path, optional=('stty',) if stty else ())
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', *size, 0, 0))
    original = termios.tcgetattr(slave)
    env = entry.environment(path, tmp_path)
    env['TERM'] = term
    proc = subprocess.Popen(
        ['/bin/sh', str(entry.SCRIPT), '--client', 'Environment fixture',
         '--customer-website', 'https://www.example.com/', '--document-author', 'Fixture Author',
         '--output-root', str(tmp_path / 'results')],
        stdin=slave, stdout=slave, stderr=slave, cwd=tmp_path, env=env, start_new_session=True)
    received = bytearray()
    cursor = position = 0
    try:
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if select.select([master], [], [], 0.05)[0]:
                received.extend(os.read(master, 65536))
            text = received.decode(errors='replace')
            if position < len(steps):
                prompt, action = steps[position]
                found = text.find(prompt, cursor)
                if found >= 0:
                    if callable(action):
                        action(proc, slave)
                    else:
                        os.write(master, action)
                    cursor = found + len(prompt)
                    position += 1
            if proc.poll() is not None:
                break
        assert proc.poll() is not None, 'Environment dialogue blocked:\n' + text[-1800:]
        assert position == len(steps), (position, text[-1800:])
        assert termios.tcgetattr(slave) == original, 'Terminal attributes were not restored'
        assert not (tmp_path / 'results').exists(), 'Exit from the menu must not publish a collection'
        return proc.returncode, received.decode(errors='replace')
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=2)
        os.close(master)
        os.close(slave)


def test_mouse_click_marks_one_environment_and_confirmation_returns_to_prompts(tmp_path):
    code, text = environment_dialogue(tmp_path, [
        (READY, b'\x1b[<0;7;9M\x1b[<0;7;9m'),  # Production checkbox.
        ('4 [x] Production', b'\x1b[<0;7;6M\x1b[<0;7;6m'),  # Change to Development.
        ('1 [x] Development', b'\x1b[<0;7;12M\x1b[<0;7;12m'),  # Complete Confirm click.
        *finish_steps('Development')])
    assert code == 0
    screen = text.split('\x1b[H\x1b[2J')[-1].split(RESTORE)[0]
    assert screen.count('[x] ') == 1
    assert '4 [ ] Production' in screen
    assert RESTORE in text
    assert text.index(RESTORE) < text.index('Referência da recolha [')


def test_number_and_enter_select_without_a_mouse_and_without_a_default(tmp_path):
    code, text = environment_dialogue(tmp_path, [
        (READY, b'\r'), ('Escolha primeiro um ambiente', b'4'),
        ('4 [x] Production', b'\r'), *finish_steps('Production')])
    assert code == 0 and RESTORE in text


def test_arrow_keys_and_x_mark_focused_environment(tmp_path):
    code, text = environment_dialogue(tmp_path, [
        (READY, b'\x1b[B\x1b[Bx'), ('3 [x] Pre-Production', b'\r'),
        *finish_steps('Pre-Production')])
    assert code == 0 and RESTORE in text


@pytest.mark.parametrize('key', [b'0', b'\x1b'])
def test_numeric_fallback_restores_terminal_before_reading_number(tmp_path, key):
    code, text = environment_dialogue(tmp_path, [
        (READY, key), ('Ambiente (1-5 ou nome):', b'2\n'), *finish_steps('Test')])
    assert code == 0
    assert text.index(RESTORE) < text.index('Ambiente (1-5 ou nome):')


@pytest.mark.parametrize('term,size,stty', [
    ('dumb', (24, 80), True), ('xterm', (10, 60), True), ('xterm', (24, 80), False)])
def test_plain_number_menu_needs_neither_mouse_support_nor_stty(tmp_path, term, size, stty):
    code, text = environment_dialogue(tmp_path, [
        ('Ambiente (1-5 ou nome):', b'3\n'), *finish_steps('Pre-Production')],
        term=term, size=size, stty=stty)
    assert code == 0 and '\x1b[?1000h' not in text


def test_other_allows_existing_environment_name_after_restoring_terminal(tmp_path):
    code, text = environment_dialogue(tmp_path, [
        (READY, b'5'), ('5 [x] Other', b'\r'),
        ('Nome do ambiente [Other]:', b'QA legacy\n'), *finish_steps('QA legacy')])
    assert code == 0
    assert text.index(RESTORE) < text.index('Nome do ambiente [Other]:')


def test_invalid_mouse_events_do_not_choose_an_environment(tmp_path):
    packets = (b'\x1b[<0;7;9m'  # Release, not a press.
               b'\x1b[<2;7;9M'  # Right button.
               b'\x1b[<64;7;9M'  # Wheel.
               b'\x1b[<0;7;09M'  # Noncanonical number must not break shell arithmetic.
               b'\x1b[<0;999999;9M'
               b'\x1b[<0;7;1M'  # Outside choices.
               b'\x1b[<0;7;12M\x1b[<0;7;12m')  # Confirm with nothing selected.
    code, text = environment_dialogue(tmp_path, [
        (READY, packets), ('Escolha primeiro um ambiente', b'1'),
        ('1 [x] Development', b'\r'), *finish_steps('Development')])
    assert code == 0 and RESTORE in text


@pytest.mark.parametrize('which', ['interrupt_group', 'terminate_parent'])
def test_interruption_restores_mouse_screen_and_terminal_modes(tmp_path, which):
    def interrupt(proc, slave):
        if which == 'interrupt_group':
            os.killpg(proc.pid, signal.SIGINT)
        else:
            proc.terminate()
    code, text = environment_dialogue(tmp_path, [(READY, interrupt)])
    assert code == 130 and RESTORE in text


def test_window_becoming_too_small_returns_to_numeric_menu(tmp_path):
    def resize(proc, slave):
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 10, 40, 0, 0))
    # A key wakes the blocking input after the terminal size has changed.
    code, text = environment_dialogue(tmp_path, [
        (READY, resize), ('', b'4'), ('Ambiente (1-5 ou nome):', b'4\n'),
        *finish_steps('Production')])
    assert code == 0 and RESTORE in text


def test_mouse_capable_menu_restores_terminal_before_metadata_password_and_queries(tmp_path):
    executable, trace = entry.make_fake_sas(tmp_path)
    code, text, output, hidden = entry.interactive(
        tmp_path, fake=executable, terminal='xterm-256color', environment_answer='4')
    assert code == 0 and hidden is True
    assert text.index(RESTORE) < text.index('Password Metadata (oculta):')
    assert (trace / 'runtime-argv.txt').is_file() and (trace / 'metadata-argv.txt').is_file()
    directory, _, bundle = entry.package(output)
    assert bundle['package_verification']['verified']
    entry.assert_no_secret(directory, text)
