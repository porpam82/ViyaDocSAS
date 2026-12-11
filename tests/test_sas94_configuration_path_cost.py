"""Configuration path selection preserves provenance without unrelated alias scans."""
from copy import deepcopy

import pytest

from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.report import Resolver


def observation(ident, *, path='/unrelated/file.cfg', host='node.example', key='setting', value='value'):
    return {'id': ident, 'key': key, 'value': value, 'status': 'confirmed',
            'evidence_class': 'file_configuration', 'scope': {'host': host},
            'source': {'source_id': ident, 'path': path, 'sha256': 'a' * 64, 'line': 1}}


def model(facts=(), references=()):
    bundle = {'facts': list(facts), 'inventories': {'configuration_file_references': list(references)},
              'hosts': [{'hostname': 'node', 'fqdn': 'node.example'}]}
    return ConfigurationData(Resolver(bundle, {}))


def selected(data, relative='sasv9.cfg'):
    return data.path({'kind': 'workspace_server', 'relative_file': relative},
                     {'root': '/synthetic/root', 'evidence': observation('component')}, 'node.example')


@pytest.mark.parametrize('host,expected', [('node', True), ('node.example', True),
                                        ('alias.example', True), ('remote.example', False), (None, False)])
@pytest.mark.parametrize('shape', ['source', 'conf_child', 'conf_lookalike', 'configuration',
                                  'sas_path', 'inventory', 'unrelated_scalar', 'unrelated_dict'])
def test_selected_path_keeps_shape_and_host_policy(host, expected, shape):
    relative = 'conf' if shape.startswith('conf') else 'sasv9.cfg'
    candidate = '/synthetic/root/' + relative
    fact = observation('target', host=host)
    if shape == 'source':
        fact['source']['path'] = candidate
    elif shape == 'conf_child':
        fact['source']['path'] = candidate + '/httpd.conf'
    elif shape == 'conf_lookalike':
        fact['source']['path'] = candidate + 'licting/httpd.conf'
        expected = False
    elif shape in {'configuration', 'sas_path', 'unrelated_scalar'}:
        fact.update(key={'configuration': 'configuration.file', 'sas_path': 'sas.paths.file',
                         'unrelated_scalar': 'unrelated'}[shape], value=candidate)
        expected &= shape != 'unrelated_scalar'
    else:
        fact.update(key='inventory.file' if shape == 'inventory' else 'unrelated', value={'path': candidate})
        expected &= shape == 'inventory'
    alias = observation('alias', key='system.host_aliases', value=['alias.example'])
    alias['evidence_class'] = 'operator_assertion'
    result = selected(model([alias, fact]), relative)
    assert result['fact_ids'] == (['target'] if expected else ['component'])
    assert result['status'] == ('confirmed' if expected else 'inferred')


def test_unrelated_paths_do_not_resolve_aliases_and_source_order_is_preserved(monkeypatch):
    candidate = '/synthetic/root/sasv9.cfg'
    noise = [observation('noise-' + str(i), host=None if i % 2 else 'remote.example') for i in range(1200)]
    target = observation('target', path=candidate)
    rejected = observation('rejected', path=candidate)
    rejected['status'] = 'conflict'
    reference = dict(observation('reference'), path=candidate)
    data = model([*noise, target, rejected], [dict(row, path=row['source']['path']) for row in noise] + [reference])
    before = deepcopy(data.r.bundle)
    calls = []
    original = data.belongs
    monkeypatch.setattr(data, 'belongs', lambda *args: (calls.append(args), original(*args))[1])
    result = selected(data)
    assert result['fact_ids'] == ['reference', 'target']
    assert [source['source_id'] for source in result['sources']] == ['reference', 'target']
    assert len(calls) == 3  # Only matching paths enter the unchanged scope/status policy.
    assert data.r.bundle == before


def test_later_alias_changes_are_rechecked_without_a_resolver_cache():
    target = observation('target', path='/synthetic/root/sasv9.cfg', host='alias.example')
    data = model([target])
    assert selected(data)['status'] == 'inferred'
    alias = observation('alias', key='system.host_aliases', value=['alias.example'])
    alias['evidence_class'] = 'operator_assertion'
    data.r.facts.append(alias)
    assert selected(data)['fact_ids'] == ['target']
    alias['value'].clear()
    assert selected(data)['status'] == 'inferred'


def test_malformed_source_and_scope_keep_existing_error_order():
    fact = observation('malformed', host='remote.example')
    fact['source']['path'] = None
    data = model([fact])
    assert selected(data, 'conf')['status'] == 'inferred'
    fact['scope']['host'] = 'node.example'
    with pytest.raises(AttributeError):
        selected(data, 'conf')
    fact['source'] = None
    with pytest.raises(AttributeError):
        selected(data)
    fact['source'] = observation('other')['source']
    fact['scope'] = None
    with pytest.raises(AttributeError):
        selected(data)
