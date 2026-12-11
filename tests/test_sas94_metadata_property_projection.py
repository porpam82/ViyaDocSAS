"""Safe property projections survive the shell adapter; omissions stay visible."""
import csv
import json

import pytest

from tests.test_sas94_shell_sas import PREFIX, metadata_files, parse


LAUNCH_PROJECTION = 'METADATA_GETATTR; launch-script projection only; command arguments omitted'


def append_property(root, name, value, *, source='METADATA_GETATTR; selected attributes only',
                    status='ok'):
    with (root / 'metadata-attributes.csv').open('a', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(PREFIX + ['Property', 'A.Projection', 'PropertyName', name, '0', 'ok'])
        writer.writerow(PREFIX[:2] + [source, 'Property', 'A.Projection', 'DefaultValue', value, '0', status])


@pytest.mark.parametrize('name,value', [
    ('LogExt', '.log'), ('OutputDir', '/synthetic/output'), ('OutDir', '/synthetic/output'),
    ('Directory', '/synthetic/work'), ('LoadBalancing', 'Cost'), ('LoadBalance', '1'),
])
def test_required_scalar_defaults_survive_with_row_provenance(tmp_path, name, value):
    files = metadata_files(tmp_path)
    append_property(tmp_path, name, value)
    result, facts = parse('metadata', files)
    assert result.returncode == 0 and not result.stderr
    record, = [row for row in facts if row.get('value', {}).get('attribute') == 'DefaultValue']
    assert record['value']['value'] == value and record['status'] == 'confirmed'
    assert record['source']['file'].endswith('metadata-attributes.csv')
    assert record['source']['line'] > 1


@pytest.mark.parametrize('name', ['Command', 'CmdLine'])
@pytest.mark.parametrize('value', ['/synthetic/WorkspaceServer.sh', '/synthetic/with spaces/WorkspaceServer.sh'])
def test_marked_launch_script_is_a_literal_path_with_no_operands(tmp_path, name, value):
    files = metadata_files(tmp_path)
    append_property(tmp_path, name, value, source=LAUNCH_PROJECTION)
    result, facts = parse('metadata', files)
    assert result.returncode == 0 and not result.stderr
    record, = [row for row in facts if row.get('value', {}).get('attribute') == 'DefaultValue']
    assert record['value']['value'] == value
    assert record['value']['source'] == LAUNCH_PROJECTION


@pytest.mark.parametrize('value,source', [
    ('/synthetic/WorkspaceServer.sh', 'METADATA_GETATTR'),
    ('relative/WorkspaceServer.sh', LAUNCH_PROJECTION),
    ('/synthetic/WorkspaceServer.sh -flag', LAUNCH_PROJECTION),
    ('/synthetic/WorkspaceServer.sh /another/Other.sh', LAUNCH_PROJECTION),
    ('/synthetic/../WorkspaceServer.sh', LAUNCH_PROJECTION),
    ('/$VARIABLE/WorkspaceServer.sh', LAUNCH_PROJECTION),
    ('/synthetic/$(side-effect).sh', LAUNCH_PROJECTION),
    ('/synthetic/one;two.sh', LAUNCH_PROJECTION),
    ('"/synthetic/WorkspaceServer.sh"', LAUNCH_PROJECTION),
    ('/synthetic/one\ntwo.sh', LAUNCH_PROJECTION),
    ('/synthetic/' + chr(96) + 'side-effect' + chr(96) + '.sh', LAUNCH_PROJECTION),
])
def test_unprojected_or_unsafe_commands_are_rejected_without_value_disclosure(tmp_path, value, source):
    files = metadata_files(tmp_path)
    append_property(tmp_path, 'Command', value, source=source)
    result, facts = parse('metadata', files)
    assert result.returncode == 2 and not result.stderr
    record, = [row for row in facts if row.get('value', {}).get('attribute') == 'DefaultValue']
    assert record['value']['value'] is None and record['status'] == 'not_found'
    assert any(row.get('value', {}).get('reason') == 'invalid_launch_script_projection' for row in facts)


@pytest.mark.parametrize('name,value', [
    ('UnrelatedSetting', 'PRIVATE_UNAPPROVED_VALUE'),
    ('Password', 'PRIVATE_UNAPPROVED_VALUE'),
    ('LogExt', '{sas002}PRIVATE_ENCODED_CREDENTIAL'),
    ('OutputDir', 'password=PRIVATE_PASSWORD_VALUE'),
])
def test_arbitrary_and_sensitive_default_values_remain_omitted(tmp_path, name, value):
    files = metadata_files(tmp_path)
    append_property(tmp_path, name, value)
    result, facts = parse('metadata', files)
    assert result.returncode == 2
    assert value not in result.stdout + result.stderr
    assert not any(row.get('value', {}).get('value') == value for row in facts)


@pytest.mark.parametrize('status', [
    'no_visible_notes', 'not_applicable_note_role', 'not_applicable_operational_search_history',
    'completed_no_allowlisted_note_properties',
])
def test_scoped_note_outcomes_are_preserved_without_claiming_field_coverage(tmp_path, status):
    files = metadata_files(tmp_path)
    detail = 'Visible-query scope only; required installation fields need independent evidence.'
    with (tmp_path / 'metadata-status.csv').open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerow(
            PREFIX[:2] + ['repository_notes', 'SoftwareComponent', 'A.Component', 'Notes', '0', status, detail])
    result, facts = parse('metadata', files)
    assert result.returncode == 0
    row, = [item for item in facts if item.get('value', {}).get('status') == status]
    assert row['value']['detail'] == detail
    check, _ = parse('metadata_check', files)
    assert check.returncode == 0
    assert not any(item.get('value', {}).get('attribute', '').startswith('RepositoryPath:') for item in facts)


@pytest.mark.parametrize('status', [
    'partial_notes_not_available', 'partial_note_unavailable_or_truncated',
    'partial_note_limit', 'partial_time_budget', 'partial_connection_error',
])
def test_actual_note_query_failures_still_block_a_completed_metadata_check(tmp_path, status):
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-status.csv').open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerow(
            PREFIX[:2] + ['repository_notes', 'SoftwareComponent', 'A.Component', 'Notes', '-1', status, 'No absence claim.'])
    result, facts = parse('metadata', files)
    assert any(row.get('value', {}).get('status') == status for row in facts)
    check, _ = parse('metadata_check', files)
    assert check.returncode == 2
    assert status in json.dumps(facts)
