"""Generated OS choices use captured literals; hostname bindings stay PID-only."""
import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_service_flow import PID_BLOCK
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, ROOT, WEB, WHEN, model, scripts


BROKER = ROOT+'/Web/activemq/bin/activemq'
CHOICE = '''if [ "$OSTYPE" = "zos" ];
then
PIDFILE="$BROKER_DIR/data/activemq-${SHOSTNAMEZOS}.pid"
else
PIDFILE="$BROKER_DIR/data/activemq-${SHOSTNAMEUNX}.pid"
fi
'''
RAW = '''LEVELDIR=/synthetic/Lev9
OSTYPE=rhel
SHOSTNAMEUNX=`hostname`
SHOSTNAMEZOS=`uname -n`
BROKER_DIR=$LEVELDIR/Web/activemq
BROKER_CMD=$BROKER_DIR/bin/activemq
STARTCMD=start
start_broker()
{
if [ -x "$BROKER_CMD" ]; then
'''+CHOICE+PID_BLOCK.replace('$WEB_DIR/server.pid','$PIDFILE')+'''"$BROKER_CMD" $STARTCMD
if [ "$?" -ne 0 ]; then
return 1;
else
return 0;
fi
fi
return 1;
}
start_servers()
{
start_broker;
if [ "$?" -eq 0 ]; then
'''+WEB+''' start
fi
}
'''


def data(raw=RAW, *, facts=True):
    observations = [{'key':key,'value':value,'host':'node-a','status':'confirmed','evidence_class':'live_system',
                     'source':{'command':command,'sha256':digest*64,'collected_utc':WHEN,'line':1}}
                    for key, command, value, digest in (
                        ('system.hostname',['uname','-n'],'machine-a.example.test','c'),
                        ('system.short_hostname',['hostname','-s'],'machine-a','d'))] if facts else []
    return model({MAIN:raw+DISPATCH}, {BROKER:'b'*64,WEB:'d'*64}, extra_facts=observations)


@pytest.mark.parametrize('platform',['rhel','linux','zos'])
def test_exact_os_pid_choice_uses_original_kernel_hostname(platform):
    rows = declared_startup_rows(data(RAW.replace('OSTYPE=rhel','OSTYPE='+platform)), 'node-a')
    assert scripts(rows) == {BROKER,WEB}
    broker = next(row for row in rows if row['script']['value']==BROKER)
    assert any(source.get('command')==['uname','-n'] for source in broker['script']['sources'])


@pytest.mark.parametrize('old,new', [
    ('OSTYPE=rhel','OSTYPE=$UNKNOWN'),
    ('SHOSTNAMEUNX=`hostname`','SHOSTNAMEUNX=`hostname -f`'),
    ('SHOSTNAMEUNX=`hostname`','SHOSTNAMEUNX=`unknown_command`'),
    ('SHOSTNAMEUNX=`hostname`','SHOSTNAMEUNX=`hostname`\nSHOSTNAMEUNX=other'),
    ('PIDFILE="$BROKER_DIR/data/activemq-${SHOSTNAMEUNX}.pid"','PIDFILE="/other/activemq-${SHOSTNAMEUNX}.pid"'),
    ('PIDFILE="$BROKER_DIR/data/activemq-${SHOSTNAMEUNX}.pid"',"PIDFILE='$BROKER_DIR/data/activemq-${SHOSTNAMEUNX}.pid'"),
    ('PIDFILE="$BROKER_DIR/data/activemq-${SHOSTNAMEUNX}.pid"','STARTCMD=stop'),
])
def test_unproven_or_modified_pid_choices_do_not_qualify_broker(old,new):
    assert not declared_startup_rows(data(RAW.replace(old,new)), 'node-a')


@pytest.mark.parametrize('name',['hostname','uname'])
def test_kernel_hostname_command_overrides_are_not_executed_or_trusted(name):
    assert not declared_startup_rows(data(name+'()\n{\nunknown_command\n}\n'+RAW), 'node-a')


def test_missing_original_hostname_capture_is_not_filled_from_report_identity():
    assert not declared_startup_rows(data(facts=False), 'node-a')


@pytest.mark.parametrize('key,value', [('platform', True), ('end_line', None), ('end_line', 999999),
                                      ('runtime_executed', True)])
def test_changed_platform_projection_does_not_supply_a_pid_path(key, value):
    current = data()
    next(row for row in current.r.inventory['startup_statements'] if row.get('kind')=='platform_choice_assignment')[key] = value
    assert not declared_startup_rows(current, 'node-a')


def test_pid_hostname_annotation_cannot_supply_control_path():
    raw = RAW.replace('BROKER_CMD=$BROKER_DIR/bin/activemq','BROKER_CMD=$BROKER_DIR/$SHOSTNAMEUNX/activemq')
    assert not declared_startup_rows(data(raw), 'node-a')


def test_global_literal_platform_command_choice_keeps_only_selected_path():
    select = '''OSTYPE=linux
if [ "$OSTYPE" = "aix" ];
then
SERVICE_CMD=/unavailable/aix-control.sh
else
SERVICE_CMD='''+WEB+'''
fi
start_servers()
{
$SERVICE_CMD start
}
'''
    assert scripts(declared_startup_rows(data(select), 'node-a')) == {WEB}
    wrapped = select.replace('if [ "$OSTYPE" = "aix" ];','if [ "$UNBOUND" = "yes" ]; then\nif [ "$OSTYPE" = "aix" ];').replace('fi\nstart_servers','fi\nfi\nstart_servers')
    assert not declared_startup_rows(data(wrapped), 'node-a')
    opposite = select.replace('if [ "$OSTYPE" = "aix" ];','if [ "$UNBOUND" = "yes" ]; then\nif [ "$OSTYPE" = "aix" ];').replace('fi\nstart_servers','fi\nelse\nstart_servers').replace('}\n','}\nfi\n')
    assert not declared_startup_rows(data(opposite), 'node-a')
