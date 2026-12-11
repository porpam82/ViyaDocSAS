"""Captured guard results can skip absent options without inventing membership."""
from copy import deepcopy
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_shell_files import parse
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, ROOT, WEB, WHEN, model, scripts


OPTIONAL = ROOT + '/Grid/sgmg.sh'
CONTROLLER = '''LEVELDIR=/synthetic/Lev9
GRID_DIR=$LEVELDIR/Grid
GRID_CMD=$GRID_DIR/sgmg.sh
optional_grid()
{
if [ -x "$GRID_CMD" ]; then
unsupported_grid_probe
fi
}
start_servers()
{
optional_grid;
/synthetic/Lev9/Web/WebServer/bin/httpdctl start
}
'''
GUARD_LINE = 6


def observation(path=OPTIONAL, *, result=False, absent=True):
    return {'key':'sas.startup.guard_observation', 'host':'node-a',
            'status':'confirmed', 'evidence_class':'filesystem_observation',
            'source':{'file':MAIN, 'sha256':'a'*64, 'collected_utc':WHEN, 'line':GUARD_LINE},
            'value':{'schema':'startup-guard-observation-v1', 'path':path, 'test':'-x',
                     'negated':False, 'test_result':result, 'absence_verified':absent,
                     'parent_chain_searchable':True, 'symlink_free':True, 'probe_completed':True,
                     'observer':'collector_account', 'content_read':False}}


def data(*records, files=None):
    return model({MAIN:CONTROLLER+DISPATCH}, files or {WEB:'b'*64}, extra_facts=records)


def test_exact_negative_guard_skips_unconfigured_optional_component():
    value = data(observation())
    before = deepcopy(value.r.bundle)
    assert scripts(declared_startup_rows(value, 'node-a')) == {WEB}
    assert value.r.bundle == before
    assert declared_startup_rows(data(), 'node-a') == []


@pytest.mark.parametrize('change', ['wrong_path', 'wrong_test', 'wrong_negation', 'wrong_line',
                                  'wrong_hash', 'wrong_host', 'wrong_capture', 'failed',
                                  'symlink', 'unsearchable', 'incomplete', 'content_read',
                                  'historical', 'unknown_observer', 'string_result'])
def test_negative_observation_requires_exact_completed_guard_binding(change):
    record = observation()
    if change == 'wrong_path': record['value']['path'] += '.other'
    elif change == 'wrong_test': record['value']['test'] = '-f'
    elif change == 'wrong_negation': record['value']['negated'] = True
    elif change == 'wrong_line': record['source']['line'] += 1
    elif change == 'wrong_hash': record['source']['sha256'] = 'f'*64
    elif change == 'wrong_host': record['host'] = 'other'
    elif change == 'wrong_capture': record['source']['collected_utc'] = '2025-01-01T00:00:00Z'
    elif change == 'failed': record['status'] = 'error'
    elif change == 'symlink': record['value']['symlink_free'] = False
    elif change == 'unsearchable': record['value']['parent_chain_searchable'] = False
    elif change == 'incomplete': record['value']['probe_completed'] = False
    elif change == 'content_read': record['value']['content_read'] = True
    elif change == 'unknown_observer': record['value']['observer'] = 'unknown'
    elif change == 'string_result': record['value']['test_result'] = 'false'
    value = data(record)
    if change == 'historical':
        next(fact for fact in value.r.facts if fact['key']=='sas.startup.guard_observation')['source']['lifecycle'] = 'historical_candidate'
    assert declared_startup_rows(value, 'node-a') == []


def test_conflicting_observations_or_present_inventory_never_prove_absence():
    assert declared_startup_rows(data(observation(), observation(result=True, absent=False)), 'node-a') == []
    assert declared_startup_rows(data(observation(), files={WEB:'b'*64, OPTIONAL:'c'*64}), 'node-a') == []
    assert declared_startup_rows(data(observation(), files={WEB:'b'*64, OPTIONAL+'/descendant':'c'*64}), 'node-a') == []


