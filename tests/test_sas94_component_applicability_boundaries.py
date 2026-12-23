"""Inventory markers must not manufacture applicable current server instances."""
from copy import deepcopy

import pytest

from app.platforms.sas94.architecture import ArchitectureData
from app.platforms.sas94.component_scope import identified_component
from app.platforms.sas94.key_configuration import ConfigurationData
from app.platforms.sas94.log_locations import LogData
from app.platforms.sas94.report import ACCEPTED, Resolver
from tests.test_sas94_report_component_scope import HOST, bundle, component, fact


TEMPLATES = [
    '/site/SASHome/SASSimulationStudio/15.4/template_unx/workspaceserver',
    '/site/SASHome/SASSimulationStudio/15.4/template_usermods/workspaceserver',
]
TOMCATS = [
    '/site/SASHome/SASWebApplicationServer/9.4/apache-tomcat-10.1.35',
    '/site/Lev7/Web/SASEnvironmentManager/server-5.8.0-EE/hq-engine/tomcat-M9',
    '/site/Lev7/Web/SASEnvironmentManager/server-5.8.0-EE/hq-engine/tomcat-M9_backup_02Jul2026.072744',
]


def observation(root, *, runtime=False):
    """Preserve the relevant closed-capture shape using synthetic bytes/hosts."""
    template = root in TEMPLATES
    marker = ('workspaceserver_usermods.sh' if '/template_usermods/' in root
              else 'workspaceserver.sh') if template else 'bin/catalina.sh'
    row = component(root, 'workspace_server' if template else 'web_app_server', marker)
    row['value'].update(name=root.rsplit('/', 1)[-1],
                        role='workspace' if template else 'middle-tier', services=[])
    row['value']['files'][0].update(status='partial' if template else 'completed',
        parser='shell_env' if template else 'inventory',
        rule='discovery_basename_shell_env' if template else 'discovery_inventory',
        reason='parser_reports_incomplete_or_unavailable_fields' if template else 'metadata_only_not_read_or_executed')
    if not template:
        row['value']['files'][0]['sha256'] = None
        # The adapter supplies the received-payload hash when original source
        # bytes were not captured; declaring a hash here would claim content.
        row['source']['sha256'] = None
    if runtime:
        row['value']['processes'] = [{
            'status': 'confirmed', 'association': 'longest_path_prefix',
            'matched_path': root + '/bin/current-process',
            'source': {'command': ['/capture/current-processes'], 'sha256': 'd' * 64}}]
    return row


def resolver_with_log(row):
    root = row['value']['paths']['root']
    log = fact('sas.log_locations', {'path': root + '/logs/session.log',
               'property': 'FileNamePattern', 'appender': 'FileAppender',
               'record_type': 'rotation_pattern'}, root + '/logconfig.xml')
    return Resolver(bundle(row, log), {})


@pytest.mark.parametrize('root', TEMPLATES + TOMCATS)
@pytest.mark.parametrize('consumer', ['qualification', 'configuration', 'logs'])
def test_unqualified_installation_markers_remain_inventory_without_current_applicability(root, consumer):
    resolver = resolver_with_log(observation(root))
    before = deepcopy(resolver.bundle)
    observed, = resolver.inventory['discovered_components']
    assert observed['identification_status'] == 'identified'
    assert observed['files'][0]['lifecycle'] == 'runtime'
    assert not observed['processes'] and not observed['services']
    if root in TOMCATS:
        assert observed['source']['hash_basis'] == 'collection_payload'
        assert observed['files'][0]['sha256'] is None
    if consumer == 'qualification':
        assert identified_component(observed, ACCEPTED) is None
        assert not ArchitectureData(resolver).mapping()['hosts'][0]['roles']
    elif consumer == 'configuration':
        model = ConfigurationData(resolver)
        assert not any(c.get('root') == root for c in model.components(HOST))
        assert not any((r.get('component') or {}).get('root') == root for _, rows in model.groups(HOST) for r in rows)
    else:
        rows = LogData(resolver).rows(HOST)
        assert not any(r.get('component_id') == root or r.get('configuration_root') == root for r in rows)
        assert not any(r['path'].get('value') == root + '/logs/session.log' for r in rows)
        expected = 'SAS Workspace Server' if root in TEMPLATES else 'SAS Web Application Server'
        assert not any(r['product'] == expected for r in rows)
    assert resolver.bundle == before
    assert observed in resolver.inventory['discovered_components']


