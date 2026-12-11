"""Schema-proven UI resources are metadata, with explicit overrides retained."""
import hashlib
import json

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path


DESCRIPTOR = ('<Component type="model" name="node" icon="node.png" resource="node.properties">'
              '<PropertyDescriptors><Property name="hostname" type="String" '
              'initial="UI_REFERENCE_SENTINEL"/></PropertyDescriptors></Component>\n')


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_war_ui_descriptor_classification_precedes_payload_export(tmp_path, content):
    config = tmp_path/'Synthetic Level'
    source = put(config, 'Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml', DESCRIPTOR)
    neighbor = put(config, 'Web/WebAppServer/SASServer1_1/conf/server.xml',
                   '<Server><Service><Connector port="9123"/></Service></Server>\n')
    result, output = run(tmp_path, '--offline', '--config-root', config, '--file-content', content,
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    row = inventory[str(source)]
    assert row['diagnostic_class'] == 'expected_exclusion' and row['outcome'] == 'SKIPPED'
    assert row['sha256'] == hashlib.sha256(DESCRIPTOR.encode()).hexdigest()
    assert row['bytes'] == len(DESCRIPTOR.encode())
    assert row['original_content'] is None and row['collected_content'] is None
    assert inventory[str(neighbor)]['status'] == 'completed'
    assert 'UI_REFERENCE_SENTINEL' not in json.dumps(bundle)
    assert all(b'UI_REFERENCE_SENTINEL' not in file.read_bytes()
               for file in directory.rglob('*') if file.is_file())
    classifications = [fact for fact in bundle['facts'] if fact['key']=='collection.file_classification']
    assert any(fact['value']['decision']=='expected_reference' for fact in classifications)


@pytest.mark.parametrize('selection', ['additional','plan'])
def test_explicit_selection_preserves_reference_xml_original(tmp_path, selection):
    config = tmp_path/'Synthetic Level'
    source = put(config, 'Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml', DESCRIPTOR)
    chosen = ('--additional', source.parent) if selection=='additional' else ('--plan', source)
    result, output = run(tmp_path, '--offline', '--config-root', config, '--file-content', 'original', *chosen,
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    row = inventory[str(source)]
    assert row['diagnostic_class'] != 'expected_exclusion'
    assert row['original_content'] is not None
    assert (directory/row['original_content']['path']).read_text() == DESCRIPTOR


@pytest.mark.parametrize('location,text', [
    ('CustomApplication/config.xml', DESCRIPTOR),
    ('Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml',
     '<Component><Property name="hostname" value="active.example"/></Component>\n'),
    ('Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml',
     DESCRIPTOR+'</broken>'),
])
def test_unknown_location_shape_or_malformed_xml_is_not_silently_excluded(tmp_path, location, text):
    config = tmp_path/'Synthetic Level'
    source = put(config, location, text)
    result, output = run(tmp_path, '--offline', '--config-root', config, '--file-content', 'original',
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    inventory = {row['path']:row for row in records(directory/'evidence/files.jsonl')}
    assert inventory[str(source)]['original_content'] is not None
    assert inventory[str(source)]['diagnostic_class'] != 'expected_exclusion'


def test_missing_hash_does_not_authorize_reference_exclusion(tmp_path):
    config = tmp_path/'Synthetic Level'
    source = put(config, 'Web/WebAppServer/SASServer1_1/sas_webapps/sas.test.war/WEB-INF/classes/ui.xml', DESCRIPTOR)
    result, output = run(tmp_path, '--offline', '--config-root', config, '--file-content', 'original')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    row = next(row for row in records(directory/'evidence/files.jsonl') if row['path']==str(source))
    assert row['diagnostic_class'] != 'expected_exclusion'
    assert row['sha256'] is None
    assert json.loads((directory/'collection.json').read_text())['hash_status'] == 'not_available'
    assert row['status'] == 'completed' and row['original_content'] is not None
    assert (directory/row['original_content']['path']).read_text() == DESCRIPTOR
    assert any(event.get('probe')=='integrity' and event.get('status')=='not_available'
               and event.get('detail')=='sha256_tool_missing_sizes_only'
               for event in records(directory/'validation/events.jsonl'))
