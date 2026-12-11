"""Verified vendor documentation/source trees keep explicit runtime overrides."""
import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('kind', ['javadoc', 'activemq'])
@pytest.mark.parametrize('proof,explicit,excluded', [(True,False,True),(False,False,False),(True,True,False)])
def test_reference_boundary_requires_content_proof_and_preserves_explicit_roots(tmp_path, kind, proof, explicit, excluded):
    config = tmp_path/'Level'
    if kind == 'javadoc':
        boundary = config/'Web/SASEnvironmentManager/agent-5.8/bundles/agent-5.8/pdk/javadoc'
        put(boundary, 'index.html', '<title>Hyperic HQ Plugin API</title>\n' if proof else '<title>Custom documentation</title>\n')
    else:
        project = config/'Web/Backup/activemq.2026-11-01-12.30.00/examples/openwire/advanced-scenarios/jms-example-demo'
        boundary = project/'src'
        put(project, 'pom.xml', '<artifactId>advanced-openwire-example</artifactId>\n' if proof else '<artifactId>custom</artifactId>\n')
    value = put(boundary, 'deep/runtime.properties', 'hostname=REFERENCE_OR_EXPLICIT_FIXTURE\n')
    active = put(config, 'Web/activemq/conf/activemq.xml', '<broker brokerName="active"/>\n')
    args = ['--offline', '--config-root', config, '--scan-seconds', '20']
    if explicit: args += ['--additional', boundary]
    result, output = run(tmp_path, *args, tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    inventory = {r['path']:r for r in records(directory/'evidence/files.jsonl')}
    assert (str(value) not in inventory) == excluded
    assert str(active) in inventory
    events = records(directory/'validation/events.jsonl')
    assert any(e.get('source')==str(boundary) and e.get('detail')=='reference_subtree_not_inspected' for e in events) == excluded
    if excluded:
        assert any(r['reason']=='bounded_classification_input_hashed_content_not_exported' for r in inventory.values())
