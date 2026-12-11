"""Selected agent helpers require literal source and captured path evidence."""
import hashlib
import json
import shlex
import shutil

import pytest

from tests.test_sas94_service_operand_lexing import engine
from tests.test_sas94_shell_files import parse, values


OUTER = '/synthetic/Web/SASEnvironmentManager/agent-fixture/bin/hq-agent.sh'
SELECTOR = '/synthetic/Web/SASEnvironmentManager/agent-fixture/conf/rollback.properties'
WRAPPER = '''#!/bin/sh
FINDNAME=$0
while [ -h $FINDNAME ] ; do FINDNAME=`ls -ld $FINDNAME | awk '{print $NF}'` ; done
RUNDIR=`echo $FINDNAME | sed -e 's@/[^/]*$@@'`
unset FINDNAME
if test -d $RUNDIR; then
cd $RUNDIR/..
else
cd ..
fi
ROLLBACK_PROPERTIES=conf/rollback.properties
PROP_NAME=set.HQ_AGENT_BUNDLE
HQ_JAVA_HOME=/synthetic/runtime/java
export HQ_JAVA_HOME
AGENT_BUNDLE=`grep $PROP_NAME $ROLLBACK_PROPERTIES | awk -F= '{print $2}'`
if test -d "./bundles/$AGENT_BUNDLE"; then
chmod -R +x ./bundles/$AGENT_BUNDLE/bin/* > /dev/null 2>&1
chmod -R +x ./bundles/$AGENT_BUNDLE/pdk/lib/*.sl > /dev/null 2>&1
chmod +x ./bundles/$AGENT_BUNDLE/* > /dev/null 2>&1
if [ $1 = "set-property" ];
then
./bundles/$AGENT_BUNDLE/bin/hq-agent-nowrapper.sh "$@"
else
./bundles/$AGENT_BUNDLE/bin/hq-agent.sh "$@"
fi
else
echo "Bundle $AGENT_BUNDLE does not exist!"
fi
'''


def test_exact_wrapper_declares_conditional_branch_contract_without_execution(engine, tmp_path):
    rows, _ = parse(WRAPPER, 'service_control', source=OUTER, executable=engine)
    contract, = values(rows, 'sas.service.delegate')
    assert contract == {
        'contract': 'hq_agent_selected_bundle_v1',
        'selector_relative_path': '../conf/rollback.properties',
        'selector_key': 'set.HQ_AGENT_BUNDLE',
        'bundle_root_relative_path': '../bundles',
        'branches': [
            {'first_argument_equals': 'set-property', 'helper_relative_path': 'bin/hq-agent-nowrapper.sh'},
            {'first_argument_not_equals': 'set-property', 'helper_relative_path': 'bin/hq-agent.sh'}],
        'forwards_all_arguments': True,
        'working_directory': 'wrapper_parent',
        'path_resolution_conditions': ['absolute_wrapper_invocation',
            'symlink_free_wrapper_and_parent_chain', 'whitespace_free_wrapper_path'],
        'runtime_tested': False,
    }
    fact, = [row for row in rows if row['key'] == 'sas.service.delegate']
    assert fact['source']['line'] == 15
    assert fact['source']['sha256'] == 'a' * 64
    assert not values(rows, 'sas.service.delegate_path_observation')
    assert not (tmp_path / 'bundles').exists()


def test_equivalent_fixed_statement_spacing_retains_contract(engine):
    source = WRAPPER.replace('chmod +x', 'chmod  +x').replace('if [ $1 = "set-property" ];', 'if [ $1 = "set-property" ]')
    rows, _ = parse(source, 'service_control', source=OUTER, executable=engine)
    assert len(values(rows, 'sas.service.delegate')) == 1


@pytest.mark.parametrize('old,new', [
    ('cd $RUNDIR/..', 'cd /another/root'),
    ('conf/rollback.properties', 'conf/other.properties'),
    ('set.HQ_AGENT_BUNDLE', 'set.OTHER_BUNDLE'),
    ('"$@"', '"$*"'),
    ('hq-agent-nowrapper.sh', 'hq-agent.sh'),
    ('HQ_JAVA_HOME=/synthetic/runtime/java', 'HQ_JAVA_HOME=$(touch PRIVATE_SENTINEL)'),
    ('unset FINDNAME', 'unset FINDNAME; AGENT_BUNDLE=other'),
    ('chmod +x', 'unknown_command +x'),
])
def test_mutated_wrapper_cannot_supply_a_delegate_contract(engine, old, new):
    rows, output = parse(WRAPPER.replace(old, new), 'service_control', source=OUTER, executable=engine)
    assert not values(rows, 'sas.service.delegate')
    assert 'PRIVATE_SENTINEL' not in output


