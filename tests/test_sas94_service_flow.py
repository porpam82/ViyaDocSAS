"""Configured startup paths distinguish enablement from transient health."""
from copy import deepcopy

import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, RAW, ROOT, SPAWNER, WEB, model, scripts
from tests.test_sas94_shell_files import parse, values


def test_successful_child_status_branch_preserves_later_configured_service():
    raw=RAW.replace('start_web;\nreturn 0;', 'start_web;\nif [ "$?" -eq 0 ]; then\n:\nelse\nreturn 1;\nfi\n'+SPAWNER+' start\nreturn 0;')
    rows=declared_startup_rows(model({MAIN:raw+DISPATCH}),'node-a')
    assert scripts(rows)=={WEB,SPAWNER}
    assert all(row['script']['membership_basis']=='configured_successful_start_path' for row in rows)
    assert all(row['script']['runtime_executed'] is False for row in rows)


@pytest.mark.parametrize('interruption',['echo altered-status', 'OTHER=value', 'unrelated_command', 'read OTHER', 'unset OTHER'])
def test_overwritten_or_unrelated_status_cannot_qualify_later_start(interruption):
    raw=RAW.replace('start_web;\nreturn 0;', 'start_web;\n'+interruption+'\nif [ "$?" -eq 0 ]; then\n:\nelse\nreturn 1;\nfi\n'+SPAWNER+' start\nreturn 0;')
    assert scripts(declared_startup_rows(model({MAIN:raw+DISPATCH}),'node-a'))=={WEB}


def test_missing_or_negative_executable_observation_does_not_establish_membership():
    for value in (None,False):
        data=model()
        child=next(f for f in data.r.facts if f.get('key')=='inventory.collection_files' and f['value']['path']==WEB)
        child['value']['executable_by_collector']=value
        assert declared_startup_rows(data,'node-a')==[]


PID_BLOCK='''if [ -r "$WEB_DIR/server.pid" ]; then
pid=`cat "$WEB_DIR/server.pid"`
kill -0 $pid >/dev/null 2>&1
if [ $? -eq 0 ]; then
return 0
fi
fi
'''


def test_same_service_pid_short_circuit_preserves_configured_start_without_reading_pid():
    raw=RAW.replace('"$WEB_DIR/bin/httpdctl" $STARTCMD',PID_BLOCK+'"$WEB_DIR/bin/httpdctl" $STARTCMD')
    # httpdctl lives in bin; its PID probe must be bound inside that control
    # directory for this generic fixture, without guessing an application's root.
    raw=raw.replace('$WEB_DIR/server.pid','$WEB_DIR/bin/server.pid')
    rows=declared_startup_rows(model({MAIN:raw+DISPATCH}),'node-a')
    assert scripts(rows)=={WEB}


@pytest.mark.parametrize('replacement',['/different/server.pid', '$UNKNOWN/server.pid'])
def test_other_service_or_unresolved_pid_probe_does_not_qualify_start(replacement):
    block=PID_BLOCK.replace('$WEB_DIR/server.pid',replacement)
    raw=RAW.replace('"$WEB_DIR/bin/httpdctl" $STARTCMD',block+'"$WEB_DIR/bin/httpdctl" $STARTCMD')
    assert declared_startup_rows(model({MAIN:raw+DISPATCH}),'node-a')==[]


def test_pid_probe_parser_requires_exact_non_destructive_probe_shape():
    source='start_servers()\n{\n'+PID_BLOCK+WEB+' start\n}\n'+DISPATCH
    facts,_=parse(source,'startup',source=MAIN)
    assert any(r.get('kind')=='runtime_pid_guard' for r in values(facts,'sas.startup.statements'))
    for altered in (source.replace('kill -0','kill -9'),source.replace('pid=`cat "$WEB_DIR/server.pid"`','pid=`cat "/other/file"`')):
        facts,_=parse(altered,'startup',source=MAIN)
        assert not any(r.get('kind')=='runtime_pid_guard' for r in values(facts,'sas.startup.statements'))


@pytest.mark.parametrize('variable,usage', [
    ('SLOGNAME', 'action'), ('LOGDIR', 'root'), ('SERVER_UP', 'action'),
    ('SERVER_PID_FILE', 'root'), ('SCONTEXT', 'root'), ('MATCH', 'action'),
    ('st', 'action'), ('SERVER_PID', 'action'), ('CHKLOG', 'root'),
    ('MATCH_TIME', 'action'),
])
def test_readiness_success_cannot_reuse_inherited_selection_values(variable, usage):
    from tests.test_sas94_service_startup_success import METADATA, WRAPPER, data
    original = 'start' if usage == 'action' else WEB.rsplit('/', 1)[0]
    invocation = WEB + ' $' + variable if usage == 'action' else '$' + variable + '/httpdctl start'
    raw = WRAPPER.replace('LEVELDIR=/synthetic/Lev9',
                          'LEVELDIR=/synthetic/Lev9\n' + variable + '=' + original)
    raw = raw.replace(WEB + ' start', invocation)
    # Probe parameters and its internal PID/log-match variables are shell
    # globals. A recognized return-success path cannot restore their old values.
    assert scripts(declared_startup_rows(data(wrapper=raw), 'node-a')) == {METADATA}


@pytest.mark.parametrize('statement', ['LEVELDIR=/other', 'STARTCMD=stop', 'unset LEVELDIR', 'read STARTCMD'])
def test_readiness_does_not_erase_preceding_root_or_action_mutation(statement):
    from tests.test_sas94_service_startup_success import METADATA, WRAPPER, data
    raw = WRAPPER.replace('SLOGNAME="MetadataServer"', statement + '\nSLOGNAME="MetadataServer"')
    assert scripts(declared_startup_rows(data(wrapper=raw), 'node-a')) == {METADATA}