@pytest.mark.parametrize('root', TEMPLATES + TOMCATS)
def test_exact_current_runtime_binding_overrides_installation_marker_limit(root):
    resolver = resolver_with_log(observation(root, runtime=True))
    observed, = resolver.inventory['discovered_components']
    assert identified_component(observed, ACCEPTED) == 'observed'
    assert any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))
    assert any(r['path'].get('value') == root + '/logs/session.log' for r in LogData(resolver).rows(HOST))
    assert ArchitectureData(resolver).mapping()['hosts'][0]['roles']


def test_compute_role_does_not_create_pooled_workspace_without_component_evidence():
    row = fact('collection.roles', 'compute', '/capture/roles', kind='manual_user')
    row['scope'] = {'host': HOST, 'component': None}
    resolver = resolver_with_log(component('/site/Lev7/App/Workspace', 'workspace_server',
                                           'WorkspaceServer.sh'))
    resolver = Resolver(_adapt_for_roles(resolver.bundle, row), {})
    components = ConfigurationData(resolver).components(HOST)
    assert any(item['kind'] == 'workspace_server' for item in components)
    assert not any(item['kind'] == 'pooled_workspace_server' for item in components)


def test_identified_pooled_workspace_component_is_retained():
    row = fact('collection.roles', 'compute', '/capture/roles', kind='manual_user')
    row['scope'] = {'host': HOST, 'component': None}
    resolver = resolver_with_log(component('/site/Lev7/App/PooledWorkspace',
                                           'pooled_workspace_server',
                                           'PooledWorkspaceServer.sh'))
    resolver = Resolver(_adapt_for_roles(resolver.bundle, row), {})
    components = ConfigurationData(resolver).components(HOST)
    assert any(item['kind'] == 'pooled_workspace_server'
               and item['root'] == '/site/Lev7/App/PooledWorkspace'
               for item in components)


def _adapt_for_roles(bundle_value, role):
    """Append a valid role fact while preserving the fixture package shape."""
    from app.platforms.sas94.evidence import consolidate
    package = deepcopy(bundle_value)
    package['facts'].append(role)
    # Resolver fixtures already contain a consolidated bundle.  No further
    # transformation is required for this focused mapping check.
    return package


@pytest.mark.parametrize('root', TEMPLATES)
@pytest.mark.parametrize('change', ['other_prefix', 'missing_hash', 'unconfirmed'])
def test_unqualified_process_link_does_not_activate_template(root, change):
    row = observation(root, runtime=True)
    link = row['value']['processes'][0]
    if change == 'other_prefix':
        link['matched_path'] = root + '-other/bin/current-process'
    elif change == 'missing_hash':
        link['source']['sha256'] = None
    else:
        link['status'] = 'candidate'
    resolver = resolver_with_log(row)
    assert not any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))
    assert not any(r['path'].get('value') == root + '/logs/session.log' for r in LogData(resolver).rows(HOST))


@pytest.mark.parametrize('folder', ['ORIGINAL', 'backup', 'history', 'Lev1.ORIGINAL'])
def test_legacy_marker_in_retained_tree_cannot_establish_current_component(folder):
    root = '/site/Lev7/' + folder + '/SASApp/WorkspaceServer'
    resolver = resolver_with_log(component(root, 'workspace_server', 'WorkspaceServer.sh'))
    observed, = resolver.inventory['discovered_components']
    assert identified_component(observed, ACCEPTED) is None
    assert not any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))


@pytest.mark.parametrize('root', [
    '/site/active-backup-service/WorkspaceServer',
    '/site/SASHome/customer.backup/WorkspaceServer',
    '/site/Lev7/Web/current_backup_service',
])
def test_backup_spelling_does_not_exclude_source_qualified_active_configuration(root):
    row = component(root, 'workspace_server', 'WorkspaceServer.sh')
    resolver = resolver_with_log(row)
    observed, = resolver.inventory['discovered_components']
    assert identified_component(observed, ACCEPTED) == 'configured'
    assert any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))
    assert any(r['path'].get('value') == root + '/logs/session.log' for r in LogData(resolver).rows(HOST))


