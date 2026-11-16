"""Keep report-required static values without evaluating installation scripts."""

import shutil

import pytest

from tests.test_sas94_shell_files import parse, values


def jvm_options(rows):
    return {row['option']: row['value'] for row in values(rows, 'sas.jvm.options')}


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_mixed_jvm_expression_keeps_independent_heap_and_log_flags(engine):
    command = ['awk']
    if engine == 'posix':
        if not shutil.which('gawk'):
            pytest.skip('gawk POSIX verifier unavailable')
        command = ['gawk', '--posix']
    elif engine == 'busybox':
        if not shutil.which('busybox'):
            pytest.skip('BusyBox AWK verifier unavailable')
        command = ['busybox', 'awk']
    source = '/site/Lev9/Web/WebAppServer/SASServer4_2/bin/setenv.sh'
    rows, text = parse(
        '# assignment is inspected, never run\n'
        'JVM_OPTS="$JAVA_AGENTS -Xms1024m ${JVM_OPTS} -Xmx8g '
        '-Djava.io.tmpdir=${PRIVATE_DYNAMIC_51}/tmp '
        '-Dconfig.lev.web.appserver.logs.dir=/site/Lev9/Web/Logs/SASServer4_2 '
        '-Dcom.sas.log.config.url=file:/site/Lev9/Web/LogConfig/server.xml"\n',
        'shell_env', source=source, executable=command,
    )
    assert jvm_options(rows) == {
        '-Xms': '1024m', '-Xmx': '8g',
        '-Dconfig.lev.web.appserver.logs.dir': '/site/Lev9/Web/Logs/SASServer4_2',
        '-Dcom.sas.log.config.url': 'file:/site/Lev9/Web/LogConfig/server.xml',
    }
    assert len(values(rows, 'sas.configuration')) == 2
    assert 'PRIVATE_DYNAMIC_51' not in text
    assert all(row['source']['line'] == 2 for row in rows[:-1])
    assert all(row['source']['file'] == source for row in rows)
    assert all(row['effective_state_verified'] is False for row in values(rows, 'sas.jvm.options'))
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('opaque', [
    '${UNKNOWN:- -Xmx99g -Xms98g}',
    '${UNKNOWN:+${NESTED:- -Xmx99g -Xms98g}}',
    '-Dopaque=${UNKNOWN:- -Xmx99g -Xms98g}',
    r'-Dopaque=\"-Xmx99g -Xms98g\"',
    r'-Dopaque=\"text -Xmx99g -Xms98g\"',
    '${JVM_OPTS}-Xmx99g',
    '$JAVA_AGENTS-Xmx99g',
])
def test_flags_inside_opaque_expansions_or_property_values_are_not_invented(opaque):
    rows, text = parse('JAVA_OPTS="' + opaque + ' -Xmx4g"\n', 'shell_env')
    assert jvm_options(rows) == {'-Xmx': '4g'}
    assert '99g' not in text and '98g' not in text
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('value', [
    '${UNKNOWN:- -Xmx99g',
    r'${UNKNOWN:-\" } -Xmx99g \"} -Xmx4g',
    "${UNKNOWN:-'} -Xmx99g '} -Xmx4g",
    "'$(touch __MARKER__) -Xmx99g'",
    '$(touch __MARKER__) -Xmx99g',
    '`touch __MARKER__` -Xmx99g',
])
def test_unbounded_or_executable_expression_never_runs_or_supplies_values(tmp_path, value):
    marker = tmp_path / 'must-not-run'
    rows, text = parse('JAVA_OPTS="' + value.replace('__MARKER__', str(marker)) + '"\n', 'shell_env')
    assert not jvm_options(rows)
    assert not marker.exists()
    assert str(marker) not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_mixed_variables_do_not_expose_passwords_or_known_secrets(tmp_path):
    secret_file = tmp_path / 'known-secret'
    secret_file.write_text('PRIVATE_KNOWN_51\n')
    rows, text = parse(
        'JAVA_OPTS="$EXTRA -Djavax.net.ssl.trustStorePassword=PRIVATE_PASSWORD_51 '
        '-Duser.timezone=PRIVATE_KNOWN_51 -Xmx4g"\n',
        'shell_env', secret_file=secret_file,
    )
    assert jvm_options(rows) == {'-Xmx': '4g'}
    assert 'PRIVATE_' not in text and 'trustStorePassword' not in text


