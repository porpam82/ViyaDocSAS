"""Focused section projections. No live collection or full report."""
from collections import Counter

from lxml import etree
from app.documents.text_ranges import text_of

from app.platforms.sas94 import document_validation as validation
from app.platforms.sas94.engagement import EngagementData
from app.platforms.sas94.evidence import add_manual_answers, consolidate
from app.platforms.sas94.installation_distribution import DistributionData
from app.platforms.sas94.product_repositories import RepositoryData, render as repositories
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.report import NS, Resolver
from app.platforms.sas94.url_audience import select_web_interfaces
from tests.test_sas94_report_component_scope import HOST, bundle, component, fact
from tests.test_sas94_installation_distribution import sample


def model(*facts):
    return RemainingData(Resolver(bundle(*facts), {}))


def test_collected_participant_without_invented_role_and_explicit_override():
    author = fact('document.author', 'Example Author', 'operator_prompt', kind='manual_user')
    data = model(author)
    row, = EngagementData(data.r).contacts('sas_contacts')
    assert row['engagement.sas_contacts[].name']['value'] == 'Example Author'
    assert not row['engagement.sas_contacts[].role']['value']
    assert not EngagementData(data.r).contacts('customer_contacts')
    data.r.manual['engagement.sas_contacts'] = 'Another Person | Consultant'
    assert EngagementData(data.r).contacts('sas_contacts')[0]['engagement.sas_contacts[].name']['value'] == 'Another Person'


def test_installer_and_recorded_child_depot():
    source = '/install/install.properties'
    data = model(fact('sas.installer_account','installer','/home/registry.xml',kind='installation_registry'),
                 fact('sas.depot','/distribution','operator_prompt',kind='manual_user'),
                 fact('configuration.os.localhost.host.name',HOST,source,kind='recorded_configuration'),
                 fact('configuration.sas.startup.location','/distribution/media',source,kind='recorded_configuration'))
    assert [row['user']['value'] for row in data.identities()] == ['installer']
    media = DistributionData(data.r).path('media_location',HOST)
    assert media['value'] == '/distribution/media'
    assert media['selected_parent']['value'] == '/distribution'


def test_optional_sections_and_publication_check():
    data = model(component(), fact('identity.roles',['middle-tier'],'/roles',kind='operator_context'),
                 fact('sas.products',{'name':'SAS Web Server','product_id':'web'},'/registry.xml',kind='installation_registry'))
    assert not any(c['kind']=='web_server' for c in data.scope.components(HOST))
    for section, host in [('webapps',HOST),('va',None)]:
        nodes, mapping = render(section,data,host)
        assert mapping['status']=='not_applicable' and not mapping['cells']
        assert not nodes
    nodes, _, rows = repositories(RepositoryData(data.r),HOST)
    assert not rows
    doc=etree.Element('{'+NS['w']+'}document')
    body=etree.SubElement(doc,'{'+NS['w']+'}body')
    body.extend(nodes)
    def missing():
        findings=[]
        validation._check_technical_tables(doc,[],1,lambda code,**kw:findings.append(kw.get('family')),Counter())
        return findings
    assert 'repositories' not in missing()
    body.remove(nodes[0])
    assert 'repositories' in missing()


def test_unsupported_optional_sections_are_omitted_without_placeholders():
    data = model(fact('identity.roles', ['middle-tier'], '/roles', kind='operator_context'))
    for key in ('webapps', 'libraries', 'balancing', 'urls'):
        nodes, mapping = render(key, data, HOST if key == 'webapps' else None)
        assert not nodes
        assert mapping['status'] == 'not_applicable'
        assert 'To be confirmed' not in ''.join(text_of(node) for node in nodes)


def test_positive_solution_and_web_evidence(tmp_path):
    from app.documents.text_ranges import text_of
    from tests.test_sas94_solution_configuration import model as solution, server
    data=solution(tmp_path,server('A','1'))
    nodes, mapping = render('va',data)
    assert any(text_of(node).strip() == 'SAS Visual Analytics' for node in nodes)
    assert len(mapping['cells'])==9
    data=model(component('/level/Web/WebAppServer/Instance','web_app_server','conf/server.xml'))
    assert render('webapps',data,HOST)[1]['status']=='not_applicable'


