"""POSIX awk parsing of synthetic SAS output; no actual SAS engine is used."""

import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
COLLECTORS = ROOT / 'collectors/sas94'
HELPER = COLLECTORS / 'sas94_json.awk'
PARSER = COLLECTORS / 'parse_sas94_results.awk'
CONTEXT = 'timestamp host source key value status'.split()
ATTRIBUTES = 'timestamp host source query_type uri attribute value return_code status'.split()
ASSOCIATIONS = 'timestamp host source query_type uri association target_uri'.split()
META_STATUS = 'timestamp host phase query_type uri probe return_code status detail'.split()
PREFIX = ['2026-11-02T03:04:05', 'query.fixture.example', 'Synthetic SAS query']


def write_csv(path, columns, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def parse(mode, files, *, secret_file=None, env=None, awk=None, salvage=False, timeout=15):
    executable = awk or shutil.which('awk')
    if not executable:
        pytest.skip('A POSIX awk implementation is needed for shell collector tests')
    command = [executable, '-f', str(HELPER), '-f', str(PARSER), '-v', 'mode=' + mode]
    if secret_file:
        command += ['-v', 'secret_file=' + str(secret_file)]
    if salvage:
        command += ['-v', 'salvage=1']
    command += [str(file) for file in files]
    environment = dict(os.environ, LC_ALL='C', S94_HOST='collector.fixture.example',
                       S94_COLLECTED_AT='2026-11-02T03:05:00Z')
    environment.pop('S94_SOURCE', None)
    environment.pop('S94_SOURCE_SHA', None)
    environment.update(env or {})
    result = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=timeout)
    facts = [json.loads(line) for line in result.stdout.splitlines() if line]
    return result, facts


def runtime_files(root):
    root.mkdir(parents=True, exist_ok=True)
    write_csv(root / 'runtime-context.csv', CONTEXT, [PREFIX + ['SYSVER', '9.4', 'ok'],
              PREFIX + ['SYSVLONG4', '9.04.01M8P011823', 'ok']])
    write_csv(root / 'runtime-options.csv', CONTEXT, [PREFIX + ['MEMSIZE', '4G', 'ok'],
              PREFIX + ['CPUCOUNT', '8', 'ok']])
    write_csv(root / 'runtime-libraries.csv',
              'timestamp host source libref engine path status'.split(),
              [PREFIX + ['RISK', 'V9', '/sas/risk', 'ok']])
    required = ['runtime_context_and_options', 'assigned_libraries',
                'product_status_log_routing', 'product_status',
                'licence_status_log_routing', 'licence_status']
    write_csv(root / 'runtime-status.csv',
              'timestamp host probe source return_code status detail'.split(),
              [[PREFIX[0], PREFIX[1], probe, PREFIX[2], '0', 'ok', ''] for probe in required])
    (root / 'product-status.log').write_text('For Base SAS Software ...\n'
                                          'Custom version information: 9.4_M8\n'
                                          'Image version information: 9.04.01M8P011823\n')
    (root / 'setinit.log').write_text("Site name: 'Synthetic Site'.\nSite number: 123456.\n"
                                    'Expiration: 27FEB2027.\nCPU MODEL: NOT_HARDWARE_87\n')
    # Deliberately use filename order with procedure logs before the context.
    return sorted(root.iterdir())


