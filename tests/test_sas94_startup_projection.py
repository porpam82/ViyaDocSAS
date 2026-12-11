"""Static startup declarations retain scope and unresolved shell semantics."""
import json

import pytest

from tests.test_sas94_shell_files import parse, values


def observations(body, global_text='STARTCMD=start\n'):
    source = '/example/Lev1/sas.servers'
    raw = (global_text + 'start_servers()\n{\n' + body + '\n}\n'
           'case "$1" in\nstart)\nstart_servers;\n;;\nesac\n')
    rows, text = parse(raw, 'startup', source=source)
    return rows, values(rows, 'sas.startup.statements'), text


def assessment(statements):
    return next(s for s in statements if s['kind'] == 'projection_assessment')


def test_declarations_keep_function_scope_and_conditions_without_claiming_membership():
    rows, statements, _ = observations('''MYPATH=/example/Lev1
if [ -x "$MYPATH/Example.sh" ]; then
"$MYPATH/Example.sh" $STARTCMD
fi''')
    declaration = next(s for s in statements if s.get('variable') == 'MYPATH')
    assert declaration['expression'] == '/example/Lev1'
    assert declaration['function'] == 'start_servers'
    assert declaration['unconditional'] is True
    assert assessment(statements)['structural_valid'] is True
    assert assessment(statements)['complete'] is False
    assert not values(rows, 'sas.startup.services')
    entry = next(s for s in statements if s['kind'] == 'entry_dispatch')
    assert entry['target'] == 'start_servers' and entry['action'] == 'start'
    assert entry['condition_evaluated'] is False


def test_conditional_and_conflicting_definitions_are_not_unconditional():
    _, statements, _ = observations('return 0;', '''STARTCMD=start
if [ "$OSTYPE" = "aix" ]; then
LEVELDIR=/example/alternate
else
LEVELDIR=/example/Lev1
fi
''')
    definitions = [s for s in statements if s.get('variable') == 'LEVELDIR']
    assert len(definitions) == 2
    assert all(s['unconditional'] is False for s in definitions)


@pytest.mark.parametrize('definition', [
    'LEVELDIR=$(touch PRIVATE_MARKER)',
    'LEVELDIR=`echo PRIVATE_MARKER`',
    'LEVELDIR=PRIVATE_SECRET_SENTINEL',
    "LEVELDIR='$UNEXPANDED/path'",
    r'LEVELDIR="\$UNEXPANDED/path"',
    'local LEVELDIR=/example/hidden',
])
def test_unresolved_technical_assignments_export_only_the_name(definition):
    _, statements, text = observations('return 0;', definition + '\n')
    invalid = next(s for s in statements if s['kind'] == 'assignment_unresolved')
    assert invalid['variable'] == 'LEVELDIR'
    assert invalid['text'] == '' and 'expression' not in invalid
    assert 'PRIVATE_' not in text and 'UNEXPANDED' not in text
    assert not any(s['kind'] == 'assignment' for s in statements)


def test_dynamic_redefinition_also_blocks_the_legacy_direct_proof():
    rows, _, _ = observations('"$LEVELDIR/Example.sh" start',
                             'LEVELDIR=/example/Lev1\nLEVELDIR=$(unknown)\n')
    assert not values(rows, 'sas.startup.services')


def test_quoted_dollar_is_never_expanded_into_an_absolute_script():
    rows, statements, _ = observations("'$LEVELDIR/Example.sh' start",
                                      'LEVELDIR=/example/Lev1\n')
    assert not values(rows, 'sas.startup.services')
    assert not any(s['kind'] == 'command_reference' for s in statements)


def test_source_and_eval_are_scoped_observations_without_exporting_arguments():
    _, statements, text = observations('eval "ARBITRARY_ARGUMENT"',
                                      '. $LEVELDIR/level_env.sh\n')
    external = [s for s in statements if s['kind'] == 'external_source_or_eval']
    assert {s['function'] for s in external} == {'', 'start_servers'}
    assert assessment(statements)['external_source_or_eval'] is True
    assert 'ARBITRARY_ARGUMENT' not in text


def test_duplicate_functions_and_unsupported_inline_bodies_block_structure():
    for extra in ['helper()\n{\nreturn 0;\n}\nhelper()\n{\nreturn 0;\n}\n',
                  'helper() { /example/ignored start; }\n', '}\n']:
        _, statements, _ = observations('return 0;', extra)
        assert assessment(statements)['structural_valid'] is False


def test_unrelated_case_cannot_manufacture_a_start_dispatch():
    raw = '''start_servers()
{
/example/Example.sh start
}
case "$1" in
stop)
return 0;
;;
esac
case "$MODE" in
start)
start_servers;
;;
esac
'''
    rows, _ = parse(raw, 'startup', source='/example/Lev1/sas.servers')
    statements = values(rows, 'sas.startup.statements')
    assert not any(s['kind'] == 'entry_dispatch' for s in statements)
    assert assessment(statements)['structural_valid'] is False
    assert not values(rows, 'sas.startup.services')


def test_balanced_global_groups_and_inline_controls_preserve_real_dispatch():
    _, statements, _ = observations('return 0;', '''if [ -x /example/Lev1 ]; then
{
if [ "$OSTYPE" = "aix" ]; then CHECK=yes; fi
}
fi # selected declaration remains outside this branch
''')
    assert assessment(statements)['structural_valid'] is True
    assert len([s for s in statements if s['kind'] == 'entry_dispatch']) == 1
    assert 'CHECK' not in json.dumps(statements)


def test_assignment_comments_are_not_exported_as_technical_source():
    _, statements, text = observations('return 0;',
                                      'LEVELDIR="/example/Lev1" # ARBITRARY_COMMENT_SENTINEL\n')
    assert 'ARBITRARY_COMMENT_SENTINEL' not in text
    declaration = next(s for s in statements if s['kind'] == 'assignment')
    assert declaration['text'] == 'LEVELDIR="/example/Lev1"'


def test_unbalanced_helper_control_blocks_projection_assessment():
    _, statements, _ = observations('return 0;',
                                    'helper()\n{\nif [ -x /example/Lev1 ]; then\nreturn 0;\n}\n')
    assert assessment(statements)['structural_valid'] is False


def test_sensitive_source_arguments_remain_opaque_but_block_direct_membership():
    rows, statements, text = observations('/example/Example.sh start',
                                         '. "$SECRET_PATH"\n')
    assert 'SECRET_PATH' not in text
    assert assessment(statements)['external_source_or_eval'] is True
    assert any(s['kind'] == 'external_source_or_eval' for s in statements)
    assert not values(rows, 'sas.startup.services')


def test_source_comments_are_not_exported():
    _, statements, text = observations('return 0;',
                                      '. /example/level_env.sh # ARBITRARY_COMMENT_SENTINEL\n')
    assert 'ARBITRARY_COMMENT_SENTINEL' not in text
    source = next(s for s in statements if s['kind'] == 'source_reference')
    assert source['text'] == '. /example/level_env.sh'
