"""Application directory mapping through actual Metadata joins; synthetic data."""
from pathlib import Path
import pytest

from app.platforms.sas94.evidence import analyze_sources, consolidate, _adapt_collection
from app.platforms.sas94.log_locations import LogData, WEB_APPLICATION_LOG_PROPERTY
from app.platforms.sas94.report import Resolver
from tests.test_sas94_web_log_paths import model as source_model


def application(tmp_path, *, logical='SASServer1', enabled='true', installed=True, owner='node-a'):
    rows=[]
    for host in ['node-a','node-b']:
        for instance in ['SASServer1_1','SASServer1_2','SASServer12_1','PaymentsWeb']:
            root=f'/customer/{host}/Web/WebAppServer/{instance}'
            rows.append((host,f'CATALINA_BASE={root}\nJAVA_OPTS="-D{WEB_APPLICATION_LOG_PROPERTY}=/customer/{host}/Web/Logs/{instance}"\n'))
    bundle=source_model(tmp_path,rows,True).r.bundle
    xml=tmp_path/'DocB.xml'
    xml.write_text(f'''<GetMetadataObjects><Objects>
    <SoftwareComponent Id="GLOBAL" ClassIdentifier="globalroot"><Notes><TextStore StoredText="webappsrv.studiomid.server=serverX"/></Notes></SoftwareComponent>
    <SoftwareComponent Id="WEB" ClassIdentifier="webappsrv"><AssociatedMachine><Machine Id="M" DNSName="{owner}"/></AssociatedMachine>
      <Notes><TextStore StoredText="webappsrv.serverX.name={logical}&#10;webappsrv.serverX.is_enabled={enabled}"/></Notes></SoftwareComponent>
    <SoftwareComponent Id="STUDIO" ClassIdentifier="studiomid" Name="SAS Studio Mid-Tier">
      <DependsOnComponents><SoftwareComponent Id="WEB"/></DependsOnComponents></SoftwareComponent>
    </Objects></GetMetadataObjects>''')
    bundle=consolidate([bundle,analyze_sources(xml,client='Example',environment='TEST')])
    if installed:
        facts=[{'key':'sas.products','value':{'name':'SAS Studio Mid-Tier','product_id':'studiomid','version':'3.8'},
                'host':host,'status':'confirmed','evidence_class':'installation_registry',
                'source':{'file':f'/customer/{host}/registry.xml','sha256':'b'*64,'locator':'installed product','line':1}}
               for host in ['node-a','node-b']]
        registry=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','facts':facts},
                                   {'path':'registry-package.json','sha256':'b'*64})
        bundle=consolidate([bundle,registry])
    return LogData(Resolver(bundle,{}))


def mapped(model,host='node-a'):
    return [r for r in model.rows(host) if r.get('property','').startswith('application_assignment+')]


def test_product_uses_all_local_replicas_without_prefix_or_remote_matches(tmp_path):
    m=application(tmp_path);rows=mapped(m)
    assert {r['path']['value'] for r in rows}=={
        '/customer/node-a/Web/Logs/SASServer1_1','/customer/node-a/Web/Logs/SASServer1_2'}
    assert not mapped(m,'node-b')
    for row in rows:
        assert row['product']=='SAS Studio Mid-Tier' and not row['path']['highlight']
        assert row['path']['status']=='confirmed' and not row['path']['individual_log_file_verified']
        paths={Path(s['path']).name for s in row['path']['sources']}
        assert {'DocB.xml','registry.xml'} <= paths
        assert any(p.startswith('setenv') for p in paths)


def test_custom_instance_name_matches_exactly(tmp_path):
    row,=mapped(application(tmp_path,logical='PaymentsWeb'))
    assert row['path']['value']=='/customer/node-a/Web/Logs/PaymentsWeb'


@pytest.mark.parametrize('options', [dict(enabled='false'),dict(installed=False),dict(logical='AbsentServer')])
def test_unsupported_assignment_does_not_invent_a_product_log_path(tmp_path,options):
    assert not mapped(application(tmp_path,**options))


def test_recorded_host_controls_product_assignment(tmp_path):
    m=application(tmp_path,owner='node-b')
    assert not mapped(m,'node-a')
    assert len(mapped(m,'node-b'))==2
