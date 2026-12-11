"""Log mapping snapshots are local to an operation and never survive evidence changes."""
from copy import deepcopy

import pytest

from app.platforms.sas94.log_locations import LogData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_key_configuration import sample


def fixture(monkeypatch):
    model = LogData(Resolver(sample(all_in_one=False), {}))
    record = {'path': '/synthetic/logs/session.log', 'status': 'confirmed',
              'evidence_class': 'file_configuration', 'scope': {'host': 'node-a'},
              'source': {'source_id': 'synthetic-log', 'path': '/synthetic/root/logconfig.xml',
                         'sha256': 'a' * 64, 'line': 1}, 'fact_id': 'synthetic-log'}
    model.records = [record]
    monkeypatch.setattr(model, 'assigned', lambda row, host: host == 'node-a')
    components = [{'kind': 'workspace_server', 'root': '/synthetic/root', 'name': 'workspace',
                   'selection': 'observed', 'evidence': record}]
    calls = []
    def current(host):
        calls.append(host)
        return deepcopy(components)
    monkeypatch.setattr(model.scope, 'components', current)
    return model, components, calls


@pytest.mark.parametrize('method', ['rows', 'mapping'])
def test_each_log_operation_builds_one_host_snapshot(monkeypatch, method):
    model, components, calls = fixture(monkeypatch)
    before = deepcopy(model.r.bundle)
    if method == 'rows':
        rows = model.rows('node-a')
    else:
        mapping = model.mapping()
        rows = mapping['hosts'][0]['rows']
        assert mapping['unassigned_locations'] == []
    assert calls == ['node-a']
    matched = [row for row in rows if row['path'].get('value') == '/synthetic/logs/session.log']
    assert len(matched) == 1 and matched[0]['product'] == 'SAS Workspace Server'
    assert matched[0]['path']['sources'] == [model.records[0]['source']]
    assert model.r.bundle == before


def test_snapshot_is_rebuilt_after_component_mutation_and_empty_is_not_recomputed(monkeypatch):
    model, components, calls = fixture(monkeypatch)
    assert model.rows('node-a')[0]['product'] == 'SAS Workspace Server'
    components[0]['kind'] = 'pooled_workspace_server'
    assert model.rows('node-a')[0]['product'] == 'SAS Pooled Workspace Server'
    assert calls == ['node-a', 'node-a']
    components.clear()
    mapping = model.mapping()
    assert calls == ['node-a', 'node-a', 'node-a']
    assert mapping['unassigned_locations'] == model.records
    assert not any(row['path'].get('value') == '/synthetic/logs/session.log'
                   for row in mapping['hosts'][0]['rows'])


def test_mapping_keeps_host_snapshots_separate(monkeypatch):
    model, components, calls = fixture(monkeypatch)
    model.r.hosts.append({'hostname': 'node-b', 'fqdn': 'node-b.example'})
    mapping = model.mapping()
    assert calls == ['node-a', 'node-b']
    by_host = {host['host']:host for host in mapping['hosts']}
    assert any(row['path'].get('value') for row in by_host['node-a']['rows'])
    assert not any(row['path'].get('value') for row in by_host['node-b']['rows'])
