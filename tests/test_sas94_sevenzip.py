"""Synthetic Collector transports, including the received multi-folder shape."""
import hashlib
import json
from pathlib import Path

import py7zr
import pytest

from app import config
from app.platforms.sas94.evidence import load_collection, validate_bundle
from app.platforms.sas94.sevenzip import collection_members, _Factory, _name
from .test_sas94_shell_package import archive, directory, payloads


def transport(path, members, *, password=None, header_encryption=False):
    with py7zr.SevenZipFile(path, 'w', password=password, header_encryption=header_encryption) as out:
        for source, name in members:
            if isinstance(source, bytes):
                out.writestr(source, name)
            elif source.is_dir():
                out.writeall(source, name)
            else:
                out.write(source, name)
    return path


def test_multiple_collector_directories_and_duplicate_tar_preserve_verified_sources(tmp_path):
    one = payloads(host='metadata.example.test')
    two = payloads(host='compute.example.test')
    first = directory(tmp_path / 'first', one)
    second = directory(tmp_path / 'second', two)
    packed = archive(tmp_path / 'copy.tar', one)
    path = transport(tmp_path / 'collection.7z', [(first, 'Metadata'), (second, 'Compute'),
                     (packed, 'Metadata.tar'), (b'Not evidence of a third host', 'terminal.txt')])
    scratch = tmp_path / 'scratch'
    scratch.mkdir()
    result = load_collection(path, temp_parent=scratch)
    again = load_collection(path, temp_parent=scratch)
    assert validate_bundle(result)['passed']
    assert {h['hostname'] for h in result['hosts']} == {'metadata.example.test', 'compute.example.test'}
    assert len(result['collection_packages']) == 2
    assert {s['id'] for s in result['sources']} == {s['id'] for s in again['sources']}
    assert not list(scratch.iterdir())
    assert 'sas94-7z-' not in json.dumps(result)
    events = [e for e in result['events'] if e['kind'] == 'collection_transport']
    assert len(events) == 3 and sum('duplicate_of' in e for e in events) == 1
    assert {e['container']['sha256'] for e in events} == {hashlib.sha256(path.read_bytes()).hexdigest()}
    source_ids = {s['id'] for s in result['sources']}
    assert all(set(e['source_ids']) <= source_ids for e in events)
    assert all(p['path'].startswith(str(path) + '!') for p in result['collection_packages'])
    assert all(p['integrity_verified'] for p in result['collection_packages'])
    original_hash = hashlib.sha256(b'MemTotal: 4194304 kB\n').hexdigest()
    assert {f['source']['sha256'] for f in result['facts'] if f['key'] == 'system.memory.bytes'} == {original_hash}


def test_nested_compressed_tar_is_a_collection_and_context_cleans_up(tmp_path):
    packed = archive(tmp_path / 'host.tar.gz', payloads(), compressed=True)
    path = transport(tmp_path / 'collections.7z', [(packed, 'results/host.tar.gz')])
    with collection_members(path, temp_parent=tmp_path) as members:
        assert len(members) == 1
        temporary, member = members[0]
        assert member == 'results/host.tar.gz' and temporary.is_file()
        assert validate_bundle(load_collection(temporary))['passed']
    assert not temporary.exists()
    assert len(load_collection(path)['hosts']) == 1


