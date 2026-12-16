"""File-name inventory is summarized without certifying logging configuration."""
from copy import deepcopy

import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import _adapt_collection, consolidate
from app.platforms.sas94.log_locations import LogData, render
from app.platforms.sas94.report import Resolver, generate_report
from tests.test_sas94_key_configuration import sample


ROOT = '/custom/node-a/Payments/WorkspaceServer'
WHEN = '2026-12-01T00:00:00Z'


def inventory(filename, *, host='node-a', when=WHEN, source=None, **extra):
    return {'key': 'sas.log_locations', 'value': filename, 'host': host, 'status': 'confirmed',
            'method': 'automatic', 'evidence_class': 'filesystem_inventory',
            'source': {'file': source or filename, 'collected_utc': when,
                       'locator': 'operational log filename and filesystem metadata only; contents not read; active use not established'},
            **extra}


def bundle(facts):
    imported = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                                 'hostname': 'node-a', 'collection_id': 'current-inventory',
                                 'collected_utc': WHEN, 'facts': facts},
                                {'path': 'inventory.json', 'sha256': 'b' * 64})
    return consolidate([sample(all_in_one=False), imported])


def model(facts, answers=None):
    return LogData(Resolver(bundle(facts), answers or {}))


def summaries(rows):
    return [row for row in rows if row.get('record_type') == 'observed_file_inventory_directory']


def test_many_filenames_become_one_literal_parent_with_all_original_members():
    names = [ROOT + '/Logs/session-2025-01-01.log', ROOT + '/Logs/session.log.2', ROOT + '/Logs/custom-name']
    m = model([inventory(name) for name in names])
    row, = summaries(m.rows('node-a'))
    assert row['path']['value'] == ROOT + '/Logs'
    assert row['observed_file_count'] == 3
    assert {member['path']['value'] for member in row['inventory_members']} == set(names)
    assert len(row['path']['fact_ids']) == len(row['evidence']) == 3
    assert {s['path'] for s in row['path']['sources']} == set(names)
    assert all(member['answer_key'] for member in row['inventory_members'])
    assert row['path']['configured_destination_verified'] is False
    assert row['path']['active_logging_verified'] is False
    assert row['path']['existence_verified'] is False
    assert 'configured destination' in row['path']['derivation']
    nodes, _, _ = render(m, 'node-a')
    visible = ''.join(text_of(node) for node in nodes)
    # Current owner policy: the Word location column contains the path only.
    # The qualification remains in the complete evidence mapping below.
    assert ROOT + '/Logs' not in visible
    assert 'observed files only; active logging not verified' not in visible
    assert row['path']['display_value'].endswith('(observed files only; active logging not verified)')
    assert all(name not in visible for name in names)
    assert m.mapping()['hosts'][0]['rows'] == m.rows('node-a')


def test_bin_directory_is_not_rewritten_to_conventional_logs():
    row, = summaries(model([inventory(ROOT + '/bin/console.out')]).rows('node-a'))
    assert row['path']['value'] == ROOT + '/bin'


def test_configured_directory_and_rotation_pattern_remain_separate_from_inventory():
    facts = [inventory(ROOT + '/Logs/dated.log'),
             {'key': 'sas.configuration', 'value': {'key': 'log', 'value': ROOT + '/Logs'},
              'host': 'node-a', 'status': 'confirmed', 'evidence_class': 'file_configuration',
              'source': {'file': ROOT + '/sasv9.cfg', 'sha256': 'c' * 64, 'line': 2}},
             {'key': 'sas.log_locations', 'value': {'path': ROOT + '/Logs/%d.log', 'property': 'FileNamePattern',
                                                  'appender': 'Rolling', 'record_type': 'rotation_pattern'},
              'host': 'node-a', 'status': 'confirmed', 'evidence_class': 'file_configuration',
              'source': {'file': ROOT + '/logconfig.xml', 'sha256': 'd' * 64, 'line': 5}}]
    rows = model(facts).rows('node-a')
    equal = [row for row in rows if row['path'].get('value') == ROOT + '/Logs']
    assert len(equal) == 2 and len(summaries(equal)) == 1
    configured, = [row for row in equal if not row.get('inventory_members')]
    assert configured['path']['evidence_classes'] == ['file_configuration']
    pattern, = [row for row in rows if row.get('record_type') == 'rotation_pattern']
    assert pattern['appender'] == 'Rolling' and pattern['path']['value'] == ROOT + '/Logs/%d.log'


def test_capture_boundaries_and_directories_do_not_merge():
    rows = model([inventory(ROOT + '/Logs/a.log'),
                  inventory(ROOT + '/Logs/b.log', when='2026-12-02T00:00:00Z'),
                  inventory(ROOT + '/Other/c.log')]).rows('node-a')
    observed = summaries(rows)
    assert len(observed) == 3
    assert {row['inventory_source_capture']['collected_at'] for row in observed} == {WHEN, '2026-12-02T00:00:00Z'}
    assert len({row['answer_key'] for row in observed}) == 3


