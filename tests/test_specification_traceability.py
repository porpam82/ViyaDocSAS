"""The recovered specification must stay connected to executed behavior tests."""
from copy import deepcopy
import json

import pytest

from scripts.specification_regression import (
    MATRIX, OFFLINE_TEST, REQUIRED_SCENARIOS, evaluate_results, junit_results, render_markdown, validate_traceability,
)


@pytest.fixture
def matrix():
    return json.loads(MATRIX.read_text())


def test_every_original_template_field_and_mandatory_scenario_has_live_behavior_links(matrix):
    assert validate_traceability(matrix) == []
    assert MATRIX.with_suffix('.md').read_text() == render_markdown(matrix)
    assert sum(len(row['fields']) for row in matrix['requirements']) == 307


@pytest.mark.parametrize('mutation,expected', [
    ('missing_field', 'exactly once'), ('duplicate_field', 'exactly once'),
    ('invented_field', 'exactly once'), ('invented_test', 'nonexistent test'),
    ('missing_tests', 'no behavioral test'), ('invented_source', 'nonexistent parser_implementation'),
    ('path_escape', 'nonexistent parser_implementation'), ('missing_scenario', 'Missing mandatory scenarios'),
    ('offline_skip_allowed', 'Offline workflow must execute'),
    ('scenario_skip_allowed', 'mandatory scenario tests must execute every case'),
    ('duplicate_requirement', 'Duplicate requirement'), ('lost_field_detail', 'field requirement detail'),
])
def test_negative_traceability_changes_block_release(matrix, mutation, expected):
    first = matrix['requirements'][0]
    if mutation == 'missing_field':
        first['fields'].pop()
    elif mutation == 'duplicate_field':
        first['fields'].append(first['fields'][0])
    elif mutation == 'invented_field':
        first['fields'].append('invented.report.field')
    elif mutation == 'invented_test':
        first['tests'] = ['tests/test_sas94_cover.py::test_this_does_not_exist']
    elif mutation == 'missing_tests':
        first['tests'] = []
    elif mutation == 'invented_source':
        first['parser_implementation'] = ['app/nonexistent.py']
    elif mutation == 'path_escape':
        first['parser_implementation'] = ['/etc/passwd']
    elif mutation == 'missing_scenario':
        for row in matrix['requirements']:
            row['scenarios'] = [value for value in row['scenarios'] if value != 'logging.non_file_appender']
    elif mutation == 'offline_skip_allowed':
        for row in matrix['requirements']:
            row.pop('must_execute_without_skip', None)
    elif mutation == 'scenario_skip_allowed':
        next(row for row in matrix['requirements'] if row['id']=='S94-SCENARIO-FOLDERS-02').pop('must_execute_without_skip')
    elif mutation == 'duplicate_requirement':
        matrix['requirements'].append(deepcopy(first))
    elif mutation == 'lost_field_detail':
        first['field_requirements'] = {}
    assert any(expected in error for error in validate_traceability(matrix))


def test_junit_uses_executed_parameter_cases_not_exit_code_or_claimed_totals(tmp_path):
    path = tmp_path/'results.xml'
    path.write_text('''<testsuites><testsuite tests="999" failures="0">
      <testcase classname="tests.test_example" name="test_rule[good]"/>
      <testcase classname="tests.test_example" name="test_rule[unavailable]"><skipped/></testcase>
      <testcase classname="tests.test_example" name="test_bad"><failure>synthetic</failure></testcase>
      <testcase classname="tests.test_example" name="test_error"><error>synthetic</error></testcase>
    </testsuite></testsuites>''')
    assert junit_results(path) == {
        'tests/test_example.py::test_rule':['passed', 'skipped'],
        'tests/test_example.py::test_bad':['failed'],
        'tests/test_example.py::test_error':['failed'],
    }


