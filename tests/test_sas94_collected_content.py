"""Verify downloadable sanitized source projections, never original configs."""
import copy
import json

import pytest

from app.platforms.sas94 import shell_collection
from app.platforms.sas94.evidence import consolidate, load_collection, validate_bundle
from tests.test_sas94_shell_package import (
    archive, digest, directory, jsonl, observation, payloads, seal,
)


SOURCE = '/sas/config/Lev2/SASApp/sasv9.cfg'
PROJECTION = 'evidence/configuration/000001-sasv9.cfg.jsonl'
SYNTHETIC_SECRET = 'DO_NOT_EXPORT_SYNTHETIC_94'


def projected_payloads(*, hashes=True):
    original = ('-MEMSIZE 4G\n-METAPASS ' + SYNTHETIC_SECRET + '\n').encode()
    source_hash = digest(original) if hashes else None
    fields = [
        observation('sas.configuration', {'key': 'memsize', 'value': '4G'}, source=SOURCE),
        observation('collection.file_parse', {'mode': 'cfg', 'records': 1,
                    'omitted': 1, 'status': 'partial', 'reason': 'selected_fields_only'},
                    source=SOURCE, status='inferred'),
    ]
    for field in fields:
        field['source']['sha256'] = source_hash
    inventory = [{'path': SOURCE, 'bytes': len(original), 'sha256': source_hash,
                  'rule': 'context_cfg', 'roles': 'compute', 'status': 'partial',
                  'reason': 'parser_reports_incomplete_or_unavailable_fields',
                  'content_status': 'sanitized_fields',
                  'collected_content': {'path': PROJECTION, 'format': 'sanitized_projection',
                                        'original_copy': False, 'status': 'partial'}}]
    data = payloads(hashes=hashes, facts=fields, inventory=inventory)
    data['collection/sas_configuration/facts.jsonl'] = data.pop('collection/hardware/facts.jsonl')
    data[PROJECTION] = jsonl(fields)
    return seal(data, hashes)


@pytest.mark.parametrize('kind', ['directory', 'tar', 'gzip'])
@pytest.mark.parametrize('hashes', [False, True])
def test_projection_is_downloadable_verified_and_does_not_duplicate_facts(tmp_path, kind, hashes):
    data = projected_payloads(hashes=hashes)
    if kind == 'directory':
        path = directory(tmp_path / 'collected', data)
    else:
        path = archive(tmp_path / ('collected.tar.gz' if kind == 'gzip' else 'collected.tar'),
                       data, compressed=kind == 'gzip')
    collected, source = shell_collection.read_shell_collection(path)
    settings = [row for row in collected['facts'] if row['key'] == 'sas.configuration']
    assert len(settings) == 1
    assert settings[0]['value'] == {'key': 'memsize', 'value': '4G'}
    assert settings[0]['source']['file'] == SOURCE
    assert 'duplicate_payload_coordinates' not in settings[0]['validation']
    inventory = next(row for row in collected['facts'] if row['key'] == 'inventory.collection_files')
    assert inventory['value']['collected_content']['path'] == PROJECTION
    assert inventory['value']['collected_content']['original_copy'] is False
    assert source['verification']['verified'] is hashes
    assert SYNTHETIC_SECRET.encode() not in b''.join(data.values())
    assert validate_bundle(load_collection(path))['passed']


@pytest.mark.parametrize('mutation', [
    'missing', 'unlinked', 'wrong-source', 'wrong-source-hash', 'missing-source-hash',
    'different-value', 'empty', 'no-parser', 'duplicate-parser', 'secret',
    'original-copy', 'wrong-format', 'not-exported', 'invalid-content-status',
    'unavailable', 'inconsistent-status', 'duplicate-source', 'duplicate-reference',
])
def test_projection_cannot_claim_missing_foreign_or_unsafe_content(tmp_path, mutation):
    data = projected_payloads()
    entries = [json.loads(row) for row in data['evidence/files.jsonl'].splitlines()]
    rows = [json.loads(row) for row in data[PROJECTION].splitlines()]
    if mutation == 'missing':
        del data[PROJECTION]
    elif mutation == 'unlinked':
        del entries[0]['collected_content']
        entries[0]['content_status'] = 'not_exported'
    elif mutation == 'original-copy':
        entries[0]['collected_content']['original_copy'] = True
    elif mutation == 'wrong-format':
        entries[0]['collected_content']['format'] = 'original'
    elif mutation == 'not-exported':
        entries[0]['content_status'] = 'not_exported'
    elif mutation == 'invalid-content-status':
        entries[0]['content_status'] = {}
    elif mutation == 'unavailable':
        entries[0]['status'] = 'not_available'
    elif mutation == 'inconsistent-status':
        entries[0]['collected_content']['status'] = 'completed'
    elif mutation in {'duplicate-source', 'duplicate-reference'}:
        another = copy.deepcopy(entries[0])
        if mutation == 'duplicate-source':
            name = 'evidence/configuration/000002-sasv9.cfg.jsonl'
            another['collected_content']['path'] = name
            data[name] = data[PROJECTION]
        else:
            another['path'] = '/sas/other/sasv9.cfg'
        entries.append(another)
    else:
        if mutation == 'wrong-source': rows[0]['source']['file'] = '/different/sasv9.cfg'
        elif mutation == 'wrong-source-hash': rows[0]['source']['sha256'] = 'a' * 64
        elif mutation == 'missing-source-hash': rows[0]['source'].pop('sha256')
        elif mutation == 'different-value': rows[0]['value']['value'] = '8G'
        elif mutation == 'empty': rows = []
        elif mutation == 'no-parser': rows.pop()
        elif mutation == 'duplicate-parser': rows.append(rows[-1])
        elif mutation == 'secret': rows[0]['value']['value'] = 'password=' + SYNTHETIC_SECRET
        data[PROJECTION] = jsonl(rows)
    data['evidence/files.jsonl'] = jsonl(entries)
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', seal(data)))


