"""Source safety requires complete, exact-capture facts and no shell execution."""
from copy import deepcopy
import os
from unittest.mock import patch

import pytest

from app.platforms.sas94.startup_declarations import declared_startup_rows
from tests.test_sas94_shell_files import parse, values
from tests.test_sas94_startup_declarations import MAIN, ROOT, RAW, DISPATCH, WEB, model


ENV = ROOT + '/level_env.sh'
USERMODS = ROOT + '/level_env_usermods.sh'
HADOOP = ROOT + '/hadoop_env.sh'


def projection(content, path=ENV, *, present=None):
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(content.encode()))}):
        facts, _ = parse(content, 'shell_env', source=path, host='node-a')
    rows = [fact for fact in facts if fact['key'] == 'sas.service.source_effects']
    if present is not None:
        with patch.dict(os.environ, {'S94_SERVICE_HADOOP_PRESENT': str(present).lower()}):
            facts, _ = parse('', 'service_source_presence', source=path, host='node-a')
        rows.extend(fact for fact in facts if fact['key'] == 'sas.service.source_effects')
    return rows


def sourced_model(content='', *, extra=None, present=None, controller=None):
    scripts = {MAIN: controller or RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH}
    sources = {ENV: content, **(extra or {})}
    facts = [fact for path, raw in sources.items()
             for fact in projection(raw, path, present=present if path == ENV else None)]
    return model(scripts, {WEB: 'b' * 64, **{path: 'a' * 64 for path in sources}}, extra_facts=facts)


def selected(data):
    return {row['script']['value'] for row in declared_startup_rows(data, 'node-a')}


def test_empty_complete_source_does_not_change_proved_controller_membership():
    data = sourced_model('# comment-only customization\n')
    before = deepcopy(data.r.bundle)
    assert selected(data) == {WEB}
    assert data.r.bundle == before


@pytest.mark.parametrize('name', ['AUXNOTE', 'SHOSTNAME'])
def test_opaque_scalar_reassignment_does_not_remove_an_independent_service(name):
    controller = name + '=before\n' + RAW + '. $LEVELDIR/level_env.sh\n' + DISPATCH
    data = sourced_model(name + '=after\n', controller=controller)
    before = deepcopy(data.r.bundle)
    assert selected(data) == {WEB}
    assert data.r.bundle == before


@pytest.mark.parametrize('use', ['path', 'condition', 'source'])
def test_opaque_source_scalar_cannot_supply_controller_selection(use):
    raw = 'AUXNOTE=before\n' + RAW
    if use == 'path':
        raw = raw.replace('WEB_DIR="$LEVELDIR/Web/WebServer"', 'WEB_DIR=$AUXNOTE')
    elif use == 'condition':
        raw = raw.replace('start_web;', 'if [ "$AUXNOTE" = "YES" ]; then\nstart_web;\nfi')
    else:
        raw += '. $AUXNOTE/another.sh\n'
    controller = raw + '. $LEVELDIR/level_env.sh\n' + DISPATCH
    assert not selected(sourced_model('AUXNOTE=/synthetic/Lev9/Web/WebServer\n', controller=controller))


def test_complete_source_chain_with_confirmed_absent_optional_file():
    raw = ('LEVEL_ROOT=' + ROOT + '\n. $LEVEL_ROOT/level_env_usermods.sh\n'
           'if [ -f $LEVEL_ROOT/hadoop_env.sh ]; then\n. $LEVEL_ROOT/hadoop_env.sh\nfi\n')
    data = sourced_model(raw, extra={USERMODS: 'CONTEXT_USERMODS_OPTIONS="-memsize 2G"\n'}, present=False)
    assert selected(data) == {WEB}
    row, = declared_startup_rows(data, 'node-a')
    assert {ENV, USERMODS}.issubset({source['path'] for source in row['script']['sources']})


