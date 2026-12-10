import hashlib
import json
import shutil

import pytest

from app.cli import main
from app.questionnaire import merge_answers
from app.platforms.viya4.collector import extract
from app.platforms.viya4.resolution import resolve
from app.workflows import read_answers, review_installation_sources, WorkflowUsageError


def sources(package, tmp_path):
    folder = tmp_path / 'input'
    folder.mkdir()
    archive = folder / 'CS000-test.tgz'
    shutil.copyfile(package(), archive)
    return folder, archive


def test_review_without_workbook_roundtrips_json_metadata(package, tmp_path):
    folder, archive = sources(package, tmp_path)
    raw = {'schema': 'viyadocsas-answers-v1', 'schema_version': 1, 'platform': 'viya4', 'revision': 7,
           'answers': {'engagement.issues_encountered': {'value': 'A reviewed issue', 'note': 'Keep this note',
                       'source': 'legacy workbook', 'evidence': {'id': 'source-42'}, 'original_response': 'older answer'}}}
    answers = tmp_path / 'web-answers.json'
    answers.write_text(json.dumps(raw))
    before = hashlib.sha256(answers.read_bytes()).hexdigest()
    first = review_installation_sources(folder, tmp_path / 'first', version=1, answers_path=answers)
    assert first['questionnaire'] is None
    assert not list((tmp_path/'first').glob('*.xlsx'))
    restored = json.loads((tmp_path/'first'/'answers.json').read_text())
    assert restored['answers'] == raw['answers']
    assert hashlib.sha256(answers.read_bytes()).hexdigest() == before
    update = tmp_path / 'update.json'
    update.write_text(json.dumps({'answers': {'engagement.issues_encountered': {'note': 'Updated note'}}}))
    second = review_installation_sources(folder, tmp_path/'second', version=2, answers_path=update,
                                        base_provenance=tmp_path/'first'/'provenance.json')
    rec = json.loads((tmp_path/'second'/'answers.json').read_text())['answers']['engagement.issues_encountered']
    assert rec['value'] == 'A reviewed issue' and rec['note'] == 'Updated note'
    assert rec['evidence'] == {'id': 'source-42'}
    assert rec['source'] == 'legacy workbook'
    assert (tmp_path/'first'/'installation-report-v1.docx').is_file()


def test_review_accepts_no_answers_and_cli_json_input(package, tmp_path, capsys):
    folder, _ = sources(package, tmp_path)
    main(['review', str(folder), str(tmp_path/'empty')])
    result = json.loads(capsys.readouterr().out)
    assert result['questionnaire'] is None
    main(['generate', str(folder/'CS000-test.tgz'), str(tmp_path/'direct.docx'), '--answers', result['answers']])
    assert (tmp_path/'direct.docx').is_file()


@pytest.mark.parametrize('value', [
    {'schema_version': 9, 'answers': {}},
    {'schema': 'unknown', 'answers': {}},
    {'platform': 'sas94', 'answers': {}},
    {'context': {'namespace': 'wrong'}, 'answers': {}},
    {'answers': {'a': {'value': ['bad']}}},
    {'answers': {'a': {'decision': 'silently-infer'}}},
])
def test_json_context_schema_and_records_are_checked(package, tmp_path, value):
    path = tmp_path/'answers.json'
    path.write_text(json.dumps(value))
    with pytest.raises(WorkflowUsageError):
        read_answers(path, extract(package()))


def test_merge_preserves_omitted_metadata_and_resolver_uses_current_answer(package):
    existing = {'cluster.tenancy': {'value': 'Dedicated', 'note': 'Retain note', 'original_response': 'DEDICADO',
                'source': 'old.xlsx', 'evidence': ['old-source']}}
    changed = merge_answers(existing, {'cluster.tenancy': 'Shared'}, table_fields=set())
    assert changed['cluster.tenancy']['note'] == 'Retain note'
    assert changed['cluster.tenancy']['original_response'] == 'DEDICADO'
    assert changed['cluster.tenancy']['response_history'][0]['source'] == 'old.xlsx'
    assert changed['cluster.tenancy']['source'] == 'Provided by technician'
    resolved = resolve(extract(package()), changed)['cluster.tenancy']
    assert resolved['technician_response'] == 'Shared'
    assert existing['cluster.tenancy']['value'] == 'Dedicated'


def test_explicit_conflict_resolution_keeps_unselected_evidence(package):
    data = extract(package())
    data['facts']['cluster.tenancy'] = {'value': 'Dedicated', 'source': 'collection', 'status': 'observed'}
    answers = {'cluster.tenancy': {'value': 'Shared', 'decision': 'manual', 'decision_reason': 'Operator verified'}}
    manual = resolve(data, answers)['cluster.tenancy']
    assert manual['value'] == 'Shared' and manual['collected_reference']['value'] == 'Dedicated'
    assert manual['decision_reason'] == 'Operator verified'
    answers['cluster.tenancy']['decision'] = 'observed'
    observed = resolve(data, answers)['cluster.tenancy']
    assert observed['value'] == 'Dedicated' and observed['questionnaire_reference']['value'] == 'Shared'