def test_grid_unit_requires_local_configuration_and_preserves_service_fields():
    unit=fact('sas.services',dict(Id='lsfd.service',FragmentPath='/units/lsfd.service',
              ActiveState='active',executable='/grid/bin/lsf_daemons',After='network.target'),
              'unit',kind='live_system')
    assert not any(row['type']['value'] for row in model(unit).services(HOST))
    data=model(unit,component('/grid/etc','lsf_cluster','lsf.conf'))
    rows=[row for row in data.services(HOST) if row['type']['value']]
    assert len(rows)==1 and rows[0]['script']['value']=='/grid/bin/lsf_daemons'
    assert rows[0]['depends_on']['value']=='After: network.target'
    assert not rows[0]['run_as']['value'] and not rows[0]['operands']['value']
    assert render('services',data,HOST)[1]['inventory_coverage']['coverage_status']=='partial'


def test_grid_service_cites_registered_component_and_unit_without_promoting_raw_observations():
    from app.platforms.sas94.architecture import ArchitectureData

    unit = fact('sas.services', dict(Id='lsfd.service', FragmentPath='/units/lsfd.service',
                ActiveState='active', executable='/grid/bin/lsf_daemons'), 'unit', kind='live_system')
    cluster = component('/grid/etc', 'lsf_cluster', 'lsf.conf')
    observations = [dict(cluster['source']), {'command': 'process inventory', 'locator': 'process', 'sha256': None}]
    cluster['value']['sources'] = observations
    data = model(unit, cluster)
    inventory = data.r.inventory
    component_row, = inventory['discovered_components']
    unit_row, = inventory['services']
    _, mapping = render('services', data, HOST)
    service, = [cell for cell in mapping['cells'] if cell.get('value') == 'LSF']
    assert service['status'] == 'confirmed'
    assert service['sources'] == [unit_row['source'], component_row['source']]
    assert service['fact_ids'] == [unit_row['fact_id'], component_row['fact_id']]
    manifest = {s['id']: s for s in data.r.bundle['sources']}
    assert all(s['sha256'] == manifest[s['source_id']]['sha256'] for s in service['sources'])
    host, = ArchitectureData(data.r).hosts()
    assert host['component_placement_evidence'] == [component_row]
    for record in [*host['roles'], *host['configuration_roots'], host['configuration_coverage']]:
        assert record['sources'] == [component_row['source']]
    assert component_row['sources'] == observations


def test_dependencies_before_ordering_and_remote_owner():
    sources=[]
    for host,services in [('one','SAS Object Spawner|/spawn|||;SAS Metadata Server|/meta|||'),
                          ('two','SAS OLAP Server|/olap|||')]:
        sources.append(add_manual_answers(sample(host), {
            'report.startup_services': {'host':host,'value':services}}))
    data=RemainingData(Resolver(consolidate(sources),{}))
    remote,=data.services('two')
    assert remote['depends_on']['remote_prerequisites']==['SAS Metadata Server']
    assert [row['script']['value'] for row in data.services('one')]==['/meta','/spawn']


def test_external_connection_pair_and_unpaired_access(tmp_path):
    from app.platforms.sas94.evidence import analyze_sources
    log=tmp_path/'GetTCPConnections.log'
    log.write_text('Internal URI http://private.example:8080/Portal\nExternal URI https://public.example:443/Portal\n'
                   'Internal URI http://private.example:8080/Other\n')
    data=RemainingData(Resolver(analyze_sources(log,client='Example',environment='TEST'),{}))
    rows,audit=select_web_interfaces(data.urls())
    assert audit['inventory_rows']==3
    assert {row['url']['value'] for row in rows}=={'https://public.example:443/Portal','http://private.example:8080/Other'}


def test_registered_external_connections_and_dedicated_management_url():
    from copy import deepcopy
    from tests.test_sas94_url_owner_labels import collection, model as metadata_model, URL
    data = collection()
    def connection(identifier, name, hostname, service):
        for index, template in enumerate(data['facts'][5:11]):
            entry = deepcopy(template)
            row = entry['value']
            row['target_uri' if index == 0 else 'uri'] = identifier
            if index:
                row['value'] = {'Id':identifier,'HostName':hostname,'Service':service}.get(row['attribute'],row['value'])
            entry['source']['line'] = len(data['facts'])+1
            data['facts'].append(entry)
        entry = deepcopy(entry)
        entry['value'].update(attribute='Name',value=name)
        entry['source']['line'] += 1
        data['facts'].append(entry)
    connection('B','Internal URI','private.example','/Portal')
    connection('C','External URI','proxy.example','/Portal')
    connection('D','Internal URI','private.example','/Different')
    connection('E','External URI','proxy.example','/')
    model_data = metadata_model(data)
    displayed, audit = select_web_interfaces(model_data.urls())
    values = {row['url']['value'] for row in displayed}
    assert URL in values
    assert 'https://proxy.example:7444/Portal' in values
    assert 'https://private.example:7444/Portal' not in values
    assert 'https://private.example:7444/Different' in values
    assert any(r['category']=='internal_connection' for r in audit['rows'])