@pytest.mark.parametrize('name', [
    'evidence/configuration/000001-sasv9.cfg',
    'evidence/configuration/000001-registry.xml',
    'evidence/configuration/000001-setenv.sh',
    'evidence/configuration/000001-folder/sasv9.cfg.jsonl',
    'evidence/configuration/../000001-sasv9.cfg.jsonl',
    'evidence/configuration/000000-sasv9.cfg.jsonl',
    'evidence/configuration/005001-sasv9.cfg.jsonl',
    'evidence/configuration/000001-' + 'x' * 81 + '.jsonl',
])
def test_only_bounded_projection_filenames_are_accepted(tmp_path, name):
    data = projected_payloads()
    data[name] = data.pop(PROJECTION)
    entry = json.loads(data['evidence/files.jsonl'])
    entry['collected_content']['path'] = name
    data['evidence/files.jsonl'] = jsonl([entry])
    with pytest.raises(ValueError):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', seal(data)))


def test_inventory_only_and_legacy_packages_need_no_projection(tmp_path):
    for index, explicit in enumerate([False, True]):
        data = payloads()
        if explicit:
            rows = [json.loads(row) for row in data['evidence/files.jsonl'].splitlines()]
            for row in rows:
                row['content_status'] = 'not_exported'
                row['collected_content'] = None
            data['evidence/files.jsonl'] = jsonl(rows)
        collected, _ = shell_collection.read_shell_collection(
            archive(tmp_path / (str(index) + '.tar'), seal(data)))
        assert any(row['key'] == 'system.memory_bytes' for row in collected['facts'])


def test_projection_tampering_is_covered_by_the_original_manifest(tmp_path):
    data = projected_payloads()
    data[PROJECTION] = data[PROJECTION].replace(b'4G', b'8G')
    with pytest.raises(ValueError, match='hash mismatch'):
        shell_collection.read_shell_collection(archive(tmp_path / 'bad.tar', data))


def test_multiple_jvm_options_and_omissions_consolidate_as_rows_without_false_conflicts(tmp_path):
    source = '/sas/config/Lev2/Web/WebAppServer/SASServer1_1/bin/setenv.sh'
    projection = 'evidence/configuration/000001-setenv.sh.jsonl'
    original = (b'JAVA_OPTS="-Xms1G -Xmx4G"\nJAVA_HOME="$CUSTOM_HOME"\n'
                b'JAVA_OPTS="$JAVA_OPTS -Dcustom.setting=value"\n')
    rows = []
    for option, value in [('-Xms', '1G'), ('-Xmx', '4G')]:
        rows.append(observation('sas.jvm.options', {'variable': 'JAVA_OPTS', 'option': option,
                    'value': value, 'scope': 'literal_source_not_executed',
                    'effective_state_verified': False}, source=source,
                    evidence_class='literal_source_not_executed'))
    for number, reason in enumerate(['unresolved_reference', 'unsupported_JVM_option'], 2):
        row = observation('sas.configuration.unresolved', {'reason': reason,
                          'expression_exported': False}, source=source, status='inferred',
                          evidence_class='literal_source_not_executed')
        row['source']['line'] = number
        rows.append(row)
    rows.append(observation('collection.file_parse', {'mode': 'shell_env', 'records': 4,
                'omitted': 2, 'status': 'partial'}, source=source, status='inferred'))
    for row in rows:
        row['source']['sha256'] = digest(original)
    entry = {'path': source, 'bytes': len(original), 'sha256': digest(original),
             'status': 'partial', 'content_status': 'sanitized_fields',
             'collected_content': {'path': projection, 'format': 'sanitized_projection',
                                   'original_copy': False, 'status': 'partial'}}
    data = payloads(facts=rows, inventory=[entry])
    data['collection/sas_configuration/facts.jsonl'] = data.pop('collection/hardware/facts.jsonl')
    data[projection] = jsonl(rows)
    bundle = consolidate([archive(tmp_path / 'environment.tar', seal(data))])
    assert validate_bundle(bundle)['passed']
    assert not bundle['validation']['conflicts']
    options = [row for row in bundle['facts'] if row['key'] == 'inventory.jvm_options']
    gaps = [row for row in bundle['facts'] if row['key'] == 'inventory.configuration_gaps']
    assert len(options) == len(gaps) == 2
    assert {row['value']['option'] for row in options} == {'-Xms', '-Xmx'}
    assert all(row['validation']['collector_key'] == 'sas.jvm.options' for row in options)
    assert all(row['validation']['collector_key'] == 'sas.configuration.unresolved' for row in gaps)
    assert all('duplicate_payload_coordinates' not in row['validation'] for row in options + gaps)
