"""CLI repository diagnostics retain raw and normalized source provenance."""
from copy import deepcopy
import json
from pathlib import Path
from zipfile import ZipFile

from app.platforms.sas94.product_repositories import mapping_markdown


def reference(path, digest, *, line=7, locator='backupserver.vault.dir'):
    return {'path': path, 'sha256': digest * 64, 'line': line,
            'locator': locator, 'source_id': 'source-' + digest}


def mapping(evidence, *, value='/synthetic/vault', status='confirmed'):
    return {'hosts': [{'host': 'synthetic-node', 'rows': [{
        'product': 'SAS Deployment Backup and Recovery Tool — Local Vault',
        'property': 'backupserver.vault.dir',
        'path': {'value': value, 'status': status}, 'evidence': evidence,
    }]}], 'limitations': [], 'unassigned_properties': []}


def test_raw_reference_retains_property_coordinates_and_query_reference():
    source = reference('/synthetic/metadata.xml', 'a')
    data = mapping([{'source': source, 'property': 'svrbakupevm.shared.vault.dir',
                     'property_line': 12, 'record_source': 'TextStore:synthetic-vault'}])
    before = deepcopy(data)
    result = mapping_markdown(data)
    assert '/synthetic/metadata.xml' in result and 'a' * 64 in result
    assert 'property svrbakupevm.shared.vault.dir; property line 12' in result
    assert 'TextStore:synthetic-vault' in result
    assert data == before


def test_normalized_local_vault_sources_survive_markdown_export():
    first = reference('/synthetic/Lev7/Backup/BackupServer.ini', 'a')
    second = reference('/synthetic/Lev7/Backup/BackupServer.ini', 'b', line=9)
    data = mapping([{'sources': [first, second], 'fact_ids': ['first', 'second'],
                     'value': '/synthetic/vault', 'status': 'confirmed'}])
    before = deepcopy(data)
    result = mapping_markdown(data)
    assert 'property backupserver.vault.dir' in result
    assert 'line 7' in result and 'line 9' in result
    assert 'a' * 64 in result and 'b' * 64 in result
    assert '/synthetic/vault' in result
    assert mapping_markdown(data) == result and data == before


def test_direct_and_aggregate_references_preserve_distinct_supporting_sources():
    first = reference('/synthetic/policy.xml', 'a')
    second = reference('/synthetic/manifest.xml', 'b')
    result = mapping_markdown(mapping([{'source': first, 'sources': [first, second],
                                       'property': 'BackupLocation'}]))
    assert result.count('SHA-256 ' + 'a' * 64) == 1
    assert result.count('SHA-256 ' + 'b' * 64) == 1
    assert '/synthetic/policy.xml' in result and '/synthetic/manifest.xml' in result


def test_source_identity_is_preserved_when_path_is_not_recorded():
    source = reference('/unused', 'c')
    source.pop('path')
    result = mapping_markdown(mapping([{'sources': [source]}]))
    assert 'source-c' in result and 'c' * 64 in result
    assert 'line 7' in result and 'backupserver.vault.dir' in result
    assert '/unused' not in result


def test_same_filename_preserves_distinct_source_and_capture_identities():
    first = reference('/synthetic/BackupServer.ini', 'a')
    first['collected_at'] = '2026-01-01T00:00:00Z'
    second = {**first, 'source_id': 'second-capture', 'collected_at': '2026-01-02T00:00:00Z'}
    result = mapping_markdown(mapping([{'sources': [first, second]}]))
    assert result.count('SHA-256 ' + 'a' * 64) == 2
    assert 'source-a' in result and 'second-capture' in result
    assert first['collected_at'] in result and second['collected_at'] in result


def test_missing_evidence_does_not_invent_a_source_or_drop_the_row():
    result = mapping_markdown(mapping([], value=None, status='not_found'))
    assert 'Local Vault' in result and 'To be confirmed' in result
    assert 'not_found' in result and 'SHA-256' not in result


def test_markdown_source_coordinates_keep_unicode_and_escape_cell_separators():
    source = reference('/synthetic/á|config.ini', 'd', locator='section\nsetting')
    result = mapping_markdown(mapping([{'sources': [source]}]))
    assert '/synthetic/á\\|config.ini' in result and 'section<br>setting' in result


def test_normal_cli_publication_finishes_with_normalized_local_vault_evidence(tmp_path):
    from app.platforms.sas94.cli import publish
    from app.platforms.sas94.evidence import consolidate
    from app.platforms.sas94.product_repositories import RepositoryData
    from app.platforms.sas94.report import Resolver
    from tests.test_sas94_deployment_backup import local_bundle
    from tests.test_sas94_key_configuration import sample

    configuration = '/synthetic/Lev7/Backup/BackupServer.ini'
    data = consolidate([sample(), local_bundle((
        'node-a', configuration, 'backupserver.vault.dir=/synthetic/vault\n'))])
    local = next(row for row in RepositoryData(Resolver(data, {})).rows('node-a')
                 if row.get('product_id') == 'svrbakupevm_local')
    assert 'source' not in local['evidence'][0] and local['evidence'][0]['sources']
    original = deepcopy(data)
    output = tmp_path / 'published'
    result = publish(data, output)
    assert data == original and Path(result['document']).is_file()
    assert (output / 'manifest.json').is_file()
    assert (output / 'Validation_Report.json').is_file()
    text = (output / 'Product_Repositories_Mapping.md').read_text()
    assert configuration in text and '/synthetic/vault' in text
    for source in local['evidence'][0]['sources']:
        assert source['sha256'] in text and source['locator'] in text
    saved = json.loads((output / 'Product_Repositories_Mapping.json').read_text())
    saved_local = next(row for row in saved['hosts'][0]['rows']
                       if row.get('product_id') == 'svrbakupevm_local')
    assert saved_local['evidence'] == local['evidence']
    with ZipFile(result['document']) as package:
        assert b'/synthetic/vault' in package.read('word/document.xml')