def test_spawner_usermods_keeps_tls_paths_as_unexpanded_source_expressions():
    source = '/site/Lev9/ObjectSpawner/ObjectSpawner_usermods.sh'
    rows, text = parse(
        'CERT_HOME="/site/certificates"\n'
        'CERT_LOC="${CERT_HOME}/server.pem"\n'
        'CERT_KEY="${CERT_HOME}/server.key"\n'
        'CALIST_LOC="${CERT_HOME}/ca-chain.pem"\n'
        'USERMODS="${JREOPTIONS} -sslpvtkeyloc ${CERT_KEY} '
        '-sslcertloc ${CERT_LOC} -sslcalistloc ${CALIST_LOC} -NETENCRYPTALGORITHM SSL"\n',
        'shell_env', source=source,
    )
    settings = {row['key']: row['value'] for row in values(rows, 'sas.configuration')}
    expressions = {row['key']: row['value'] for row in values(rows, 'sas.configuration.expressions')}
    assert settings == {'CERT_HOME': '/site/certificates', 'netencryptalgorithm': 'SSL'}
    assert expressions == {
        'CERT_LOC': '${CERT_HOME}/server.pem', 'CERT_KEY': '${CERT_HOME}/server.key',
        'CALIST_LOC': '${CERT_HOME}/ca-chain.pem', 'sslpvtkeyloc': '${CERT_KEY}',
        'sslcertloc': '${CERT_LOC}', 'sslcalistloc': '${CALIST_LOC}',
    }
    assert '/site/certificates/server.key' not in text
    assert all(row['effective_state_verified'] is False for row in values(rows, 'sas.configuration.expressions'))
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('source', ['/site/other.sh', '/site/ObjectSpawner/ObjectSpawner.sh'])
def test_spawner_specific_names_are_not_allowed_in_arbitrary_scripts(source):
    rows, text = parse('CERT_HOME=/PRIVATE_PATH_51\nUSERMODS="-netencryptalgorithm SSL"\n', 'shell_env', source=source)
    assert not values(rows, 'sas.configuration')
    assert 'PRIVATE_' not in text


def test_spawner_unknown_options_and_parameters_do_not_export_secrets():
    rows, text = parse(
        'CERT_KEY="${PRIVATE_PATH_51}/key"\n'
        'USERMODS="${USERMODS:- -netencryptalgorithm DES} '
        '-sslcertloc ${PRIVATE_CERT_51} -metapass PRIVATE_PASSWORD_51 '
        '-sslcalistloc /site/ca.pem -netencryptalgorithm SSL"\n',
        'shell_env', source='/site/ObjectSpawner_usermods.sh',
    )
    assert {r['key']: r['value'] for r in values(rows, 'sas.configuration')} == {
        'sslcalistloc': '/site/ca.pem', 'netencryptalgorithm': 'SSL',
    }
    assert not values(rows, 'sas.configuration.expressions')
    assert 'PRIVATE_' not in text and 'DES' not in text


def test_sasv9_local_standard_values_are_retained_and_blank_source_is_not_invented():
    rows, _ = parse('/* Installation comments */\n-WORK /site/work/Lev9\n-MEMSIZE 8G\n-SORTSIZE 4G\n',
                    'cfg', source='/site/SASHome/SASFoundation/9.4/sasv9_local.cfg')
    assert values(rows, 'sas.configuration') == [
        {'key': 'WORK', 'value': '/site/work/Lev9'},
        {'key': 'MEMSIZE', 'value': '8G'}, {'key': 'SORTSIZE', 'value': '4G'},
    ]
    empty, _ = parse('/* No local overrides */\n', 'cfg', source='/site/sasv9_local.cfg')
    assert not values(empty, 'sas.configuration')
    assert empty[-1]['value']['reason'] == 'no_supported_fields'
