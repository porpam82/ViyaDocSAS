"""Guard source contract and realistic CSV outcomes; no SAS engine is executed."""
import csv
from pathlib import Path
import re

import pytest

from tests.test_sas94_shell_sas import (
    CONTEXT, META_STATUS, PREFIX, metadata_files, parse, write_csv,
)


PROGRAM = Path(__file__).resolve().parents[1] / 'collectors/sas94/Collect-SAS94-Metadata.sas'


def test_repository_guard_dequotes_comparison_only_and_keeps_true_mismatch_stop():
    source = PROGRAM.read_text()
    raw_assignment = source.index("active_repository=getoption('METAREPOSITORY');")
    context = source.index("context_key='METAREPOSITORY';", raw_assignment)
    guard = source.index("phase='connection_guard';", context)
    query = source.index('do type_index=1 to type_count;', guard)
    assert 'value=active_repository;' in source[context:guard]
    # Context must retain the actual GETOPTION representation for diagnosis.
    assert not re.search(r'active_repository\s*=\s*dequote', source[raw_assignment:guard], re.I)
    guard_source = source[guard:query]
    assert 'missing(dequote(strip(active_repository)))' in guard_source
    assert re.search(
        r'if not missing\(dequote\(strip\(expected_repository\)\)\) and\s+'
        r'dequote\(strip\(expected_repository\)\) ne dequote\(strip\(active_repository\)\) then do;\s+'
        r"status='not_run_repository_mismatch';.*?link status_row;\s+stop;\s+end;",
        guard_source, re.S)
    # Do not use a case fold, substring test or automatic fallback repository.
    assert not re.search(r'\b(upcase|lowcase|find|index)\s*\(', guard_source, re.I)


@pytest.mark.parametrize('active', ['Foundation', "'Foundation'", '"Foundation"'])
def test_successful_query_with_getoption_repository_spelling_preserves_raw_context(tmp_path, active):
    files = metadata_files(tmp_path)
    write_csv(tmp_path / 'metadata-context.csv', CONTEXT,
              [PREFIX + ['METASERVER', 'metadata.fixture.example', 'ok'],
               PREFIX + ['METAPORT', '8561', 'ok'],
               PREFIX + ['METAREPOSITORY', active, 'ok'],
               PREFIX + ['expected_repository', 'Foundation', 'ok']])
    check, _ = parse('metadata_check', files)
    assert check.returncode == 0
    _, facts = parse('metadata', files)
    repository = next(f for f in facts if f['value'].get('key') == 'METAREPOSITORY')
    assert repository['value']['value'] == active
    _, endpoints = parse('endpoints', files)
    assert endpoints and all(f['value']['query_completed'] for f in endpoints)


def test_true_repository_mismatch_remains_partial_and_never_yields_endpoints(tmp_path):
    files = metadata_files(tmp_path)
    write_csv(tmp_path / 'metadata-context.csv', CONTEXT,
              [PREFIX + ['METASERVER', 'metadata.fixture.example', 'ok'],
               PREFIX + ['METAPORT', '8561', 'ok'],
               PREFIX + ['METAREPOSITORY', "'Other Repository'", 'ok'],
               PREFIX + ['expected_repository', 'Foundation', 'ok']])
    for name in ('metadata-objects.csv', 'metadata-attributes.csv', 'metadata-associations.csv'):
        path = tmp_path / name
        with path.open(newline='') as stream:
            header = next(csv.reader(stream))
        write_csv(path, header, [])
    write_csv(tmp_path / 'metadata-status.csv', META_STATUS,
              [[PREFIX[0], PREFIX[1], 'connection_guard', '', '', 'active_metadata_connection',
                '', 'not_run_repository_mismatch', 'Expected repository differs from active repository.'],
               [PREFIX[0], PREFIX[1], 'sas_execution', '', '', 'metadata_data_step',
                '0', 'data_step_ok_review_query_status', '']])
    check, _ = parse('metadata_check', files)
    assert check.returncode == 2
    _, endpoints = parse('endpoints', files, salvage=True)
    assert not endpoints
    _, facts = parse('metadata', files, salvage=True)
    assert any(f['value'].get('status') == 'not_run_repository_mismatch' for f in facts)