def metadata_files(root, *, port='8443', service='/risk'):
    root.mkdir(parents=True, exist_ok=True)
    write_csv(root / 'metadata-context.csv', CONTEXT,
              [PREFIX + ['METASERVER', 'metadata.fixture.example', 'ok'],
               PREFIX + ['METAPORT', '8561', 'ok'],
               PREFIX + ['METAREPOSITORY', 'Foundation', 'ok']])
    objects = [('ServerContext', 'A.Context'), ('LogicalServer', 'A.Logical'),
               ('ServerComponent', 'A.Component'), ('TCPIPConnection', 'A.Connection'),
               ('Machine', 'A.Machine'), ('ServerContext', 'A.Other'),
               ('Person', 'A.Person'), ('IdentityGroup', 'A.Group'),
               ('AuthenticationDomain', 'A.Domain')]
    write_csv(root / 'metadata-objects.csv', 'timestamp host source query_type uri'.split(),
              [PREFIX + list(row) for row in objects])
    attrs = [
        ('ServerContext', 'A.Context', 'Name', 'SASApp'),
        ('ServerContext', 'A.Other', 'Name', 'Unrelated Context'),
        ('TCPIPConnection', 'A.Connection', 'Name', 'Registered endpoint'),
        ('TCPIPConnection', 'A.Connection', 'HostName', 'web.fixture.example'),
        ('TCPIPConnection', 'A.Connection', 'Port', port),
        ('TCPIPConnection', 'A.Connection', 'CommunicationProtocol', 'https'),
        ('TCPIPConnection', 'A.Connection', 'Service', service),
        ('Person', 'A.Person', 'Name', 'Analyst "Fixture"\nTeam'),
        ('IdentityGroup', 'A.Group', 'Name', 'Risk Analysts'),
        ('AuthenticationDomain', 'A.Domain', 'Name', 'FixtureAuth'),
    ]
    write_csv(root / 'metadata-attributes.csv', ATTRIBUTES,
              [PREFIX + list(row) + ['0', 'ok'] for row in attrs])
    relationships = [
        ('ServerContext', 'A.Context', 'UsingComponents', 'A.Logical'),
        ('LogicalServer', 'A.Logical', 'UsingComponents', 'A.Component'),
        ('ServerComponent', 'A.Component', 'SourceConnections', 'A.Connection'),
        ('ServerComponent', 'A.Component', 'AssociatedMachine', 'A.Machine'),
        ('ServerContext', 'A.Other', 'AssociatedMachine', 'A.Machine'),
        ('TCPIPConnection', 'A.Connection', 'Domain', 'A.Domain'),
        ('IdentityGroup', 'A.Group', 'MemberIdentities', 'A.Person'),
    ]
    write_csv(root / 'metadata-associations.csv', ASSOCIATIONS,
              [PREFIX + list(row) for row in relationships])
    write_csv(root / 'metadata-status.csv', META_STATUS,
              [[PREFIX[0], PREFIX[1], 'summary', '', '', 'allowlisted_visible_inventory',
                '0', 'completed_allowlisted_queries_review_rows', 'visible inventory'],
               [PREFIX[0], PREFIX[1], 'sas_execution', '', '', 'metadata_data_step',
                '0', 'data_step_ok_review_query_status', '']])
    return sorted(root.iterdir())


def test_runtime_procedure_evidence_imports_with_true_session_host_and_sources(tmp_path):
    files = runtime_files(tmp_path)
    result, facts = parse('runtime', files)
    assert result.returncode == 0, result.stderr
    product = next(f for f in facts if isinstance(f['value'], dict)
                   and f['value'].get('kind') == 'product_status')
    license_fact = next(f for f in facts if f['key'] == 'sas.license')
    assert product['value']['product'] == 'Base SAS Software'
    assert product['value']['custom_version'] == '9.4_M8'
    assert product['value']['field_lines']['custom_version'] == 2
    assert product['source']['file'] == str(tmp_path / 'product-status.log')
    assert product['host'] == license_fact['host'] == 'query.fixture.example'
    assert license_fact['value']['site_number'] == '123456'
    assert license_fact['value']['expiry_date'] == '27FEB2027'
    assert 'NOT_HARDWARE_87' not in result.stdout
    assert not any(f['key'].startswith('system.') for f in facts)
    check, check_facts = parse('runtime_check', files)
    assert check.returncode == 0 and not check_facts


@pytest.mark.parametrize('failure', ['empty_product', 'empty_license', 'no_status',
                                   'failed_probe', 'error_log', 'version_conflict', 'host_conflict'])
