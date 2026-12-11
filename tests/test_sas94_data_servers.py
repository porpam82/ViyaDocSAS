"""PostgreSQL service configuration is distinct from internal database data."""
import hashlib
import json

from tests.test_sas94_component_classifier import components, entry, run as classify
from tests.test_sas94_discovery import write
from tests.test_sas94_shell_entry import assert_log_metadata_only, package, run, tools_path


DATA_TYPES = {'web_database', 'postgresql_data_server'}


def test_known_data_server_directory_names_are_candidates_without_configuration():
    paths = ['/srv/sas/AdvancedAnalyticsCommonDataServer', '/srv/sas/DecisionManagerCommonDataSvr']
    rows = [entry(path, kind='directory') for path in paths]
    found = [row for row in components(classify(rows)) if row['type'] in DATA_TYPES]
    assert {row['paths']['root'] for row in found} == set(paths)
    assert all(row['type'] == 'postgresql_data_server' and row['role'] == 'custom' for row in found)
    assert all(row['identification_status'] == 'candidate' for row in found)
    assert all(not row['processes'] and not row['services'] for row in found)


def test_multiple_custom_data_servers_and_wip_keep_distinct_stable_ownership():
    definitions = [
        ('Analytics Store', 'aacmndbsvrc.sh', 'postgresql_data_server'),
        ('Decision Store', 'dcmcomdsvrc.sh', 'postgresql_data_server'),
        ('Other Store', None, 'postgresql_data_server'),
        ('WebInfrastructurePlatformDataServer', 'webinfdsvrc.sh', 'web_database'),
        ('Custom WIP', 'webinfdsvrc.sh', 'web_database'),
    ]
    rows = []
    for name, launcher, _ in definitions:
        prefix = '/srv/sas/Lev4/' + name
        rows += [entry(prefix, kind='directory'), entry(prefix + '/data/postgresql.conf'),
                 entry(prefix + '/data/pg_hba.conf')]
        if launcher:
            rows.append(entry(prefix + '/' + launcher))
    found = [row for row in components(classify(rows)) if row['type'] in DATA_TYPES]
    assert len(found) == len(definitions)
    assert {(row['paths']['root'], row['type']) for row in found} == {
        ('/srv/sas/Lev4/' + name, kind) for name, _, kind in definitions}
    assert all(row['identification_status'] == 'identified' for row in found)
    assert all(not row['services'] and not row['processes'] for row in found)
    assert {row['id'] for row in found} == {
        row['id'] for row in components(classify(list(reversed(rows)))) if row['type'] in DATA_TYPES}
    plans = {row[0]: row for row in classify(rows, 'plan')}
    for name, launcher, _ in definitions:
        root = '/srv/sas/Lev4/' + name
        assert plans[root + '/data/postgresql.conf'][1] == 'postgresql'
        assert plans[root + '/data/pg_hba.conf'][1] == 'pg_hba'
        if launcher:
            assert plans[root + '/' + launcher][1] == 'service_control'


def test_authentication_file_alone_and_historical_sources_do_not_prove_a_configured_server():
    rows = [entry('/srv/sas/policy-only/data/pg_hba.conf'),
            entry('/srv/sas/old-store/data/postgresql.conf') + '\thistorical_candidate',
            entry('/srv/sas/old-store/aacmndbsvrc.sh') + '\thistorical_candidate',
            entry('/srv/sas/unreadable/data/postgresql.conf', status='not_available')]
    found = [row for row in components(classify(rows)) if row['type'] in DATA_TYPES]
    assert len(found) == 1
    assert found[0]['paths']['root'] == '/srv/sas/policy-only'
    assert found[0]['identification_status'] == 'candidate'


def test_data_directory_given_as_scan_root_does_not_invent_a_parent_instance():
    root = '/srv/sas/external/data'
    found = [row for row in components(classify([entry(root + '/postgresql.conf', root=root)]))
             if row['type'] in DATA_TYPES]
    assert len(found) == 1 and found[0]['paths']['root'] == root


