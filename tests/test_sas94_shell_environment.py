"""Static environment/configuration parsing against synthetic inputs.

Only AWK processes these files. These tests neither require nor demonstrate
execution of a customer's SAS or JVM installation.
"""
import shutil

import pytest

from tests.test_sas94_shell_files import parse, values


def settings(rows):
    return {row['key']: row['value'] for row in values(rows, 'sas.configuration')}


def jvm_options(rows):
    return {row['option']: row['value'] for row in values(rows, 'sas.jvm.options')}


@pytest.mark.parametrize('engine', ['awk', 'posix', 'busybox'])
def test_static_environment_literals_quotes_exports_and_continuations(engine):
    if engine == 'posix':
        if not shutil.which('gawk'):
            pytest.skip('gawk POSIX verifier unavailable')
        command = ['gawk', '--posix']
    elif engine == 'busybox':
        if not shutil.which('busybox'):
            pytest.skip('BusyBox AWK verifier unavailable')
        command = ['busybox', 'awk']
    else:
        command = ['awk']
    source = '/fixture/SASFoundation/9.4/bin/sasenv_local'
    rows, _ = parse('''#!/bin/sh
export SASROOT="/srv/SAS Foundation"
SASHOME='/srv/sas'; export SASHOME
LD_LIBRARY_PATH=/srv/db2/lib:/usr/lib64
JAVA_HOME=/srv/java\\
/jdk
PATH=/usr/bin:/bin # operational comment
export PATH
LANG=en_GB.UTF-8
''', 'shell_env', source=source, executable=command)
    assert settings(rows) == {
        'SASROOT': '/srv/SAS Foundation', 'SASHOME': '/srv/sas',
        'LD_LIBRARY_PATH': '/srv/db2/lib:/usr/lib64', 'JAVA_HOME': '/srv/java/jdk',
        'PATH': '/usr/bin:/bin', 'LANG': 'en_GB.UTF-8',
    }
    for row in rows[:-1]:
        assert row['source']['file'] == source
        assert row['source']['sha256'] == 'a' * 64
        assert row['value']['effective_state_verified'] is False
        assert row['value']['scope'] == 'literal_source_not_executed'
    java = next(row for row in rows if row['key'] == 'sas.configuration' and row['value']['key'] == 'JAVA_HOME')
    assert java['source']['line'] == 5
    assert rows[-1]['value']['status'] == 'completed'


def test_jvm_exports_only_individually_allowed_technical_options():
    rows, text = parse('''JAVA_HOME=/srv/jdk
JAVA_OPTS="-Xms1024m -Xmx4G -Xss512k -XX:MaxMetaspaceSize=256m -XX:ParallelGCThreads=4 -XX:+UseG1GC -XX:-UseNUMA -Djava.io.tmpdir=/srv/tmp -Dfile.encoding=UTF-8 -Djava.awt.headless=true -Djavax.net.ssl.trustStore=/srv/certs/trust.jks -Djavax.net.ssl.trustStorePassword=PRIVATE_STORE_92 -Dunknown=PRIVATE_UNKNOWN_92"
''', 'shell_env', source='/fixture/WebAppServer/SASServer1_1/bin/setenv.sh')
    assert jvm_options(rows) == {
        '-Xms': '1024m', '-Xmx': '4G', '-Xss': '512k',
        '-XX:MaxMetaspaceSize': '256m', '-XX:ParallelGCThreads': '4',
        '-XX:UseG1GC': 'true', '-XX:UseNUMA': 'false',
        '-Djava.io.tmpdir': '/srv/tmp', '-Dfile.encoding': 'UTF-8',
        '-Djava.awt.headless': 'true', '-Djavax.net.ssl.trustStore': '/srv/certs/trust.jks',
    }
    assert 'PRIVATE_' not in text
    assert 'trustStorePassword' not in text
    assert rows[-1]['value']['status'] == 'partial'
    assert rows[-1]['value']['omitted'] == 2