@pytest.mark.parametrize('raw', [
    'LEVELDIR=/different\n',
    'STARTCMD=stop\n',
    'WEB_DIR=/different\n',
    'eval "$UNKNOWN"\n',
    'start_web() { return 0; }\n',
    'return 0\n',
    'exit 0\n',
    'cd /other\n',
    'IFS=/\n',
    'PATH=/other\n',
    'FUNCNEST=1\n',
    'POSIXLY_CORRECT=1\n',
    'BASH_COMPAT=3.2\n',
    'set -e\n',
    'alias start_web=false\n',
    'read LEVELDIR\n',
    'UNKNOWN="${LEVELDIR:=/different}"\n',
    'UNKNOWN=$(touch /never-executed-source-proof)\n',
    'trap "exit 0" EXIT\n',
    'cat <<EOF\nLEVELDIR=/different\nEOF\n',
])
def test_mutation_or_uninterpreted_code_cannot_establish_membership(raw):
    assert not selected(sourced_model(raw))


@pytest.mark.parametrize('present,has_child,expected', [
    (None, False, False), (False, False, True), (True, False, False),
    (None, True, True), (True, True, True), (False, True, False),
])
def test_conditional_source_needs_observed_presence_not_inventory_absence(present, has_child, expected):
    raw = ('LEVEL_ROOT=' + ROOT + '\nif [ -f $LEVEL_ROOT/hadoop_env.sh ]; then\n'
           '. $LEVEL_ROOT/hadoop_env.sh\nfi\n')
    data = sourced_model(raw, extra={HADOOP: 'HADOOP_OPTIONS=\n'} if has_child else None, present=present)
    assert bool(selected(data)) is expected


@pytest.mark.parametrize('change', [
    'missing_assessment', 'incomplete', 'wrong_hash', 'wrong_host', 'wrong_time',
    'wrong_package', 'conflicting_statement', 'missing_inventory', 'unknown_effect',
])
def test_source_chain_requires_exact_complete_capture(change):
    data = sourced_model('LEVEL_ROOT=' + ROOT + '\n')
    rows = data.r.inventory['service_source_effects']
    check = next(row for row in rows if row['kind'] == 'assessment')
    assignment = next(row for row in rows if row['kind'] == 'assignment')
    inventory = next(fact for fact in data.r.facts
                     if fact['key'] == 'inventory.collection_files' and fact['value']['path'] == ENV)
    if change == 'missing_assessment': rows.remove(check)
    elif change == 'incomplete': check['complete'] = False
    elif change == 'wrong_hash': inventory['value']['sha256'] = 'f' * 64
    elif change == 'wrong_host': check['scope']['host'] = 'node-b'
    elif change == 'wrong_time': check['source']['collected_at'] = '2026-12-01T00:00:00Z'
    elif change == 'wrong_package':
        src = next(source for source in data.r.bundle['sources'] if source['id'] == check['source']['source_id'])
        src['package'] = {'path': 'foreign.zip', 'sha256': 'f' * 64}
    elif change == 'conflicting_statement':
        conflicting = deepcopy(assignment); conflicting['expression'] = '/other'; rows.append(conflicting)
    elif change == 'missing_inventory': data.r.facts.remove(inventory)
    elif change == 'unknown_effect': assignment['kind'] = 'shell_execution'
    assert not selected(data)


def test_recursive_source_cycle_is_not_proved():
    data = sourced_model('. ' + USERMODS + '\n', extra={USERMODS: '. ' + ENV + '\n'})
    assert not selected(data)


def test_controller_literal_single_quoted_variable_does_not_expand():
    data = sourced_model('', controller=RAW + ". '$LEVELDIR/level_env.sh'\n" + DISPATCH)
    assert not selected(data)


def test_unknown_source_variable_is_not_invented():
    assert not selected(sourced_model('. $UNPROVED/custom.sh\n'))


def test_irrelevant_unresolved_path_assignment_does_not_change_controller_selection():
    assert selected(sourced_model('JAVA_HOME=$UNSET_JAVA_HOME\n')) == {WEB}
    assert not selected(sourced_model('JAVA_HOME=$UNSET_JAVA_HOME\n. $JAVA_HOME/custom.sh\n'))


