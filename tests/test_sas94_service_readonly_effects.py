"""Vendor Web bookkeeping cannot change configured membership or prove health."""
import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, ROOT, SPAWNER, model, scripts


INSTANCE = ROOT + '/Web/WebAppServer/SASServer7_2/bin/tcruntime-ctl.sh'
OTHER = ROOT + '/Web/WebAppServer/SASServer13_4/bin/tcruntime-ctl.sh'
TIMESTAMP = 'echo `date` - $(basename "$0") $STARTCMD >> "$APP_DIR/$INSTANCE/$APP_CMD_LOG"'
COMMAND = '"$APP_DIR/$INSTANCE/$APP_CMD" $STARTCMD >> "$APP_DIR/$INSTANCE/$APP_CMD_LOG" 2>&1'
MARKERS = '''if [ -r "$APP_DIR/$INSTANCE/logs/server.log" ]; then
MYMARK=`cat $APP_DIR/$INSTANCE/logs/server.log | wc -l`
MYMARK=`expr $MYMARK + 1`
ROLLMARK=`ls -l $APP_DIR/$INSTANCE/logs/server.log`
ROLLMARK=`echo $ROLLMARK | tr -s ' ' | cut -d ' ' -f 5`
else
MYMARK=1
ROLLMARK=0
fi
'''
READINESS = '''if [ "$?" -ne 0 ]; then
return 1;
else
RETRY_SERIES="2 3"
MATCH=
for st in $RETRY_SERIES
do
if [ ! -r "$APP_DIR/$INSTANCE/logs/server.log" ]; then
return 1
fi
ROLLCHK=`ls -l $APP_DIR/$INSTANCE/logs/server.log`
ROLLCHK=`echo $ROLLCHK | tr -s ' ' | cut -d ' ' -f 5`
if [ $ROLLCHK -lt $ROLLMARK ]; then
MYMARK=1
fi
ROLLMARK=$ROLLCHK
$TAIL +${MYMARK} $APP_DIR/$INSTANCE/logs/server.log | $GREP "Server startup in .* milliseconds" >/dev/null 2>&1 ;
if [ "$?" -eq 0 ]; then
MATCH=yes
break;
else
sleep $st;
fi
done
if [ -z "$MATCH" ]; then
return 1
fi
return 0
fi
'''
CASE = '''case "$INSTANCE" in
SASServer13_*)
'''+TIMESTAMP+'\n'+COMMAND+'''
rc=$?
if [ $rc -ne 0 ]; then
return 1;
fi
return 0;
;;
esac
'''
CONTROLLER = '''LEVELDIR=/synthetic/Lev9
APP_DIR=$LEVELDIR/Web/WebAppServer
APP_CMD=bin/tcruntime-ctl.sh
APP_CMD_LOG=logs/control.log
STARTCMD=start
GREP="grep -a"
TAIL="tail -n "
INSTANCES=`cd "$APP_DIR"; echo SASServer*`
start_instance()
{
if [ -x "$APP_DIR/$INSTANCE/$APP_CMD" ]; then
'''+CASE+MARKERS+TIMESTAMP+'\n'+COMMAND+'\n'+READINESS+'''fi
return 1;
}
start_servers()
{
for INSTANCE in $INSTANCES
do
start_instance;
done
'''+SPAWNER+''' start
}
'''


def data(raw=CONTROLLER, files=None):
    return model({MAIN: raw+DISPATCH}, files or {INSTANCE:'b'*64, SPAWNER:'c'*64})


def test_web_log_bookkeeping_preserves_service_and_unconditional_sibling_without_reading_logs():
    rows = declared_startup_rows(data(), 'node-a')
    assert scripts(rows) == {INSTANCE, SPAWNER}
    assert all(row['script']['runtime_executed'] is False for row in rows)


def test_single_prefix_case_uses_captured_instance_only():
    rows = declared_startup_rows(data(files={INSTANCE:'b'*64,OTHER:'d'*64,SPAWNER:'c'*64}), 'node-a')
    assert scripts(rows) == {INSTANCE, OTHER, SPAWNER}


def test_readonly_effects_do_not_prove_success_for_a_later_conditional_service():
    raw = CONTROLLER.replace(SPAWNER+' start', 'if [ "$?" -eq 0 ]; then\n'+SPAWNER+' start\nfi')
    assert scripts(declared_startup_rows(data(raw), 'node-a')) == {INSTANCE}


