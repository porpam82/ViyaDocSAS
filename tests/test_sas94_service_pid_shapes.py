"""Bounded generated PID probes describe configured services, never live health."""
import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_service_flow import PID_BLOCK
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, RAW, SPAWNER, WEB, model, scripts


OUTPUT = '''Logmsg=log_message
log_message()
{
echo "$*"
}
'''
DIAGNOSTIC = '''if [ -r "$WEB_DIR/bin/server.pid" ]; then
pid=`cat "$WEB_DIR/bin/server.pid"`
kill -0 $pid >/dev/null 2>&1
if [ "$?" -eq 0 ]; then
$Logmsg "$SERVICE_UP"
else
$Logmsg "$SERVICE_DOWN"
fi
else
$Logmsg "$SERVICE_DOWN"
fi
'''


def data(diagnostic=DIAGNOSTIC, *, after=None, output=OUTPUT, before=False):
    command = '"$WEB_DIR/bin/httpdctl" $STARTCMD'
    raw = RAW.replace(command, diagnostic+command if before else command+'\n'+diagnostic)
    raw = raw.replace('start_web;\nreturn 0;', 'start_web;\n'+(after or SPAWNER+' start')+'\nreturn 0;')
    return model({MAIN:output+raw+DISPATCH})


def test_post_start_log_only_probe_keeps_later_unconditional_service():
    rows = declared_startup_rows(data(), 'node-a')
    assert scripts(rows) == {WEB, SPAWNER}
    assert all(row['script']['runtime_executed'] is False for row in rows)


@pytest.mark.parametrize('change', ['other_pid','different_read','kill_signal','side_effect',
                                  'unknown_helper','overridden_cat','overridden_echo','before_start'])
def test_pid_diagnostics_need_exact_same_service_prior_start_and_output_only_branches(change):
    diagnostic = DIAGNOSTIC
    output = OUTPUT
    if change == 'other_pid': diagnostic = diagnostic.replace('$WEB_DIR/bin/server.pid','/other/server.pid')
    elif change == 'different_read': diagnostic = diagnostic.replace('cat "$WEB_DIR/bin/server.pid"','cat "/other/server.pid"')
    elif change == 'kill_signal': diagnostic = diagnostic.replace('kill -0','kill -9')
    elif change == 'side_effect': diagnostic = diagnostic.replace('$Logmsg "$SERVICE_UP"','STARTCMD=stop')
    elif change == 'unknown_helper': output = output.replace('echo "$*"','unknown_command')
    elif change == 'overridden_cat': output += 'cat()\n{\nunknown_command\n}\n'
    elif change == 'overridden_echo': output += 'echo()\n{\nunknown_command\n}\n'
    rows = declared_startup_rows(data(diagnostic,output=output,before=change=='before_start'), 'node-a')
    assert SPAWNER not in scripts(rows)
    if change != 'before_start': assert WEB in scripts(rows)


def test_diagnostic_only_probe_does_not_establish_command_success():
    after='if [ "$?" -eq 0 ]; then\n'+SPAWNER+' start\nfi'
    assert scripts(declared_startup_rows(data(after=after), 'node-a')) == {WEB}


def test_postgres_first_line_pid_probe_and_literal_messages_do_not_remove_service():
    block = PID_BLOCK.replace('$WEB_DIR/server.pid','$WEB_DIR/bin/data/postmaster.pid')
    block = block.replace('pid=`cat ', 'pid=`head -n 1 ').replace('return 0','echo "Database is already up"\nreturn 0')
    raw = RAW.replace('"$WEB_DIR/bin/httpdctl" $STARTCMD',block+'echo "Starting database"\n"$WEB_DIR/bin/httpdctl" $STARTCMD')
    assert scripts(declared_startup_rows(model({MAIN:raw+DISPATCH}), 'node-a')) == {WEB}
    for altered in (raw.replace('head -n 1','head -n 2'),
                    raw.replace('echo "Database is already up"','echo "$(unsafe-command)"'),
                    'head()\n{\nunknown_command\n}\n'+raw):
        assert declared_startup_rows(model({MAIN:altered+DISPATCH}), 'node-a') == []


def test_literal_output_clears_command_status_and_never_executes_interpolation(tmp_path):
    marker=tmp_path/'must-not-exist'
    raw = RAW.replace('start_web;\nreturn 0;',
                      'start_web;\necho "Progress"\nif [ "$?" -eq 0 ]; then\n'+SPAWNER+' start\nfi\nreturn 0;')
    assert scripts(declared_startup_rows(model({MAIN:raw+DISPATCH}), 'node-a')) == {WEB}
    raw = RAW.replace('start_web;', 'echo "$(touch '+str(marker)+')"\nstart_web;')
    assert declared_startup_rows(model({MAIN:raw+DISPATCH}), 'node-a') == []
    assert not marker.exists()


def test_broker_pid_is_bound_to_its_known_component_root_above_bin():
    broker = '/synthetic/Lev9/Web/activemq/bin/activemq'
    raw = RAW.replace('$LEVELDIR/Web/WebServer', '$LEVELDIR/Web/activemq')
    raw = raw.replace('bin/httpdctl', 'bin/activemq')
    block = PID_BLOCK.replace('$WEB_DIR/server.pid', '$WEB_DIR/data/activemq.pid')
    raw = raw.replace('"$WEB_DIR/bin/activemq" $STARTCMD', block+'"$WEB_DIR/bin/activemq" $STARTCMD')
    assert scripts(declared_startup_rows(model({MAIN:raw+DISPATCH}, {broker:'b'*64}), 'node-a')) == {broker}
    for other in ('/foreign/activemq.pid', '$WEB_DIR/../other/activemq.pid'):
        altered = raw.replace('$WEB_DIR/data/activemq.pid', other)
        assert not declared_startup_rows(model({MAIN:altered+DISPATCH}, {broker:'b'*64}), 'node-a')