def test_literal_selector_is_unique_preserves_line_hash_and_omits_other_settings(engine):
    source = '# unrelated note\nset.HQ_AGENT_BUNDLE=agent-active_1\nPASSWORD=PRIVATE_SENTINEL\n'
    rows, output = parse(source, 'properties', source=SELECTOR, executable=engine)
    fact, = [row for row in rows if row['key'] == 'sas.service.bundle_selector']
    assert fact['value'] == {'contract': 'hq_agent_selected_bundle_v1',
        'property': 'set.HQ_AGENT_BUNDLE', 'bundle': 'agent-active_1',
        'compatible_match_count': 1, 'runtime_tested': False}
    assert fact['source']['line'] == 2 and fact['source']['sha256'] == 'a' * 64
    assert not values(rows, 'sas.configuration')
    assert 'PRIVATE_SENTINEL' not in output


@pytest.mark.parametrize('source', [
    'set.HQ_AGENT_BUNDLE=active\nset.HQ_AGENT_BUNDLE=active\n',
    'set.HQ_AGENT_BUNDLE=active\nset.HQ_AGENT_BUNDLE=old\n',
    'set.HQ_AGENT_BUNDLE=active\n# set.HQ_AGENT_BUNDLE=old\n',
    'set.HQ_AGENT_BUNDLE=active\nother.setXHQ_AGENT_BUNDLE=old\n',
    'set.HQ_AGENT_BUNDLE=../outside\n',
    'set.HQ_AGENT_BUNDLE=/outside\n',
    'set.HQ_AGENT_BUNDLE=active/child\n',
    'set.HQ_AGENT_BUNDLE=$OTHER\n',
    'set.HQ_AGENT_BUNDLE=$(touch PRIVATE_SENTINEL)\n',
    'set.HQ_AGENT_BUNDLE="active"\n',
    'set.HQ_AGENT_BUNDLE=active=other\n',
    ' set.HQ_AGENT_BUNDLE=active\n',
    'set.HQ_AGENT_BUNDLE=active \n',
    'set.HQ_AGENT_BUNDLE=\n',
    'unrelated=active\n',
])
def test_ambiguous_nonliteral_or_unsafe_selector_is_not_exported(engine, source):
    rows, output = parse(source, 'properties', source=SELECTOR, executable=engine)
    assert not values(rows, 'sas.service.bundle_selector')
    assert values(rows, 'sas.service.delegate_assessment')
    assert 'PRIVATE_SENTINEL' not in output


def test_oversized_selector_source_is_not_treated_as_complete(engine):
    source = 'set.HQ_AGENT_BUNDLE=active\n#' + 'x' * 65536 + '\n'
    rows, _ = parse(source, 'properties', source=SELECTOR, executable=engine)
    assert not values(rows, 'sas.service.bundle_selector')
    assert values(rows, 'sas.service.delegate_assessment')[0]['reason'] == 'bundle_selector_source_limit'


def fixture(tmp_path, *, selector='set.HQ_AGENT_BUNDLE=agent-active\n', portable=False):
    from tests.test_sas94_shell_entry import tools_path

    config = tmp_path / 'config'
    root = config / 'Web/SASEnvironmentManager/agent-fixture'
    wrapper = root / 'bin/hq-agent.sh'
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text(WRAPPER)
    wrapper.chmod(0o700)
    properties = root / 'conf/rollback.properties'
    properties.parent.mkdir()
    properties.write_text(selector + 'PASSWORD=PRIVATE_SENTINEL\n')
    marker = tmp_path / 'must-not-execute'
    selected = []
    for name, actions in [('hq-agent.sh', 'start|stop|status'), ('hq-agent-nowrapper.sh', 'set-property')]:
        path = root / 'bundles/agent-active/bin' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('#!/bin/sh\necho "Usage: helper.sh {' + actions + '}"\ntouch ' + str(marker) + '\nPASSWORD=HELPER_PRIVATE_SENTINEL\n')
        # The source contains chmod commands; collection must not execute them.
        path.chmod(0o600)
        selected.append(path)
    inactive = root / 'bundles/agent-old/bin/hq-agent-nowrapper.sh'
    inactive.parent.mkdir(parents=True)
    inactive.write_text('echo "Usage: helper.sh {old_action}"\n')
    home = tmp_path / 'empty-home'
    home.mkdir()
    local_tools = tools_path(tmp_path, optional=('sha256sum', 'readlink', 'stat'))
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
    return config, home, wrapper, properties, selected, inactive, marker, local_tools


