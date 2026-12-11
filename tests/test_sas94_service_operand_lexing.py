"""Bounded service-source lexing uses synthetic inputs and never runs them."""
import hashlib
import json
import shlex
import shutil

import pytest

from tests.test_sas94_shell_files import parse


@pytest.fixture(params=['awk', 'posix', 'busybox'])
def engine(request):
    if request.param == 'posix':
        if not shutil.which('gawk'):
            pytest.skip('Optional POSIX AWK verifier unavailable')
        return ['gawk', '--posix']
    if request.param == 'busybox':
        if not shutil.which('busybox'):
            pytest.skip('Optional BusyBox AWK unavailable')
        return ['busybox', 'awk']
    return ['awk']


def project(source, engine):
    return parse(source, 'service_control', executable=engine,
                 source='/synthetic/control.sh')


def selected(rows, scope):
    return [row for row in rows if row['key'] == 'sas.service.actions'
            and row['value']['scope'] == scope]


def operands(rows, scope='declared_argument_case_labels'):
    return [action for row in selected(rows, scope) for action in row['value']['actions']]


DISPATCH = 'case "$1" in\nstart | -start) : ;;\nstop | --stop) : ;;\nesac\n'
USAGE = 'echo "Usage: control.sh {start|stop|status}"\n'


def test_dash_alternatives_keep_spelling_siblings_and_source_lines(engine):
    rows, _ = project(DISPATCH, engine)
    assert operands(rows) == ['start', '-start', 'stop', '--stop']
    for row, line in zip(selected(rows, 'declared_argument_case_labels'), [2, 3]):
        assert row['source']['line'] == line
        assert row['source']['sha256'] == 'a' * 64
        assert row['source']['file'] == '/synthetic/control.sh'
        assert row['value']['dispatcher_line'] == 1
        assert not row['value']['complete'] and not row['value']['runtime_tested']


@pytest.mark.parametrize('label', ['start|---start', 'start|-', 'start|*',
    'start|$ACTION', 'start|$(touch marker)', 'start||stop', 'start|--password'])
def test_unknown_or_sensitive_branch_is_rejected_as_a_whole(engine, label):
    rows, output = project('case "$1" in\n' + label + ') : ;;\nstatus) : ;;\nesac\n', engine)
    assert operands(rows) == ['status']
    assert 'password' not in output.lower()


@pytest.mark.parametrize('opaque', [
    '"$COMMAND" --path "$LOCATION" \\\n  --flag value\n',
    'MESSAGE="A multiline message\nnot a declaration"\n',
    "MESSAGE='A multiline message\nnot a declaration'\n",
    'cat <<EOF\nopaque body\nEOF\n',
    "cat <<'EOF'\nopaque body\nEOF\n",
    'cat <<"EOF"\nopaque body\nEOF\n',
    'cat <<-EOF\n\topaque body\n\tEOF\n',
])
def test_closed_unrelated_statements_do_not_hide_later_usage_and_dispatch(engine, opaque):
    source = opaque + USAGE + DISPATCH
    rows, _ = project(source, engine)
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'status']
    assert operands(rows) == ['start', '-start', 'stop', '--stop']
    public, = selected(rows, 'documented_public_usage')
    assert public['source']['line'] == opaque.count('\n') + 1


@pytest.mark.parametrize('prefix,suffix', [
    ('cat <<EOF\n', 'EOF\n'),
    ("cat <<'EOF'\n", 'EOF\n'),
    ('cat <<-EOF\n', '\tEOF\n'),
    ('MESSAGE="\n', '"\n'),
    ("MESSAGE='\n", "'\n"),
    ('ignored \\\n', '\n'),
])
def test_opaque_content_cannot_manufacture_usage_or_dispatch(engine, prefix, suffix):
    # Match the surrounding quote when needed, so the fake declaration is
    # entirely literal content rather than a real closure of that statement.
    inside = "echo 'Usage: control.sh {injected}'\n"
    if prefix == "MESSAGE='\n":
        inside = 'echo "Usage: control.sh {injected}"\n'
    if prefix == 'ignored \\\n':
        inside = 'echo "Usage: control.sh {injected}"'
    rows, output = project(prefix + inside + suffix + USAGE, engine)
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'status']
    assert 'injected' not in json.dumps(selected(rows, 'documented_public_usage'))


@pytest.mark.parametrize('opener', ['cat <<$DELIMITER', 'cat <<EOF extra <<OTHER',
    "cat <<'UNCLOSED", 'cat <<<text', 'cat <<EOF; case "$1" in',
    'cat <<EOF', 'MESSAGE="unclosed', 'MESSAGE=$(unknown', 'MESSAGE=`unknown',
    'MESSAGE=${UNKNOWN:-', 'MESSAGE=$(case value in value)', 'cat <(unknown',
    'MESSAGE=$(echo "$(printf \")\")"',
    'MESSAGE=${OTHER:-"$(printf \"}\")"'])
def test_unknown_or_unclosed_boundary_does_not_resynchronize_on_fake_declarations(engine, opener):
    rows, _ = project(opener + '\n' + USAGE + DISPATCH, engine)
    assert not selected(rows, 'documented_public_usage')
    assert not selected(rows, 'declared_argument_case_labels')