def test_overlapping_additional_data_root_does_not_duplicate_an_observed_instance():
    root = '/srv/sas/AdvancedAnalyticsCommonDataServer'
    rows = [entry(root + '/aacmndbsvrc.sh'), entry(root + '/data/postgresql.conf'),
            entry(root + '/data/postgresql.conf', root=root + '/data', root_kind='additional')]
    for ordered in (rows, list(reversed(rows))):
        found = [row for row in components(classify(ordered)) if row['type'] in DATA_TYPES]
        assert len(found) == 1 and found[0]['paths']['root'] == root


def test_collector_imports_data_servers_and_launchers_without_database_payloads(tmp_path):
    config = tmp_path / 'configuration/Lev1'
    definitions = [
        ('AdvancedAnalyticsCommonDataServer', 'aacmndbsvrc.sh', 'postgresql_data_server'),
        ('DecisionManagerCommonDataSvr', 'dcmcomdsvrc.sh', 'postgresql_data_server'),
        ('Customer Analytics Store', 'aacmndbsvrc_shared.sh', 'postgresql_data_server'),
        ('WebInfrastructurePlatformDataServer', 'webinfdsvrc.sh', 'web_database'),
    ]
    sources = []
    excluded = []
    log_inventory = []
    for number, (name, launcher, _) in enumerate(definitions):
        sources.append(write(config, name + '/' + launcher,
                             'SASCONFIG=/fixture/Lev1\ncase "$1" in\nstart) : ;;\nstop) : ;;\nesac\n'))
        sources.append(write(config, name + '/data/postgresql.conf',
                             "port = %d\nlisten_addresses = 'localhost'\nlog_directory = '/fixture/logs'\n" % (9432 + number)))
        sources.append(write(config, name + '/data/pg_hba.conf', 'local all all peer\n'))
        write(config, name + '/data/PG_VERSION', '9.1\n')
        for directory in ('base/12345', 'global', 'pg_xlog', 'pg_tblspc', 'pg_wal'):
            excluded.append(write(config, name + '/data/' + directory + '/secrets.conf',
                                  'PAYLOAD_MUST_NOT_APPEAR\nport = 6666\n'))
        log_inventory.append(write(config, name + '/data/pg_log/postgresql.log', 'PAYLOAD_MUST_NOT_APPEAR\n'))
    # A folder called base without PG_VERSION is still searched for SAS config.
    ordinary = write(config, 'Ordinary/base/sasv9.cfg', '-MEMSIZE 5G\n')
    # Even an explicitly selected root below an old snapshot must stay historical.
    historical = write(config, 'snapshot.old/Archive Store/data/postgresql.conf', 'port = 7777\n')
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (*sources, *excluded, *log_inventory, ordinary, historical)}
    tools = tools_path(tmp_path, optional=('sha256sum',))
    result, output = run(tmp_path, '--offline', '--roles', 'compute', '--config-root', config,
                         '--additional', config / 'AdvancedAnalyticsCommonDataServer/data/base',
                         '--additional', historical.parent, '--max-files', '90', '--scan-seconds', '30', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    found = [row for row in bundle['inventories']['discovered_components'] if row['type'] in DATA_TYPES]
    assert {(row['paths']['root'], row['type']) for row in found} == {
        (str(config / name), kind) for name, _, kind in definitions}
    assert all(row['identification_status'] == 'identified' for row in found)
    assert all(not row['services'] and not row['processes'] for row in found)
    records = [json.loads(line) for line in (directory / 'evidence/files.jsonl').read_text().splitlines()]
    inventory = {row['path']: row for row in records}
    for path in (*sources, ordinary):
        assert inventory[str(path)]['collected_content']
        assert inventory[str(path)]['sha256'] == hashes[str(path)]
    assert not set(map(str, excluded)) & inventory.keys()
    for path in log_inventory:
        assert sum(row['path'] == str(path) for row in records) == 1
        assert_log_metadata_only(inventory[str(path)], path.stat().st_size)
    text = '\n'.join(path.read_text() for path in directory.rglob('*') if path.is_file())
    assert 'PAYLOAD_MUST_NOT_APPEAR' not in text
    assert 'entry_limit' not in (directory / 'validation/events.jsonl').read_text()
    assert {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (*sources, *excluded, *log_inventory, ordinary, historical)} == hashes