def _portable_projection(command):
    raw = 'LEVEL_ROOT=/synthetic/Lev9\n. $LEVEL_ROOT/level_env_usermods.sh\n'
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(raw.encode()))}):
        rows, _ = parse(raw, 'shell_env', executable=command, source=ENV, host='node-a')
    effects = values(rows, 'sas.service.source_effects')
    assert [row['kind'] for row in effects] == ['assignment', 'source', 'assessment']
    assert effects[-1]['complete'] is True
    assert all(row['effective_state_verified'] is False for row in effects)
    assert all(row['scope'] == 'literal_source_not_executed' for row in effects)


def test_source_effect_projection_default_awk():
    _portable_projection(['awk'])


@pytest.mark.parametrize('engine', ['posix', 'busybox'])
def test_source_effect_projection_optional_awk(engine):
    import shutil
    if engine == 'posix':
        if not shutil.which('gawk'):
            pytest.skip('gawk POSIX verifier unavailable')
        command = ['gawk', '--posix']
    else:
        if not shutil.which('busybox'):
            pytest.skip('BusyBox awk unavailable')
        command = ['busybox', 'awk']
    _portable_projection(command)


@pytest.mark.parametrize('filename,expected', [
    ('server.pid', 'server.pid'), ('"server.pid"', 'server.pid'),
    ('$UNRESOLVED.pid', None), ('/other/server.pid', None), ('..', None),
])
def test_source_effects_export_only_literal_pid_basename(filename, expected):
    rows = projection('SERVER_PID_FILE_NAME=' + filename + '\nUNRELATED=omit_this_scalar\n')
    record = next(row['value'] for row in rows if row['value']['name'] == 'SERVER_PID_FILE_NAME')
    assert record.get('literal_filename') == expected
    assert 'omit_this_scalar' not in str(rows)


def test_source_projection_never_exports_secret_values_or_requires_execution():
    raw = 'API_PASSWORD=DO_NOT_EXPORT_THIS_VALUE\nOTHER_VALUE="opaque text"\n'
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(raw.encode()))}):
        rows, text = parse(raw, 'shell_env', source=ENV, host='node-a')
    projected = values(rows, 'sas.service.source_effects')
    assert 'DO_NOT_EXPORT_THIS_VALUE' not in text
    assert all(row.get('expression') == '' for row in projected)


def test_source_projection_requires_complete_byte_count():
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': '99999'}):
        rows, _ = parse('UNRELATED=\n', 'shell_env', source=ENV, host='node-a')
    assert next(row for row in values(rows, 'sas.service.source_effects') if row['kind'] == 'assessment')['complete'] is False


@pytest.mark.parametrize('statement,omitted', [
    ('PRIVATE_VALUE=hidden_scalar', 'PRIVATE_VALUE'),
    ('PRIVATE_=hidden_scalar', 'PRIVATE_'),
    ('PRIVATE=hidden_scalar', 'PRIVATE'),
    ('export private_context=hidden_scalar', 'private_context'),
    ('SERVICE_PASSWORD_NAME=hidden_scalar', 'SERVICE_PASSWORD_NAME'),
    ('CLIENT_SECRET_REF=hidden_scalar', 'CLIENT_SECRET_REF'),
    ('AUTH_TOKEN_ID=hidden_scalar', 'AUTH_TOKEN_ID'),
    ('CREDENTIAL_STORE=hidden_scalar', 'CREDENTIAL_STORE'),
    ('ACCESS_KEY_REFERENCE=hidden_scalar', 'ACCESS_KEY_REFERENCE'),
    ('LEVEL_ROOT=/synthetic/PRIVATE_LOCATION', 'PRIVATE_LOCATION'),
    ('JAVA_HOME=$PRIVATE_JAVA_ROOT', 'PRIVATE_JAVA_ROOT'),
    ('SERVER_PID_FILE_NAME=PRIVATE_SERVER.pid', 'PRIVATE_SERVER'),
    ('. $PRIVATE_ROOT/level_env_usermods.sh', 'PRIVATE_ROOT'),
    ('. $PRIVATE_/level_env_usermods.sh', 'PRIVATE_'),
    ('. ${PRIVATE}/level_env_usermods.sh', 'PRIVATE'),
    ('if [ -f $LEVEL_ROOT/hadoop_env.sh ]; then\n'
     '. $LEVEL_ROOT/hadoop_env.sh\nelse\n'
     '. $PRIVATE_ROOT/alternate.sh\nfi', 'PRIVATE_ROOT'),
])
def test_sensitive_source_identifiers_and_expressions_are_omitted_without_claiming_complete_effects(statement, omitted):
    raw = statement + '\n'
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(raw.encode()))}):
        rows, text = parse(raw, 'shell_env', source=ENV, host='node-a')
    assert omitted not in text
    assert omitted not in str(rows)
    projected = values(rows, 'sas.service.source_effects')
    assessment, = [row for row in projected if row['kind'] == 'assessment']
    assert assessment['complete'] is False
    library_assessment, = [row for row in values(rows, 'sas.library_startup') if row['kind'] == 'assessment']
    assert library_assessment['complete'] is False
    assert not selected(sourced_model(raw))


