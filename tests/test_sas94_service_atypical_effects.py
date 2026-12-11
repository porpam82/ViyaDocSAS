"""Exact PID/log helper effects do not fabricate readiness or runtime values."""
import os
from unittest.mock import patch

import pytest

from tests.test_sas94_service_startup_success import METADATA, WRAPPER, scripts
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, WEB, model


ATYPICAL = '''GREP="grep -a"
RETRY_SERIES="2 3"
is_atypical_server_up()
{
if [ "$SCONTEXT" != "NULL" ];
then
CHKLOG="$SCONTEXT_$SLOGNAME.log"
else
CHKLOG="$SLOGNAME.log"
fi
MATCH=
for st in $RETRY_SERIES
do
sleep $st
$GREP "$SERVER_UP" "$LOGDIR/$CHKLOG" > /dev/null 2>&1
if [ "$?" -eq 0 ];
then
{
if [ -f $SERVER_PID_FILE ];
then
{
pid=`cat $SERVER_PID_FILE`
kill -0 $pid >/dev/null 2>&1
if [ $? -eq 0 ]; then
return 1;
else
return 0;
fi
}
else
continue;
fi
}
fi
done
return 0;
}
'''
UNCONDITIONAL = WRAPPER.replace('is_server_up;', 'is_atypical_server_up;').replace(
    'if [ "$?" -eq 0 ]; then\n'+WEB+' start\nfi', WEB+' start')


def data(probe=ATYPICAL, wrapper=UNCONDITIONAL, byte_count=None):
    raw = probe+wrapper+DISPATCH
    with patch.dict(os.environ, {'S94_SOURCE_BYTES':str(len(raw.encode()) if byte_count is None else byte_count)}):
        return model({MAIN:raw}, {METADATA:'b'*64, WEB:'c'*64})


def test_readonly_atypical_helper_preserves_only_unconditional_sibling():
    assert scripts(data()) == {METADATA, WEB}
    guarded = WRAPPER.replace('is_server_up;', 'is_atypical_server_up;')
    assert scripts(data(wrapper=guarded)) == {METADATA}


@pytest.mark.parametrize('old,new', [
    ('kill -0', 'kill -9'), ('cat $SERVER_PID_FILE', 'cat /foreign/server.pid'),
    ('sleep $st', 'unknown_command'), ('MATCH=', 'MATCH=\nSTARTCMD=stop'),
    ('continue;', 'continue 2;'), ('return 0;\n}', 'return 0;\n. /foreign/source.sh\n}'),
    ('GREP="grep -a"', 'GREP="unknown-command"'),
])
def test_modified_probe_is_never_assumed_readonly(old, new):
    assert scripts(data(probe=ATYPICAL.replace(old,new))) == {METADATA}


@pytest.mark.parametrize('name', ['cat','kill','grep','sleep','test'])
def test_overridden_atypical_probe_commands_block_caller(name):
    assert WEB not in scripts(data(probe=name+'()\n{\nunknown_command\n}\n'+ATYPICAL))


@pytest.mark.parametrize('name', ['CHKLOG','MATCH','st','pid'])
def test_atypical_global_writes_cannot_restore_caller_selection(name):
    assert WEB not in scripts(data(probe=name+'=/before\n'+ATYPICAL))


@pytest.mark.parametrize('old,new', [
    ('LOGDIR="$METADATA_SERVER_LOGS"', 'LOGDIR=/foreign/logs'),
    ('SERVER_PID_FILE="$METADATA_SERVER_DIR/server.pid"', 'SERVER_PID_FILE=/foreign/server.pid'),
    ('SCONTEXT="$METADATA_SERVER_CONTEXT"', 'SCONTEXT="$METADATA_SERVER_CONTEXT"\nunknown_command'),
])
def test_same_service_parameters_and_unknown_effects_remain_required(old,new):
    assert scripts(data(wrapper=UNCONDITIONAL.replace(old,new))) == {METADATA}


def test_complete_original_bytes_and_exact_contract_are_required():
    assert scripts(data(byte_count=999999)) == {METADATA}
    value = data()
    contract = next(row for row in value.r.inventory['startup_statements']
                    if row.get('kind') == 'readiness_effects_contract')
    assert contract['logs_read'] is False and contract['runtime_executed'] is False
    contract['written_variables'] = []
    assert scripts(value) == {METADATA}
