"""Generated readiness predicates qualify a possible start path, never health."""
from copy import deepcopy
import os
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_shell_files import parse, values
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, ROOT, WEB, model


PROBE = Path(__file__).with_name('data').joinpath('service_readiness.sh').read_text()
METADATA = ROOT + '/SASMeta/MetadataServer/MetadataServer.sh'
WRAPPER = '''LEVELDIR=/synthetic/Lev9
METADATA_SERVER_DIR=$LEVELDIR/SASMeta/MetadataServer
METADATA_SERVER_LOGS=$METADATA_SERVER_DIR/Logs
METADATA_SERVER_CONTEXT=SASMeta
STARTCMD=start
start_metadata_server()
{
if [ -x "$METADATA_SERVER_DIR/MetadataServer.sh" ];
then
{
"$METADATA_SERVER_DIR/MetadataServer.sh" $STARTCMD >/dev/null 2>&1
if [ "$?" -ne 0 ];
then return 1;
fi
SLOGNAME="MetadataServer"
LOGDIR="$METADATA_SERVER_LOGS"
SERVER_UP="$METADATA_SERVER_UP"
SERVER_PID_FILE="$METADATA_SERVER_DIR/server.pid"
SCONTEXT="$METADATA_SERVER_CONTEXT"
is_server_up;
if [ "$?" -eq 1 ];
then return 0;
else return 1;
fi
}
fi
return 1;
}
start_servers()
{
start_metadata_server;
if [ "$?" -eq 0 ]; then
/synthetic/Lev9/Web/WebServer/bin/httpdctl start
fi
}
'''


def data(probe=PROBE, wrapper=WRAPPER, *, byte_count=None):
    source = probe + wrapper + DISPATCH
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(source.encode()) if byte_count is None else byte_count)}):
        return model({MAIN: source}, {METADATA: 'b' * 64, WEB: 'c' * 64})


def scripts(value):
    return {row['script']['value'] for row in declared_startup_rows(value, 'node-a')}


def test_generated_same_service_readiness_has_configured_success_path_without_probe_execution():
    value = data()
    before = deepcopy(value.r.bundle)
    assert scripts(value) == {METADATA, WEB}
    assert value.r.bundle == before
    web = next(row for row in declared_startup_rows(value, 'node-a') if row['script']['value'] == WEB)
    assert web['script']['runtime_executed'] is False
    assert web['script']['membership_basis'] == 'configured_successful_start_path'


def test_readiness_timestamp_can_come_from_the_reached_start_routine():
    statement = 'SCRIPT_TIME=`date +%Y%m%d%H%M%S`\n'
    probe = PROBE.replace(statement, '')
    wrapper = WRAPPER.replace('start_servers()\n{\n', 'start_servers()\n{\n'+statement)
    assert scripts(data(probe=probe, wrapper=wrapper)) == {METADATA, WEB}
    # A syntactically identical timestamp in a different function cannot bind.
    other = probe + 'unrelated()\n{\n'+statement+'}\n'
    assert WEB not in scripts(data(probe=other))


@pytest.mark.parametrize('old,new', [
    ('GREP="grep -a"', 'GREP="false"'),
    ('TAIL="/usr/bin/tail -n "', 'TAIL="unknown-command "'),
    ('RETRY_SERIES="2 3"', 'RETRY_SERIES=""'),
    ('SCRIPT_TIME=`date +%Y%m%d%H%M%S`', 'SCRIPT_TIME=`unknown-command`'),
    ('MATCH=yes', 'MATCH=no'),
    ('sleep $st', 'unknown_command'),
    ('if [ $SCRIPT_TIME -le $MATCH_TIME ];', 'if [ $SCRIPT_TIME -gt $MATCH_TIME ];'),
    ('check_match;', 'unrelated_probe;'),
    ('MATCH=', 'MATCH=\nreturn 0;'),
])
def test_changed_or_custom_readiness_never_qualifies_later_services(old, new):
    value = data(probe=PROBE.replace(old, new, 1))
    assert WEB not in scripts(value)


