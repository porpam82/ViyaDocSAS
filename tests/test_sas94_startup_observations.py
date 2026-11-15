"""Startup source observations are not installed-service or runtime assertions."""
from pathlib import Path
import json
import shutil

import pytest

from tests.test_sas94_shell_files import parse, values


SOURCE = '/reference/LevCustom/sas.servers'
REFERENCE = '''LEVELDIR=/reference/LevCustom
SERVERUSER=sas
SASWEBAPPSRV_DIR="$LEVELDIR/Web/WebAppServer"
GEODE_DIR="$LEVELDIR/Web/geode/instances"
dormant()
{
  /reference/not-in-start start
} # Probe
start_servers()
{
SCRIPT_PRE=NO
SCRIPT_MID=YES
MYPATH=/reference/LevCustom
  if [ "$SCRIPT_PRE" = "YES" ];
  then
  {
    if [ -x "$MYPATH/sas.servers.pre" ]; then
      $MYPATH/sas.servers.pre start
    fi
  } # block
  fi
  start_custom;
  if [ "$?" -eq 0 ]; then
    return 0;
  else
    return 1;
  fi
}
TMPLIST=`cd $SASWEBAPPSRV_DIR; /bin/echo SASServer*`
GEODELIST=`cd $GEODE_DIR; /bin/echo *`
. $LEVELDIR/level_env.sh
su "$SERVERUSER" -c "$0 $1"
case "$1" in
start)
start_servers;
;;
esac
'''


@pytest.mark.parametrize('engine', ['gawk', 'busybox'])
def test_condition_and_instance_evidence_survives_without_becoming_membership(engine):
    if not shutil.which(engine):
        pytest.skip('Optional AWK test engine unavailable')
    command = [engine, '--posix'] if engine == 'gawk' else [engine, 'awk']
    rows, _ = parse(REFERENCE, 'startup', executable=command, source=SOURCE)
    statements = values(rows, 'sas.startup.statements')
    assert not values(rows, 'sas.startup.services')
    assert values(rows, 'sas.startup.assessment')[0]['complete'] is False
    for row in rows:
        if row['key'] != 'sas.startup.statements':
            continue
        original = REFERENCE.splitlines()[row['source']['line'] - 1].strip()
        assert row['value']['text'] in original
        assert row['source']['file'] == SOURCE
    call = next(s for s in statements if s['text'] == 'start_custom;')
    assert call['function'] == 'start_servers'
    guard = next(s for s in statements if s['kind'] == 'file_guard')
    assert guard['test'] == '-x' and guard['condition_evaluated'] is False
    assert guard['path_expression'] == '$MYPATH/sas.servers.pre'
    assert any(s['text'] == 'SCRIPT_PRE=NO' for s in statements)
    assert any(s['kind'] == 'condition' and s['left_expression'] == '$SCRIPT_PRE' for s in statements)
    enumerations = [s for s in statements if s['kind'] == 'instance_enumeration']
    assert {s['pattern'] for s in enumerations} == {'*', 'SASServer*'}
    assert all(not s['enumeration_executed'] and s['function'] == '' for s in enumerations)
    identity = next(s for s in statements if s['kind'] == 'controller_identity_switch')
    assert not identity['effective_child_identity_verified']
    assert identity['scope'] == 'controller_intent_only'
    assert any(s['kind'] == 'source_reference' and not s['source_executed'] for s in statements)


def test_unknown_substitutions_arguments_and_secrets_are_not_exported_or_executed(tmp_path):
    marker = tmp_path / 'must-not-execute'
    raw = REFERENCE + f'''
TMPLIST=`cd $SASWEBAPPSRV_DIR; /bin/echo SASServer*; touch {marker}`
MYPATH=$(touch {marker})
if [ -x "$(touch {marker})" ]; then
fi
. /path/unknown --argument FORBIDDEN_SOURCE_ARG
su "$SERVERUSER" -c "echo FORBIDDEN_SU_ARG"
SCRIPT_MID=SECRET_SENTINEL
PASSWORD=PRIVATE_SENTINEL
'''
    rows, text = parse(raw, 'startup', source=SOURCE)
    assert not marker.exists()
    assert all(s not in text for s in ('must-not-execute', 'FORBIDDEN_', 'SECRET_SENTINEL', 'PRIVATE_SENTINEL'))
    assert len([s for s in values(rows, 'sas.startup.statements') if s['kind'] == 'instance_enumeration']) == 2
    assert not values(rows, 'sas.startup.services')


@pytest.mark.parametrize('name,helper_count', [('sas.servers', 5), ('sas.servers.pre', 20), ('sas.servers.mid', 6)])
def test_supplied_laboratory_sources_keep_actual_function_scope(name, helper_count):
    path = Path(__file__).resolve().parents[1] / 'cases/sas94' / name
    if not path.exists():
        pytest.skip('Private laboratory input is not distributed with the source checkout')
    rows, _ = parse(path.read_bytes(), 'startup', source=str(path))
    statements = values(rows, 'sas.startup.statements')
    calls = [s['text'] for s in statements if s['function'] == 'start_servers'
             and s['kind'] == 'call_or_control' and s['text'].startswith('start_')]
    assert len(calls) == helper_count
    assert 'start_remote_services;' not in calls
    assert 'start_deployment_testsrv;' not in calls
    assert not values(rows, 'sas.startup.services')
    assert values(rows, 'sas.startup.assessment')[0]['complete'] is False
    switches = [s for s in statements if s['kind'] == 'controller_identity_switch']
    assert len(switches) == 1 and switches[0]['function'] == ''
    if name == 'sas.servers.mid':
        assert len([s for s in statements if s['kind'] == 'function']) == 19
        assert {s['pattern'] for s in statements if s['kind'] == 'instance_enumeration'} == {'SASServer*', '*'}
    if name == 'sas.servers':
        assert any(s['text'] == 'SCRIPT_MID=YES' and s['function'] == 'start_servers' for s in statements)
        assert any(s['text'] == 'return 1;' and s['function'] == 'start_servers' for s in statements)


def test_all_three_real_controllers_survive_portable_collection(tmp_path):
    from tests.test_sas94_shell_entry import run, package, tools_path
    source = Path(__file__).resolve().parents[1] / 'cases/sas94'
    names = ('sas.servers', 'sas.servers.pre', 'sas.servers.mid')
    if not all((source / n).exists() for n in names):
        pytest.skip('Private laboratory input is not distributed with the source checkout')
    config = tmp_path / 'configuration/LevCustom'
    config.mkdir(parents=True)
    for name in names:
        shutil.copyfile(source / name, config / name)
    result, destination = run(tmp_path, '--roles', 'auto', '--config-root', config,
                              '--skip-sas', tools=tools_path(tmp_path, optional=('sha256sum',)), timeout=90)
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(destination)
    assert archives and bundle['package_verification']['verified']
    entries = [json.loads(s) for s in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    assert all(any(e['path'] == str(config / n) and e['collected_content'] and e['sha256']
                   and e['status'] == 'partial' for e in entries) for n in names)
    statements = bundle['inventories']['startup_statements']
    assert any(s['kind'] == 'instance_enumeration' for s in statements)
    assert any(s['kind'] == 'file_guard' for s in statements)
    assert not bundle['inventories'].get('startup_services')