@pytest.mark.parametrize('content', ['extracts', 'original'])
@pytest.mark.parametrize('portable', [False, True])
def test_actual_archive_binds_only_selected_helpers_and_keeps_selector_projection_only(tmp_path, content, portable):
    from tests.test_sas94_shell_entry import package, run

    config, home, wrapper, properties, selected, inactive, marker, local_tools = fixture(tmp_path, portable=portable)
    result, destination = run(tmp_path, '--roles', 'middle-tier', '--config-root', config,
        '--sas-home', home, '--skip-sas', '--file-content', content, tools=local_tools, timeout=70)
    assert result.returncode == 0, result.stdout + result.stderr
    directory, archives, bundle = package(destination)
    assert archives and bundle['package_verification']['verified']
    assert not marker.exists() and all(path.stat().st_mode & 0o777 == 0o600 for path in selected)
    assert 'PRIVATE_SENTINEL' not in json.dumps(bundle)
    observed = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    selector, = [row for row in observed if row['path'] == str(properties)]
    assert selector['collected_content'] and not selector.get('original_content')
    assert not any(row['path'] == str(inactive) for row in observed)
    assert all(any(row['path'] == str(path) and row['sha256'] for row in observed) for path in selected)
    assert all(row['collected_content'] and not row.get('original_content') for row in observed if row['path'] in set(map(str, selected)))
    delegate, = [row for row in bundle['facts'] if row['key'] == 'sas.service.delegate']
    observation, = [row for row in bundle['facts'] if row['key'] == 'sas.service.delegate_path_observation']
    assert observation['value'] == {'schema': 'service-delegate-path-v1', 'path': str(wrapper),
        'absolute_path': True, 'symlink_free': True, 'parent_chain_searchable': True,
        'regular_file': True, 'whitespace_free': True, 'fingerprint_stable': True, 'probe_completed': True,
        'observer': 'collector_account', 'content_read': False}
    assert observation['evidence_class'] == 'filesystem_observation'
    assert observation['source']['sha256'] == delegate['source']['sha256'] == hashlib.sha256(WRAPPER.encode()).hexdigest()
    assert observation['source']['line'] == delegate['source']['line'] == 15
    rows = bundle['inventories']['service_actions']
    assert {row['source']['path'] for row in rows} >= set(map(str, selected))


@pytest.mark.parametrize('failure', ['conflicting_selector', 'compatible_near_key', 'changed_wrapper',
    'symlink_wrapper', 'whitespace_path', 'missing_stat', 'same_metadata_content_race'])
def test_collector_declines_unproved_targeted_helper_selection(tmp_path, failure):
    from tests.test_sas94_shell_entry import package, run

    selector = 'set.HQ_AGENT_BUNDLE=agent-active\n'
    if failure == 'conflicting_selector': selector += 'set.HQ_AGENT_BUNDLE=agent-old\n'
    if failure == 'compatible_near_key': selector += '# prefixsetXHQ_AGENT_BUNDLE=agent-old\n'
    fixture_root = tmp_path / 'with spaces' if failure == 'whitespace_path' else tmp_path
    config, home, wrapper, properties, selected, inactive, marker, local_tools = fixture(fixture_root, selector=selector)
    if failure == 'changed_wrapper': wrapper.write_text(WRAPPER + 'AGENT_BUNDLE=agent-old\n')
    if failure == 'symlink_wrapper':
        target = wrapper.with_name('opaque-wrapper-source')
        wrapper.rename(target)
        wrapper.symlink_to(target)
    if failure == 'missing_stat': (local_tools / 'stat').unlink()
    if failure == 'same_metadata_content_race':
        # Simulate an equal-size change after the first capture. Even a tool
        # reporting unchanged metadata must not defeat the fresh byte hash.
        replacement = tmp_path / 'changed-wrapper'
        replacement.write_text(WRAPPER.replace('set-property', 'get-property'))
        assert replacement.stat().st_size == wrapper.stat().st_size
        counter = tmp_path / 'wrapper-read-once'
        (local_tools / 'dd').unlink()
        (local_tools / 'dd').write_text('#!/bin/sh\nif [ "$1" = ' + shlex.quote('if=' + str(wrapper)) + ' ]; then\n'
            ' if [ -e ' + shlex.quote(str(counter)) + ' ]; then cat ' + shlex.quote(str(replacement)) + ' > ' + shlex.quote(str(wrapper)) + '\n'
            ' else : > ' + shlex.quote(str(counter)) + '; fi\nfi\nexec ' + shlex.quote(shutil.which('dd')) + ' "$@"\n')
        (local_tools / 'dd').chmod(0o700)
        (local_tools / 'stat').unlink()
        (local_tools / 'stat').write_text('#!/bin/sh\nif [ "$4" = ' + shlex.quote(str(wrapper)) + ' ]; then\n'
            ' printf "%s\\n" "constant-synthetic-wrapper-metadata"\nelse\nexec ' + shlex.quote(shutil.which('stat')) + ' "$@"\nfi\n')
        (local_tools / 'stat').chmod(0o700)
    result, destination = run(tmp_path, '--roles', 'middle-tier', '--config-root', config,
        '--sas-home', home, '--skip-sas', tools=local_tools, timeout=70)
    assert result.returncode == 0, result.stdout + result.stderr
    directory, _, bundle = package(destination)
    observed = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    assert not any(row['path'] == str(selected[1]) for row in observed)
    assert not any(row['path'] == str(inactive) for row in observed)
    assert not marker.exists()
    if failure not in {'conflicting_selector', 'compatible_near_key'}:
        assert not any(row['key'] == 'sas.service.delegate_path_observation' for row in bundle['facts'])