def test_service_order_respects_levels_and_explicit_unit_order():
    from app.platforms.sas94.service_order import order
    from tests.test_sas94_service_order import row
    entries=[row('SAS Object Spawner'),row('SAS Metadata Server'),row('SAS Metadata Server')]
    for entry, level in zip(entries,['first','first','second']):
        entry['script']['configuration_level']=level
    entries[0]['depends_on'].update(mapping_basis='sas94_documented_dependencies',
                                   ordering_targets=['SAS Metadata Server'])
    assert order(model(),HOST,entries)==[entries[1],entries[2],entries[0]]
    assert entries[0]['type']['presentation_order']['prerequisite_rows']==['SAS Metadata Server']
    entries[1]['depends_on']['after_units']=['other.service']
    entries[2]['script']['service_units']=['other.service']
    assert order(model(),HOST,entries)==entries[::-1]


def test_configured_service_without_startup_proof_keeps_field_boundaries():
    from tests.test_sas94_service_quality import actions
    from tests.test_sas94_startup_declarations import MAIN, ROOT, WEB, model
    files = {MAIN: 'a'*64, WEB: 'b'*64, ROOT+'/Web/WebServer/conf/httpd.conf': 'c'*64}
    for digest, expected in [('b'*64, 'start, stop'), ('e'*64, None)]:
        data = model({}, files, extra_facts=[actions(['start', 'stop'], digest=digest)])
        for fact in data.r.facts:
            if fact['key'] == 'inventory.collection_files':
                fact['value'].pop('executable_by_collector', None)
        row, = [r for r in data.services('node-a') if r['type']['value']]
        assert row['type']['membership_basis'] == 'configured_instance'
        assert row['type']['runtime_tested'] is False
        assert row['script']['value'] == WEB and row['operands']['value'] == expected
        assert row['run_as']['value'] is None
        _, fields = render('services', data, 'node-a')
        assert len(fields['cells']) == 5
        assert fields['inventory_coverage']['coverage_status'] == 'partial'


def test_configured_services_require_local_matching_instance_and_level():
    from app.platforms.sas94.service_configuration import configured_services
    from tests.test_sas94_startup_declarations import ROOT, model
    base = ROOT+'/Web/WebAppServer/'
    script = '/bin/tcruntime-ctl.sh'
    files = {base+x+script: 'a'*64 for x in ('one','two','three')}
    files.update({base+x+'/conf/server.xml': 'b'*64 for x in ('one','three','four')})
    files[ROOT+'/Context/WorkspaceServer/WorkspaceServer.sh'] = 'c'*64
    files[ROOT+'/Context/WorkspaceServer/sasv9.cfg'] = 'd'*64
    assert not list(configured_services(model({}, files), 'node-a', set()))
    files[ROOT+'/level_env.sh'] = 'e'*64
    data = model({}, files)
    assert not list(configured_services(data, 'node-b', set()))
    assert {row['script']['value'] for row in configured_services(data, 'node-a', set())} == {
        base+'one'+script, base+'three'+script}
    for fact in data.r.facts:
        if fact['key']=='inventory.collection_files' and fact['value']['path'].endswith('server.xml'):
            fact['value']['collected_utc'] = '2020-01-01T00:00:00Z'
    assert not list(configured_services(data, 'node-a', set()))


def test_discovery_only_control_proves_path_without_operand_evidence():
    from tests.test_sas94_service_quality import actions
    from tests.test_sas94_startup_declarations import MAIN, ROOT, WEB, model
    data = model({}, {MAIN:'a'*64, WEB:'b'*64, ROOT+'/Web/WebServer/conf/httpd.conf':'c'*64},
                 extra_facts=[actions(['start'])])
    for fact in data.r.facts:
        if fact['key']=='inventory.collection_files' and fact['value']['path']==WEB:
            fact['value'].update(rule='discovery_inventory', sha256=None)
    row, = [r for r in data.services('node-a') if r['type']['value']]
    assert row['script']['value']==WEB
    assert not row['operands']['value']