def test_runtime_check_requires_actual_outputs_and_probes(tmp_path, failure):
    files = runtime_files(tmp_path)
    if failure == 'empty_product': (tmp_path / 'product-status.log').write_text(' \n')
    elif failure == 'empty_license': (tmp_path / 'setinit.log').write_text('')
    elif failure == 'no_status': files.remove(tmp_path / 'runtime-status.csv')
    elif failure == 'failed_probe':
        p = tmp_path / 'runtime-status.csv'
        p.write_text(p.read_text().replace(',0,ok,', ',8,error,', 1))
    elif failure == 'error_log':
        with (tmp_path / 'product-status.log').open('a') as stream: stream.write('ERROR: Synthetic failure\n')
    elif failure == 'version_conflict':
        with (tmp_path / 'product-status.log').open('a') as stream: stream.write('Custom version information: 9.4_M7\n')
    else:
        p = tmp_path / 'runtime-context.csv'
        p.write_text(p.read_text().replace('query.fixture.example', 'other.fixture.example', 1))
    result, facts = parse('runtime_check', files)
    assert result.returncode == 2
    assert not facts and not result.stderr


def test_metadata_csv_handles_quotes_newlines_and_extended_public_identities(tmp_path):
    result, facts = parse('metadata', metadata_files(tmp_path))
    assert result.returncode == 0, result.stderr
    person = next(f for f in facts if f['value'].get('query_type') == 'Person'
                  and f['value'].get('attribute') == 'Name')
    assert person['value']['value'] == 'Analyst "Fixture"\nTeam'
    assert person['source']['line'] == 9
    assert person['host'] == 'query.fixture.example'
    domain = next(f for f in facts if f['value'].get('query_type') == 'AuthenticationDomain'
                  and f['value'].get('attribute') == 'Name')
    assert domain['source']['line'] == 12  # The preceding multiline record occupies two physical lines.
    assert domain['value']['value'] == 'FixtureAuth'
    assert any(f['value'].get('association') == 'MemberIdentities' for f in facts)
    check, _ = parse('metadata_check', sorted(tmp_path.iterdir()))
    assert check.returncode == 0


def test_endpoints_keep_object_context_and_relationship_provenance(tmp_path):
    result, facts = parse('endpoints', metadata_files(tmp_path))
    assert result.returncode == 0, result.stderr
    endpoint, = [f for f in facts if f['key'] == 'sas.endpoints']
    value = endpoint['value']
    assert value['url'] == 'https://web.fixture.example:8443/risk'
    assert value['host'] == 'web.fixture.example'
    assert endpoint['host'] is None
    assert value['operationally_tested'] is False
    assert value['query_completed'] is True
    assert [item['name'] for item in value['contexts']] == ['SASApp']
    path = value['contexts'][0]['relationship_path']
    assert len(path) == 3
    assert all(item['source']['file'].endswith('metadata-associations.csv') for item in path)
    assert any(item['association'] == 'Domain' for item in value['relations'])
    assert value['field_sources']['Port']['file'].endswith('metadata-attributes.csv')


@pytest.mark.parametrize('failure', ['authentication', 'missing_step', 'empty_objects', 'missing_context'])
def test_metadata_query_failure_never_becomes_completed(tmp_path, failure):
    files = metadata_files(tmp_path)
    if failure == 'authentication':
        p = tmp_path / 'metadata-status.csv'
        p.write_text(p.read_text().replace('0,completed_allowlisted_queries_review_rows', '-1,partial_connection_error'))
    elif failure == 'missing_step':
        p = tmp_path / 'metadata-status.csv'
        p.write_text('\n'.join(p.read_text().splitlines()[:2]) + '\n')
    elif failure == 'empty_objects': (tmp_path / 'metadata-objects.csv').write_text('')
    else: files.remove(tmp_path / 'metadata-context.csv')
    result, facts = parse('metadata_check', files)
    assert result.returncode == 2 and not facts


def test_endpoint_attribute_conflict_does_not_choose_an_arbitrary_port(tmp_path):
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerow(PREFIX + ['TCPIPConnection', 'A.Connection', 'Port', '9443', '0', 'ok'])
    result, facts = parse('endpoints', files)
    assert result.returncode == 0
    endpoint, = facts
    assert endpoint['status'] == 'conflict'
    assert endpoint['value']['port'] is None
    assert endpoint['value']['url'] is None
    assert endpoint['value']['conflicting_attributes'] == ['Port']