@pytest.mark.parametrize('old,new', [
    ('LOGDIR="$METADATA_SERVER_LOGS"', 'LOGDIR="/unrelated/logs"'),
    ('SERVER_PID_FILE="$METADATA_SERVER_DIR/server.pid"', 'SERVER_PID_FILE="/unrelated/server.pid"'),
    ('SERVER_UP="$METADATA_SERVER_UP"', 'SERVER_UP="$OTHER_UP"'),
    ('SCONTEXT="$METADATA_SERVER_CONTEXT"', 'SCONTEXT="$OTHER_CONTEXT"'),
    ('is_server_up;', 'return 1;\nis_server_up;'),
    ('then return 0;', 'then return 1;'),
    ('if [ "$?" -eq 1 ];', 'if [ "$?" -eq 0 ];'),
    ('SLOGNAME="MetadataServer"', 'unknown_command\nSLOGNAME="MetadataServer"'),
])
def test_failure_unrelated_service_or_intervening_command_cannot_create_success(old, new):
    value = data(wrapper=WRAPPER.replace(old, new, 1))
    assert scripts(value) == {METADATA}


def test_complete_source_bytes_are_required_for_readiness_contract():
    assert WEB not in scripts(data(byte_count=999999))


def test_probe_macro_duplicate_and_function_override_are_not_trusted():
    assert WEB not in scripts(data(probe=PROBE+'GREP="grep -a"\n'))
    assert WEB not in scripts(data(probe=PROBE+'grep()\n{\nreturn 1;\n}\n'))


@pytest.mark.parametrize('prefix', ['if [ "NO" = "YES" ]; then', 'if [ "$UNPROVED" = "YES" ]; then'])
def test_conditional_readiness_macro_is_not_an_established_command(prefix):
    assert WEB not in scripts(data(probe=PROBE.replace('GREP="grep -a"', prefix+'\nGREP="grep -a"\nfi')))


@pytest.mark.parametrize('change', ['foreign_capture', 'missing_inventory', 'changed_hash', 'missing_summary'])
def test_readiness_proof_keeps_exact_controller_capture(change):
    value = data()
    rows = value.r.inventory['startup_statements']
    proof = next(row for row in rows if row['kind'] == 'readiness_success_contract')
    if change == 'foreign_capture': proof['source']['collected_at'] = '2020-01-01T00:00:00Z'
    elif change == 'missing_inventory':
        value.r.facts[:] = [row for row in value.r.facts if not
                           (row['key'] == 'inventory.collection_files' and row['value']['path'] == MAIN)]
    elif change == 'changed_hash': proof['source']['sha256'] = 'f' * 64
    else: rows.remove(proof)
    assert WEB not in scripts(value)


def test_readiness_contract_projection_contains_no_logs_or_commands_to_execute():
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(PROBE.encode()))}):
        rows, _ = parse(PROBE, 'startup', source=MAIN)
    contract, = [row for row in values(rows, 'sas.startup.statements') if row['kind'] == 'readiness_success_contract']
    assert contract['logs_read'] is False and contract['runtime_executed'] is False
    assert contract['text'] == ''


@pytest.mark.parametrize('failure', [False, True])
def test_actual_docx_retains_earlier_service_and_only_proved_successor(tmp_path, failure):
    value = data(wrapper=WRAPPER.replace('is_server_up;', 'return 1;\nis_server_up;', 1) if failure else WRAPPER)
    report = tmp_path/'services.docx'
    generate_report(value.r.bundle, report)
    with ZipFile(report) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    tables = [table for table in root.findall('.//w:tbl', NS)
              if [text_of(cell) for cell in table.find('w:tr', NS).findall('w:tc', NS)]
              == ['Service Type', 'Script Location', 'Operands', 'Run As', 'Depends On']]
    displayed = {text_of(row.findall('w:tc', NS)[1]) for table in tables for row in table.findall('w:tr', NS)[1:]}
    assert METADATA in displayed
    assert (WEB in displayed) is not failure
