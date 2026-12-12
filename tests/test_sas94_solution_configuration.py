"""LASR topology from actual property shapes; offline and portable fixtures."""
import csv
import json
import pytest
from app.platforms.sas94.evidence import analyze_sources, _adapt_collection
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.solution_configuration import lasr_modes


def server(oid,mode,cls='SASIOLA'):
    value='' if mode is None else '<Property Id="'+oid+'P" PropertyName="SMPMODE" DefaultValue="'+mode+'"/>'
    return '<ServerComponent Id="'+oid+'" Name="LASR '+oid+'" ClassIdentifier="'+cls+'"><Properties>'+value+'</Properties></ServerComponent>'


def model(tmp_path,content):
    p=tmp_path/'servers.xml';p.write_text('<GetMetadataObjects><Objects>'+content+'</Objects></GetMetadataObjects>')
    return RemainingData(Resolver(analyze_sources(p,client='Example',environment='TEST'),{}))


def test_non_distributed_servers_have_no_workers_but_do_not_identify_monitor(tmp_path):
    m=model(tmp_path,server('L1','1')+server('L2','1'))
    assert m.va()[2]['value']=='Not applicable (non-distributed LASR)'
    assert m.va()[2]['applicability']=='not_applicable'
    assert len(m.va()[2]['sources'])==2
    assert m.va()[0]['value'] is None


def test_monitor_is_inapplicable_for_smp_without_distributed_data_server(tmp_path):
    from tests.test_sas94_account_rules import component
    topology = server('L1','1') + component('VA','bihpgrdc',[('bihpgrdc.lasrserver.dataserver.type','None')])
    result = model(tmp_path,topology).va()[0]
    assert result['value'] == 'Not applicable (non-distributed LASR)'
    assert result['applicability'] == 'not_applicable' and not result.get('highlight')
    monitor = component('MON','bihpgrdc',[('bihpgrdc.hpmc.url','https://monitor.example:7980/')])
    assert model(tmp_path,topology+monitor).va()[0]['value'] == 'monitor.example'
    assert model(tmp_path,topology+server('L2','0')).va()[0]['value'] is None


@pytest.mark.parametrize('url,expected',[('https://monitor.example:7980/','monitor.example'),('not-an-endpoint',None)])
def test_monitor_requires_its_own_explicit_endpoint(tmp_path,url,expected):
    from tests.test_sas94_account_rules import component
    m=model(tmp_path,component('VA','bihpgrdc',[
        ('bihpgrdc.hpmc.url',url),('bihpgrdc.lasrserver.host','different-lasr.example')]))
    assert m.va()[0]['value']==expected
    assert m.va()[1]['value']=='different-lasr.example'


@pytest.mark.parametrize('mode',['0',None,'unexpected'])
def test_mixed_missing_or_invalid_modes_do_not_claim_no_workers(tmp_path,mode):
    m=model(tmp_path,server('L1','1')+server('L2',mode))
    assert m.va()[2]['value'] is None


def test_conflicting_or_unrelated_properties_do_not_establish_lasr_mode(tmp_path):
    m=model(tmp_path,server('L1','1')+server('L1','0')+server('OTHER','1','unrelated'))
    assert m.va()[2]['value'] is None
    assert len(lasr_modes(m))==1
    assert lasr_modes(m)[0]['mode']['status']=='conflict'


def test_portable_property_queries_require_explicit_sasiola_ownership(tmp_path):
    from tests.test_sas94_shell_sas import metadata_files,parse,PREFIX
    files=metadata_files(tmp_path)
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as f:
        w=csv.writer(f)
        for oid,cls in [('L','SASIOLA'),('Other','unrelated')]:
            w.writerow(PREFIX+['ServerComponent',oid,'ClassIdentifier',cls,'0','ok'])
        for oid,key,value in [('Mode','SMPMODE','1'),('Install','INSTALL','/customer/TKGrid'),('Path','PATH','/customer/sigfiles'),('Bad','SMPMODE','2')]:
            w.writerow(PREFIX+['Property',oid,'PropertyName',key,'0','ok'])
            w.writerow(PREFIX+['Property',oid,'DefaultValue',value,'0','ok'])
    with (tmp_path/'metadata-associations.csv').open('a',newline='') as f:
        w=csv.writer(f)
        for target in ('Mode','Install','Path'):w.writerow(PREFIX+['ServerComponent','L','Properties',target])
        w.writerow(PREFIX+['ServerComponent','Other','Properties','Mode'])
    result,facts=parse('metadata',files,salvage=True)
    bundle=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                            {'path':'collector.json','sha256':'c'*64})
    m=RemainingData(Resolver(bundle,{}))
    assert m.m.prop('L','SMPMODE')['value']=='1'
    assert m.m.prop('L','INSTALL')['value']=='/customer/TKGrid'
    assert m.m.prop('L','PATH')['value']=='/customer/sigfiles'
    assert m.m.prop('Other','SMPMODE')['value'] is None
    assert m.va()[2]['applicability']=='not_applicable'
    assert 'invalid_lasr_property_value' in result.stdout