@pytest.mark.parametrize('states', [[], ['skipped'], ['failed'], ['passed', 'failed']])
def test_missing_skipped_or_failed_behavior_cannot_prove_requirement(states):
    selected = {'requirements':[{'id':'required', 'tests':['tests/test_example.py::test_rule']}]}
    records = evaluate_results(selected, {'tests/test_example.py::test_rule':states})
    assert records[0]['status'] == 'failed'


def test_optional_executable_parameter_may_skip_only_when_another_case_passed():
    selected = {'requirements':[{'id':'portable', 'tests':['tests/test_example.py::test_rule']}]}
    assert evaluate_results(selected, {'tests/test_example.py::test_rule':['passed', 'skipped']})[0]['status'] == 'passed'


@pytest.mark.parametrize('states', [[], ['skipped'], ['passed', 'skipped'], ['failed']])
def test_offline_acceptance_must_execute_without_skip(matrix, states):
    results = {node:['passed'] for row in matrix['requirements'] for node in row['tests']}
    results[OFFLINE_TEST] = states
    records = evaluate_results(matrix, results)
    assert next(row for row in records if row['id']=='S94-NO-AI')['status'] == 'failed'


def test_complete_passing_behavior_execution_satisfies_every_linked_requirement(matrix):
    results = {node:['passed'] for row in matrix['requirements'] for node in row['tests']}
    assert all(row['status']=='passed' for row in evaluate_results(matrix, results))


def test_one_passed_parameter_cannot_hide_a_skipped_mandatory_inventory_scenario(matrix):
    results = {node:['passed'] for row in matrix['requirements'] for node in row['tests']}
    requirement = next(row for row in matrix['requirements'] if row['id']=='S94-SCENARIO-FOLDERS-02')
    assert set(requirement['scenarios']) == {'inventory.no_independent_directory', 'inventory.optional_missing'}
    results[requirement['tests'][0]] = ['passed', 'skipped']
    records = evaluate_results(matrix, results)
    assert next(row for row in records if row['id']==requirement['id'])['status'] == 'failed'


@pytest.mark.parametrize('scenario', [
    'cover.complete_catalogue', 'cover.original_boundary', 'cover.automatic_pagination',
    'cover.supplied_licence_precedence', 'cover.source_separation', 'cover.targeted_revision',
])
def test_owner_required_cover_scenarios_cannot_be_removed_from_release_gate(matrix, scenario):
    cover = next(row for row in matrix['requirements'] if row['id']=='S94-COVER')
    assert scenario in cover['scenarios']
    assert set(cover['must_execute_without_skip']) == set(cover['tests'])
    for row in matrix['requirements']:
        row['scenarios'] = [value for value in row['scenarios'] if value != scenario]
    assert any('Missing mandatory scenarios' in error and scenario in error
               for error in validate_traceability(matrix))


@pytest.mark.parametrize('states', [[], ['skipped'], ['passed', 'skipped'], ['failed']])
def test_cover_catalogue_acceptance_cannot_skip_any_linked_case(matrix, states):
    results = {node:['passed'] for row in matrix['requirements'] for node in row['tests']}
    requirement = next(row for row in matrix['requirements'] if row['id']=='S94-COVER')
    for selector in requirement['tests']:
        changed = {**results, selector:states}
        records = evaluate_results(matrix, changed)
        assert next(row for row in records if row['id']==requirement['id'])['status']=='failed', selector


@pytest.mark.parametrize('scenario', [
    'docx.review_highlight_preservation', 'docx.exact_field_occurrence',
])
def test_confirmed_highlight_defect_scenarios_cannot_be_removed_or_made_optional(matrix, scenario):
    gate = next(row for row in matrix['requirements'] if row['id']=='S94-DOCX-GATE')
    assert scenario in gate['scenarios']
    for row in matrix['requirements']:
        if scenario in row['scenarios']:
            assert set(row['must_execute_without_skip']) == set(row['tests'])
        row['scenarios'] = [value for value in row['scenarios'] if value != scenario]
    assert any('Missing mandatory scenarios' in error and scenario in error
               for error in validate_traceability(matrix))