def test_comments_and_quoted_shift_operators_do_not_open_heredocs(engine):
    rows, _ = project('# comment <<EOF\necho "literal <<EOF"\n' + USAGE + DISPATCH, engine)
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'status']
    assert operands(rows) == ['start', '-start', 'stop', '--stop']


def test_literal_heredoc_with_redirection_and_tabbed_dispatch(engine):
    source = 'cat << EOF > $manifest\n<opaque>Usage is XML data</opaque>\nEOF\n'
    source += 'case "$1" in\nstart\t|\t-start) : ;;\nesac\n' + USAGE
    rows, _ = project(source, engine)
    assert operands(rows) == ['start', '-start']
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'status']


def test_dash_usage_preserves_the_explicit_documented_spelling(engine):
    rows, _ = project('echo "Usage: control.sh {-start|--stop|stat up}"\n', engine)
    assert operands(rows, 'documented_public_usage') == ['-start', '--stop', 'stat up']


def test_case_without_in_cannot_establish_dispatch(engine):
    rows, _ = project('case "$1"\nstart) : ;;\nesac\n', engine)
    assert not operands(rows)


@pytest.mark.parametrize('prefix', ['echo \\ #"', 'echo " "#"', 'echo \\t#"',
                                    'echo ' + chr(92) + '\t#"'])
def test_hash_inside_a_word_cannot_hide_an_open_quote(engine, prefix):
    source = prefix + "\necho 'Usage: control.sh {injected}'\n\"\n" + USAGE
    rows, _ = project(source, engine)
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'status']


@pytest.mark.parametrize('opaque', [
    'ACTION="changed\nvalue"\n',
    'ACTION=changed \\\n  ignored\n',
    'if true; then ACTION=changed; fi\n',
    'cat <<EOF\nACTION="$1"\nEOF\n',
    'readonly ACTION=changed\n',
    'eval "ACTION=changed"\n',
    'OTHER="${ACTION:=changed}"\n',
])
def test_aliases_are_invalidated_across_uninterpreted_statements(engine, opaque):
    rows, _ = project('ACTION="$1"\n' + opaque +
                      'case "$ACTION" in\ninjected) : ;;\nesac\n' + DISPATCH, engine)
    assert operands(rows) == ['start', '-start', 'stop', '--stop']


@pytest.mark.parametrize('source', [
    "ACTION='$1'\ncase \"$ACTION\" in\n",
    'ACTION="\\$1"\ncase "$ACTION" in\n',
    "case '$1' in\n",
    'case "\\$1" in\n',
])
def test_literal_dollar_text_does_not_establish_argument_dispatch(engine, source):
    rows, _ = project(source + 'injected) : ;;\nesac\n' + DISPATCH, engine)
    assert operands(rows) == ['start', '-start', 'stop', '--stop']


HELP = '''show_help()
{
 echo "Usage: control.sh <command>"
 echo "commands:"
 echo "   start       Start the service"
 echo "   stop        Stop the service"
 echo "   configtest  Check configuration syntax"
 echo "   version     Print the installed version"
}
'''

MULTILINE_HELP = '''echo_usage() {
    echo "Usage: $0 {command}";
    echo "{command} is one of:
        start
        stop
        graceful (or [force-]reload)
        configtest
        " ;
}
'''


def test_multiline_literal_help_rows_keep_heads_without_expanding_shorthand(engine):
    rows, _ = project(MULTILINE_HELP, engine)
    public, = selected(rows, 'documented_public_usage')
    assert public['value']['actions'] == ['start', 'stop', 'graceful', 'configtest']
    assert public['value']['action_lines'] == [4, 5, 6, 7]
    assert public['source']['line'] == 2
    assert public['value']['usage_alternatives_omitted'] is True
    assert not public['value']['complete'] and not public['value']['runtime_tested']


@pytest.mark.parametrize('source', [
    MULTILINE_HELP.replace('echo "{command} is one of:', 'MESSAGE="{command} is one of:'),
    MULTILINE_HELP.replace('echo "{command} is one of:', 'echo "other prose:'),
    MULTILINE_HELP.replace('        start', '        $ACTION'),
    MULTILINE_HELP.replace('        start', '        start || arbitrary'),
    MULTILINE_HELP.replace('        start', '        --password PRIVATE_SENTINEL'),
    MULTILINE_HELP.replace('    echo "{command} is one of:', '}\nother() {\n    echo "{command} is one of:'),
    MULTILINE_HELP.rstrip()[:-1],
    'cat <<EOF\n' + MULTILINE_HELP + 'EOF\n',
])
def test_multiline_help_requires_one_complete_literal_help_function(engine, source):
    rows, output = project(source, engine)
    assert not selected(rows, 'documented_public_usage')
    assert 'PRIVATE_SENTINEL' not in output