@pytest.mark.parametrize('variable', ['WEB_DIR', 'OTHER_DIR'])
def test_source_minimization_preserves_custom_technical_mutation_barriers(variable):
    controller = RAW.replace('WEB_DIR', variable) + '. $LEVELDIR/level_env.sh\n' + DISPATCH
    raw = variable + '=/different\n'
    assignments = [row['value'] for row in projection(raw) if row['value']['kind'] == 'assignment']
    assert any(row['name'] == variable for row in assignments)
    assert not selected(sourced_model(raw, controller=controller))


def test_private_assignment_name_and_value_never_leave_the_shell_projection():
    raw = 'PRIVATE_VALUE=PRIVATE_ENV_SENTINEL\n'
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(raw.encode()))}):
        rows, text = parse(raw, 'shell_env', source=ROOT+'/sasenv_local', host='node-a')
    assert 'PRIVATE_' not in text
    assert 'PRIVATE_' not in str(rows)
    assert next(row for row in values(rows, 'sas.service.source_effects') if row['kind'] == 'assessment')['complete'] is False


@pytest.mark.parametrize('path', [
    '/software/SASHome/SASPrivateJavaRuntimeEnvironment/9.4/jre',
    '/software/private/java',
])
def test_private_java_product_directory_remains_a_technical_path_and_safe_source(path):
    raw = 'JAVA_HOME=' + path + '\n'
    with patch.dict(os.environ, {'S94_SOURCE_BYTES': str(len(raw.encode()))}):
        rows, text = parse(raw, 'shell_env', source=ENV, host='node-a')
    assert any(row.get('key') == 'JAVA_HOME' and row.get('value') == path
               for row in values(rows, 'sas.configuration'))
    effects = values(rows, 'sas.service.source_effects')
    assert any(row['name'] == 'JAVA_HOME' and row['expression'] == path for row in effects)
    assert all(row['effective_state_verified'] is False for row in effects)
    for key in ('sas.service.source_effects', 'sas.library_startup'):
        assessment, = [row for row in values(rows, key) if row['kind'] == 'assessment']
        assert assessment['complete'] is True
    assert selected(sourced_model(raw)) == {WEB}


@pytest.mark.parametrize('raw,line,complete', [
    ('# header\n\nJAVA_HOME=/software/java\n', 3, True),
    ('# header\nPRIVATE_VALUE=hidden\nJAVA_HOME=/software/java\n', 2, False),
    ('\n# comment only\n', 1, True),
    ('', 1, True),
])
def test_source_effect_assessment_anchors_first_considered_statement(raw, line, complete):
    records=projection(raw)
    assessment,=[record for record in records if record['value']['kind']=='assessment']
    assert assessment['source']['line']==assessment['value']['statement_line']==line
    assert assessment['source']['sha256']=='a'*64
    assert assessment['value']['complete'] is complete
    assert assessment['value']['effective_state_verified'] is False
    assert assessment['value']['runtime_verified'] is False
