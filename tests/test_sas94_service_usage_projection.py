"""Public service usage is a static, bounded projection, never Shell execution."""
from zipfile import ZipFile
import shutil

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_shell_files import parse, values
from tests.test_sas94_service_quality import actions, service_model, service_row


def public(rows):
    return [item for item in values(rows, 'sas.service.actions')
            if item['scope'] == 'documented_public_usage']


@pytest.mark.parametrize('source', [
    'echo "Usage: $SCRIPT {-}{start|stop|status|restart|rotate_logs}"',
    'echo "Usage: ${SCRIPT} {start | stop | status | restart | rotate_logs}";',
    "# Usage: control.sh [start|stop|status|restart|rotate_logs]",
    "printf '%s\\n' 'Usage: /custom/control.sh <start|stop|status|restart|rotate_logs>'",
])
def test_exact_public_usage_retains_custom_operands_and_provenance(source):
    rows, _ = parse('#!/bin/sh\n' + source + '\n', 'service_control', source='/custom/control.sh')
    projected = public(rows)
    assert [item['actions'] for item in projected] == [['start', 'stop', 'status', 'restart', 'rotate_logs']]
    assert projected[0]['complete'] is False and projected[0]['runtime_tested'] is False
    fact = next(item for item in rows if item['value'] == projected[0])
    assert fact['status'] == 'confirmed'
    assert fact['evidence_class'] == 'literal_source_not_executed'
    assert fact['source']['line'] == 2
    assert fact['source']['file'] == '/custom/control.sh'
    assert fact['source']['sha256'] == 'a' * 64
    assert fact['source']['collected_utc'] == '2026-11-02T00:00:00Z'


@pytest.mark.parametrize('engine', ['gawk', 'busybox'])
def test_multiword_usage_is_portable_and_deduplicated(engine):
    if not shutil.which(engine):
        pytest.skip('Optional portable AWK engine unavailable')
    command = [engine, '--posix'] if engine == 'gawk' else [engine, 'awk']
    rows, _ = parse('echo "Usage: $0 {start|stop|stat  up|stat up}"\n',
                    'service_control', executable=command)
    assert public(rows)[0]['actions'] == ['start', 'stop', 'stat up']


def test_default_awk_preserves_multiword_usage_and_deduplicates_spacing():
    rows, _ = parse('echo "Usage: $0 {start|stop|stat  up|stat up}"\n', 'service_control')
    assert public(rows)[0]['actions'] == ['start', 'stop', 'stat up']


@pytest.mark.parametrize('source', [
    'echo "Usage: $SCRIPT {$ACTIONS}"',
    'echo "Usage: $(command) {start|stop}"',
    'echo "Usage: `command` {start|stop}"',
    'echo "Usage: $SCRIPT {start|stop}"; command',
    'echo "Usage: $SCRIPT {command}"',
    'echo "Usage: $SCRIPT <options>"',
    'echo "Usage Report: $SCRIPT {start|stop}"',
    'MESSAGE="Usage: $SCRIPT {start|stop}"',
    'echo "Usage: $SCRIPT {start|stop}; secret=PRIVATE_SENTINEL"',
    'echo "Usage: $SCRIPT {start|stop}" > output',
    'printf "%s %s\\n" "Usage: $SCRIPT {start|stop}" value',
    'echo "Usage: $SCRIPT {start||stop}"',
    'echo "Usage: $SCRIPT {start|stop]"',
    'echo "Usage: $SCRIPT {start|--password PRIVATE_SENTINEL}"',
    'echo "Usage: $SCRIPT {start|go do arbitrary prose here}"',
])
def test_unsupported_and_sensitive_usage_is_not_exported(source):
    rows, output = parse(source + '\n', 'service_control')
    assert not public(rows)
    assert 'PRIVATE_SENTINEL' not in output


def test_public_usage_never_executes_substitutions_or_scripts(tmp_path):
    marker = tmp_path / 'must-not-execute'
    source = f'echo "Usage: $(touch {marker}) {{start|stop}}"\ntouch {marker}\n'
    rows, _ = parse(source, 'service_control')
    assert not public(rows) and not marker.exists()


def test_ambiguous_multiline_source_keeps_existing_no_interpretation_boundary():
    for source in ('cat <<EOF\necho "Usage: control.sh {start|stop}"\nEOF\n',
                   'MESSAGE="\necho \'Usage: control.sh {start|stop}\'\n"\n'):
        rows, _ = parse(source, 'service_control')
        assert not public(rows)


def test_multiword_public_operand_matches_first_argument_dispatch():
    data = service_model(
        actions(['start', 'stop', 'stat', 'internal_tag']),
        actions(['start', 'stop', 'stat up', 'unmatched down'], purpose='documented_public_usage'))
    row = service_row(data)
    assert row['operands']['value'] == 'start, stop, stat up'
    assert row['operands']['mapping_basis'] == 'documented_public_usage'
    assert not row['operands'].get('highlight')


def test_usage_and_case_labels_stay_separate_and_actual_word_uses_public_list(tmp_path):
    from tests.test_sas94_startup_declarations import WEB, WHEN
    script = '''case "$1" in
start|stop|stat|start2_tag) : ;;
esac
echo "Usage: $SCRIPT {-}{start|stop|stat up}"
'''
    rows, _ = parse(script, 'service_control', source=WEB, host='node-a')
    facts = [row for row in rows if row['key'] == 'sas.service.actions']
    for fact in facts:
        fact['source'].update(sha256='b' * 64, collected_utc=WHEN)
    assert {item['value']['scope'] for item in facts} == {
        'documented_public_usage', 'declared_argument_case_labels'}
    data = service_model(*facts)
    assert service_row(data)['operands']['value'] == 'start, stop, stat up'
    output = tmp_path / 'public-usage.docx'
    generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    row = next(row for row in document.findall('.//w:tr', NS)
               if [text_of(cell).strip() for cell in row.findall('w:tc', NS)][1:2] == [WEB])
    cells = row.findall('w:tc', NS)
    assert text_of(cells[2]).strip() == 'start, stop, stat up'
    assert 'start2_tag' not in text_of(row)
    assert not cells[2].findall('.//w:highlight', NS)
