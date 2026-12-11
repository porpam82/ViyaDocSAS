"""A partial dispatcher cannot discard the same script's documented commands."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.report import NS, generate_report
from tests.test_sas94_service_quality import actions, service_model, service_row
from tests.test_sas94_startup_declarations import WEB


def partial(values, **kwargs):
    record = actions(values, **kwargs)
    record['value']['complete'] = False
    return record


@pytest.mark.parametrize('declared', [
    ['start2_tag'], ['start'], ['start', '-start', 'stop', '-stop', 'start2_tag'],
])
def test_partial_dispatch_keeps_every_explicit_public_operand(declared):
    data = service_model(partial(declared), partial(
        ['start', 'stop', 'status', 'restart'], purpose='documented_public_usage'))
    record = service_row(data)['operands']
    assert record['value'] == 'start, stop, restart, status'
    assert record['complete'] is False and record['runtime_tested'] is False
    assert record['status'] == 'confirmed' and not record.get('highlight')
    assert record['declared_dispatch_actions'] == sorted(declared)
    assert any(issue['kind'] == 'partial_dispatch_corroboration' for issue in data.issues)
    assert not any(issue['kind'] == 'public_usage_conflict' for issue in data.issues)


def test_typed_partial_and_legacy_multiword_corroboration_are_distinct():
    usage = partial(['start', 'stat up', 'custom down'], purpose='documented_public_usage')
    current = service_row(service_model(partial(['start', 'stat']), usage))['operands']
    assert current['value'] == 'start, custom down, stat up'
    legacy = service_model(actions(['start', 'stat']), usage)
    assert service_row(legacy)['operands']['value'] == 'start, stat up'
    assert any(issue['kind'] == 'legacy_dispatch_corroboration' for issue in legacy.issues)


def test_documented_dash_operands_preserve_exact_public_spelling():
    record = service_row(service_model(partial(['-start']), partial(
        ['-start', '--status', 'custom command'], purpose='documented_public_usage')))['operands']
    assert record['value'] == '-start, --status, custom command'


@pytest.mark.parametrize('declared,expected', [
    (['start', '-start', 'stop', '-stop', 'start2_tag'], 'start, stop'),
    (['-start', '--status', '-internal_tag'], '-start, --status'),
])
def test_dispatch_aliases_preserve_supported_spelling_without_invented_bare_forms(declared, expected):
    record = service_row(service_model(partial(declared)))['operands']
    assert record['value'] == expected
    assert record['declared_dispatch_actions'] == sorted(declared)


@pytest.mark.parametrize('change', ['host', 'sha256', 'conflicting_usage'])
def test_partial_dispatch_does_not_override_capture_or_usage_conflicts(change):
    usage = partial(['start', 'custom_command'], purpose='documented_public_usage')
    extra = []
    if change == 'host':
        usage['host'] = 'another-host'
    elif change == 'sha256':
        usage['source']['sha256'] = 'c' * 64
    else:
        extra = [partial(['start', 'different_command'], purpose='documented_public_usage', line=9)]
    record = service_row(service_model(partial(['start', 'start2_tag']), usage, *extra))['operands']
    assert record['value'] == 'start'


def test_actual_docx_contains_public_commands_with_partial_dispatch(tmp_path):
    data = service_model(partial(['start2_tag']), partial(
        ['start', 'stop', 'restart', 'status'], purpose='documented_public_usage'))
    output = tmp_path / 'documented-operands.docx'
    generate_report(data.r.bundle, output)
    with ZipFile(output) as package:
        root = etree.fromstring(package.read('word/document.xml'))
    row = next(row for row in root.findall('.//w:tr', NS)
               if [text_of(cell).strip() for cell in row.findall('w:tc', NS)][1:2] == [WEB])
    cell = row.findall('w:tc', NS)[2]
    assert text_of(cell).strip() == 'start, stop, restart, status'
    assert not cell.findall('.//w:highlight', NS)
    assert 'start2_tag' not in text_of(row)
