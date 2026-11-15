"""Actual /bin/sh collection -> verified package -> 4.1.4, using synthetic SAS files.

The collector PATH has no Python. Host OS probes run locally; no SAS installation
or Metadata endpoint is exercised. These tests do not certify a customer site.
"""
import hashlib
import json

import pytest

from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.log_locations import LogData, WEB_APPLICATION_LOG_PROPERTY
from app.platforms.sas94.report import Resolver
from tests.test_sas94_discovery import write
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('missing_setenv', [False, True])
def test_real_shell_package_verifies_each_discovered_web_instance_path(tmp_path, missing_setenv):
    config = tmp_path / 'custom-configuration' / 'Lev4'
    roots = {name: config / 'Web/WebAppServer' / name
             for name in ('SASServer13_1', 'SASServer14_1', 'PaymentsWeb')}
    originals = {}
    for name, root in roots.items():
        files = {
            'bin/catalina.sh': '#!/bin/sh\ntouch MUST_NOT_RUN_COLLECTED_SCRIPT\n',
            'conf/server.xml': '<Server><Service><Connector port="8543" protocol="HTTP/1.1"/></Service></Server>\n',
        }
        if not (missing_setenv and name == 'SASServer14_1'):
            files['bin/setenv.sh'] = (f'CATALINA_BASE="{root}"\nJAVA_OPTS="-Xmx4G -Dconfig.lev.web.appserver.logs.dir={config}/Web/Logs/{name}"\n'
                                      'PASSWORD=PRIVATE_FIXTURE_NOT_FOR_EXPORT\n')
        for relative, content in files.items():
            path = write(root, relative, content)
            originals[path] = hashlib.sha256(path.read_bytes()).hexdigest()
    tools = tools_path(tmp_path, optional=('sha256sum',))
    # The initial Metadata hint must not suppress local Web discovery/retrieval.
    result, output = run(tmp_path, '--config-root', config, '--roles', 'metadata',
                         '--skip-sas', tools=tools, timeout=60)
    assert result.returncode == 0, result.stderr
    directory, archives, bundle = package(output)
    assert archives and bundle['package_verification']['verified']
    inventory = {row['path']: row for row in map(json.loads,
                 (directory / 'evidence/files.jsonl').read_text().splitlines())}
    for name, root in roots.items():
        for suffix in ('conf/server.xml', 'bin/setenv.sh'):
            path = root / suffix
            if not path.exists():
                continue
            entry = inventory[str(path)]
            assert entry['sha256'] == originals[path]
            assert entry['collected_content']['format'] == 'sanitized_projection'
            assert (directory / entry['collected_content']['path']).is_file()
    assert 'PRIVATE_FIXTURE_NOT_FOR_EXPORT' not in '\n'.join(
        p.read_text() for p in directory.rglob('*') if p.is_file())
    assert not list(tmp_path.rglob('MUST_NOT_RUN_COLLECTED_SCRIPT'))
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == digest for p, digest in originals.items())

    model = ConfigurationData(Resolver(bundle, {}))
    host = bundle['hosts'][0]['hostname']
    log_rows = [r for r in LogData(Resolver(bundle, {})).rows(host)
                if r.get('property') == WEB_APPLICATION_LOG_PROPERTY]
    assert len(log_rows) == (2 if missing_setenv else 3)
    for row in log_rows:
        assert row['path']['value'] == str(config / 'Web/Logs' / row['component_id'].split('/')[-1])
        assert not row['path']['highlight'] and row['path']['status'] == 'confirmed'
    rows = [row for _, group in model.groups(host) for row in group
            if row['component']['kind'] == 'web_app_server']
    assert len(rows) == 6
    for row in rows:
        record = row['path']
        is_missing = missing_setenv and record['value'] == str(roots['SASServer14_1'] / 'bin/setenv.sh')
        assert record['status'] == ('inferred' if is_missing else 'confirmed')
        assert bool(record.get('highlight')) == is_missing
        assert record['sources']
        if not is_missing:
            source_paths = {s['path'] for s in record['sources']}
            assert record['value'] in source_paths or record['value'] + '/server.xml' in source_paths
        else:
            assert record['existence_verified'] is False
            assert record['collection_action']
