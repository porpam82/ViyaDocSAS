"""Portable-shell payloads enter the existing SAS94 reporting pipeline safely."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

import pytest

from app.platforms.sas94 import shell_collection
from app.platforms.sas94.evidence import _adapt_collection, consolidate, load_collection, validate_bundle


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False) + '\n').encode('utf-8')


def jsonl(rows):
    return b''.join(json_bytes(row) for row in rows)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def observation(key, value, host='host-a.example', source='/proc/meminfo', **extra):
    return {'key': key, 'value': value, 'host': host, 'status': 'confirmed',
            'method': 'automatic', 'evidence_class': 'live_system',
            'source': {'file': source, 'locator': 'selected-field', 'line': 1,
                       'collected_utc': '2026-11-02T00:00:00Z'}, **extra}


def payloads(*, host='host-a.example', hashes=True, facts=None, inventory=None):
    rows = [observation('system.hostname', host, host=host, source='/proc/sys/kernel/hostname'),
            observation('system.memory_bytes', 4 * 1024 ** 3, host=host)] if facts is None else facts
    original_hash = digest(b'MemTotal: 4194304 kB\n')
    entries = [{'path': '/proc/meminfo', 'bytes': 21, 'sha256': original_hash if hashes else None,
                'role': 'compute', 'rule': 'linux-memory', 'status': 'completed', 'reason': None},
               {'path': '/sas/config/Lev1/SASMeta/MetadataServer/omaconfig.xml', 'bytes': None,
                'sha256': None, 'role': 'metadata', 'rule': 'metadata-oma',
                'status': 'not_available', 'reason': 'not_found'}] if inventory is None else inventory
    envelope = {'schema': shell_collection.SCHEMA, 'collector_version': '4.0.0',
                'collection_id': 'sas94-' + host + '-fixture', 'client': 'Fixture Client',
                'environment': 'TEST', 'hostname': host, 'server_label': 'Operator display alias',
                'roles': ['metadata', 'workspace', 'grid'], 'collected_utc': '2026-11-02T00:00:00Z',
                'hash_algorithm': 'sha256' if hashes else None,
                'hash_status': 'completed' if hashes else 'not_available'}
    data = {'collection.json': json_bytes(envelope),
            'collection/hardware/facts.jsonl': jsonl(rows),
            'evidence/files.jsonl': jsonl(entries),
            'validation/events.jsonl': jsonl([{'kind': 'sas_batch', 'status': 'not_available',
                                             'reason': 'no_sas_in_fixture'}]),
            'validation/report.json': json_bytes({'status': 'partial'}),
            'reports/collection-report.txt': b'Synthetic test fixture; no SAS query executed.\n'}
    return seal(data, hashes)


def seal(data, hashes=True):
    data = {key: raw for key, raw in data.items()
            if key not in {shell_collection.MANIFEST, shell_collection.CHECKSUMS}}
    records = [{'path': name, 'bytes': len(raw), 'sha256': digest(raw) if hashes else None}
               for name, raw in sorted(data.items())]
    data[shell_collection.MANIFEST] = jsonl(records)
    if hashes:
        data[shell_collection.CHECKSUMS] = ''.join(digest(raw) + '  ' + name + '\n'
                                                       for name, raw in sorted(data.items())).encode()
    return data


def archive(path, data, *, compressed=False, extra=()):
    with tarfile.open(path, 'w:gz' if compressed else 'w') as output:
        folder = tarfile.TarInfo('sas94-test-host')
        folder.type = tarfile.DIRTYPE
        output.addfile(folder)
        for name, raw in data.items():
            info = tarfile.TarInfo('sas94-test-host/' + name)
            info.size = len(raw)
            output.addfile(info, io.BytesIO(raw))
        for name, kind, raw in extra:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind in {tarfile.SYMTYPE, tarfile.LNKTYPE}:
                info.linkname = '/etc/passwd'
            if kind == tarfile.REGTYPE:
                info.size = len(raw)
            output.addfile(info, io.BytesIO(raw) if kind == tarfile.REGTYPE else None)
    return path


def directory(path, data):
    path.mkdir()
    for name, raw in data.items():
        target = path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    return path


@pytest.mark.parametrize('kind', ['tar', 'gzip', 'directory', 'json'])
def test_shell_package_roundtrip_has_real_source_and_manual_label_separation(tmp_path, kind):
    data = payloads()
    if kind in {'directory', 'json'}:
        path = directory(tmp_path / 'package', data)
        path = path / 'collection.json' if kind == 'json' else path
    else:
        path = archive(tmp_path / ('package.tar.gz' if kind == 'gzip' else 'package.tar'),
                       data, compressed=kind == 'gzip')
    collected, source = shell_collection.read_shell_collection(path)
    assert collected['hostname'] == 'host-a.example'
    assert collected['roles'] == ['metadata', 'workspace', 'grid']
    assert source['verification']['verified'] is True
    assert source['verification']['hash_verification'] == 'completed'
    memory = next(row for row in collected['facts'] if row['key'] == 'system.memory_bytes')
    assert memory['source']['sha256'] == digest(b'MemTotal: 4194304 kB\n')
    assert memory['source']['locator'] == 'selected-field'
    label = next(row for row in collected['facts'] if row['key'] == 'identity.server_label')
    assert label['method'] == 'manual' and label['host'] == 'host-a.example'
    bundle = _adapt_collection(collected, source)
    assert validate_bundle(bundle)['passed']
    assert bundle['hosts'][0]['hostname'] != label['value']
    inventory = [row for row in bundle['facts'] if row['key'] == 'inventory.collection_files']
    assert len(inventory) == 2
    assert inventory[1]['status'] == 'not_found'
    assert inventory[1]['value']['reason'] == 'not_found'


def test_unavailable_sha256_stays_unverified_but_package_can_be_consolidated(tmp_path):
    path = archive(tmp_path / 'without-hashes.tar', payloads(hashes=False))
    collected, source = shell_collection.read_shell_collection(path)
    assert source['verification']['verified'] is False
    assert source['verification']['structure_verified'] is True
    assert source['verification']['hash_verification'] == 'not_available'
    assert source['verification']['manifest_hash_basis'] == 'computed_on_analysis_machine'
    memory = next(row for row in collected['facts'] if row['key'] == 'system.memory_bytes')
    assert memory['source']['sha256'] is None
    bundle = _adapt_collection(collected, source)
    assert validate_bundle(bundle)['passed']
    fact = next(row for row in bundle['facts'] if row['key'] == 'system.memory.bytes')
    origin = next(row for row in bundle['sources'] if row['id'] == fact['source']['source_id'])
    assert origin['hash_basis'] == 'collection_payload'
    assert origin['sha256'] == source['sha256']
    assert origin['package']['integrity_verified'] is False
    fallback_ids = {row['id'] for row in bundle['sources'] if row['hash_basis'] == 'collection_payload'}
    assert not any(fallback_ids.intersection(group) for group in bundle['validation']['duplicate_sources'])
    assert any(event['event']['kind'] == 'package_hash_verification' for event in bundle['events'])


def test_package_fingerprint_covers_facts_not_only_the_envelope(tmp_path):
    first = payloads(hashes=False)
    second = dict(first)
    rows = [json.loads(line) for line in second['collection/hardware/facts.jsonl'].splitlines()]
    rows[1]['value'] *= 2
    second['collection/hardware/facts.jsonl'] = jsonl(rows)
    second = seal(second, hashes=False)
    assert first['collection.json'] == second['collection.json']
    _, a = shell_collection.read_shell_collection(archive(tmp_path / 'a.tar', first))
    _, b = shell_collection.read_shell_collection(archive(tmp_path / 'b.tar', second))
    assert a['sha256'] != b['sha256']


def test_offline_inventory_and_operator_labels_do_not_bind_copies_to_analyst_host(tmp_path):
    data = payloads(facts=[observation('sas.configuration', {'key': 'memsize', 'value': '4G'},
                                     host=None, source='/copied/sasv9.cfg')])
    envelope = json.loads(data['collection.json'])
    envelope['mode'] = 'offline_files_only'
    data['collection.json'] = json_bytes(envelope)
    bundle = load_collection(archive(tmp_path / 'offline.tar', seal(data)))
    assert not bundle['hosts']
    assert all(row['scope'].get('host') is None for row in bundle['facts'])


def test_duplicate_file_diagnostic_counts_origins_not_each_field_coordinate(tmp_path):
    rows = []
    for source, line in [('/sas/a.cfg', 1), ('/sas/a.cfg', 2), ('/sas/b.cfg', 1)]:
        row = observation('sas.configuration', {'key': 'MEMSIZE', 'value': '4G'}, source=source)
        row['source'].update(line=line, sha256=digest(b'-MEMSIZE 4G\n'))
        rows.append(row)
    bundle = load_collection(archive(tmp_path / 'duplicates.tar', payloads(facts=rows)))
    sources = {row['id']: row for row in bundle['sources']}
    groups = [group for group in bundle['validation']['duplicate_sources']
              if sources[group[0]]['path'].endswith('.cfg')]
    assert len(groups) == 1 and len(groups[0]) == 2
    assert {sources[ident]['path'] for ident in groups[0]} == {'/sas/a.cfg', '/sas/b.cfg'}
    captured = [s for s in bundle['sources'] if s['path'] == '/sas/a.cfg']
    assert len(captured) == 1
    observations = [f for f in bundle['facts'] if f['key'] == 'configuration.MEMSIZE'
                    and f['source']['path'] == '/sas/a.cfg']
    assert {f['source']['line'] for f in observations} == {1, 2}
    assert {f['source']['source_id'] for f in observations} == {captured[0]['id']}


def test_repeated_parser_diagnostic_keeps_both_payload_coordinates_without_duplicate_fact_ids(tmp_path):
    row = observation('collection.parser', {'parser': 'sas_results', 'reason': 'omitted'},
                      source='/session/metadata-attributes.csv', status='inferred')
    data = payloads(facts=[row])
    data['collection/metadata/endpoints.jsonl'] = jsonl([row])
    bundle = load_collection(archive(tmp_path / 'repeated.tar', seal(data)))
    assert validate_bundle(bundle)['passed']
    facts = [f for f in bundle['facts'] if f['key'] == 'inventory.result_parser']
    assert len(facts) == 1
    assert facts[0]['validation']['duplicate_payload_coordinates'] == [
        {'payload': 'collection/metadata/endpoints.jsonl', 'line': 1}]
    assert any(e['event'].get('kind') == 'duplicate_shell_observations' for e in bundle['events'])


def test_inconsistent_duplicate_statuses_are_not_returned_as_valid_normalized_evidence(tmp_path):
    first = observation('system.memory_bytes', 4096)
    second = {**first, 'status': 'inferred'}
    with pytest.raises(ValueError, match='normalized evidence integrity'):
        load_collection(archive(tmp_path / 'inconsistent.tar', payloads(facts=[first, second])))


@pytest.mark.parametrize('mutation', ['hash', 'size', 'missing', 'unlisted', 'mixed-hash', 'checksums', 'manifest-duplicate'])
def test_manifest_and_checksum_inconsistencies_are_rejected(tmp_path, mutation):
    data = payloads(hashes=mutation != 'mixed-hash')
    if mutation == 'hash':
        data['reports/collection-report.txt'] = b'X' * len(data['reports/collection-report.txt'])
    elif mutation == 'size':
        data['reports/collection-report.txt'] += b'extra'
    elif mutation == 'missing':
        del data['reports/collection-report.txt']
    elif mutation == 'unlisted':
        data['reports/unlisted.txt'] = b'Undeclared evidence'
    elif mutation == 'checksums':
        data[shell_collection.CHECKSUMS] = b'0' * 64 + b'  collection.json\n'
    else:
        rows = [json.loads(line) for line in data[shell_collection.MANIFEST].splitlines()]
        if mutation == 'mixed-hash':
            rows[0]['sha256'] = digest(data[rows[0]['path']])
        else:
            rows.append(rows[0])
        data[shell_collection.MANIFEST] = jsonl(rows)
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', data))


@pytest.mark.parametrize('member,kind', [
    ('sas94-test-host/../escape', tarfile.REGTYPE),
    ('/absolute/path', tarfile.REGTYPE),
    ('sas94-test-host/collection.json', tarfile.REGTYPE),
    ('other-root/collection.json', tarfile.REGTYPE),
    ('sas94-test-host/linked', tarfile.SYMTYPE),
    ('sas94-test-host/linked', tarfile.LNKTYPE),
    ('sas94-test-host/fifo', tarfile.FIFOTYPE),
    ('sas94-test-host/source.cfg', tarfile.REGTYPE),
    ('sas94-test-host/a\\b', tarfile.REGTYPE),
])
def test_tar_never_extracts_links_special_files_or_untrusted_paths(tmp_path, member, kind):
    path = archive(tmp_path / 'bad.tar', payloads(), extra=[(member, kind, b'untrusted')])
    before = sorted(str(p) for p in tmp_path.rglob('*'))
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(path)
    assert sorted(str(p) for p in tmp_path.rglob('*')) == before


def test_extracted_collection_rejects_symbolic_links(tmp_path):
    root = directory(tmp_path / 'package', payloads())
    (root / 'reports/linked.txt').symlink_to('/etc/passwd')
    with pytest.raises(ValueError, match='Links'):
        shell_collection.read_shell_collection(root)


@pytest.mark.parametrize('raw', [b'{"key":"x","key":"y"}\n', b'[]\n', b'{"value":NaN}\n', b'not json\n'])
def test_bad_or_ambiguous_jsonl_is_not_silently_accepted(tmp_path, raw):
    data = payloads()
    data['collection/hardware/facts.jsonl'] = raw
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', seal(data)))


@pytest.mark.parametrize('change', ['no-source', 'no-locator', 'negative-line', 'unsafe-value', 'wrong-hash',
                                  'state-object', 'method-object', 'locator-object', 'command-object'])
def test_invalid_provenance_and_sensitive_values_fail_import(tmp_path, change):
    row = observation('system.memory_bytes', 4096)
    if change == 'no-source':
        row.pop('source')
    elif change == 'no-locator':
        row['source'].pop('locator'); row['source'].pop('line')
    elif change == 'negative-line':
        row['source']['line'] = -1
    elif change == 'unsafe-value':
        row['value'] = 'password=DO_NOT_INCLUDE'
    elif change == 'wrong-hash':
        row['source']['sha256'] = 'a' * 64
    elif change == 'state-object':
        row['status'] = {}
    elif change == 'method-object':
        row['method'] = []
    elif change == 'locator-object':
        row['source']['locator'] = []
    else:
        row['source']['command'] = [{}]
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', payloads(facts=[row])))


def test_limit_applies_before_reading_large_payload(tmp_path, monkeypatch):
    path = archive(tmp_path / 'large.tar', payloads())
    monkeypatch.setattr(shell_collection, 'MAX_FILE_BYTES', 16)
    with pytest.raises(ValueError, match='byte limit'):
        shell_collection.read_shell_collection(path)


def test_limit_applies_to_archive_member_count(tmp_path, monkeypatch):
    path = archive(tmp_path / 'many.tar', payloads())
    monkeypatch.setattr(shell_collection, 'MAX_FILES', 3)
    with pytest.raises(ValueError, match='count limit'):
        shell_collection.read_shell_collection(path)


def test_expanded_stream_bound_covers_headers_as_well_as_payloads():
    compressed = gzip.compress(b'a' * 4096)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        bounded = shell_collection._BoundedStream(stream, 1024)
        assert len(bounded.read(512)) == 512
        with pytest.raises(ValueError, match='expanded stream'):
            bounded.read(4096)


def test_endpoint_collection_rows_do_not_create_false_scalar_conflicts(tmp_path):
    rows = [observation('sas.endpoints', {'host': host, 'port': '8561', 'operationally_tested': False})
            for host in ['meta-a.example', 'meta-b.example']]
    collected, source = shell_collection.read_shell_collection(
        archive(tmp_path / 'endpoints.tar', payloads(facts=rows)))
    bundle = _adapt_collection(collected, source)
    endpoints = [row for row in bundle['facts'] if row['key'] == 'inventory.shell_endpoints']
    assert len(endpoints) == 2
    assert all(row['status'] == 'confirmed' for row in endpoints)
    assert not bundle['validation']['conflicts']
    assert all(row['validation']['collector_key'] == 'sas.endpoints' for row in endpoints)


@pytest.mark.parametrize('key', ['collection.file_parse', 'sas.grid', 'security.tls', 'security.authentication'])
def test_independent_file_and_setting_rows_remain_an_inventory(tmp_path, key):
    rows = [observation(key, {'key': str(number), 'value': 'observed'}, source='/sas/' + str(number))
            for number in range(2)]
    collected, source = shell_collection.read_shell_collection(
        archive(tmp_path / 'rows.tar', payloads(facts=rows)))
    bundle = _adapt_collection(collected, source)
    retained = [row for row in bundle['facts'] if row['key'] == shell_collection.ROW_KEYS[key]]
    assert len(retained) == 2
    assert all(row['status'] == 'confirmed' for row in retained)
    assert not bundle['validation']['conflicts']


def test_public_entrypoint_multihost_consolidation_and_word(tmp_path):
    paths = [archive(tmp_path / (host + '.tar'), payloads(host=host))
             for host in ['host-a.example', 'host-b.example']]
    bundles = [load_collection(path) for path in paths]
    assert all(bundle['package_verification']['verified'] for bundle in bundles)
    bundle = consolidate(paths)
    assert validate_bundle(bundle)['passed']
    assert {row['hostname'] for row in bundle['hosts']} == {'host-a.example', 'host-b.example'}
    assert all(row['roles'] == ['metadata', 'workspace', 'grid'] for row in bundle['hosts'])
    from app.platforms.sas94.cli import publish
    result = publish(bundle, tmp_path / 'report')
    assert Path(result['document']).is_file()
    provenance = json.loads((tmp_path / 'report/provenance.json').read_text())
    memory = [row for row in provenance['substitutions']
              if row['normalized_field'] == 'servers[].summary.memory_ram']
    assert len(memory) == 2 and all(row['status'] == 'confirmed' for row in memory)
    assert all(row['sources'][0]['path'] == '/proc/meminfo' for row in memory)