@pytest.mark.parametrize('root', [
    '/site/customer/template_unx/workspaceserver',
    '/site/SASHome/CustomerRuntime/15.4/template_usermods/workspaceserver',
])
def test_template_like_names_outside_proven_product_boundary_remain_eligible(root):
    resolver = resolver_with_log(component(root, 'workspace_server', 'WorkspaceServer.sh'))
    observed, = resolver.inventory['discovered_components']
    assert identified_component(observed, ACCEPTED) == 'configured'
    assert any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))
    assert any(r['path'].get('value') == root + '/logs/session.log' for r in LogData(resolver).rows(HOST))


@pytest.mark.parametrize('root', TEMPLATES + TOMCATS)
def test_payload_only_catalina_base_does_not_reintroduce_rejected_component(root):
    declaration = fact('sas.configuration', {'key': 'CATALINA_BASE', 'value': root},
                       root + '/bin/setenv.sh', digest=None)
    resolver = Resolver(bundle(observation(root), declaration), {})
    configuration, = resolver.inventory['configuration']
    assert configuration['source']['hash_basis'] == 'collection_payload'
    assert configuration['value'] == root  # Retained evidence, not discarded.
    assert not any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))
    assert not any(r.get('component_id') == root or r.get('configuration_root') == root
                   for r in LogData(resolver).rows(HOST))


@pytest.mark.parametrize('root', [
    '/site/Lev7/Web/WebAppServer/CustomerWeb',
    '/site/Lev7/Web/WebAppServer/active_backup_service',
])
def test_literal_source_content_catalina_base_remains_a_configured_instance(root):
    declaration = fact('sas.configuration', {'key': 'CATALINA_BASE', 'value': root},
                       root + '/bin/setenv.sh')
    resolver = Resolver(bundle(declaration), {})
    configuration, = resolver.inventory['configuration']
    assert configuration['source']['hash_basis'] == 'source_content'
    selected = [c for c in ConfigurationData(resolver).components(HOST) if c.get('root') == root]
    assert len(selected) == 1 and selected[0]['selection'] == 'literal_configuration'
    # CATALINA_BASE identifies the configured instance. It does not by itself
    # establish an application-log destination.
    assert not any(r.get('configuration_root') == root for r in LogData(resolver).rows(HOST))


@pytest.mark.parametrize('root', TEMPLATES + TOMCATS)
def test_direct_log_label_fallback_does_not_reintroduce_rejected_component(root):
    model = LogData(resolver_with_log(observation(root)))
    log_source = {'source': {'path': root + '/logconfig.xml'}}
    assert model.label_for_source(log_source, HOST, components=[]) is None


@pytest.mark.parametrize('root', TEMPLATES + TOMCATS)
def test_direct_log_label_fallback_accepts_exact_current_runtime_binding(root):
    model = LogData(resolver_with_log(observation(root, runtime=True)))
    log_source = {'source': {'path': root + '/logconfig.xml'}}
    label = 'SAS Workspace Server' if root in TEMPLATES else 'SAS Web Application Server'
    assert model.label_for_source(log_source, HOST, components=[]) == label


def test_inventory_only_legacy_type_with_nearby_parsed_option_is_not_current_component():
    root = '/site/Legacy/WorkspaceServer'
    inventory = fact('sas.components', {'type': 'workspace_server', 'host': HOST,
        'locality': 'local', 'paths': {'root': root}, 'identification_status': 'identified',
        'collection_status': 'partial'}, '/capture/components.json', kind='filesystem_inventory')
    option = fact('sas.configuration', {'key': 'MEMSIZE', 'value': '4G'}, root + '/sasv9.cfg')
    resolver = Resolver(bundle(inventory, option), {})
    before = deepcopy(resolver.bundle)
    observed, = resolver.inventory['discovered_components']
    assert observed['evidence_class'] == 'filesystem_inventory'
    assert resolver.inventory['configuration'][0]['value'] == '4G'
    assert identified_component(observed, ACCEPTED) is None
    assert not any(c.get('root') == root for c in ConfigurationData(resolver).components(HOST))
    assert LogData(resolver).label_for_source({'source': {'path': root + '/logconfig.xml'}},
                                             HOST, components=[]) is None
    assert resolver.bundle == before
