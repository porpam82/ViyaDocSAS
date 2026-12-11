"""Source-backed log mappings and simulated Metadata projection (no SAS engine)."""
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.evidence import analyze_sources, consolidate, _adapt_collection
from app.platforms.sas94.log_locations import LogData, OWNERS, catalog, render, revise_logs
from app.platforms.sas94.report import NS, Resolver, generate_report
from tests.test_sas94_key_configuration import sample


def source(tmp_path, text, host='node-a', explicit=False):
    r = etree.Element('GetMetadataObjects'); objects = etree.SubElement(r, 'Objects')
    d = etree.SubElement(objects, 'SoftwareComponent', Id='D', ClassIdentifier='levdirroot')
    etree.SubElement(etree.SubElement(d, 'Notes'), 'TextStore', Id='TD', StoredText='os.localhost.fqdn.host.name=' + host)
    s = etree.SubElement(objects, 'SoftwareComponent', Id='J', ClassIdentifier='jps', Name='Foundation Services')
    if explicit:
        etree.SubElement(etree.SubElement(s, 'AssociatedMachine'), 'Machine', Id='M', DNSName=host)
    etree.SubElement(etree.SubElement(s, 'Notes'), 'TextStore', Id='TJ', StoredText=text)
    p = tmp_path / 'DocB.xml'; p.write_bytes(etree.tostring(r))
    return analyze_sources(p, client='Example', environment='TEST')


def test_exact_filename_patterns_partial_base_and_no_template_values(tmp_path):
    b = source(tmp_path, 'services.rmi.log.file.name=Custom_%d_%S{hostname}.log\n'
               'services.rmi.console.log.file.name=/site/logs/console.log\n'
               'password=PRIVATE_SENTINEL\nwebapp.svcslogon.name=/PRIVATE_SENTINEL\n')
    assert 'PRIVATE_SENTINEL' not in json.dumps(b)
    m = LogData(Resolver(consolidate([sample(all_in_one=False), b]), {}))
    rows = [r for r in m.rows('node-a') if r['product'] == 'SAS Foundation Services']
    assert len(rows) == 2
    relative = next(r for r in rows if not r['path']['directory_resolved'])
    assert relative['path']['value'] == 'Custom_%d_%S{hostname}.log'
    assert relative['path']['status'] == 'confirmed' and relative['path']['highlight']
    absolute = next(r for r in rows if r['path']['directory_resolved'])
    assert absolute['path']['value'] == '/site/logs/console.log' and not absolute['path']['highlight']
    e = relative['evidence'][0]
    assert e['property_line'] == 1 and e['source']['locator'].endswith('/@StoredText')
    assert e['source']['sha256'] == hashlib.sha256((tmp_path / 'DocB.xml').read_bytes()).hexdigest()
    nodes, origins, _ = render(m, 'node-a')
    assert origins == [358, 359, 360]
    assert 'SASAMLPRD' not in ''.join(text_of(n) for n in nodes)
    assert text_of(nodes[0]) == text_of(etree.fromstring(catalog()['intro_xml'].encode()))


@pytest.mark.parametrize('explicit', [False, True])
def test_multi_machine_does_not_bind_properties_to_query_or_deployment_host(tmp_path, explicit):
    b = source(tmp_path, 'services.rmi.log.file.name=/site/logs/remote.log', host='node-b', explicit=explicit)
    m = LogData(Resolver(consolidate([sample(topology='Multi-Machine Deployment'),
             sample('node-b', topology='Multi-Machine Deployment'), b]), {}))
    assert not any(r['path'].get('value') == '/site/logs/remote.log' for r in m.rows('node-a'))
    assert any(r['path'].get('value') == '/site/logs/remote.log' for r in m.rows('node-b')) is explicit
    assert bool(m.mapping()['unassigned_locations']) is not explicit


def test_conflicting_values_are_missing_not_arbitrarily_selected(tmp_path):
    b = source(tmp_path, 'services.rmi.log.file.name=/one.log\nservices.rmi.log.file.name=/two.log')
    m = LogData(Resolver(consolidate([sample(), b]), {}))
    r, = [r for r in m.rows('node-a') if r['product'] == 'SAS Foundation Services']
    assert r['path']['status'] == 'conflict' and r['path']['value'] is None
    assert set(r['path']['candidates']) == {'/one.log', '/two.log'}


