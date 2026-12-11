"""Captured instance scripts qualify declarations without executing a loop."""
from copy import deepcopy

import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, ROOT, model, scripts
from tests.test_sas94_shell_files import parse, values


MID = ROOT + '/sas.servers.mid'
INSTANCE = ROOT + '/Web/WebAppServer/SASServer8_3/bin/tcruntime-ctl.sh'
OTHER = ROOT + '/Web/WebAppServer/SASServer9_2/bin/tcruntime-ctl.sh'
CONTROLLER = '''LEVELDIR=/synthetic/Lev9
SASWEBAPPSRV_DIR="$LEVELDIR/Web/WebAppServer"
SASWEBAPPSRV_CMD="bin/tcruntime-ctl.sh"
STARTCMD=start
start_instance()
{
if [ -x "$SASWEBAPPSRV_DIR/$INSTANCE/$SASWEBAPPSRV_CMD" ]; then
"$SASWEBAPPSRV_DIR/$INSTANCE/$SASWEBAPPSRV_CMD" $STARTCMD
fi
}
start_servers()
{
for INSTANCE in $APPLIST;
do
start_instance;
done
}
TMPLIST=""
TMPLIST=`cd $SASWEBAPPSRV_DIR; /bin/echo SASServer*`
APPLIST=""
for INSTANCE in $TMPLIST;
do
if [ -x "$SASWEBAPPSRV_DIR/$INSTANCE/$SASWEBAPPSRV_CMD" ]; then
APPLIST="$APPLIST $INSTANCE"
fi
done
'''


def instance_model(raw=CONTROLLER, files=None):
    return model({MAIN: 'start_servers()\n{\n' + MID + ' start\n}\n' + DISPATCH,
                  MID: raw + DISPATCH},
                 {INSTANCE: 'b' * 64, OTHER: 'c' * 64} if files is None else files)


def test_captured_configured_instances_expand_literal_loop_without_shell():
    data = instance_model()
    original = deepcopy(data.r.bundle)
    rows = declared_startup_rows(data, 'node-a')
    assert scripts(rows) == {INSTANCE, OTHER}
    assert {row['type']['value'] for row in rows} == {
        'SAS Web Application Server: SASServer8_3', 'SAS Web Application Server: SASServer9_2'}
    for row in rows:
        assert row['script']['existence_verified']
        assert row['script']['membership_established']
        assert not row['script']['highlight']
    assert data.r.bundle == original


def test_other_instance_families_keep_their_actual_scripts_and_labels():
    control = ROOT + '/Web/geode/instances/ins_51515/geode-locator.sh'
    raw = CONTROLLER.replace('/Web/WebAppServer','/Web/geode/instances').replace('bin/tcruntime-ctl.sh','geode-locator.sh').replace('SASServer*','ins_*')
    row, = declared_startup_rows(instance_model(raw, files={control:'b'*64}), 'node-a')
    assert row['script']['value'] == control
    assert row['type']['value'] == 'SAS Cache Locator: ins_51515'


def test_sorted_generated_list_and_no_match_guard_preserve_distinct_instances():
    raw=CONTROLLER.replace('TMPLIST=`cd $SASWEBAPPSRV_DIR; /bin/echo SASServer*`',
        'if [ -x "$SASWEBAPPSRV_DIR" ]; then\nTMPLIST=`cd $SASWEBAPPSRV_DIR; /bin/echo SASServer*`\n'
        'if [ "$TMPLIST" = "*" ]; then TMPLIST=""; fi\nfi')
    raw=raw.replace('APPLIST="$APPLIST $INSTANCE"',
        'if [ "$INSTANCE" = "SASServer8_3" ]; then\nAPPLIST="SASServer8_3 $APPLIST"\n'
        'else\nAPPLIST="$APPLIST $INSTANCE"\nfi')
    assert scripts(declared_startup_rows(instance_model(raw),'node-a'))=={INSTANCE,OTHER}


def test_disabled_list_builder_or_later_reset_cannot_create_membership():
    disabled='ENABLED=NO\n'+CONTROLLER.replace('APPLIST="$APPLIST $INSTANCE"',
        'if [ "$ENABLED" = "YES" ]; then\nAPPLIST="$APPLIST $INSTANCE"\nfi')
    reset=CONTROLLER+'APPLIST=""\n'
    for raw in (disabled,reset):
        assert declared_startup_rows(instance_model(raw),'node-a')==[]


@pytest.mark.parametrize('old,new', [
    ('start_instance;', 'return 0;'),
    ('APPLIST="$APPLIST $INSTANCE"', 'APPLIST="$(unsafe-command)"'),
    ('APPLIST="$APPLIST $INSTANCE"', 'APPLIST="$APPLIST $UNKNOWN"'),
    ('/bin/echo SASServer*', '/bin/ls SASServer*'),
    ('SASWEBAPPSRV_DIR="$LEVELDIR/Web/WebAppServer"', 'SASWEBAPPSRV_DIR="$UNKNOWN/Web/WebAppServer"'),
    ('if [ -x "$SASWEBAPPSRV_DIR/$INSTANCE/$SASWEBAPPSRV_CMD" ]; then', 'if true; then'),
    ('for INSTANCE in $APPLIST;', 'for INSTANCE in $(unsafe-command);'),
])
def test_unsupported_or_unqualified_instance_flow_is_not_promoted(old, new):
    assert declared_startup_rows(instance_model(CONTROLLER.replace(old,new)), 'node-a') == []


def test_missing_foreign_and_historical_instance_files_are_not_promoted():
    data = instance_model(files={INSTANCE:'b'*64})
    assert scripts(declared_startup_rows(data, 'node-a')) == {INSTANCE}
    for change in ('foreign', 'historical', 'time'):
        changed = deepcopy(data)
        fact = next(f for f in changed.r.facts if f.get('key') == 'inventory.collection_files' and f['value']['path'] == INSTANCE)
        if change == 'foreign': fact['scope']['host'] = 'node-b'
        elif change == 'historical': fact['value']['lifecycle'] = 'historical_candidate'
        else: fact['value']['collected_utc'] = '2025-01-01T00:00:00Z'
        assert declared_startup_rows(changed, 'node-a') == []


def test_collector_projects_loop_and_list_links_but_no_arbitrary_shell():
    facts, text = parse(CONTROLLER + DISPATCH, 'startup')
    rows = values(facts, 'sas.startup.statements')
    loop = next(r for r in rows if r.get('kind') == 'instance_loop')
    assert loop['iterator'] == 'INSTANCE' and loop['list_variable'] == 'APPLIST'
    assert loop['loop_executed'] is False
    assert any(r.get('kind') == 'list_member_declaration' for r in rows)
    assert 'unsafe-command' not in text
