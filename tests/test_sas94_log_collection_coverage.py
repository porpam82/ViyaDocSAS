"""No-Python collector fixtures and per-WAR report mappings; no live SAS."""
import csv
import fnmatch
import hashlib
import json
from pathlib import Path

from app.platforms.sas94.evidence import consolidate, _adapt_collection
from app.platforms.sas94.log_locations import LogData, render
from app.platforms.sas94.report import Resolver, NS
from app.documents.text_ranges import text_of
from tests.test_sas94_shell_files import CATALOG
from tests.test_sas94_shell_entry import run, package, tools_path
from tests.test_sas94_discovery import write
from tests.test_sas94_web_log_paths import model
from tests.test_sas94_log_path_inventory import inventory


LOGXML = '<logging:configuration xmlns:logging="http://www.sas.com/xml/logging/1.0"><appender name="File" class="RollingFileAppender"><param name="FileNamePattern" value="/site/logs/server_%d.log"/></appender></logging:configuration>'
PATHS = {
    'SASMeta/MetadataServer/omaconfig.xml': '<OMA><Property name="JournalDir" value="/site/Journal"/></OMA>',
    'SASMeta/MetadataServer/logconfig.xml': LOGXML,
    'SASMeta/MetadataServer/MetadataServer.sh': 'SAS_LOG_CONFIG=/site/logconfig.xml\n',
    'ObjectSpawner/logconfig.xml': LOGXML,
    'ObjectSpawner/ObjectSpawner.sh': 'SAS_LOG_CONFIG=/site/logconfig.xml\n',
    'SASApp/WorkspaceServer/logconfig.xml': LOGXML,
    'SASApp/PooledWorkspaceServer/logconfig.xml': LOGXML,
    'SASApp/StoredProcessServer/logconfig.xml': LOGXML,
    'SchedulingServer/logconfig.xml': LOGXML,
    'SchedulingServer/SchedulingServer.sh': 'SAS_LOG_CONFIG=/site/logconfig.xml\n',
    'Web/Applications/RemoteServices/RemoteServices.sh': 'JAVA_HOME=/site/java\n',
    'Web/Applications/RemoteServices/wrapper.conf': 'wrapper.logfile=/site/logs/RemoteServices_wrapper.log\nwrapper.password=PRIVATE_SENTINEL\n',
    'Web/Applications/RemoteServices/log4j.xml': '<configuration><appender name="A"><param name="File" value="/site/logs/RemoteServices.log"/></appender></configuration>',
    'WebInfrastructurePlatformDataServer/webinfdsvrc.sh': 'SASCONFIG=/site/config\n',
    'WebInfrastructurePlatformDataServer/webinfdsvrc_shared.sh': 'SASCONFIG=/site/config\n',
}


def test_requested_files_have_explicit_content_rules():
    with CATALOG.open() as f: rules=list(csv.DictReader(f, delimiter='\t'))
    for path in PATHS:
        assert any(r['root']=='config' and r['mode']!='inventory' and fnmatch.fnmatchcase(path,r['pattern']) for r in rules),path


def test_collector_collects_requested_sources_and_all_war_boundaries_without_python(tmp_path):
    config=tmp_path/'config/Lev8'
    files=[write(config,path,text+'\n') for path,text in PATHS.items()]
    journal=write(config,'SASMeta/MetadataServer/Journal/MetadataJournal.dat','PRIVATE_JOURNAL_DATA')
    for instance in ['SASServer14_2','CustomPortal']:
        root=config/'Web/WebAppServer'/instance
        write(root,'bin/setenv.sh',f'CATALINA_BASE={root}\nJAVA_OPTS="-Dconfig.lev.web.appserver.logs.dir={config}/Web/Logs/{instance}"\n')
        for app in ['first.war','second.war']:
            write(root,'sas_webapps/'+app+'/WEB-INF/web.xml','<web-app/>\n')
        write(config,'Web/Logs/'+instance+'/existing.log.1','PRIVATE_SENTINEL')
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files+[journal]}
    result,out=run(tmp_path,'--config-root',config,'--roles','auto','--skip-sas',
                   '--scan-seconds','30',tools=tools_path(tmp_path,optional=('sha256sum',)),timeout=90)
    assert result.returncode==0,result.stderr
    directory,archives,bundle=package(out)
    assert archives and bundle['package_verification']['verified']
    rows={r['path']:r for r in map(json.loads,(directory/'evidence/files.jsonl').read_text().splitlines())}
    for p in files:
        assert str(p) in rows and rows[str(p)]['collected_content'],(p,rows.get(str(p)))
    assert rows[str(journal)]['reason']=='metadata_only_not_read_or_executed'
    apps=bundle['inventories']['web_application_inventory']
    assert len(apps)==4
    assert {a['instance'] for a in apps}=={'SASServer14_2','CustomPortal'}
    assert all(not a['running_verified'] for a in apps)
    host=bundle['hosts'][0]['hostname']
    mapped=LogData(Resolver(bundle,{})).web_application_rows(host)
    assert len(mapped)==4 and all(r['path'].get('value') for r in mapped)
    for p in directory.rglob('*'):
        if p.is_file():assert b'PRIVATE_SENTINEL' not in p.read_bytes() and b'PRIVATE_JOURNAL_DATA' not in p.read_bytes()
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==sha for p,sha in before.items())


def test_war_mapping_uses_full_instance_name_and_does_not_mix_hosts(tmp_path):
    sources=[]
    for h in ['node-a','node-b']:
        for instance in ['SASServer1_1','SASServer12_1','CustomPortal']:
            root='/site/'+h+'/Web/WebAppServer/'+instance
            sources.append((h,f'CATALINA_BASE={root}\nJAVA_OPTS="-Dconfig.lev.web.appserver.logs.dir=/logs/{h}/{instance}"\n'))
    b=model(tmp_path,sources,True).r.bundle
    root='/site/node-a/Web/WebAppServer/SASServer12_1/sas_webapps'
    b=consolidate([b,inventory(f'{root}/custom.war/WEB-INF/web.xml\n{root}/sas.biws.war/WEB-INF/web.xml\n')])
    m=LogData(Resolver(b,{}))
    rows=m.web_application_rows('node-a')
    assert {r['application'] for r in rows} == {'custom.war','sas.biws.war'}
    assert all(r['path']['value']=='/logs/node-a/SASServer12_1' and
               not r['path']['individual_log_file_verified'] for r in rows)
    assert not m.web_application_rows('node-b')
    _, omitted = m.report_projection('node-a')
    assert [r['row']['application'] for r in omitted if r['reason']=='unmapped_deployment_artifact'] == ['custom.war']
    nodes, _, _ = render(m, 'node-a')
    assert all('custom.war' not in text_of(n) for n in nodes)
    application_rows = [tr for n in nodes for tr in n.findall('w:tr', NS)
                        if text_of(tr.findall('w:tc', NS)[0]) == 'SAS BI Web Services for Java']
    assert len(application_rows) == 1
    assert text_of(application_rows[0].findall('w:tc', NS)[1]) == '/logs/node-a/SASServer12_1'
    assert application_rows[0].find('w:trPr/w:cantSplit', NS) is not None


def test_war_without_recorded_log_directory_stays_incomplete():
    m=LogData(Resolver(inventory('/site/Web/WebAppServer/Custom/sas_webapps/example.war\n'),{}))
    row,=m.web_application_rows('node-a')
    assert row['path'].get('value') is None and row['path']['highlight']
