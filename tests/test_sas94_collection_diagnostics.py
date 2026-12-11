"""Expected omissions remain visible without disguising genuine failures."""
import json
from pathlib import Path
import subprocess

import pytest

from app.platforms.sas94.shell_collection import _operation_outcome

from tests.test_sas94_shell_entry import ROOT


def test_collector_and_renderer_keep_exact_diagnostic_classes_and_failures(tmp_path):
    events = tmp_path / 'validation/events.jsonl'
    events.parent.mkdir()
    fixtures = [
        ('partial', 'payload_subtree_not_inspected', 'SKIPPED', 'expected_exclusion'),
        ('partial', 'historical_candidate_content_not_interpreted_or_used_as_live_configuration', 'SKIPPED', 'expected_exclusion'),
        ('not_available', 'not_found_within_selected_roots_and_bounds;optional', 'SKIPPED', 'optional_omission'),
        ('not_available', 'not_found_within_selected_roots_and_bounds;topology', 'WARNING', 'significant_warning'),
        ('partial', 'active_scan_time_limit', 'WARNING', 'significant_warning'),
        ('partial', 'parser_reports_incomplete_or_unavailable_fields', 'WARNING', 'significant_warning'),
        ('failed', 'payload_subtree_not_inspected', 'FAILED', 'failure'),
        ('error', 'not_found_within_selected_roots_and_bounds;optional', 'FAILED', 'failure'),
        ('partial', 'payload_subtree_not_inspected_extra', 'WARNING', 'significant_warning'),
        ('not_available', 'explicitly_skipped', 'SKIPPED', 'operator_skip'),
    ]
    events.write_text(''.join(json.dumps({'probe': 'fixture', 'status': s, 'detail': reason}) + '\n'
                              for s, reason, _, _ in fixtures))
    program = ROOT / 'collectors/sas94/render_sas94_report.awk'
    result = subprocess.run(['awk', '-v', 'mode=status_summary', '-f', str(program), str(events)],
                            text=True, capture_output=True, check=True)
    summary = json.loads(result.stdout)
    assert summary['outcomes'] == {'SUCCESS': 0, 'NOT_APPLICABLE': 0, 'SKIPPED': 4, 'WARNING': 4, 'FAILED': 2}
    assert summary['diagnostic_classes']['expected_exclusion'] == 2
    assert summary['diagnostic_classes']['optional_omission'] == 1
    assert summary['diagnostic_classes']['operator_skip'] == 1
    assert summary['informational_operations'] == 3
    assert summary['status'] == 'partial' and summary['effective_failures'] == 2
    assert summary['operations'] == sum(summary['diagnostic_classes'].values()) == len(fixtures)
    # Compare both implementations against the same independent expectations.
    functions = 'BEGIN {FS="\\t"} {print s94_outcome($1,$2) "\\t" s94_diagnostic_class($1,$2)}'
    driver = tmp_path / 'driver.awk'
    driver.write_text(functions)
    tool = subprocess.run(['awk', '-f', str(ROOT / 'collectors/sas94/sas94_json.awk'), '-f', str(driver)],
                          input=''.join(s+'\t'+r+'\n' for s,r,_,_ in fixtures),
                          text=True, capture_output=True, check=True)
    assert tool.stdout.splitlines() == [outcome+'\t'+category for _,_,outcome,category in fixtures]
    for status, reason, outcome, category in fixtures:
        _operation_outcome({'status': status, 'reason': reason, 'outcome': outcome,
                            'diagnostic_class': category}, 'reason')


def test_importer_preserves_legacy_warning_and_rejects_false_optional_success():
    row = {'status': 'partial', 'detail': 'payload_subtree_not_inspected', 'outcome': 'WARNING'}
    _operation_outcome(row, 'detail')
    with pytest.raises(ValueError):
        _operation_outcome({**row, 'outcome': 'SKIPPED'}, 'detail')
    with pytest.raises(ValueError):
        _operation_outcome({**row, 'status': 'failed', 'outcome': 'SKIPPED',
                            'diagnostic_class': 'expected_exclusion'}, 'detail')
    with pytest.raises(ValueError):
        _operation_outcome({'status': 'not_available', 'reason': 'not_found_within_selected_roots_and_bounds;topology',
                            'outcome': 'SKIPPED', 'diagnostic_class': 'optional_omission'}, 'reason')