@pytest.mark.parametrize('implementation', ['mawk', 'gawk', 'busybox'])
def test_results_parser_runs_on_available_posix_awk_implementations(tmp_path, implementation):
    executable = shutil.which(implementation)
    if not executable:
        pytest.skip(implementation + ' is not installed in the test environment')
    if implementation == 'busybox':
        wrapper = tmp_path / 'busybox-awk'
        wrapper.write_text('#!/bin/sh\nexec ' + executable + ' awk "$@"\n')
        wrapper.chmod(0o700)
        executable = str(wrapper)
    files = metadata_files(tmp_path / 'results')
    check, facts = parse('metadata_check', files, awk=executable)
    assert check.returncode == 0, check.stderr
    assert not facts
    result, facts = parse('endpoints', files, awk=executable)
    assert result.returncode == 0, result.stderr
    assert facts[0]['value']['url'] == 'https://web.fixture.example:8443/risk'
    assert facts[0]['value']['query_session_host'] == 'query.fixture.example'


def test_metadata_queries_from_different_directories_are_not_joined(tmp_path):
    first = metadata_files(tmp_path / 'first')
    second = metadata_files(tmp_path / 'second', port='9443')
    result, facts = parse('endpoints', first + second)
    assert result.returncode == 2
    endpoints = [f for f in facts if f['key'] == 'sas.endpoints']
    assert len(endpoints) == 1
    assert endpoints[0]['value']['port'] == '8443'
    assert any(f['key'] == 'collection.parser' and f['value']['reason'] == 'mixed_query_directories'
               for f in facts)


