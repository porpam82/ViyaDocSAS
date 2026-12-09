"""SAS results are private data; only the trusted workstation grammar runs."""
import copy
import json
from pathlib import PurePosixPath
import subprocess

import pytest

from app.platforms.sas94 import raw_sas_results, shell_collection
from tests.test_sas94_shell_package import digest, directory, jsonl, payloads, seal
from tests.test_sas94_shell_sas import metadata_files, runtime_files


STAMP = '2026-11-02T03:05:00Z'
HOST = 'collector.fixture.example'


def query_group(root, phase='runtime', *, number=1, host=HOST, exit_code=0):
    files = runtime_files(root) if phase == 'runtime' else metadata_files(root)
    data, entries = {}, {}
    output = f'/sas/collector/private/{phase}/raw/query-{number:04d}'
    for path in files:
        name = f'gerados/sas-{phase}/resultado-{number:04d}/{path.name}'
        raw = path.read_bytes()
        sha = digest(raw)
        data[name] = raw
        entries[name] = dict(path=name, parser='sas:' + phase, bytes=len(raw), sha256=sha,
                             host=host, probe='sas_' + phase,
                             status='completed' if exit_code == 0 else 'failed', exit_code=exit_code,
                             source=dict(command=['/sas/SASHome/SASFoundation/9.4/sas driver.sas -log batch.log'],
                                         output_file=output + '/' + path.name,
                                         cwd='/sas/collector/private/' + phase,
                                         sha256=sha, collected_utc=STAMP))
    return data, entries


def replace_member(data, entries, suffix, raw):
    name = next(name for name in data if name.endswith('/' + suffix))
    data[name] = raw
    entries[name]['bytes'] = len(raw)
    entries[name]['sha256'] = entries[name]['source']['sha256'] = digest(raw)


def source_objects(value):
    if isinstance(value, dict):
        if 'file' in value:
            yield value
        for child in value.values():
            yield from source_objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from source_objects(child)


def test_runtime_preserves_true_session_host_file_hash_line_and_command(tmp_path):
    data, entries = query_group(tmp_path / 'raw')
    before = copy.deepcopy((data, entries))
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    assert len(facts) > 5
    assert events == [dict(probe='sas_runtime_validation', status='completed',
                           detail='expected_query_results_present', host=HOST,
                           source='gerados/sas-runtime/resultado-0001', collected_utc=STAMP)]
    assert (data, entries) == before
    for fact in facts:
        entry = entries[fact['validation']['shell_payload']]
        assert fact['source']['file'] == entry['source']['output_file']
        assert fact['source']['sha256'] == entry['sha256']
        assert fact['source']['command'] == entry['source']['command']
        assert fact['source']['collected_utc'] == STAMP
        assert fact['validation']['shell_payload_line'] == fact['source']['line']
        assert fact['validation']['parser_location'] == 'analysis_machine'
        assert fact['host'] == 'query.fixture.example'
    product = next(f for f in facts if isinstance(f['value'], dict)
                   and f['value'].get('kind') == 'product_status')
    assert product['value']['custom_version'] == '9.4_M8'
    assert '/sas94-query-' not in json.dumps(facts)


