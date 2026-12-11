"""Current Metadata backup bases are selected data, never backup payloads."""
import pytest

from tests.test_sas94_essential_xml import engine_command
from tests.test_sas94_shell_files import parse, values


MANIFEST = '''<MetadataServerBackupManifest
 xmlns:schema="http://www.w3.org/2001/XMLSchema-instance"
 schema:noNamespaceSchemaLocation="file:///PRIVATE_SCHEMA_SENTINEL">
 <MetadataServer GUID="A0000001.SYNTHETIC" Pathname="/synthetic/Lev8/CustomMeta/MetadataServer"
   BackupLocation="Backups" Password="PRIVATE_PASSWORD_SENTINEL">
  <Repositories><Repository Name="PRIVATE_REPOSITORY_SENTINEL" Path="/private/repository">
   <File Path="/private/customer-data" Token="PRIVATE_TOKEN_SENTINEL"/>
  </Repository></Repositories>
 </MetadataServer>
 <Backups><MetadataServer GUID="PRIVATE_HISTORICAL_SENTINEL" Pathname="/wrong/historical" BackupLocation="/wrong"/></Backups>
 <Other><MetadataServer GUID="PRIVATE_NESTED_SENTINEL" Pathname="/wrong/nested" BackupLocation="/wrong"/></Other>
 <BackupConfiguration BackupLocation="/wrong/policy"/>
</MetadataServerBackupManifest>'''


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_manifest_projects_only_direct_current_server_attributes(engine):
    rows, text = parse(MANIFEST, 'xml', executable=engine_command(engine),
        source='/synthetic/Lev8/CustomMeta/MetadataServer/MetadataServerBackupManifest.xml')
    selected = values(rows, 'sas.metadata_backup')
    assert {(r['property'], r['value']) for r in selected} == {
        ('GUID', 'A0000001.SYNTHETIC'),
        ('Pathname', '/synthetic/Lev8/CustomMeta/MetadataServer'), ('BackupLocation', 'Backups')}
    assert len(selected) == 3
    assert {r['record_type'] for r in selected} == {'manifest_server'}
    assert all(not r['runtime_verified'] and not r['variables_expanded']
               and not r['existence_verified'] for r in selected)
    assert {row['key'] for row in rows} == {'sas.metadata_backup', 'collection.file_parse'}
    assert rows[-1]['value']['status'] == 'completed'
    assert 'PRIVATE_' not in text and '/wrong' not in text and '/private/' not in text
    for row in rows[:-1]:
        assert row['source']['line'] == 4 and row['source']['sha256'] == 'a' * 64
        assert row['source']['locator'] == '/MetadataServerBackupManifest[1]/MetadataServer[1]/@' + row['value']['property']


@pytest.mark.parametrize('xml', [
    MANIFEST + '</wrong>',
    '<!DOCTYPE MetadataServerBackupManifest SYSTEM "file:///private">' + MANIFEST,
    MANIFEST.replace('http://www.w3.org/2001/XMLSchema-instance', 'urn:unrelated'),
    MANIFEST.replace('<MetadataServer GUID=', '<MetadataServer xmlns:schema="urn:unrelated" GUID=', 1),
])
def test_invalid_or_external_schema_cannot_emit_earlier_manifest_values(xml):
    rows, _ = parse(xml, 'xml')
    assert len(rows) == 1 and rows[0]['value']['status'] == 'not_available'


@pytest.mark.parametrize('guid', ['', 'value with spaces', '$(touch SHOULD_NOT_EXIST)', 'a' * 129])
def test_invalid_instance_identity_is_not_used_as_a_matching_guid(guid):
    rows, text = parse(MANIFEST.replace('A0000001.SYNTHETIC', guid), 'xml')
    assert not [r for r in values(rows, 'sas.metadata_backup') if r['property'] == 'GUID']
    assert rows[-1]['value']['status'] == 'partial'
    assert 'SHOULD_NOT_EXIST' not in text


def test_policy_identity_and_manifest_are_distinct_record_types():
    policy = '''<MetadataServerBackupConfiguration>
 <MetadataServer GUID="A0000001.SYNTHETIC" Pathname="/wrong/policy/base"/>
 <BackupConfiguration BackupLocation="Backups" DaysToRetainBackups="14"/>
 <Backups><MetadataServer GUID="PRIVATE_HISTORICAL_SENTINEL"/></Backups>
</MetadataServerBackupConfiguration>'''
    rows, text = parse(policy, 'xml')
    selected = values(rows, 'sas.metadata_backup')
    assert len(selected) == 3
    assert {(r['record_type'], r['property']) for r in selected} == {
        ('policy_server', 'GUID'), ('policy', 'BackupLocation'), ('policy', 'DaysToRetainBackups')}
    assert '/wrong' not in text and 'PRIVATE_' not in text


def test_native_collection_and_import_resolve_current_policy_without_reading_payloads(tmp_path):
    from tests.test_sas94_allinone_discovery import put, records
    from tests.test_sas94_shell_entry import package, run, tools_path
    from app.platforms.sas94.product_repositories import RepositoryData
    from app.platforms.sas94.report import Resolver

    level = tmp_path / 'synthetic' / 'Lev8'
    server = level / 'CustomMeta' / 'MetadataServer'
    put(server, 'omaconfig.xml', '<OMA PORT="8561"/>\n')
    manifest = put(server, 'MetadataServerBackupManifest.xml',
        MANIFEST.replace('/synthetic/Lev8/CustomMeta/MetadataServer', str(server)))
    policy = put(server, 'Backups/MetadataServerBackupConfiguration.xml',
        '<MetadataServerBackupConfiguration><MetadataServer GUID="A0000001.SYNTHETIC"/>'
        '<BackupConfiguration BackupLocation="Backups" DaysToRetainBackups="14"/>'
        '</MetadataServerBackupConfiguration>')
    retained = server / 'Backups' / '2026-11-04T01_00_00-06_00'
    put(retained, 'ConfigurationFiles/MetadataServerBackupManifest.xml',
        MANIFEST.replace('/synthetic/Lev8/CustomMeta/MetadataServer', '/wrong/historical'))
    result, output = run(tmp_path, '--skip-sas', '--config-root', level, '--file-content', 'extracts',
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory/'evidence/files.jsonl')}
    assert inventory[str(manifest)]['status'] == 'completed'
    assert inventory[str(policy)]['status'] == 'completed'
    assert not any(path.startswith(str(retained) + '/') for path in inventory)
    selected = [f for f in bundle['facts'] if f['key'] == 'sas.metadata_backup']
    assert {f['source']['path'] for f in selected} == {str(manifest), str(policy)}
    resolver = Resolver(bundle, {})
    host = resolver.hosts[0]['hostname']
    rows = RepositoryData(resolver).report_rows(host)
    assert any(row['path'].get('value') == str(server/'Backups') for row in rows)
    assert not any(b'PRIVATE_' in path.read_bytes() for path in directory.rglob('*') if path.is_file())