@pytest.mark.parametrize('secret', ['SECRET_CSV_87_"quotes"', "SECRET_CSV_87_'apostrophe'", 'SECRET_CSV_87_%&'])
def test_secret_file_sanitizes_decoded_csv_cells_and_sas_quoted_variants(tmp_path, secret):
    files = metadata_files(tmp_path / 'results')
    secret_file = tmp_path / 'private-password'
    secret_file.write_text(secret + '\n')
    with (tmp_path / 'results/metadata-attributes.csv').open('a', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        for value in [secret, secret.replace("'", "''")]:
            writer.writerow(PREFIX + ['Person', 'A.OtherPerson', 'Name', 'prefix_' + value + '_suffix', '0', 'ok'])
        writer.writerow(PREFIX + ['TCPIPConnection', 'A.Connection', 'Password', 'UNRECOGNIZED_SECRET_87', '0', 'ok'])
    result, facts = parse('metadata', files, secret_file=secret_file)
    assert result.returncode == 2
    assert 'SECRET_CSV_87' not in result.stdout + result.stderr
    assert 'UNRECOGNIZED_SECRET_87' not in result.stdout + result.stderr
    redacted = [f for f in facts if f.get('value', {}).get('uri') == 'A.OtherPerson']
    assert redacted and all(f['value']['value'] is None and f['status'] == 'not_found' for f in redacted)


def test_arbitrary_properties_and_login_objects_are_not_exported(tmp_path):
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(PREFIX + ['Property', 'A.Property', 'Name', 'UnrecognizedSetting', '0', 'ok'])
        writer.writerow(PREFIX + ['Property', 'A.Property', 'DefaultValue', 'PRIVATE_UNRECOGNIZED_87', '0', 'ok'])
        writer.writerow(PREFIX + ['Login', 'A.Login', 'UserID', 'PRIVATE_LOGIN_87', '0', 'ok'])
    result, facts = parse('metadata', files)
    assert result.returncode == 2
    assert 'PRIVATE_UNRECOGNIZED_87' not in result.stdout
    assert 'PRIVATE_LOGIN_87' not in result.stdout
    assert any(f['key'] == 'collection.parser' for f in facts)


def test_salvage_retains_good_facts_and_explicit_redaction_without_claiming_query_success(tmp_path):
    files = metadata_files(tmp_path / 'results')
    secret = tmp_path / 'private-password'
    secret.write_text('SYNTHETIC_SALVAGE_PASSWORD_87\n')
    with (tmp_path / 'results/metadata-attributes.csv').open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerow(PREFIX + ['Person', 'A.Redacted', 'Name',
                                            'SYNTHETIC_SALVAGE_PASSWORD_87', '0', 'ok'])
    result, facts = parse('metadata', files, secret_file=secret, salvage=True)
    assert result.returncode == 0
    assert any(f['value'].get('value') == 'FixtureAuth' for f in facts)
    assert any(f['key'] == 'collection.parser' and f['status'] == 'error' for f in facts)
    assert any(f['value'].get('uri') == 'A.Redacted' and f['value']['value'] is None for f in facts)
    assert 'SYNTHETIC_SALVAGE_PASSWORD_87' not in result.stdout
    check, _ = parse('metadata_check', files, secret_file=secret, salvage=True)
    assert check.returncode == 2
    failed, failed_facts = parse('metadata', files, secret_file=tmp_path / 'missing-secret', salvage=True)
    assert failed.returncode == 2 and not failed_facts


@pytest.mark.parametrize('bad', ['"unterminated\n', 'bad"quote,another\n', 'x' * 70000])
def test_malformed_or_oversized_csv_is_reported_without_raw_data(tmp_path, bad):
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a') as stream: stream.write(bad)
    result, facts = parse('metadata', files)
    assert result.returncode == 2
    assert any(f['key'] == 'collection.parser' for f in facts)
    assert bad.strip() not in result.stdout


def test_missing_private_secret_file_fails_closed(tmp_path):
    result, facts = parse('metadata', metadata_files(tmp_path), secret_file=tmp_path / 'absent')
    assert result.returncode == 2 and not facts


def test_valid_utf8_is_preserved_and_invalid_byte_values_are_omitted(tmp_path):
    files = metadata_files(tmp_path)
    with (tmp_path / 'metadata-attributes.csv').open('a', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerow(PREFIX + ['Person', 'A.Accent', 'Name', 'João — Área Técnica', '0', 'ok'])
    with (tmp_path / 'metadata-attributes.csv').open('ab') as stream:
        stream.write(b'2026-11-02T03:04:05,query.fixture.example,Fixture,Person,A.Invalid,Name,invalid_\xff_byte,0,ok\n')
    result, facts = parse('metadata', files)
    assert result.returncode == 2
    accent = next(f for f in facts if f['value'].get('uri') == 'A.Accent')
    invalid = next(f for f in facts if f['value'].get('uri') == 'A.Invalid')
    assert accent['value']['value'] == 'João — Área Técnica'
    assert invalid['value']['value'] is None
    assert invalid['status'] == 'not_found'


def test_shared_json_primitives_escape_values_and_reject_unknown_hashes(tmp_path):
    code = tmp_path / 'fixture.awk'
    code.write_text('BEGIN { emit("fixture", jquote("slash\\\\ quote\\\" newline\\n"), "confirmed", "synthetic", "fixture.field", 1) }\n')
    result = subprocess.run(['awk', '-f', str(HELPER), '-f', str(code)],
                            capture_output=True, text=True, check=True,
                            env=dict(os.environ, LC_ALL='C', S94_HOST='fixture',
                                     S94_SOURCE='/fixture/source', S94_SOURCE_SHA='unknown'))
    fact = json.loads(result.stdout)
    assert fact['value'] == 'slash\\ quote" newline\n'
    assert 'sha256' not in fact['source']


def test_extended_metadata_uses_read_only_allowlists_and_preserves_default_scope():
    text = (COLLECTORS / 'Collect-SAS94-Metadata.sas').read_text()
    assert 'type_count=18+2*extended_metadata;' in text
    assert "extended_metadata=(strip(extended_flag)='1');" in text
    assert "'Person' 'AuthenticationDomain'" in text
    assert "if extended_metadata then association_list='MemberIdentities IdentityGroups';" in text
    assert "if extended_metadata then association_list=catx(' ',association_list,'Domain');" in text
    assert not re.search(r"metadata_(?:set|new|del|delete)\w*\s*\(", text, re.I)
    assert not re.search(r"['\"](?:Login|Logins|Password|UserID)['\"]", text)
