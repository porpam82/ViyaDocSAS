"""One technical HPMC URL default is collectable without inferring its owner."""
import csv

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.report_metadata import Metadata
from tests.test_sas94_shell_sas import metadata_files, parse, PREFIX


def query(tmp_path, value, *, name='vaa.HPMC.URL', status='ok'):
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(PREFIX + ['Property', 'HPMC', 'Name', name, '0', 'ok'])
        writer.writerow(PREFIX + ['Property', 'HPMC', 'PropertyName', name, '0', 'ok'])
        writer.writerow(PREFIX + ['Property', 'HPMC', 'DefaultValue', value, '0', status])
    return parse('metadata', files, salvage=True)


@pytest.mark.parametrize('value', ['http://monitor.example/', 'https://monitor.example:7443/hpm',
                                  'HTTP://Monitor.Example.:80/a%20b', 'https://192.0.2.1:65535/',
                                  'https://monitor/a-b_c.d~e+f/g'])
def test_supported_absolute_default_keeps_uri_capture_and_does_not_map_to_product(tmp_path, value):
    result, facts = query(tmp_path, value)
    assert result.returncode == 0
    selected = next(fact for fact in facts if fact['key'] == 'sas.metadata'
                    and fact['value'].get('uri') == 'HPMC' and fact['value'].get('attribute') == 'DefaultValue')
    assert selected['value']['value'] == value and selected['status'] == 'confirmed'
    assert selected['source']['line'] > 1 and selected['source']['collected_utc']
    bundle = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Synthetic',
                               'environment': 'TEST', 'facts': facts},
                              {'path': 'synthetic.json', 'sha256': 'f' * 64})
    metadata = Metadata(Resolver(bundle, {}))
    assert metadata.prop('HPMC', 'vaa.HPMC.URL').get('value') is None
    assert not any(key == 'vaa.HPMC.URL' for _, key in metadata.properties)


@pytest.mark.parametrize('value', ['http://user:PRIVATE_SENTINEL@monitor/',
                                  'http://monitor/?token=PRIVATE_SENTINEL', 'http://monitor/#PRIVATE_SENTINEL',
                                  '/relative', 'ftp://monitor/hpm', 'http://monitor:0/',
                                  'http://monitor:65536/', 'http://monitor:000080/',
                                  'http://-monitor.example/', 'http://monitor..example/',
                                  'http://256.0.0.1/', 'http://192.0.2/', 'http://[2001:db8::1]/',
                                  'http://monitor/$(secret)', 'http://monitor/`secret`',
                                  'http://monitor/%ZZ', 'http://monitor/%PATH%',
                                  'http://monitor/path with space', 'http://monitor/line\nnext',
                                  'http://monitor/line\x7fnext', 'http://monitor/' + 'x' * 2048])
def test_unsafe_dynamic_or_unsupported_default_is_omitted_with_diagnostic(tmp_path, value):
    result, facts = query(tmp_path, value)
    selected = [fact for fact in facts if fact['key'] == 'sas.metadata'
                and fact['value'].get('uri') == 'HPMC' and fact['value'].get('attribute') == 'DefaultValue']
    assert not any(fact['value'].get('value') for fact in selected)
    assert any(fact['key'] == 'collection.parser' for fact in facts)
    assert 'PRIVATE_SENTINEL' not in result.stdout


def test_empty_default_retains_empty_status_without_claiming_no_monitor(tmp_path):
    _, facts = query(tmp_path, '', status='empty')
    selected = next(fact for fact in facts if fact['key'] == 'sas.metadata'
                    and fact['value'].get('uri') == 'HPMC' and fact['value'].get('attribute') == 'DefaultValue')
    assert selected['value']['status'] == 'empty' and not selected['value']['value']
    assert not any(fact['key'] == 'collection.parser' for fact in facts)


@pytest.mark.parametrize('name', ['vaa.Other.URL', 'vaa_HPMC_URL', 'vaa-HPMC-URL', 'vaaHPMCURL',
                                  'vaa HPMC URL', ' vaa.HPMC.URL', 'vaa.HPMC.URL '])
def test_neighbor_or_normalization_collision_is_not_added_to_allowlist(tmp_path, name):
    _, facts = query(tmp_path, 'http://monitor.example/', name=name)
    selected = [fact for fact in facts if fact['key'] == 'sas.metadata'
                and fact['value'].get('uri') == 'HPMC' and fact['value'].get('attribute') == 'DefaultValue']
    assert not any(fact['value'].get('value') for fact in selected)
    assert any(fact.get('value', {}).get('reason') == 'unapproved_property_value_omitted' for fact in facts)