@pytest.mark.parametrize('multi', [False, True])
def test_full_and_targeted_generation_preserve_unrelated_xml(tmp_path, multi):
    b = consolidate([sample(topology='Multi-Machine Deployment' if multi else 'Single Machine Deployment'),
                     source(tmp_path, 'services.rmi.log.file.name=/customer/remote.log', explicit=multi)])
    if multi:
        b = consolidate([b, sample('node-b', topology='Multi-Machine Deployment')])
    base = tmp_path / 'base.docx'; report = generate_report(b, base)
    assert report['log_locations_mapping']['hosts']
    target = tmp_path / 'target.docx'; review = revise_logs(b, base, target)
    assert review['validation']['other_body_xml_byte_identical']
    assert review['validation']['other_zip_members_byte_identical']
    with ZipFile(base) as a, ZipFile(target) as z:
        assert all(a.read(n) == z.read(n) for n in a.namelist() if n != 'word/document.xml')
    with pytest.raises(FileExistsError):
        revise_logs(b, base, target)


def test_collector_projection_allowlist_and_import(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files, parse, PREFIX
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', newline='') as f:
        w = csv.writer(f)
        for cls, (typ, _, keys) in OWNERS.items():
            if keys == ['LogDir']: continue
            w.writerow([PREFIX[0], 'node-a', 'Synthetic query', typ, cls, 'ClassIdentifier', cls, 0, 'ok'])
            for key in keys:
                w.writerow([PREFIX[0], 'node-a', 'METADATA_GETATTR TextStore:T StoredText; property_line=3',
                            typ, cls, 'LogLocation:' + key, '/custom/logs/log_%d_%S{hostname}.log', 0, 'ok'])
        for typ, cls, attr in [('SoftwareComponent', 'jps', 'StoredText'),
                              ('SoftwareComponent', 'jps', 'LogLocation:password'),
                              ('ServerComponent', 'jps', 'LogLocation:services.rmi.log.file.name')]:
            w.writerow([PREFIX[0], 'node-a', 'Synthetic query', typ, cls, attr, '/PRIVATE_SENTINEL', 0, 'ok'])
    result, facts = parse('metadata', files, salvage=True)
    assert 'PRIVATE_SENTINEL' not in result.stdout
    imported = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                                 'hostname': 'node-a', 'facts': facts}, {'path': 'collector.json', 'sha256': 'a' * 64})
    model = LogData(Resolver(consolidate([sample(), imported]), {}))
    rs = [r for r in model.records if r.get('attribute', '').startswith('LogLocation:')]
    assert len(rs) == sum(len(keys) for _, _, keys in OWNERS.values()) - 1
    assert all(r['path'] == '/custom/logs/log_%d_%S{hostname}.log' for r in rs)
    assert all('TextStore:T' in r['record_source'] for r in rs)


def test_actual_shell_without_python_exports_local_log_destinations(tmp_path):
    from tests.test_sas94_shell_entry import run, package, tools_path
    from tests.test_sas94_discovery import write
    config = tmp_path / 'config' / 'Lev9'
    p = write(config, 'Payments/WorkspaceServer/logconfig.xml', '<logging:configuration xmlns:logging="http://www.sas.com/xml/logging/1.0/">'
              '<appender name="Rolling"><param name="FileNamePattern" value="/custom/logs/Workspace_%d_%S{hostname}.log"/></appender>'
              '</logging:configuration>')
    write(config, 'Payments/WorkspaceServer/sasv9.cfg', '-log /custom/batch/session.log\n')
    before = p.read_bytes()
    r, output = run(tmp_path, '--config-root', config, '--roles', 'compute', '--skip-sas',
                    tools=tools_path(tmp_path, optional=('sha256sum',)), timeout=60)
    assert r.returncode == 0, r.stderr
    _, archives, b = package(output)
    assert archives and b['package_verification']['verified']
    values = [f['value'] for f in b['facts'] if f['key'] == 'sas.log_locations']
    assert any(v.get('path') == '/custom/logs/Workspace_%d_%S{hostname}.log' for v in values if isinstance(v, dict))
    assert any(v.get('path') == '/custom/batch/session.log' for v in values if isinstance(v, dict))
    assert p.read_bytes() == before


@pytest.mark.parametrize('instances', [['SASServer14_1'], ['CustomWeb', 'SASServer13_2', 'SASServer18_7']])
def test_instances_are_dynamic_and_not_filled_from_other_servers(instances):
    facts = []
    for i in instances:
        facts.append({'key': 'sas.configuration', 'value': {'key': 'CATALINA_BASE', 'value': '/config/Web/WebAppServer/' + i},
                      'host': 'node-a', 'status': 'confirmed',
                      # A payload hash cannot prove a literal came from this
                      # file: the existing source contract needs its own hash.
                      'source': {'file': '/config/' + i + '/setenv.sh', 'sha256': 'b' * 64}})
    b = _adapt_collection({'schema': 'sas94-collection-v1', 'client': 'Example', 'environment': 'TEST',
                          'hostname': 'node-a', 'facts': facts}, {'path': 'collector.json', 'sha256': 'a' * 64})
    model = LogData(Resolver(consolidate([sample(all_in_one=False), b]), {}))
    rows = [r for r in model.rows('node-a') if r['product'] == 'SAS Web Application Server']
    assert {r['configuration_root'].split('/')[-1] for r in rows} == set(instances)
    assert all(r['path'].get('value') is None for r in rows)