def test_other_host_is_not_a_local_observation():
    assert not summaries(model([inventory(ROOT + '/Logs/remote.log', host='node-b')]).rows('node-a'))


@pytest.mark.parametrize('change', [
    {'evidence_class': 'file_configuration'},
    {'source': {'file': ROOT + '/other.conf', 'sha256': 'e' * 64}},
    {'value': {'path': ROOT + '/Logs/file.log', 'record_type': 'configured_file', 'appender': 'FILE'}},
])
def test_only_source_bound_scalar_filesystem_observations_are_summarized(change):
    fact = inventory(ROOT + '/Logs/file.log')
    fact.update(change)
    assert not summaries(model([fact]).rows('node-a'))


def test_existing_file_manual_answer_is_retained_and_new_summary_can_be_edited():
    facts = [inventory(ROOT + '/Logs/a.log'), inventory(ROOT + '/Logs/b.log')]
    original, = summaries(model(facts).rows('node-a'))
    old_answer = original['inventory_members'][0]['answer_key']
    revised = model(facts, {old_answer: {'value': '/owner/confirmed.log', 'source': 'Owner review'}}).rows('node-a')
    manual, = [row for row in revised if row['path'].get('value') == '/owner/confirmed.log']
    assert manual['path']['method'] == 'manual'
    assert sum(row['observed_file_count'] for row in summaries(revised)) == 1
    edited = model(facts, {original['answer_key']: {'value': '/owner/logs', 'source': 'Owner review'}}).rows('node-a')
    summary, = summaries(edited)
    assert summary['path']['value'] == '/owner/logs' and summary['path']['method'] == 'manual'
    assert len(summary['inventory_members']) == 2


def test_summary_keeps_member_records_unchanged():
    m = model([inventory(ROOT + '/Logs/a.log'), inventory(ROOT + '/Logs/b.log')])
    row, = summaries(m.rows('node-a'))
    members = deepcopy(row['inventory_members'])
    again = m.inventory_directory_rows(members, 'node-a', m.scope.components('node-a'))
    assert again[0]['inventory_members'] == members


def test_unresolved_manual_difference_stays_separate_and_highlighted():
    facts = [inventory(ROOT + '/Logs/a.log'), inventory(ROOT + '/Logs/b.log')]
    original, = summaries(model(facts).rows('node-a'))
    member = original['inventory_members'][0]
    answer = {member['answer_key']: {'value': '/different/location', 'decision': 'unresolved',
                                     'reason': 'Owner has not resolved the source difference.'}}
    rows = model(facts, answer).rows('node-a')
    conflict, = [row for row in rows if row['path']['status'] == 'conflict']
    assert conflict['answer_key'] == member['answer_key']
    assert conflict['path']['value'] == member['path']['value'] and conflict['path']['highlight']
    assert conflict['path']['resolution']['type'] == 'unresolved_manual_difference'
    assert sum(row['observed_file_count'] for row in summaries(rows)) == 1


def test_report_coverage_retains_inventory_sources_without_a_new_gap(tmp_path):
    report = generate_report(bundle([inventory(ROOT + '/Logs/a.log'), inventory(ROOT + '/Logs/b.log')]), tmp_path / 'report.docx')
    mapped, = summaries(report['log_locations_mapping']['hosts'][0]['rows'])
    assert len(mapped['path']['fact_ids']) == len(mapped['path']['sources']) == 2
    assert mapped['path']['display_value'].endswith('(observed files only; active logging not verified)')
    assert not any(row.get('answer_key') == mapped['answer_key'] for row in report['coverage']['fields'])
    assert any(o['answer_key']==mapped['answer_key'] and o['reason']=='unverified_log_directory'
               for o in report['log_locations_mapping']['hosts'][0]['omitted_rows'])


def test_only_configured_subdirectory_is_published_and_archive_inventory_is_retained():
    paths = [ROOT+'/logs/'+folder for folder in ('manual-copy','manual-copy/old','backup','active')]
    facts = [inventory(path+'/app.log') for path in paths]
    facts.append({'key':'sas.configuration','value':{'key':'log','value':paths[-1]},'host':'node-a',
                  'status':'confirmed','evidence_class':'file_configuration',
                  'source':{'file':ROOT+'/sasv9.cfg','sha256':'c'*64,'line':2}})
    data = model(facts)
    assert len(summaries(data.rows('node-a'))) == 4
    nodes,_,rows = render(data,'node-a')
    visible = ''.join(text_of(n) for n in nodes)
    assert paths[-1] in visible and all(path not in visible for path in paths[:-1])
    assert len([r for r in rows if r['path']['value']==paths[-1]]) == 1
