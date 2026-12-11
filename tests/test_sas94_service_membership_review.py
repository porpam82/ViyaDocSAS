"""Independent controls: an observed script is not startup membership."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, RAW, WEB, model


def controller_with_unestablished_call(scenario):
    if scenario == 'disabled_literal':
        return RAW.replace('LEVELDIR=/synthetic/Lev9',
                           'LEVELDIR=/synthetic/Lev9\nENABLED=NO').replace(
            'if [ -x "$WEB_DIR/bin/httpdctl" ]; then',
            'if [ "$ENABLED" = "YES" ]; then')
    if scenario == 'negative_file_guard':
        # Inventory establishes a file, not the result of an executable test.
        return RAW.replace('if [ -x "$WEB_DIR/bin/httpdctl" ]; then',
                           'if [ ! -x "$WEB_DIR/bin/httpdctl" ]; then')
    if scenario == 'else_only':
        return RAW.replace('"$WEB_DIR/bin/httpdctl" $STARTCMD',
                           'return 0;\nelse\n"$WEB_DIR/bin/httpdctl" $STARTCMD')
    if scenario == 'after_return':
        return RAW.replace('start_web;\nreturn 0;', 'return 0;\nstart_web;')
    if scenario in {'read_controller_variable', 'unset_controller_variable', 'unknown_controller_command'}:
        command = {'read_controller_variable': 'read WEB_DIR',
                   'unset_controller_variable': 'unset WEB_DIR',
                   'unknown_controller_command': 'unknown_command'}[scenario]
        return RAW.replace('start_web;\nreturn 0;', command + '\nstart_web;\nreturn 0;')
    if scenario == 'global_unset_direct_call':
        # Exercise the older direct-membership projection as well as the
        # declaration walker; neither route may bypass controller effects.
        return ('LEVELDIR=/synthetic/Lev9\nstart_servers()\n{\n'
                '$LEVELDIR/Web/WebServer/bin/httpdctl start\n}\nunset LEVELDIR\n')
    if scenario in {'child_helper_mutation', 'child_helper_literal_mutation', 'child_helper_unknown_effect'}:
        command = {'child_helper_mutation': 'read WEB_DIR',
                   'child_helper_literal_mutation': 'WEB_DIR=/other',
                   'child_helper_unknown_effect': 'unknown_command'}[scenario]
        helper = 'mutate()\n{\n' + command + '\n}\n'
        return helper + RAW.replace('start_web;\nreturn 0;', 'mutate;\nstart_web;\nreturn 0;')
    raise AssertionError('Unknown synthetic scenario')


@pytest.mark.parametrize('scenario', [
    'disabled_literal', 'negative_file_guard', 'else_only', 'after_return',
    'read_controller_variable', 'unset_controller_variable', 'unknown_controller_command',
    'global_unset_direct_call',
    'child_helper_mutation', 'child_helper_literal_mutation', 'child_helper_unknown_effect',
])
def test_unestablished_controller_call_is_absent_from_generated_service_table(tmp_path, scenario):
    data = model({MAIN: controller_with_unestablished_call(scenario) + DISPATCH})
    # The child deliberately exists in the same hashed capture. Presence alone
    # must not turn a false or unresolved call path into service membership.
    assert any(f.get('key') == 'inventory.collection_files' and
               f['value'].get('path') == WEB for f in data.r.facts)
    output = tmp_path / (scenario + '.docx')
    generate_report(data.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    tables = [table for table in document.findall('.//w:tbl', NS)
              if [text_of(cell).strip() for cell in table.find('w:tr', NS).findall('w:tc', NS)]
              == ['Service Type', 'Script Location', 'Operands', 'Run As', 'Depends On']]
    assert tables
    displayed_scripts = [text_of(row.findall('w:tc', NS)[1]).strip()
                         for table in tables for row in table.findall('w:tr', NS)[1:]]
    assert WEB not in displayed_scripts
    assert not any(row['script'].get('value') == WEB for row in data.services('node-a'))


@pytest.mark.parametrize('process', ['sas', 'objspawn'])
def test_same_directory_configuration_does_not_establish_service_process_identity(process):
    from app.platforms.sas94.service_runtime import _matches
    assert not _matches('/synthetic/Lev9/SASMeta/MetadataServer/MetadataServer.sh', {
        'binding_kind': 'config',
        'binding_path': '/synthetic/Lev9/SASMeta/MetadataServer/unrelated.cfg',
        'process_name': process,
    })


def test_readiness_success_does_not_restore_mutated_caller_variable(tmp_path):
    from tests.test_sas94_service_startup_success import METADATA, WRAPPER, data
    raw = WRAPPER.replace('LEVELDIR=/synthetic/Lev9',
                          'LEVELDIR=/synthetic/Lev9\nLOGDIR=/synthetic/Lev9/Web/WebServer/bin')
    raw = raw.replace(WEB + ' start', '$LOGDIR/httpdctl start')
    subject = data(wrapper=raw)
    output = tmp_path / 'readiness-caller-mutation.docx'
    generate_report(subject.r.bundle, output)
    with ZipFile(output) as archive:
        document = etree.fromstring(archive.read('word/document.xml'))
    tables = [table for table in document.findall('.//w:tbl', NS)
              if [text_of(cell).strip() for cell in table.find('w:tr', NS).findall('w:tc', NS)]
              == ['Service Type', 'Script Location', 'Operands', 'Run As', 'Depends On']]
    assert tables
    scripts = {text_of(row.findall('w:tc', NS)[1]).strip()
               for table in tables for row in table.findall('w:tr', NS)[1:]}
    assert METADATA in scripts
    # The earlier helper assigns LOGDIR to its own log directory. A proved
    # readiness success cannot restore the caller's old LOGDIR declaration.
    assert WEB not in scripts