def test_metadata_remaps_nested_attribute_and_relationship_sources(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    assert events[0]['status'] == 'completed'
    endpoint, = [f for f in facts if f['key'] == 'sas.endpoints']
    assert endpoint['value']['url'] == 'https://web.fixture.example:8443/risk'
    references = list(source_objects(endpoint))
    assert len(references) > 8
    by_source = {entry['source']['output_file']: entry for entry in entries.values()}
    for reference in references:
        assert reference['file'] in by_source
        assert reference['sha256'] == by_source[reference['file']]['sha256']
        assert reference['collected_utc'] == STAMP
        assert reference['line'] >= 1
    attributes = endpoint['value']['field_sources']['Port']
    relationship = endpoint['value']['contexts'][0]['relationship_path'][0]['source']
    assert attributes['file'].endswith('/metadata-attributes.csv')
    assert relationship['file'].endswith('/metadata-associations.csv')
    assert attributes['sha256'] != relationship['sha256']
    assert '/sas94-query-' not in json.dumps(facts)


def fqdn_capture(value, *, host='meta', probe='fqdn', status='completed', rc=0, argv=None, number=1):
    data, entries = {}, {}
    for stream in ('stdout', 'stderr'):
        name = f'gerados/comandos/{number:06d}-{probe}/{stream}.txt'
        raw = (value + '\n').encode() if stream == 'stdout' else b''
        data[name] = raw
        entries[name] = dict(path=name, parser='command:stdout' if stream == 'stdout' else 'none',
                             bytes=len(raw), sha256=digest(raw), host=host, probe=probe,
                             status=status, exit_code=rc,
                             source=dict(command=argv or ['hostname -f'], cwd='/private/collection',
                                         sha256=digest(raw), collected_utc=STAMP))
    return data, entries


def local_machine(data, entries):
    name = next(name for name in data if name.endswith('/metadata-attributes.csv'))
    replace_member(data, entries, 'metadata-attributes.csv', data[name] +
                   b'2026-11-02T03:04:05,query.fixture.example,Synthetic SAS query,Machine,A.Machine,DNSName,meta.example,0,ok\n')


def test_local_metadata_machine_uses_verified_observed_fqdn_and_retains_source(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata', host='meta')
    local_machine(data, entries)
    identity_data, identity_entries = fqdn_capture('meta.example')
    facts, _ = raw_sas_results.parse_sas_results(data | identity_data, entries,
                                                identity_entries=identity_entries)
    component = next(f for f in facts if f['key'] == 'sas.components' and f['value']['uri'] == 'A.Component')
    assert component['value']['locality'] == 'local'
    assert component['value']['associated_machines'][0]['locality'] == 'local'
    source, = component['source']['related_sources']
    assert source['payload'].endswith('-fqdn/stdout.txt')
    assert source['command'] == ['hostname -f']
    assert source['sha256'] == digest(b'meta.example\n')


@pytest.mark.parametrize('failure', ['other_host', 'failed', 'other_command', 'conflict', 'wrong_hash'])
def test_local_fqdn_never_infers_identity_from_unusable_or_conflicting_captures(tmp_path, failure):
    data, entries = query_group(tmp_path / 'raw', 'metadata', host='meta')
    local_machine(data, entries)
    identity_data, identity_entries = fqdn_capture(
        'meta.example', host='other' if failure == 'other_host' else 'meta',
        status='failed' if failure == 'failed' else 'completed', rc=1 if failure == 'failed' else 0,
        argv=['printf meta.example'] if failure == 'other_command' else None)
    if failure == 'conflict':
        other_data, other_entries = fqdn_capture('different.example', probe='discovery_fqdn', number=2)
        identity_data.update(other_data); identity_entries.update(other_entries)
    elif failure == 'wrong_hash':
        for entry in identity_entries.values():
            entry['sha256'] = '0' * 64
    facts, _ = raw_sas_results.parse_sas_results(data | identity_data, entries,
                                                identity_entries=identity_entries)
    component = next(f for f in facts if f['key'] == 'sas.components' and f['value']['uri'] == 'A.Component')
    assert component['value']['locality'] != 'local'
    assert 'related_sources' not in component['source']


def test_importer_passes_fqdn_capture_to_sas_component_parser(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata', host=HOST)
    name = next(name for name in data if name.endswith('/metadata-attributes.csv'))
    replace_member(data, entries, 'metadata-attributes.csv', data[name] +
                   b'2026-11-02T03:04:05,query.fixture.example,Synthetic SAS query,Machine,A.Machine,DNSName,observed.example,0,ok\n')
    identity_data, identity_entries = fqdn_capture('observed.example', host=HOST)
    data.update(identity_data); entries.update(identity_entries)
    collected, _ = shell_collection.read_shell_collection(
        directory(tmp_path / 'package', package_data(data, entries)))
    component = next(f for f in collected['facts'] if f['key'] == 'sas.components'
                     and f['value']['uri'] == 'A.Component')
    assert component['value']['locality'] == 'local'
    assert component['source']['related_sources'][0]['sha256'] == digest(b'observed.example\n')


def test_independent_query_groups_do_not_join_graphs_or_sources(tmp_path):
    data, entries = query_group(tmp_path / 'first', 'metadata')
    other_data, other_entries = query_group(tmp_path / 'second', 'metadata', number=2,
                                           host='other-collector.fixture.example')
    original = next(raw for name, raw in other_data.items() if name.endswith('metadata-attributes.csv'))
    replace_member(other_data, other_entries, 'metadata-attributes.csv',
                   original.replace(b'8443', b'9443').replace(b'/risk', b'/second'))
    facts, events = raw_sas_results.parse_sas_results(data | other_data, entries | other_entries)
    endpoints = [f for f in facts if f['key'] == 'sas.endpoints']
    assert {f['value']['url'] for f in endpoints} == {
        'https://web.fixture.example:8443/risk', 'https://web.fixture.example:9443/second'}
    assert len(events) == 2 and all(e['status'] == 'completed' for e in events)
    for endpoint in endpoints:
        group = PurePosixPath(endpoint['source']['file']).parent
        assert all(PurePosixPath(s['file']).parent == group for s in source_objects(endpoint))


@pytest.mark.parametrize('record_limit', [None, 65536])
def test_large_component_graph_preserved_with_provenance_or_explicitly_limited(tmp_path, monkeypatch, record_limit):
    if record_limit is not None:
        monkeypatch.setattr(raw_sas_results, 'MAX_RECORD_BYTES', record_limit)
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    objects = next(name for name in data if name.endswith('/metadata-objects.csv'))
    associations = next(name for name in data if name.endswith('/metadata-associations.csv'))
    prefix = '2026-11-02T03:04:05,query.fixture.example,Synthetic SAS query,'
    replace_member(data, entries, 'metadata-objects.csv', data[objects] +
                   ''.join(prefix + f'Property,A.Property{i}\n' for i in range(170)).encode())
    replace_member(data, entries, 'metadata-associations.csv', data[associations] +
                   ''.join(prefix + f'ServerComponent,A.Component,Properties,A.Property{i}\n'
                           for i in range(170)).encode())
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    components = [f for f in facts if f['key'] == 'sas.components']
    assert any(f['value']['uri'] == 'A.Other' for f in components)
    assert any(f['value']['uri'] == 'A.Component' for f in components) == (record_limit is None)
    assert any(f['key'] == 'sas.endpoints' for f in facts)
    assert any(e['status'] == 'partial' and e['detail'] == 'invalid_or_unmapped_parser_output' for e in events) == (record_limit is not None)
    assert all(len(json.dumps(f, ensure_ascii=False).encode()) <= raw_sas_results.MAX_RECORD_BYTES for f in facts)


@pytest.mark.parametrize('phase', ['runtime', 'metadata'])
@pytest.mark.parametrize('failure', ['batch_failed', 'missing_status', 'headerless_status', 'invalid_header'])
def test_incomplete_results_salvage_safe_facts_and_report_partial(tmp_path, phase, failure):
    data, entries = query_group(tmp_path / 'raw', phase, exit_code=2 if failure == 'batch_failed' else 0)
    if failure == 'missing_status':
        name = next(name for name in data if name.endswith(phase + '-status.csv'))
        del data[name], entries[name]
    elif failure == 'headerless_status':
        replace_member(data, entries, phase + '-status.csv', b'0,partial_bad_step\n')
    elif failure == 'invalid_header':
        replace_member(data, entries, phase + '-context.csv', b'not,a,recognized,header\n')
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    assert facts, 'Other complete records must survive an incomplete query'
    assert events[0]['status'] == 'partial'
    assert all(f['validation']['query_validation'] == 'partial' for f in facts)
    if failure == 'batch_failed':
        assert events[0]['detail'] == 'batch_failed_with_some_query_results'


def test_status_only_output_remains_partial_without_raising(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata')
    name = next(name for name in data if name.endswith('metadata-status.csv'))
    facts, events = raw_sas_results.parse_sas_results({name: data[name]}, {name: entries[name]})
    assert events[0]['status'] == 'partial'
    assert not any(f['key'] == 'sas.endpoints' for f in facts)


def test_untrusted_bytes_and_environment_are_never_executed_or_echoed(tmp_path, monkeypatch):
    data, entries = query_group(tmp_path / 'raw')
    marker = tmp_path / 'executed'
    attack = f'touch {marker}; PRIVATE_RAW_DIAGNOSTIC\n'.encode()
    replace_member(data, entries, 'runtime-options.csv', attack)
    for variable in ('S94_SECRET_FILE', 'S94_CERT_REFERENCES', 'S94_COMPONENT_OBSERVATIONS', 'ENV', 'BASH_ENV'):
        monkeypatch.setenv(variable, str(marker))
    facts, events = raw_sas_results.parse_sas_results(data, entries)
    assert facts and events[0]['status'] == 'partial'
    assert not marker.exists()
    assert 'PRIVATE_RAW_DIAGNOSTIC' not in json.dumps((facts, events))


@pytest.mark.parametrize('failure', ['mixed_directory', 'mixed_status', 'missing_status',
                                    'missing_exit', 'wrong_hash', 'wrong_basename', 'unsafe_member'])
def test_invalid_query_group_is_diagnostic_and_does_not_abort_other_groups(tmp_path, failure):
    data, entries = query_group(tmp_path / 'raw')
    name, entry = next(iter(entries.items()))
    if failure == 'mixed_directory': entry['source']['output_file'] = '/other/' + PurePosixPath(name).name
    elif failure == 'mixed_status': entry.update(status='failed', exit_code=2)
    elif failure == 'missing_status': del entry['status']
    elif failure == 'missing_exit': del entry['exit_code']
    elif failure == 'wrong_hash': entry['sha256'] = '0' * 64
    elif failure == 'wrong_basename': entry['source']['output_file'] = '/sas/other.csv'
    else:
        entries['gerados/sas-runtime/resultado-0001/driver.sas'] = entries.pop(name)
    good, good_entries = query_group(tmp_path / 'good', 'metadata')
    facts, events = raw_sas_results.parse_sas_results(data | good, entries | good_entries)
    assert any(f['key'] == 'sas.endpoints' for f in facts)
    assert any(e['status'] == 'partial' for e in events)


@pytest.mark.parametrize('failure', ['missing_awk', 'timeout', 'output_limit', 'deadline'])
def test_parser_resource_failures_are_safe_diagnostics(tmp_path, monkeypatch, failure):
    data, entries = query_group(tmp_path / 'raw')
    if failure == 'missing_awk':
        monkeypatch.setattr(raw_sas_results.shutil, 'which', lambda *args, **kwargs: None)
    elif failure == 'timeout':
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired('trusted awk', 0.01)
        monkeypatch.setattr(raw_sas_results.subprocess, 'run', fail)
    elif failure == 'output_limit':
        monkeypatch.setattr(raw_sas_results, 'MAX_OUTPUT_BYTES', 32)
    facts, events = raw_sas_results.parse_sas_results(data, entries,
                                                    timeout=0 if failure == 'deadline' else 20)
    assert not facts
    detail = {'missing_awk': 'trusted_query_parser_unavailable', 'timeout': 'parser_timeout',
              'output_limit': 'parser_output_byte_limit', 'deadline': 'package_parse_time_limit'}[failure]
    assert any(event['detail'] == detail for event in events)


def package_data(data, entries):
    result = payloads(host=HOST, facts=[], inventory=[])
    result.update(data)
    result[shell_collection.ORIGINAL_INDEX] = jsonl(entries.values())
    return seal(result)


def test_importer_preserves_original_bytes_and_accepts_runtime_session_host(tmp_path):
    data, entries = query_group(tmp_path / 'raw')
    package = package_data(data, entries)
    root = directory(tmp_path / 'package', package)
    collected, source = shell_collection.read_shell_collection(root)
    runtime = [f for f in collected['facts'] if f.get('validation', {}).get('parser_location') == 'analysis_machine']
    assert runtime
    assert all(f['host'] == 'query.fixture.example' for f in runtime)
    assert all(f['source']['collection_host'] == HOST for f in runtime)
    assert source['integrity_verified']
    for name, raw in data.items():
        assert (root / name).read_bytes() == raw


def test_importer_keeps_failed_metadata_results_and_partial_diagnostics(tmp_path):
    data, entries = query_group(tmp_path / 'raw', 'metadata', exit_code=2)
    replace_member(data, entries, 'metadata-status.csv', b'headerless,status,error\n')
    collected, _ = shell_collection.read_shell_collection(
        directory(tmp_path / 'package', package_data(data, entries)))
    parsed = [f for f in collected['facts'] if f.get('validation', {}).get('parser_location') == 'analysis_machine']
    assert parsed
    assert all(f['validation']['query_validation'] == 'partial' for f in parsed)
    assert any(e.get('probe') == 'sas_metadata_validation' and e['status'] == 'partial'
               for e in collected['events'])


@pytest.mark.parametrize('failure', ['host', 'size', 'sha256', 'execution', 'orphan', 'envelope'])
def test_importer_rejects_invalid_package_before_any_sas_parser(tmp_path, monkeypatch, failure):
    data, entries = query_group(tmp_path / 'raw')
    entry = next(iter(entries.values()))
    if failure == 'host': entry['host'] = 'other.fixture.example'
    elif failure == 'size': entry['bytes'] += 1
    elif failure == 'sha256': entry['source']['sha256'] = '0' * 64
    elif failure == 'execution': entry['status'] = 'failed'
    elif failure == 'orphan': data['gerados/sas-runtime/resultado-0001/driver.sas'] = b'run;'
    package = package_data(data, entries)
    if failure == 'envelope': package['collection.json'] = b'{}'
    def forbidden(*args, **kwargs):
        pytest.fail('Parser was invoked before whole-package validation')
    monkeypatch.setattr(raw_sas_results, 'parse_sas_results', forbidden)
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(directory(tmp_path / 'package', package))