def test_independent_guard_targets_are_not_conflicting_host_scalars():
    other = observation(path=ROOT+'/Other/optional.sh')
    other['source']['line'] = 30
    value = data(observation(), other)
    records = [fact for fact in value.r.facts if fact['key']=='sas.startup.guard_observation']
    assert len(records) == 2 and all(fact['status']=='confirmed' for fact in records)
    assert scripts(declared_startup_rows(value, 'node-a')) == {WEB}
    conflicting = data(observation(), observation(result=True, absent=False))
    assert all(fact['status']=='conflict' for fact in conflicting.r.facts
               if fact['key']=='sas.startup.guard_observation')


def test_collector_permission_failure_is_not_confirmed_absence_for_other_service_account():
    value = data(observation(result=False, absent=False), files={WEB:'b'*64, OPTIONAL:'c'*64})
    captured = next(fact for fact in value.r.facts if fact.get('key')=='inventory.collection_files'
                    and fact.get('value',{}).get('path')==OPTIONAL)
    captured['value']['executable_by_collector'] = False
    assert declared_startup_rows(value, 'node-a') == []
    value.r.facts[:] = [fact for fact in value.r.facts if fact.get('key')!='sas.startup.guard_observation']
    assert declared_startup_rows(value, 'node-a') == []


def test_candidate_projection_is_only_bounded_literal_in_controller_directory(tmp_path):
    destination = tmp_path/'guards.tsv'
    with patch.dict(os.environ, {'S94_STARTUP_GUARDS':str(destination)}):
        parse(CONTROLLER+DISPATCH, 'startup', source=MAIN)
    assert destination.read_text() == f'{GUARD_LINE}\t-x\tfalse\t{OPTIONAL}\n'
    for raw in (CONTROLLER.replace('$LEVELDIR/Grid','/outside/Grid'),
                CONTROLLER.replace('$LEVELDIR/Grid','$UNKNOWN/Grid'),
                CONTROLLER.replace('"$GRID_CMD"',"'$GRID_CMD'"),
                CONTROLLER.replace('$LEVELDIR/Grid','$LEVELDIR/../Grid')):
        destination.write_text('')
        with patch.dict(os.environ, {'S94_STARTUP_GUARDS':str(destination)}):
            parse(raw+DISPATCH, 'startup', source=MAIN)
        assert not destination.read_text()


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_actual_shell_collector_exports_guard_metadata_and_excludes_symlink(tmp_path, content):
    from tests.test_sas94_shell_entry import run, package, tools_path
    level = tmp_path/'configuration/LevCustom'
    level.mkdir(parents=True)
    raw = CONTROLLER.replace(ROOT, str(level)) + DISPATCH
    (level/'sas.servers').write_text(raw)
    control = level/'Web/WebServer/bin/httpdctl'
    control.parent.mkdir(parents=True)
    control.write_text('case "$1" in\nstart)\n:;;\nesac\n')
    control.chmod(0o700)
    # A symlinked ancestor cannot establish absence of this other target.
    (level/'link').symlink_to(level/'absent')
    raw = raw.replace('optional_grid;','if [ -x "'+str(level)+'/link/other.sh" ]; then\n:\nfi\noptional_grid;')
    (level/'sas.servers').write_text(raw)
    local_tools = tools_path(tmp_path, optional=('sha256sum',))
    (local_tools/'ps').unlink()
    (local_tools/'ps').write_text('#!/bin/sh\nexit 0\n')
    (local_tools/'ps').chmod(0o700)
    sas_home = tmp_path/'empty-synthetic-home'
    sas_home.mkdir()
    result, destination = run(tmp_path, '--roles','auto','--config-root',level,'--skip-sas',
                              '--sas-home',sas_home,'--file-content',content,
                              tools=local_tools, timeout=90)
    assert result.returncode == 0, result.stderr
    _, _, bundle = package(destination)
    records = [fact for fact in bundle['facts'] if fact['key']=='sas.startup.guard_observation']
    assert any(fact['value']['path'] == str(level/'Grid/sgmg.sh')
               and fact['value']['test_result'] is False
               and fact['value']['absence_verified'] is True for fact in records)
    assert not any('/link/' in fact['value']['path'] for fact in records)
    assert all(fact['value']['content_read'] is False for fact in records)