@pytest.mark.parametrize('self_reference', ['$JAVA_OPTS', '${JAVA_OPTS}'])
def test_jvm_append_keeps_literal_flags_but_does_not_expand_self_reference(self_reference):
    rows, text = parse('JAVA_OPTS="{} -Xmx4g -XX:MaxPermSize=256m"\n'.format(self_reference), 'shell_env')
    assert jvm_options(rows) == {'-Xmx': '4g', '-XX:MaxPermSize': '256m'}
    unresolved = values(rows, 'sas.configuration.unresolved')
    assert unresolved == [{'key': 'JAVA_OPTS', 'reason': 'variable_reference_not_expanded',
                           'expression_exported': False}]
    assert self_reference not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_dynamic_shell_and_secrets_are_never_executed_or_echoed(tmp_path):
    marker = tmp_path / 'must-not-exist'
    source = '''SASROOT="$(touch __MARKER__; echo PRIVATE_COMMAND_92)"
SASHOME=BACKTICKecho PRIVATE_BACKTICK_92BACKTICK
SAS_CONFIG="${PRIVATE_PATH_92}/Lev2"
DB_PASSWORD=PRIVATE_PASSWORD_92
JAVA_OPTS="$UNRECOGNIZED_PRIVATE_92 -Xmx8g"
touch __MARKER__
JAVA_HOME=/srv/jdk
'''.replace('__MARKER__', str(marker)).replace('BACKTICK', chr(96))
    rows, text = parse(source, 'shell_env')
    assert settings(rows) == {'JAVA_HOME': '/srv/jdk'}
    assert jvm_options(rows) == {'-Xmx': '8g'}
    assert not marker.exists()
    assert 'PRIVATE_' not in text
    assert str(marker) not in text
    assert rows[-1]['value']['status'] == 'partial'
    assert all(row['expression_exported'] is False for row in values(rows, 'sas.configuration.unresolved'))


def test_known_secret_inside_allowlisted_path_or_jvm_value_is_omitted(tmp_path):
    credential = tmp_path / 'credential'
    credential.write_text('PRIVATE_KNOWN_92\n')
    rows, text = parse('SASROOT=/srv/PRIVATE_KNOWN_92\nJAVA_OPTS="-Duser.timezone=PRIVATE_KNOWN_92 -Xmx4g"\n',
                       'shell_env', secret_file=credential)
    assert not settings(rows)
    assert jvm_options(rows) == {'-Xmx': '4g'}
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('statement', [
    'JAVA_HOME=/srv/jdk some-command PRIVATE_TAIL_92',
    'JAVA_HOME=/srv/jdk; some-command PRIVATE_TAIL_92',
    'JAVA_HOME=/srv/jdk && some-command PRIVATE_TAIL_92',
    'JAVA_HOME=/srv/*',
    'JAVA_HOME=/srv/jdk; export ANOTHER_NAME',
])
def test_nonassignment_shell_statements_are_not_promoted_to_complete_values(statement):
    rows, text = parse(statement + '\n', 'shell_env')
    assert not settings(rows)
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_comment_backslash_does_not_join_the_next_assignment():
    rows, _ = parse('JAVA_HOME=/srv/java # trailing comment \\\nSASROOT=/srv/sas\n', 'shell_env')
    assert settings(rows) == {'JAVA_HOME': '/srv/java', 'SASROOT': '/srv/sas'}


@pytest.mark.parametrize('body', [
    "UNKNOWN='\\nSASROOT=/PRIVATE_BODY_92\\n'\\nJAVA_HOME=/srv/java\\n",
    'echo "\\nSASROOT=/PRIVATE_BODY_92\\n"\\nJAVA_HOME=/srv/java\\n',
])
def test_assignments_inside_multiline_quoted_text_are_not_interpreted(body):
    rows, text = parse(body.replace('\\n', '\n'), 'shell_env')
    assert settings(rows) == {'JAVA_HOME': '/srv/java'}
    assert 'PRIVATE_BODY_92' not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_here_document_cannot_supply_fake_environment_facts():
    rows, text = parse('cat <<EOF\nSASROOT=/PRIVATE_BODY_92\nEOF\n', 'shell_env')
    assert not settings(rows)
    assert 'PRIVATE_BODY_92' not in text
    assert values(rows, 'sas.configuration.unresolved')[0]['reason'] == 'here_document_syntax_not_interpreted'
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('source', [
    'SASROOT="/unfinished\n', 'SASROOT=/unfinished\\\n',
    'UNKNOWN="' + 'part\\\n' * 80 + 'SASROOT=/PRIVATE_BODY_92\n"\n',
])
def test_incomplete_or_excessive_statement_stays_partial(source):
    rows, text = parse(source, 'shell_env')
    assert not settings(rows)
    assert 'PRIVATE_BODY_92' not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_install_properties_uses_existing_technical_vocabulary_and_exposes_gaps():
    rows, text = parse('''SAS_HOME=/srv/sas
CONFIGURATION_DIRECTORY=/srv/config
CONFIGURATION_LEVEL=Lev2
metadata.host.name=meta.fixture.invalid
metaport=8561
opaque=PRIVATE_UNKNOWN_92
password=PRIVATE_PASSWORD_92
component.path=${PRIVATE_DYNAMIC_92}
''', 'properties', source='/fixture/InstallMisc/install.properties')
    assert settings(rows) == {
        'SAS_HOME': '/srv/sas', 'CONFIGURATION_DIRECTORY': '/srv/config',
        'CONFIGURATION_LEVEL': 'Lev2', 'metadata.host.name': 'meta.fixture.invalid',
        'metaport': '8561',
    }
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'partial'
    assert rows[-1]['value']['omitted'] == 3