def test_batch_logdir_property_joins_to_owning_server(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files, parse, PREFIX
    files = metadata_files(tmp_path)
    with (tmp_path/'metadata-attributes.csv').open('a', newline='') as f:
        w = csv.writer(f)
        for typ, uri, key, value in [
            ('ServerComponent','S','ClassIdentifier','e20e54b3-e5f4-47ed-b21d-03109bf9a4b8'),
            ('Property','P','PropertyName','LogDir'), ('Property','P','DefaultValue','/custom/batch/logs'),
            ('Machine','M','DNSName','node-b')]:
            w.writerow([PREFIX[0], 'node-a', 'Synthetic query', typ, uri, key, value, 0, 'ok'])
    with (tmp_path/'metadata-associations.csv').open('a', newline='') as f:
        w = csv.writer(f)
        for association, target in [('Properties','P'), ('AssociatedMachine','M')]:
            w.writerow([PREFIX[0], 'node-a', 'Synthetic query', 'ServerComponent', 'S', association, target])
    _, facts = parse('metadata', files, salvage=True)
    imported = _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
                'hostname':'node-a','facts':facts},{'path':'collector.json','sha256':'a'*64})
    m = LogData(Resolver(consolidate([sample(topology='Multi-Machine Deployment'),
                sample('node-b', topology='Multi-Machine Deployment'), imported]),{}))
    assert not any(r['path'].get('value') == '/custom/batch/logs' for r in m.rows('node-a'))
    row, = [r for r in m.rows('node-b') if r['path'].get('value') == '/custom/batch/logs']
    assert row['product'] == 'SAS DATA Step Batch Server'
    assert row['evidence'][0]['property_association_source']


def test_relative_only_location_is_not_reported_as_complete(tmp_path):
    b = consolidate([sample(all_in_one=False), source(tmp_path, 'services.rmi.log.file.name=RemoteServices.log')])
    result = generate_report(b, tmp_path/'relative.docx')
    section, = [s for s in result['coverage']['sections'] if s['section'] == '4 Location of SAS log files']
    assert section['status'] != 'complete'


def test_apache_and_wrapper_fields_reuse_component_ownership():
    facts = []
    for kind, root, key, value in [('web_server','/custom/httpd','ErrorLog','/logs/httpd/error_log'),
            ('remote_services','/custom/remote','wrapper.logfile','/logs/remote/wrapper.log'),
            ('metadata_server','/custom/metadata','log','/logs/metadata/session.log')]:
        marker = root + '/configuration'
        facts += [{'key':'sas.components','value':{'type':kind,'locality':'local','identification_status':'identified',
                   'paths':{'root':root},
                   'files':[{'path':marker,'kind':'file','lifecycle':'runtime','sha256':'b'*64}]},
                   'host':'node-a','status':'confirmed','evidence_class':'component_discovery',
                   'source':{'file':marker,'sha256':'b'*64}},
                  {'key':'sas.configuration','value':{'key':key,'value':value},'host':'node-a','status':'confirmed',
                   'source':{'file':root+'/configuration'}}]
    facts.append({'key':'sas.configuration','value':{'key':'log','value':'/logs/unassigned.log'},
                  'host':'node-a','status':'confirmed','source':{'file':'/custom/unknown/configuration'}})
    b = _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
                'hostname':'node-a','facts':facts},{'path':'collector.json','sha256':'a'*64})
    m = LogData(Resolver(consolidate([sample(all_in_one=False),b]),{}))
    rendered = {r['path'].get('value'):r['product'] for r in m.rows('node-a')}
    assert rendered['/logs/httpd/error_log'] == 'SAS Web Server Configuration'
    assert rendered['/logs/remote/wrapper.log'] == 'SAS Foundation Services'
    assert rendered['/logs/metadata/session.log'] == 'SAS Metadata Server Configuration'
    assert '/logs/unassigned.log' not in rendered
    assert any(r.get('path')=='/logs/unassigned.log' for r in m.mapping()['unassigned_locations'])
