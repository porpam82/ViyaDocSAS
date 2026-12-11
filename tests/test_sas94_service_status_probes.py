"""Same-script status probes model the generated successful configuration path."""
import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, ROOT, WEB, model, scripts


CACHE=ROOT+'/Web/geode/instances/cache_7/geode-locator.sh'
GUARD='''CMDSTAT=`$CACHE_DIR/$CACHE_CMD status 2>&1`
if [[ "$CMDSTAT" == *"online"* ]]; then
echo "Cache is already up"
return 0
fi
'''
READINESS='''RETRY_SERIES="2 3"
MATCH=
for st in $RETRY_SERIES
do
CMDSTAT=`$CACHE_DIR/$CACHE_CMD status 2>&1`
if [[ "$CMDSTAT" == *"online"* ]]; then
MATCH=yes
break;
else
echo "waiting $st"
sleep $st;
fi
done
if [ -z "$MATCH" ]; then
echo "Service is still starting"
return 1;
fi
return 0;
'''
CONTROLLER='''LEVELDIR=/synthetic/Lev9
CACHE_DIR=$LEVELDIR/Web/geode/instances/cache_7
CACHE_CMD=geode-locator.sh
STARTCMD=start
start_cache()
{
if [ -x "$CACHE_DIR/$CACHE_CMD" ]; then
'''+GUARD+'''echo "Starting cache"
"$CACHE_DIR/$CACHE_CMD" $STARTCMD
if [ "$?" -ne 0 ]; then
return 1;
else
'''+READINESS+'''fi
fi
return 1;
}
start_servers()
{
start_cache;
'''+WEB+''' start
}
'''


def data(raw=CONTROLLER):
    return model({MAIN:raw+DISPATCH},{CACHE:'b'*64,WEB:'c'*64})


def test_generated_status_guard_and_readiness_preserve_cache_and_next_service_without_execution():
    rows=declared_startup_rows(data(),'node-a')
    assert scripts(rows)=={CACHE,WEB}
    assert all(row['script']['runtime_executed'] is False for row in rows)


@pytest.mark.parametrize('old,new', [
    ('status 2>&1','restart 2>&1'),
    ('CMDSTAT=`$CACHE_DIR/$CACHE_CMD','CMDSTAT=`/different/control.sh'),
    ('*"online"*','*"offline"*'),
    ('echo "Cache is already up"','STARTCMD=stop'),
    ('return 0\nfi','return 1\nfi'),
])
def test_unbound_or_changed_prestart_status_cannot_establish_cache(old,new):
    raw=CONTROLLER.replace(GUARD,GUARD.replace(old,new,1))
    assert declared_startup_rows(data(raw),'node-a')==[]


@pytest.mark.parametrize('old,new', [
    ('RETRY_SERIES="2 3"','RETRY_SERIES="$UNKNOWN"'),
    ('MATCH=yes','MATCH=no'),
    ('status 2>&1','help 2>&1'),
    ('CMDSTAT=`$CACHE_DIR/$CACHE_CMD','CMDSTAT=`/different/control.sh'),
    ('sleep $st','unknown_command'),
    ('return 1;','return 0;'),
    ('return 0;','return 1;'),
    ('MATCH=\n','MATCH=\nSTARTCMD=stop\n'),
])
def test_readiness_changes_never_establish_later_service(old,new):
    raw=CONTROLLER.replace(READINESS,READINESS.replace(old,new,1))
    assert scripts(declared_startup_rows(data(raw),'node-a'))=={CACHE}


@pytest.mark.parametrize('name',['CMDSTAT','RETRY_SERIES','MATCH','st'])
def test_status_probe_writes_cannot_overwrite_inherited_caller_selection(name):
    raw=name+'=/before\n'+CONTROLLER
    assert WEB not in scripts(declared_startup_rows(data(raw),'node-a'))


@pytest.mark.parametrize('name',['echo','sleep','test'])
def test_overridden_probe_commands_are_not_treated_as_readiness(name):
    raw=name+'()\n{\nunknown_command\n}\n'+CONTROLLER
    assert WEB not in scripts(declared_startup_rows(data(raw),'node-a'))


@pytest.mark.parametrize('guard',['if [ "$ENABLED" = "no" ]; then','if [ "$UNKNOWN" = "yes" ]; then'])
def test_readiness_success_requires_every_enclosing_configuration_condition(guard):
    raw='ENABLED=yes\n'+CONTROLLER.replace(READINESS,guard+'\n'+READINESS+'fi\n')
    raw=raw.replace('start_cache;\n'+WEB+' start','start_cache;\nif [ "$?" -eq 0 ]; then\n'+WEB+' start\nfi')
    assert scripts(declared_startup_rows(data(raw),'node-a'))=={CACHE}