def test_unknown_install_properties_schema_is_not_declared_complete():
    rows, text = parse('opaque=PRIVATE_UNKNOWN_92\nunrecognized-line\n',
                       'properties', source='/fixture/install.properties')
    assert not settings(rows)
    assert 'PRIVATE_UNKNOWN_92' not in text
    assert rows[-1]['value']['status'] == 'partial'


@pytest.mark.parametrize('engine', ['awk', 'busybox'])
def test_java_wrapper_paths_memory_and_safe_jvm_options(engine):
    if engine == 'busybox' and not shutil.which('busybox'):
        pytest.skip('BusyBox AWK verifier unavailable')
    command = ['busybox', 'awk'] if engine == 'busybox' else ['awk']
    rows, text = parse('''wrapper.java.command=/srv/java/bin/java
wrapper.java.classpath.1=../lib/*.jar
wrapper.java.library.path.1=/srv/native
wrapper.java.mainclass=org.example.Service
wrapper.java.initmemory=512
wrapper.java.maxmemory=2048
wrapper.java.additional.1=-Xmx2g
wrapper.java.additional.2=-Djava.io.tmpdir=/srv/tmp
wrapper.java.additional.3=-Ddb.password=PRIVATE_JVM_92
wrapper.app.parameter.1=PRIVATE_ARGUMENT_92
set.DB_PASSWORD=PRIVATE_ENV_92
wrapper.logfile=/srv/logs/service.log
''', 'java_wrapper', source='/fixture/agent/wrapper.conf', executable=command)
    assert settings(rows) == {
        'wrapper.java.command': '/srv/java/bin/java', 'wrapper.java.classpath.1': '../lib/*.jar',
        'wrapper.java.library.path.1': '/srv/native', 'wrapper.java.mainclass': 'org.example.Service',
        'wrapper.java.initmemory': '512', 'wrapper.java.maxmemory': '2048',
        'wrapper.logfile': '/srv/logs/service.log',
    }
    assert jvm_options(rows) == {'-Xmx': '2g', '-Djava.io.tmpdir': '/srv/tmp'}
    assert all(row['unit'] == 'MB' for row in values(rows, 'sas.configuration')
               if row['key'] in {'wrapper.java.initmemory', 'wrapper.java.maxmemory'})
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'partial'


def test_java_wrapper_includes_and_variable_substitution_remain_unresolved():
    rows, text = parse('''#include ../PRIVATE_INCLUDE_92.conf
wrapper.java.command=%PRIVATE_JAVA_HOME_92%/bin/java
wrapper.java.maxmemory=not-a-number
wrapper.java.additional.1=-Xmx%PRIVATE_MEMORY_92%
wrapper.java.library.path.1=/srv/safe
''', 'java_wrapper')
    assert settings(rows) == {'wrapper.java.library.path.1': '/srv/safe'}
    assert not jvm_options(rows)
    assert 'PRIVATE_' not in text
    assert rows[-1]['value']['status'] == 'partial'



@pytest.mark.parametrize('expression',['${OPENSSL_PATH}/libssl.so.3','$ORACLE_HOME/lib:$LD_LIBRARY_PATH'])
def test_selected_path_expressions_are_literal_and_never_resolved(expression):
    rows,_=parse('LD_LIBRARY_PATH="'+expression+'"\n','shell_env')
    assert not settings(rows)
    assert values(rows,'sas.configuration.expressions')[0]['value']==expression


@pytest.mark.parametrize('expression',['${OPENSSL_PATH:-/secret}/lib','${OPENSSL_PATH','${PASSWORD}/lib','$(touch /tmp/should-not-run)','`id`'])
def test_unsafe_or_unsupported_expressions_are_not_exported(expression):
    rows,text=parse('LD_LIBRARY_PATH="'+expression+'"\n','shell_env')
    assert not settings(rows) and not values(rows,'sas.configuration.expressions')
    assert expression not in text