@pytest.mark.parametrize('scenario', sorted(REQUIRED_SCENARIOS))
def test_required_scenario_removal_blocks_release(matrix, scenario):
    matching = [row for row in matrix['requirements'] if scenario in row['scenarios']]
    assert matching, scenario
    for row in matching:
        assert set(row['must_execute_without_skip']) == set(row['tests'])
        row['scenarios'].remove(scenario)
    assert any('Missing mandatory scenarios' in error and scenario in error
               for error in validate_traceability(matrix))


@pytest.mark.parametrize('states', [[], ['skipped'], ['passed', 'skipped'], ['failed']])
def test_report_quality_corrections_require_every_linked_case(matrix, states):
    results = {node: ['passed'] for row in matrix['requirements'] for node in row['tests']}
    selected = {'S94-DOCX-INTEGRITY-P0', 'S94-PRODUCT-NAMES', 'S94-SCENARIO-LOG-09',
                'S94-SERVICE-QUALITY', 'S94-05', 'S94-09', 'S94-10'}
    requirements = [row for row in matrix['requirements'] if row['id'] in selected]
    assert {row['id'] for row in requirements} == selected
    for requirement in requirements:
        assert set(requirement['must_execute_without_skip']) == set(requirement['tests'])
        for selector in requirement['tests']:
            records = evaluate_results(matrix, {**results, selector: states})
            assert next(row for row in records if row['id'] == requirement['id'])['status'] == 'failed', selector


def test_recovered_drafts_are_not_relabelled_as_owner_approval(matrix):
    assert matrix['approval_gaps']
    for ident in ['S94-04-PORTS', 'S94-05', 'S94-07', 'S94-10']:
        row = next(row for row in matrix['requirements'] if row['id']==ident)
        assert 'full historical approval not established' in row['approval_status']


def test_ci_executes_full_release_gate_with_required_offline_prerequisite():
    from scripts.specification_regression import ROOT
    workflow = (ROOT/'.github/workflows/regression.yml').read_text()
    assert 'scripts/specification_regression.py --output' in workflow
    assert '--requirements-only' not in workflow
    assert 'bubblewrap' in workflow
    assert 'pull_request:' in workflow and 'push:' in workflow
    assert 'continue-on-error' not in workflow


@pytest.mark.parametrize('outcome,pytest_code', [('offline_skipped',0), ('missing_junit',0), ('unlinked_failure',1)])
def test_release_command_rejects_skips_missing_results_and_unlinked_suite_failure(tmp_path, monkeypatch, matrix, outcome, pytest_code):
    import types
    import xml.etree.ElementTree as ET
    from scripts import specification_regression as runner
    # Synthetic JUnit is a unit test of the gate itself, never acceptance evidence.
    def pretend_pytest(command, cwd):
        assert command[:4] == [runner.sys.executable, '-m', 'pytest', '-q']
        assert 'tests' in command  # The release default includes unlinked tests too.
        if outcome != 'missing_junit':
            suite = ET.Element('testsuite')
            for nodeid in sorted({node for row in matrix['requirements'] for node in row['tests']}):
                path, name = nodeid.split('::')
                case = ET.SubElement(suite, 'testcase', classname=path.removesuffix('.py').replace('/','.'), name=name)
                if nodeid == OFFLINE_TEST and outcome == 'offline_skipped':
                    ET.SubElement(case, 'skipped')
            path = next(value.split('=',1)[1] for value in command if value.startswith('--junitxml='))
            ET.ElementTree(suite).write(path)
        return types.SimpleNamespace(returncode=pytest_code)
    monkeypatch.setattr(runner.subprocess, 'run', pretend_pytest)
    # Avoid modifying the pytest process's inherited hard resource limits.
    monkeypatch.setattr(runner.sys, 'platform', 'synthetic-gate-test')
    destination = tmp_path/'synthetic-unit-output'
    assert runner.main(['--output',str(destination)]) == 1
    saved = json.loads((destination/'specification-results.json').read_text())
    assert saved['status']=='failed' and saved['pytest_exit_code']==pytest_code
