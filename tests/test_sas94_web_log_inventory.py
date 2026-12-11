"""Portable local fixtures, not a customer's live SAS/logging configuration."""
import gzip
import hashlib
import json
import os
import shutil
import time
import pytest

from tests.test_sas94_shell_files import parse, values
from tests.test_sas94_shell_entry import run, package, tools_path
from tests.test_sas94_discovery import write


LOG4J1 = '''<!DOCTYPE log4j:configuration SYSTEM "log4j.dtd">
<log4j:configuration xmlns:log4j="http://jakarta.apache.org/log4j/">
 <appender name="FILE" class="org.apache.log4j.RollingFileAppender">
  <param name="File" value="${config.lev.web.appserver.logs.dir}/Portal.log"/>
  <rollingPolicy class="example"><param name="FileNamePattern" value="/logs/Portal.%d.log.gz"/></rollingPolicy>
  <param name="password" value="PRIVATE_SENTINEL"/>
 </appender>
</log4j:configuration>'''

LOG4J2 = '''<Configuration><Appenders>
 <RollingFile name="FILE" fileName="/logs/Studio.log" filePattern="/logs/Studio.%d.log.gz"/>
 <RollingFile name="OTHER"><fileName>/logs/Other.log</fileName><filePattern>/logs/Other.%i.gz</filePattern></RollingFile>
</Appenders></Configuration>'''


def test_local_logconfig_url_keeps_source_without_fetching_remote_resources():
    rows,_=parse('JAVA_OPTS="-Dcom.sas.log.config.url=file:////customer/Lev9/Web/Common/LogConfig"\n','shell_env')
    assert {'key':'com.sas.log.config.url','value':'file:////customer/Lev9/Web/Common/LogConfig'} in values(rows,'sas.configuration')
    for value in ['https://remote.example/config','file://remote.example/config','file:///safe/../private','file:///$UNRESOLVED/config']:
        rows,_=parse(f'JAVA_OPTS="-Dcom.sas.log.config.url={value}"\n','shell_env')
        assert not values(rows,'sas.configuration')


@pytest.mark.parametrize('engine', ['awk','posix','busybox'])
@pytest.mark.parametrize('source,expected',[(LOG4J1,2),(LOG4J2,4)])
def test_logging_formats_preserve_names_patterns_and_coordinates(engine,source,expected):
    if engine=='posix':
        if not shutil.which('gawk'):pytest.skip('Optional gawk not installed')
        command=['gawk','--posix']
    elif engine=='busybox':
        if not shutil.which('busybox'):pytest.skip('Optional BusyBox not installed')
        command=['busybox','awk']
    else:command=['awk']
    rows,text=parse(source,'xml',executable=command,source='/config/Web/Common/LogConfig/Portal-log4j.xml')
    locations=values(rows,'sas.log_locations')
    assert len(locations)==expected
    assert {r['record_type'] for r in locations}=={'configured_file','rotation_pattern'}
    assert all(not r['variables_expanded'] and not r['existence_verified'] for r in locations)
    assert rows[-1]['value']['status']=='completed'
    assert 'PRIVATE_SENTINEL' not in text
    if expected==2:assert locations[0]['path']=='${config.lev.web.appserver.logs.dir}/Portal.log'


@pytest.mark.parametrize('declaration',[
    '<!DOCTYPE log4j:configuration SYSTEM "file:///etc/passwd">',
    '<!DOCTYPE log4j:configuration SYSTEM "https://example.invalid/log4j.dtd">',
    '<!DOCTYPE log4j:configuration [<!ENTITY x SYSTEM "file:///etc/passwd">]>',
    '<!DOCTYPE log4j:configuration SYSTEM "log4j.dtd\'>',
])
def test_external_entities_and_nonstandard_doctypes_are_not_loaded(declaration):
    text=declaration+LOG4J1.split('\n',1)[1]
    rows,_=parse(text,'xml')
    assert not values(rows,'sas.log_locations')
    assert rows[-1]['value']['status']=='not_available'


def test_actual_shell_inventories_rotated_large_old_logs_and_extracts_logging_xml(tmp_path):
    config=tmp_path/'config/Lev9'
    instance=config/'Web/WebAppServer/CustomPortal'
    logs=config/'Web/Logs/CustomPortal'
    write(instance,'bin/setenv.sh',f'CATALINA_BASE={instance}\nJAVA_OPTS="-Dconfig.lev.web.appserver.logs.dir={logs}"\n')
    paths={}
    for name,text in [('Portal.log','ERROR PRIVATE_SENTINEL\n'),('old.log','FATAL PRIVATE_SENTINEL\n'),
                      ('large.log','PRIVATE_SENTINEL'*30),('Portal.log.1','PRIVATE_SENTINEL\n')]:
        paths[name]=write(logs,name,text)
    old=time.time()-30*86400;os.utime(paths['old.log'],(old,old))
    compressed=logs/'Portal.log.2.gz';compressed.write_bytes(gzip.compress(b'PRIVATE_SENTINEL'))
    paths[compressed.name]=compressed
    xml1=write(config,'Web/Common/LogConfig/Portal-log4j.xml',LOG4J1)
    xml2=write(config,'Web/Common/LogConfig/Studio-log4j2.xml',LOG4J2)
    originals={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*paths.values(),xml1,xml2]}
    result,output=run(tmp_path,'--config-root',config,'--roles','auto','--skip-sas',
                      '--max-log-bytes','128','--scan-seconds','15',tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=60)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(output)
    assert archives and bundle['package_verification']['verified']
    inventory={r['path']:r for r in map(json.loads,(directory/'evidence/files.jsonl').read_text().splitlines())}
    for name,path in paths.items():
        assert str(path) in inventory
        assert inventory[str(path)]['bytes']==path.stat().st_size
    # Every operational log is metadata-only, regardless of age/size/rotation.
    # Legacy age/byte limits applied to reading contents; that is no longer part
    # of the installation-documentation contract.
    for path in paths.values():
        assert inventory[str(path)]['reason']=='metadata_only_not_read_or_executed'
        assert inventory[str(path)]['status']=='completed'
        assert inventory[str(path)]['content_read'] is False
        assert inventory[str(path)]['sha256'] is None
        assert inventory[str(path)]['collected_content'] is None
        assert inventory[str(path)]['original_content'] is None
    observations=[f for f in bundle['facts'] if f['key']=='sas.log_locations']
    assert any(isinstance(f['value'],dict) and f['value'].get('path')=='/logs/Studio.log' for f in observations)
    assert any(f['value']==str(paths['Portal.log']) for f in observations)
    for p in directory.rglob('*'):
        if p.is_file():assert b'PRIVATE_SENTINEL' not in p.read_bytes()
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==originals[str(p)] for p in [*paths.values(),xml1,xml2])
