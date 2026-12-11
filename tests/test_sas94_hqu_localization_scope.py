"""Localization labels cannot become SAS settings, authentication or log facts."""
import json

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run
from tests.test_sas94_shell_files import parse


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_environment_manager_localization_is_inventoried_without_false_technical_facts(tmp_path, content):
    config = tmp_path / 'Synthetic Level'
    hq = 'Web/SASEnvironmentManager/server-demo/hq-engine/hq-server'
    hqu = hq + '/webapps/ROOT/hqu/sample'
    classes = hq + '/webapps/ROOT/WEB-INF/classes'
    labels = ('Host=HQU_UI_HOST_LABEL\nServices=HQU_UI_SERVICES_LABEL\n'
              'log=HQU_UI_LOG_LABEL\nlabel.hostname=HQU_UI_HOSTNAME_LABEL\n'
              'label.config.file=HQU_UI_CONFIG_LABEL\nlabel.location=HQU_UI_LOCATION_LABEL\n'
              'label.port=HQU_UI_PORT_LABEL\n')
    # These keys are valid generic settings: the contextual file classification
    # must prevent parsing UI resources without weakening configuration support.
    generic, _ = parse(labels, 'properties')
    assert {'sas.configuration', 'security.authentication', 'sas.log_locations', 'sas.ports'} <= {
        row['key'] for row in generic}
    translations = [put(config, hqu + '/etc/sample_i18n' + suffix + '.properties', labels)
                    for suffix in ['', '_en', '_pt_BR']]
    translations += [put(config, classes + '/org/hyperic/hq/appdef/Resources' + suffix + '.properties', labels)
                     for suffix in ['', '_en', '_pt_BR']]
    translations += [put(config, classes + '/ApplicationResources' + suffix + '.properties', labels)
                     for suffix in ['', '_en', '_pt_BR']]
    real = [
        put(config, hqu + '/plugin.properties', 'hostname=plugin.runtime.example\n'),
        put(config, hqu + '/etc/runtime.properties', 'log=/srv/hqu/runtime.log\n'),
        put(config, hqu + '/etc/runtime.xml', '<Context><Parameter name="port" value="9888"/></Context>\n'),
        put(config, 'CustomConnector/custom_i18n.properties', 'hostname=outside.runtime.example\n'),
        put(config, classes + '/org/hyperic/hq/appdef/runtime.properties', 'hostname=hyperic.runtime.example\n'),
        put(config, classes + '/org/custom/ApplicationResources.properties', 'hostname=nested.runtime.example\n'),
        put(config, 'CustomConnector/Resources_en.properties', 'hostname=outside.resources.example\n'),
    ]
    result, output = run(tmp_path, '--offline', '--roles', 'middle-tier', '--config-root', config,
                         '--additional', config / hq,
                         '--file-content', content, '--scan-seconds', '20', timeout=60)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']: row for row in records(directory / 'evidence/files.jsonl')}
    for path in translations:
        assert inventory[str(path)]['lifecycle'] == 'payload'
        assert inventory[str(path)]['status'] == 'partial'
        assert inventory[str(path)]['sha256'] is None
        assert inventory[str(path)]['content_status'] == 'not_exported'
    for path in real:
        assert inventory[str(path)]['status'] == 'completed'
    serialized = json.dumps(bundle)
    assert 'HQU_UI_' not in serialized
    assert all('HQU_UI_'.encode() not in path.read_bytes()
               for path in directory.rglob('*') if path.is_file())
    for value in ['plugin.runtime.example', '/srv/hqu/runtime.log', '9888', 'outside.runtime.example',
                  'hyperic.runtime.example', 'nested.runtime.example', 'outside.resources.example']:
        assert value in serialized
    assert any(row['key'].startswith('configuration.')
               and row['source'].get('path') == str(real[0]) for row in bundle['facts'])