@pytest.mark.parametrize('transfer', ['break', 'continue', 'break 2', 'continue 2', 'break $LEVELS'])
def test_helper_loop_transfer_cannot_escape_into_caller_instance_loop(transfer):
    raw = CONTROLLER.replace(COMMAND+'\n'+READINESS, COMMAND+'\n'+transfer+'\n'+READINESS)
    raw = raw.replace('start_instance;\ndone\n'+SPAWNER+' start', 'start_instance;\n'+SPAWNER+' start\ndone')
    assert SPAWNER not in scripts(declared_startup_rows(data(raw), 'node-a'))


@pytest.mark.parametrize('observation', [TIMESTAMP,
    'ROLLCHK=`ls -l $APP_DIR/$INSTANCE/logs/server.log`',
    '$TAIL +${MYMARK} $APP_DIR/$INSTANCE/logs/server.log | $GREP "Server startup in .* milliseconds" >/dev/null 2>&1',
    'rc=$?', 'sleep $st'])
def test_every_observation_clears_previous_start_exit_status(observation):
    raw = CONTROLLER.replace(CASE, '').replace(MARKERS, '').replace(READINESS, observation+'\n')
    raw = raw.replace('fi\nreturn 1;\n}', 'fi\n}')
    raw = raw.replace(SPAWNER+' start', 'if [ "$?" -eq 0 ]; then\n'+SPAWNER+' start\nfi')
    assert scripts(declared_startup_rows(data(raw), 'node-a')) == {INSTANCE}


@pytest.mark.parametrize('statement', ['unknown_command', 'eval "$HOOK"', '. /unknown/helper.sh',
                                      'STARTCMD=stop', 'INSTANCE=other', 'PATH=/other',
                                      'MYMARK=`unknown_command`', 'exit 0'])
def test_entire_helper_is_checked_after_uncertain_returns(statement):
    raw = CONTROLLER.replace('return 1\nfi\nROLLCHK=', 'return 1\nfi\n'+statement+'\nROLLCHK=', 1)
    assert SPAWNER not in scripts(declared_startup_rows(data(raw), 'node-a'))


@pytest.mark.parametrize('name', ['cat','wc','expr','ls','echo','tr','cut','tail','grep','date','basename','sleep','test'])
def test_overridden_commands_are_never_treated_as_readonly(name):
    raw = name+'()\n{\nunknown_command\n}\n'+CONTROLLER
    assert SPAWNER not in scripts(declared_startup_rows(data(raw), 'node-a'))


@pytest.mark.parametrize('name', ['MYMARK','ROLLMARK','ROLLCHK','rc','st','MATCH','RETRY_SERIES'])
def test_runtime_writes_cannot_overwrite_caller_selection(name):
    raw = name+'=/captured\n'+CONTROLLER
    assert SPAWNER not in scripts(declared_startup_rows(data(raw), 'node-a'))


@pytest.mark.parametrize('old,new', [
    ('GREP="grep -a"', 'GREP="unknown_command"'),
    ('TAIL="tail -n "', 'TAIL="tail; unknown_command"'),
    ('GREP="grep -a"', 'if [ "$ENABLED" = "yes" ]; then\nGREP="grep -a"\nfi'),
    ('TAIL="tail -n "', 'dormant()\n{\nTAIL="tail -n "\n}'),
    ('logs/server.log', '../../../foreign/server.log'),
    ('APP_CMD_LOG=logs/control.log', 'APP_CMD_LOG=../../foreign/control.log'),
    ('SASServer13_*)', 'SASServer13_*)\n;;\nSASServer7_*)'),
    ('case "$INSTANCE" in', 'case "$UNBOUND" in'),
    ('fi\nreturn 1;\n}', 'fi\n;;\nreturn 1;\n}'),
])
def test_unbound_commands_paths_and_case_constructs_do_not_release_later_membership(old,new):
    assert SPAWNER not in scripts(declared_startup_rows(data(CONTROLLER.replace(old,new)), 'node-a'))


def test_supported_platform_command_bindings_are_selected_by_configured_ostype():
    platform = '''OSTYPE=linux
case "$OSTYPE" in
linux|rhel)
GREP="grep -a"
TAIL="tail -n "
;;
aix)
GREP="grep"
TAIL="/usr/bin/tail -n "
;;
*)
exit 1
;;
esac'''
    raw = CONTROLLER.replace('GREP="grep -a"\nTAIL="tail -n "', platform)
    assert scripts(declared_startup_rows(data(raw), 'node-a')) == {INSTANCE, SPAWNER}