def test_cli_source_analysis_uses_same_verified_transport_reader(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    packed = archive(tmp_path / 'host.tar', payloads())
    path = transport(tmp_path / 'collection.7z', [(packed, 'host.tar')])
    bundle = analyze_sources(path, client='Fixture Client', environment='TEST')
    assert validate_bundle(bundle)['passed']
    assert len(bundle['hosts']) == 1
    with pytest.raises(ValueError, match='client does not match'):
        analyze_sources(path, client='Another customer', environment='TEST')


@pytest.mark.parametrize('name', ['../outside', '/absolute', 'a/../../outside', 'a\\b', 'C:/drive', 'a//b', './file'])
def test_unsafe_member_names_are_rejected(name):
    with pytest.raises(ValueError, match='Unsafe'):
        _name(name)


def test_actual_traversal_archive_is_rejected_before_writing(tmp_path):
    path = tmp_path / 'unsafe.7z'
    with py7zr.SevenZipFile(path, 'w') as out:
        # Deliberately bypass the archive creator's path check to model a hostile input.
        out._writestr(b'outside', '../outside.txt')
    with pytest.raises(ValueError, match='Unsafe'):
        load_collection(path)
    assert not (tmp_path / 'outside.txt').exists()


def test_duplicate_archive_names_are_not_renamed_or_overwritten(tmp_path):
    path = transport(tmp_path / 'duplicate.7z', [(b'one', 'same'), (b'two', 'same')])
    with pytest.raises(ValueError, match='Duplicate'):
        load_collection(path)


def test_symlink_is_rejected_even_if_it_points_inside_archive(tmp_path):
    original = tmp_path / 'file'
    original.write_bytes(b'content')
    link = tmp_path / 'link'
    link.symlink_to(original)
    path = transport(tmp_path / 'links.7z', [(link, 'link')])
    with pytest.raises(ValueError, match='Links'):
        load_collection(path)


@pytest.mark.parametrize('headers', [False, True])
def test_encrypted_collections_are_rejected_without_password_prompts(tmp_path, headers):
    path = transport(tmp_path / 'encrypted.7z', [(b'{}', 'collection.json')],
                     password='synthetic-encryption-only', header_encryption=headers)
    with pytest.raises(ValueError, match='[Ee]ncrypted'):
        load_collection(path)


@pytest.mark.parametrize('limit', ['MAX_ENTRIES', 'MAX_MEMBER_BYTES', 'MAX_EXPANDED_BYTES', 'MAX_JOB_DISK_BYTES'])
def test_archive_limits_fail_and_remove_temporary_files(tmp_path, monkeypatch, limit):
    path = transport(tmp_path / 'large.7z', [(b'x' * 100, 'one'), (b'y' * 100, 'two')])
    monkeypatch.setattr(config, limit, 1 if limit == 'MAX_ENTRIES' else 150 if limit != 'MAX_MEMBER_BYTES' else 50)
    scratch = tmp_path / 'scratch'; scratch.mkdir()
    with pytest.raises(ValueError, match='limit'):
        load_collection(path, temp_parent=scratch)
    assert not list(scratch.iterdir())


def test_bounded_writer_checks_actual_bytes_not_just_archive_headers(tmp_path):
    factory = _Factory(tmp_path, {'file': 4}, 4)
    writer = factory.create(str(tmp_path / 'file'))
    try:
        with pytest.raises(ValueError, match='declared size'):
            writer.write(b'12345')
        assert (tmp_path / 'file').stat().st_size == 0
    finally:
        factory.close()


def test_nested_payloads_share_outer_expansion_budget(tmp_path, monkeypatch):
    packed = archive(tmp_path / 'host.tar.gz', payloads(), compressed=True)
    path = transport(tmp_path / 'combined.7z', [(packed, 'host.tar.gz')])
    monkeypatch.setattr(config, 'MAX_EXPANDED_BYTES', packed.stat().st_size + 100)
    with pytest.raises(ValueError, match='limit'):
        load_collection(path)


def test_nested_entries_share_outer_entry_budget(tmp_path, monkeypatch):
    import tarfile
    packed = archive(tmp_path / 'host.tar', payloads())
    with tarfile.open(packed) as source:
        inner_count = len(source.getmembers())
    path = transport(tmp_path / 'combined.7z', [(packed, 'host.tar'), (b'notes', 'notes.txt')])
    monkeypatch.setattr(config, 'MAX_ENTRIES', inner_count + 1)
    with pytest.raises(ValueError, match='limit'):
        load_collection(path)


def test_no_collector_is_not_a_successful_empty_import(tmp_path):
    path = transport(tmp_path / 'notes.7z', [(b'hostname=made-up', 'terminal.txt')])
    with pytest.raises(ValueError, match='no supported'):
        load_collection(path)


def test_invalid_discovered_package_cannot_be_hidden_by_a_valid_one(tmp_path):
    good = directory(tmp_path / 'good', payloads())
    bad = directory(tmp_path / 'bad', payloads(host='other.example.test'))
    (bad / 'evidence/files.jsonl').write_bytes(b'tampered')
    path = transport(tmp_path / 'mixed.7z', [(good, 'good'), (bad, 'bad')])
    with pytest.raises(ValueError, match='mismatch'):
        load_collection(path)


def test_unknown_collection_schema_and_recursive_transport_are_rejected(tmp_path):
    unknown = transport(tmp_path / 'unknown.7z', [(b'{"schema":"unknown"}', 'collection.json')])
    nested = transport(tmp_path / 'nested.7z', [(unknown, 'another.7z')])
    for path in (unknown, nested):
        with pytest.raises(ValueError):
            load_collection(path)


def test_mixed_customers_are_not_silently_combined(tmp_path):
    from .test_sas94_shell_package import seal
    one = payloads()
    two = payloads(host='other.example.test')
    envelope = json.loads(two['collection.json'])
    envelope['client'] = 'Different synthetic customer'
    two['collection.json'] = json.dumps(envelope).encode()
    path = transport(tmp_path / 'mixed.7z', [(directory(tmp_path/'one', one), 'one'),
                     (directory(tmp_path/'two', seal(two)), 'two')])
    with pytest.raises(ValueError, match='different'):
        load_collection(path)