def test_literal_help_table_supplies_documented_operands_with_row_provenance(engine):
    rows, _ = project(HELP, engine)
    public, = selected(rows, 'documented_public_usage')
    assert public['value']['actions'] == ['start', 'stop', 'configtest', 'version']
    assert public['source']['line'] == 3
    assert public['source']['sha256'] == 'a' * 64
    assert public['value']['usage_line'] == 3
    assert public['value']['action_lines'] == [5, 6, 7, 8]
    assert public['value']['help_block_start_line'] == 1
    assert public['value']['help_block_end_line'] == 9
    assert not public['value']['complete'] and not public['value']['runtime_tested']


@pytest.mark.parametrize('style', ['blank_echo_edges', 'inline_brace'])
def test_complete_help_function_accepts_literal_formatting_variants(engine, style):
    source = HELP
    if style == 'blank_echo_edges':
        source = source.replace('{\n', '{\necho\n').replace('\n}\n', '\necho\n}\n')
    else:
        source = source.replace('show_help()\n{', 'show_help() {')
    rows, _ = project(source, engine)
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'configtest', 'version']


@pytest.mark.parametrize('source', [
    HELP.replace('echo "commands:"', 'echo "$TABLE"'),
    HELP.replace('echo "commands:"', 'other_command\n echo "commands:"'),
    HELP.replace('echo "   start       Start the service"', 'echo "   $ACTION  Start the service"'),
    HELP.replace('echo "   version     Print the installed version"', 'echo "   --password  PRIVATE_SENTINEL"'),
    HELP.replace(' echo "commands:"', '}\nother_help()\n{\n echo "commands:"'),
    HELP.rstrip()[:-1] + '\n',
    'echo "Usage: control.sh <command>"\n',
    'echo "Usage: control.sh <options>"\n',
    'cat <<EOF\n' + HELP + 'EOF\n',
])
def test_incomplete_separated_dynamic_or_sensitive_help_table_is_not_public(engine, source):
    rows, output = project(source, engine)
    assert not selected(rows, 'documented_public_usage')
    assert 'PRIVATE_SENTINEL' not in output


def test_projection_does_not_execute_or_export_opaque_contents(engine, tmp_path):
    marker = tmp_path / 'must-not-execute'
    source = 'cat <<EOF\nPASSWORD=PRIVATE_SENTINEL\n' + str(marker) + '\nEOF\n'
    source += 'touch ' + str(marker) + '\n' + USAGE + DISPATCH
    rows, output = project(source, engine)
    assert not marker.exists() and 'PRIVATE_SENTINEL' not in output
    assert operands(rows, 'documented_public_usage') == ['start', 'stop', 'status']


@pytest.mark.parametrize('content', ['extracts', 'original'])
@pytest.mark.parametrize('portable', [False, True])
def test_actual_collector_archive_retains_lexed_operands_and_source_hash(tmp_path, content, portable):
    from tests.test_sas94_shell_entry import package, run, tools_path

    config = tmp_path / 'config'
    control = config / 'SASMeta/MetadataServer/MetadataServer.sh'
    control.parent.mkdir(parents=True)
    marker = tmp_path / 'must-not-execute'
    source = '#!/bin/sh\ntouch ' + str(marker) + '\n'
    source += 'cat <<EOF\necho "Usage: control.sh {injected}"\nEOF\n'
    source += 'MESSAGE="Multiline text\nnot public help"\n' + HELP + DISPATCH
    control.write_text(source)
    control.chmod(0o700)
    home = tmp_path / 'empty-home'
    home.mkdir()
    local_tools = tools_path(tmp_path, optional=('sha256sum', 'readlink'))
    # Synthetic archive tests must not discover real SAS processes or roots.
    (local_tools / 'ps').unlink()
    (local_tools / 'ps').write_text('#!/bin/sh\nexit 0\n')
    (local_tools / 'ps').chmod(0o700)
    if portable:
        busybox = shutil.which('busybox')
        if not busybox:
            pytest.skip('Optional BusyBox AWK unavailable')
        (local_tools / 'awk').unlink()
        (local_tools / 'awk').write_text('#!/bin/sh\nexec ' + shlex.quote(busybox) + ' awk "$@"\n')
        (local_tools / 'awk').chmod(0o700)
    result, destination = run(tmp_path, '--roles', 'metadata', '--config-root', config,
                              '--sas-home', home, '--skip-sas', '--file-content', content,
                              tools=local_tools, timeout=70)
    assert result.returncode == 0, result.stdout + result.stderr
    _, archives, bundle = package(destination)
    assert archives and bundle['package_verification']['verified']
    assert not marker.exists()
    rows = [row for row in bundle['inventories']['service_actions']
            if row['source']['path'] == str(control)]
    assert rows
    assert all(row['source']['sha256'] == hashlib.sha256(source.encode()).hexdigest() for row in rows)
    public, = [row for row in rows if row['record_scope'] == 'documented_public_usage']
    assert public['actions'] == ['start', 'stop', 'configtest', 'version']
    assert public['source']['line'] == source.splitlines().index(' echo "Usage: control.sh <command>"') + 1
    dispatch = [row for row in rows if row['record_scope'] == 'declared_argument_case_labels']
    assert [action for row in dispatch for action in row['actions']] == ['start', '-start', 'stop', '--stop']
