"""A generated PID basename uses bound original hostname captures, never aliases."""
from copy import deepcopy

import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_service_flow import PID_BLOCK
from tests.test_sas94_service_source_effects import ENV, projection
from tests.test_sas94_startup_declarations import DISPATCH, MAIN, RAW, WEB, WHEN, model, scripts


HOSTNAME = "SHOSTNAME=`hostname | awk -F. '{ printf $1 }'`\n"
SOURCE = HOSTNAME + 'SERVER_PID_FILE_NAME="server.$SHOSTNAME.pid"\n'


def data(source=SOURCE):
    block = PID_BLOCK.replace('$WEB_DIR/server.pid', '$WEB_DIR/bin/$SERVER_PID_FILE_NAME')
    raw = RAW.replace('"$WEB_DIR/bin/httpdctl" $STARTCMD', block+'"$WEB_DIR/bin/httpdctl" $STARTCMD')
    # This controller hostname stays opaque even when a separate source's
    # narrow transform establishes a PID-only filename derivation.
    raw = 'SHOSTNAME=opaque\n' + raw + '. $LEVELDIR/level_env.sh\n' + DISPATCH
    facts = projection(source)
    for key, command, value, digest in (
        ('system.hostname', ['uname', '-n'], 'machine-a.example.test', 'c'),
        ('system.short_hostname', ['hostname', '-s'], 'machine-a', 'd'),
    ):
        facts.append({'key':key, 'value':value, 'host':'node-a', 'status':'confirmed',
                      'evidence_class':'live_system',
                      'source':{'command':command, 'sha256':digest*64,
                                'collected_utc':WHEN, 'line':1}})
    return model({MAIN:raw}, {WEB:'b'*64, ENV:'a'*64}, extra_facts=facts)


def test_original_hostname_pair_resolves_only_the_generated_pid_basename():
    value = data()
    before = deepcopy(value.r.bundle)
    rows = declared_startup_rows(value, 'node-a')
    assert scripts(rows) == {WEB}
    assert value.r.bundle == before
    assert rows[0]['script']['runtime_executed'] is False
    assert any(source.get('command') == ['uname', '-n'] for source in rows[0]['script']['sources'])
    assert any(source.get('command') == ['hostname', '-s'] for source in rows[0]['script']['sources'])


@pytest.mark.parametrize('source', [
    SOURCE.replace('$SHOSTNAME', '${SHOSTNAME}'),
    HOSTNAME + 'SERVER_PID_FILE_NAME="control-$SHOSTNAME.lock"\n',
])
def test_supported_basename_shapes_do_not_assume_a_fixed_pid_name(source):
    assert scripts(declared_startup_rows(data(source), 'node-a')) == {WEB}


@pytest.mark.parametrize('source', [
    SOURCE.replace('$SHOSTNAME', '$OTHER'),
    SOURCE.replace('$SHOSTNAME', '${SHOSTNAME:-fallback}'),
    SOURCE.replace('server.$SHOSTNAME.pid', 'server.$SHOSTNAME/$SHOSTNAME.pid'),
    SOURCE.replace('server.$SHOSTNAME.pid', '../$SHOSTNAME.pid'),
    SOURCE.replace('server.$SHOSTNAME.pid', 'server.$SHOSTNAME.$SHOSTNAME.pid'),
    SOURCE.replace('"server.$SHOSTNAME.pid"', "'server.$SHOSTNAME.pid'"),
    SOURCE.replace('hostname | awk', 'unknown_command | awk'),
    SOURCE.replace('SERVER_PID_FILE_NAME=', 'SHOSTNAME=other\nSERVER_PID_FILE_NAME='),
    'SERVER_PID_FILE_NAME="server.$SHOSTNAME.pid"\n' + HOSTNAME,
    HOSTNAME + 'SERVER_PID_FILE_NAME="$(unsafe-command)"\n',
])
def test_other_or_ambiguous_source_expressions_cannot_bind_pid_guard(source):
    assert declared_startup_rows(data(source), 'node-a') == []


@pytest.mark.parametrize('change', ['missing', 'alias', 'conflict', 'wrong_host', 'wrong_capture',
                                  'wrong_hash', 'wrong_command', 'unverified', 'invalid_basename',
                                  'reference_fact', 'historical_source', 'historical_catalog',
                                  'catalog_command_conflict'])
def test_hostname_bindings_require_exact_consistent_original_captures(change):
    value = data()
    fact = next(f for f in value.r.facts if f['key'] == 'system.short_hostname')
    if change == 'missing': value.r.facts.remove(fact)
    elif change == 'alias': fact['value'] = 'service-alias'
    elif change == 'conflict':
        other = deepcopy(fact);other['value']='other';value.r.facts.append(other)
    elif change == 'wrong_host': fact['scope']['host'] = 'other'
    elif change == 'wrong_capture': fact['source']['collected_at'] = '2025-01-01T00:00:00Z'
    elif change == 'wrong_hash': fact['source']['sha256'] = 'f'*64
    elif change == 'wrong_command': fact['source']['command'] = ['hostname', '-f']
    elif change == 'unverified': fact['status'] = 'conflict'
    elif change == 'invalid_basename': fact['value'] = '../other'
    elif change == 'reference_fact': fact['lifecycle'] = 'reference'
    elif change == 'historical_source': fact['source']['lifecycle'] = 'historical_candidate'
    elif change == 'historical_catalog':
        value.r.bundle['sources'][next(i for i,src in enumerate(value.r.bundle['sources']) if src['id']==fact['source']['source_id'])]['lifecycle'] = 'historical_candidate'
    elif change == 'catalog_command_conflict':
        next(src for src in value.r.bundle['sources'] if src['id']==fact['source']['source_id'])['command']=['hostname','-f']
    assert declared_startup_rows(value, 'node-a') == []


def test_pid_derivation_never_supplies_an_opaque_controller_path():
    value = data()
    assignments = value.r.inventory['startup_statements']
    target = next(row for row in assignments if row.get('variable') == 'WEB_DIR')
    target['expression'] = '$SHOSTNAME'
    assert declared_startup_rows(value, 'node-a') == []
