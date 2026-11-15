"""Synthetic TSV discovery tests; no SAS, Metadata or Grid server is exercised."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
JSON_AWK = ROOT / 'collectors/sas94/sas94_json.awk'
CLASSIFIER = ROOT / 'collectors/sas94/classify_sas94_components.awk'


def entry(path, *, root='/srv/sas', root_kind='config', kind='file', parser='', rule='', roles='', status='completed'):
    return '\t'.join(('entry', root_kind, root, kind, path, status, '123' if kind == 'file' else '', '', parser, rule, roles))


def run(rows, mode='export', *, offline=False, extra=(), executable='awk', secret=None):
    env = dict(os.environ, LC_ALL='C', S94_HOST='observed-host', S94_OFFLINE='yes' if offline else 'no', S94_COLLECTED_AT='2026-11-03T10:00:00Z')
    env.pop('S94_SECRET_FILE', None)
    if secret:
        env['S94_SECRET_FILE'] = str(secret)
    cmd = [executable, *extra, '-v', 'mode=' + mode, '-f', str(JSON_AWK), '-f', str(CLASSIFIER)]
    result = subprocess.run(cmd, input='\n'.join(rows) + '\n', text=True, capture_output=True, env=env, check=True)
    assert not result.stderr
    return [json.loads(line) for line in result.stdout.splitlines()] if mode == 'export' else [line.split('\t') for line in result.stdout.splitlines()]


def components(rows):
    return [r['value'] for r in rows if r['key'] == 'sas.components']


def one(rows, kind):
    matches = [r for r in components(rows) if r['type'] == kind]
    assert len(matches) == 1, matches
    return matches[0]


def test_arbitrary_contexts_instances_and_multiple_levels_are_distinct():
    rows = [entry('/srv/sas', kind='directory')]
    for level, context, instance in [('Lev2', 'Finance', 'session-blue'), ('Lev9', 'Warehouse', 'session-blue')]:
        prefix = f'/srv/sas/{level}/{context}/{instance}'
        rows.extend([entry(f'/srv/sas/{level}', kind='directory'), entry(f'/srv/sas/{level}/sas.servers'), entry(prefix + '/WorkspaceServer.sh'), entry(prefix + '/sasv9.cfg')])
    facts = run(rows)
    found = [r for r in components(facts) if r['type'] == 'workspace_server']
    assert len(found) == 2 and len({r['id'] for r in found}) == 2
    assert {r['paths']['level'] for r in found} == {'/srv/sas/Lev2', '/srv/sas/Lev9'}
    assert {r['paths']['context'] for r in found} == {'/srv/sas/Lev2/Finance', '/srv/sas/Lev9/Warehouse'}
    assert all(r['identification_status'] == 'identified' and r['collection_status'] == 'not_available' for r in found)
    reversed_ids = {r['id'] for r in components(run(list(reversed(rows))))}
    assert {r['id'] for r in components(facts)} == reversed_ids


def test_file_plan_has_no_role_gate_and_preserves_existing_safe_parsers():
    rows = [entry('/srv/sas/metadados/omaconfig.xml', parser='xml', rule='metadata_oma', roles='metadata'),
            entry('/srv/sas/apps/session/WorkspaceServer.sh'), entry('/srv/sas/apps/session/sasv9.cfg'),
            entry('/srv/sas/lsf/conf/lsf.conf'), entry('/srv/sas/custom/plugin.conf')]
    plans = run(rows, 'plan')
    assert len(plans) == len(rows) and all(len(r) == 7 and all(r) for r in plans)
    plan = {r[0]: r for r in plans}
    assert plan['/srv/sas/metadados/omaconfig.xml'][1:4] == ['xml', 'metadata_oma', 'metadata']
    assert plan['/srv/sas/apps/session/sasv9.cfg'][1] == 'cfg'
    assert plan['/srv/sas/lsf/conf/lsf.conf'][1] == 'grid'
    assert plan['/srv/sas/custom/plugin.conf'][1] == 'cfg'
    assert plan['/srv/sas/apps/session/WorkspaceServer.sh'][1] == 'shell_env'


def test_authorization_uses_component_owner_not_generic_file_catalog_roles():
    rows = [entry('/srv/sas/SASMeta/MetadataServer', kind='directory'),
            entry('/srv/sas/SASMeta/MetadataServer/omaconfig.xml'),
            entry('/srv/sas/SASMeta/MetadataServer/sasv9.cfg', parser='cfg', rule='context_cfg', roles='compute,workspace,stored-process'),
            entry('/srv/sas/custom/settings.conf', parser='cfg', rule='additional_conf', roles='all'),
            entry('/srv/sas/SASFoundation/9.4/sas')]
    plan = {row[0]: row for row in run(rows, 'plan')}
    assert plan['/srv/sas/SASMeta/MetadataServer/sasv9.cfg'][3] == 'metadata'
    assert plan['/srv/sas/custom/settings.conf'][3] == 'custom'
    assert plan['/srv/sas/SASFoundation/9.4/sas'][3] == 'all'


def test_unknown_and_candidate_inventory_does_not_claim_complete_identification():
    rows = [entry('/srv/sas/VaaR', kind='directory'), entry('/srv/sas/VaaR/custom.xml'),
            entry('/srv/sas/plugin/custom.xml'),
            'outcome\t/srv/sas/VaaR/custom.xml\tcompleted\tinventory_only',
            'outcome\t/srv/sas/plugin/custom.xml\tcompleted\tinventory_only']
    found = components(run(rows))
    assert all(c['collection_status'] != 'completed' for c in found)
    assert one(run(rows), 'vaar')['collection_status'] == 'partial'


def test_arbitrary_web_instance_names_and_generic_server_xml_remain_candidates():
    rows = [entry('/srv/sas/frontend/instance-red/conf/server.xml'), entry('/srv/sas/frontend/instance-red/bin/catalina.sh'),
            entry('/srv/sas/other/instance-blue/conf/server.xml'), entry('/srv/sas/public/proxy/conf/httpd.conf')]
    found = components(run(rows))
    web = {r['paths']['root']: r for r in found if r['type'] == 'web_app_server'}
    assert web['/srv/sas/frontend/instance-red']['identification_status'] == 'identified'
    assert web['/srv/sas/other/instance-blue']['identification_status'] == 'candidate'
    assert next(r for r in found if r['type'] == 'web_server')['paths']['root'] == '/srv/sas/public/proxy'


def test_grid_shared_configuration_is_not_a_controller_or_execution_node():
    entries = [entry('/srv/sas/grid/conf/lsf.conf')]
    initial = components(run(entries))
    assert 'lsf_cluster' in {r['type'] for r in initial}
    assert not {'lsf_control', 'lsf_execution'} & {r['type'] for r in initial}
    facts = run(entries + ['hint\t/srv/sas/grid/master\tgrid-control\tidentified\tcommand\tps -eo pid,comm\tmbatchd process observed\t',
                           'hint\t/srv/sas/grid/node\tgrid-execution\tidentified\tcommand\tps -eo pid,comm\tsbatchd process observed\t'])
    assert one(facts, 'lsf_control')['identification_status'] == 'identified'
    assert one(facts, 'lsf_execution')['identification_status'] == 'identified'
    unsafe = run(entries + ['hint\t/srv/sas/grid/conf\tlsf_control\tidentified\tfile\t/srv/sas/grid/conf/lsf.conf\tfilename only\t'])
    assert not any(r['type'] == 'lsf_control' for r in components(unsafe))
    assert unsafe[-1]['value']['invalid_records'] == 1


def test_links_match_longest_path_prefix_without_similar_name_or_remote_host_joins():
    root = '/srv/sas/Finance/session'
    rows = [entry(root + '/WorkspaceServer.sh'), entry(root + '/sasv9.cfg'), entry('/srv/sas/Finance/session-other/WorkspaceServer.sh'),
            'link\t' + root + '/sasv9.cfg\tprocess\tpid=45;name=sas\tcommand\tps + /proc\tpid=45;-config\tconfirmed\t',
            'link\t/remote/sas/Finance/session/sasv9.cfg\tservice\tunit=remote-sas\tcommand\tsystemctl\tExecStart\tcompleted\t']
    found = [r for r in components(run(rows)) if r['type'] == 'workspace_server']
    target = next(r for r in found if r['paths']['root'] == root)
    other = next(r for r in found if r['paths']['root'] != root)
    assert target['processes'][0]['value'] == 'pid=45;name=sas'
    assert target['processes'][0]['status'] == 'completed'
    assert target['processes'][0]['association'] == 'longest_path_prefix'
    assert other['processes'] == [] and target['services'] == []
    assert run(rows)[-1]['value']['unassociated_links'] == 1


def test_actual_outcomes_hashes_exclusions_and_failures_are_preserved():
    root = '/srv/sas/meta'
    digest = 'abcde12345' * 6 + 'abcd'
    rows = [entry(root + '/omaconfig.xml'), entry(root + '/sasv9.cfg')]
    initial = one(run(rows), 'metadata_server')
    assert initial['collection_status'] == 'not_available'
    completed = one(run(rows + [f'outcome\t{root}/omaconfig.xml\tcompleted\tparsed\t{digest}\t250', f'outcome\t{root}/sasv9.cfg\tcompleted\tparsed']), 'metadata_server')
    assert completed['collection_status'] == 'completed'
    oma = next(f for f in completed['files'] if f['path'].endswith('omaconfig.xml'))
    assert oma['sha256'] == digest and oma['source']['sha256'] == digest and oma['bytes'] == 250
    excluded = one(run(rows + [f'outcome\t{root}/omaconfig.xml\tpartial\toperator_excluded_additional_component']), 'metadata_server')
    assert excluded['collection_status'] == 'partial'
    assert any('Operator excluded' in text for text in excluded['limitations'])
    failed = one(run(rows + [f'outcome\t{root}/omaconfig.xml\tfailed\tpermission_denied', f'outcome\t{root}/sasv9.cfg\tfailed\tpermission_denied']), 'metadata_server')
    assert failed['collection_status'] == 'failed'


def test_vaar_and_unknown_directories_never_prove_services_or_hardware():
    rows = [entry('/srv/sas/Lev2/VaaR', kind='directory'), entry('/srv/sas/Lev2/VaaR/custom.xml'),
            entry('/srv/sas/Lev2/UnrecognizedPlugin', kind='directory'), entry('/srv/sas/Lev2/UnrecognizedPlugin/settings.xml')]
    found = run(rows, offline=True)
    vaar = one(found, 'vaar')
    assert vaar['identification_status'] == 'candidate'
    assert vaar['host'] is None and vaar['locality'] == 'undetermined' and vaar['scan_root_eligible'] is False
    assert vaar['processes'] == vaar['services'] == vaar['endpoints'] == []
    assert any(r['type'] == 'unknown' for r in components(found))
    assert all(r['host'] is None for r in found)
    assert not any(r['key'].startswith('system.') for r in found)


def test_array_limits_are_explicit_partial_and_component_limit_keeps_plan_paths():
    rows = [entry('/srv/sas/meta/omaconfig.xml')]
    rows += [entry(f'/srv/sas/meta/extra-{i}.conf') for i in range(12)]
    rows += [f'outcome\t/srv/sas/meta/extra-{i}.conf\tcompleted\tinventory_only' for i in range(12)]
    rows += ['outcome\t/srv/sas/meta/omaconfig.xml\tcompleted\tparsed']
    found = one(run(rows, extra=('-v', 'max_items=3')), 'metadata_server')
    assert found['file_count'] == 13 and found['counts']['files'] == 13
    assert len(found['files']) == 3 and found['omitted_counts']['files'] == 10
    assert found['collection_status'] == 'partial'
    distinct = [entry(f'/srv/sas/instance-{i}/omaconfig.xml') for i in range(5)]
    limited = run(distinct, 'plan', extra=('-v', 'max_components=1'))
    assert len(limited) == 5 and all(len(row) == 7 and all(row) for row in limited)


def test_overlapping_roots_deduplicate_paths_and_use_specific_boundary():
    path = '/srv/sas/Lev2/meta/omaconfig.xml'
    rows = [entry(path), entry(path, root='/srv/sas/Lev2')]
    assert len(run(rows, 'plan')) == 1
    meta = one(run(rows), 'metadata_server')
    assert meta['file_count'] == 1 and meta['paths']['scan_root'] == '/srv/sas/Lev2'


def test_installation_configuration_and_copied_paths_are_not_interchangeable():
    rows = [entry('/opt/custom/SASFoundation/9.4/sas', root='/opt/custom', root_kind='sas_home'),
            entry('/srv/sas/Lev8/sas.servers'), entry('/srv/sas/Lev8/Private/omaconfig.xml'),
            entry('/copied/custom/SASFoundation/9.4/sas', root='/copied', root_kind='additional')]
    live = components(run(rows))
    installation = next(c for c in live if c['paths']['root'] == '/opt/custom/SASFoundation/9.4')
    assert installation['paths']['installation'] == '/opt/custom'
    assert installation['paths']['configuration'] is None
    meta = next(c for c in live if c['type'] == 'metadata_server')
    assert meta['paths']['configuration'] == '/srv/sas/Lev8'
    assert meta['paths']['installation'] is None
    copied = next(c for c in live if c['paths']['root'] == '/copied/custom/SASFoundation/9.4')
    assert copied['paths']['installation'] is None
    offline = components(run(rows, offline=True))
    assert all(c['paths']['installation'] is None and c['paths']['configuration'] is None for c in offline)


def test_configured_endpoint_sidecar_attaches_sources_without_invented_urls_or_secrets(tmp_path):
    parser = ROOT / 'collectors/sas94/parse_sas94_files.awk'
    sidecar = tmp_path / 'endpoint-observations'
    secret = tmp_path / 'secret'
    secret.write_text('SYNTHETIC_ENDPOINT_SECRET_982\n')
    digest = 'e' * 64

    def parse(data, mode, source):
        env = dict(os.environ, LC_ALL='C', S94_SOURCE=source, S94_SOURCE_SHA=digest, S94_HOST='observed-host',
                   S94_COLLECTED_AT='2026-11-03T10:00:00Z', S94_COMPONENT_OBSERVATIONS=str(sidecar), S94_SECRET_FILE=str(secret))
        result = subprocess.run(['awk', '-f', str(JSON_AWK), '-f', str(parser), '-v', 'mode=' + mode],
                                input=data, text=True, capture_output=True, env=env, check=True)
        assert not result.stderr
        return [json.loads(line) for line in result.stdout.splitlines()]

    config = '/srv/sas/Finance/session/sasv9.cfg'
    xml = '/srv/sas/Web/custom/conf/server.xml'
    parsed = parse('-metaserver metadata.example\n-metaport 8561\n-metapass SYNTHETIC_ENDPOINT_SECRET_982\n', 'cfg', config)
    assert parsed[-1]['value']['endpoint_links_written'] == 2
    parse('<Server><Connector port="8543" protocol="HTTP/1.1" address="127.0.0.1" keystorePass="SYNTHETIC_ENDPOINT_SECRET_982"/></Server>', 'xml', xml)
    content = sidecar.read_text()
    assert 'SYNTHETIC_ENDPOINT_SECRET_982' not in content
    assert 'https://' not in content and 'http://' not in content
    assert 'configured_parameter metaport=8561' in content
    assert 'configured_Connector port=8543;protocol=HTTP/1.1;address=127.0.0.1' in content
    before = content
    parse('<Server><Connector port="9999"/></Broken>', 'xml', xml)
    assert sidecar.read_text() == before
    rows = [entry('/srv/sas/Finance/session/WorkspaceServer.sh'), entry(config), entry(xml)] + content.splitlines()
    workspace = one(run(rows), 'workspace_server')
    web = one(run(rows), 'web_app_server')
    assert len(workspace['endpoints']) == 2 and len(web['endpoints']) == 1
    port = next(e for e in workspace['endpoints'] if 'metaport' in e['value'])
    assert port['source']['file'] == config and port['source']['sha256'] == digest and port['source']['line'] == 2
    assert port['association'] == 'longest_path_prefix'

    # The global budget remains effective across separate awk processes/files.
    sidecar.with_name(sidecar.name + '.budget').write_text('2000\t20000\n')
    limited = parse('-metaport 8600\n', 'cfg', config)
    assert limited[-1]['value']['endpoint_links_omitted'] == 1
    assert limited[-1]['value']['status'] == 'partial'
    assert sidecar.read_text() == before


def test_unsafe_paths_and_supplied_secret_are_rejected_without_execution(tmp_path):
    secret = tmp_path / 'password'
    secret.write_text('SYNTHETIC_COLLECTOR_PASSWORD_123\n')
    marker = tmp_path / 'must-not-exist'
    rows = [entry('/srv/sas/plugin/$(touch ' + str(marker) + ').sh'), entry('/srv/sas/plugin/SYNTHETIC_COLLECTOR_PASSWORD_123.cfg'),
            entry('/srv/sas/../outside/omaconfig.xml'), entry('/outside/omaconfig.xml'), entry('/srv/sas/untrusted/MetadataServer', kind='symlink', status='not_available')]
    facts = run(rows, secret=secret)
    assert not marker.exists()
    assert 'SYNTHETIC_COLLECTOR_PASSWORD_123' not in json.dumps(facts)
    assert not any(c['type'] == 'metadata_server' for c in components(facts))
    assert facts[-1]['value']['invalid_records'] >= 3
    plans = run(rows, 'plan', secret=secret)
    assert all(row[1] == 'inventory' for row in plans)


@pytest.mark.parametrize('binary,args', [('gawk', ('--posix',)), ('mawk', ())])
def test_posix_awk_variants_and_utf8(binary, args):
    if not shutil.which(binary):
        pytest.skip(binary + ' is not installed in the development environment')
    facts = run([entry('/srv/sas/Operações/servidor/WorkspaceServer.sh')], executable=binary, extra=args)
    workspace = one(facts, 'workspace_server')
    assert workspace['paths']['context'] == '/srv/sas/Operações'
