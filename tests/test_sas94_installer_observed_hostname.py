"""Installer ownership requires explicit machine observations, never a suffix."""
from copy import deepcopy

import pytest

from app.platforms.sas94.evidence import _adapt_collection
from app.platforms.sas94.installation_distribution import DistributionData
from app.platforms.sas94.report import Resolver, generate_report

HOST='node-a.example.test'
WHEN='2026-11-01T00:00:00Z'


def inputs(*,fqdn_hostname=False,configured_fqdn=None,alias_status=None):
    facts=[]
    for key,value,path,kind in [
        ('system.hostname',HOST if fqdn_hostname else 'node-a','/capture/hostname','live_system'),
        ('system.fqdn',HOST,'/capture/hostname-fqdn','live_system'),
        ('sas.version','9.4M9','/capture/version','sas_session'),
        ('configuration.os.localhost.host.name','node-a','/site/SASHome/install.properties','file_configuration'),
        ('configuration.sas.startup.location','/installation/depot','/site/SASHome/install.properties','file_configuration')]:
        facts.append({'key':key,'value':value,'host':HOST,'status':'confirmed','evidence_class':kind,
                      'source':{'file':path,'sha256':'a'*64,'locator':key,'line':1,'collected_utc':WHEN}})
    if configured_fqdn is not None:
        facts.append({'key':'configuration.os.localhost.fqdn.host.name','value':configured_fqdn,
            'host':HOST,'status':'confirmed','evidence_class':'file_configuration',
            'source':{'file':'/site/SASHome/install.properties','sha256':'a'*64,
                      'locator':'configuration.os.localhost.fqdn.host.name','line':2,'collected_utc':WHEN}})
    if alias_status is not None:
        facts.append({'key':'system.host_aliases','value':['other-service.example.test'],
            'host':HOST,'status':alias_status,'evidence_class':'operator_assertion',
            'source':{'file':'/operator/aliases.json','sha256':'e'*64,'locator':'system.host_aliases',
                      'line':1,'collected_utc':WHEN}})
    return _adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST',
        'hostname':HOST,'collected_utc':WHEN,'facts':facts},{'path':'synthetic.json','sha256':'b'*64})


def test_exact_observed_short_name_recovers_installer_location_with_identity_provenance(tmp_path):
    evidence=inputs();before=deepcopy(evidence)
    assert not Resolver(evidence,{}).same_host('node-a',HOST)
    values=DistributionData(Resolver(evidence,{})).host(HOST)['values']
    assert values['media_location']['value']=='/installation/depot'
    assert values['media_location']['recorded_hostname']=='node-a'
    assert values['media_host']['value']==HOST
    assert {source['path'] for source in values['media_location']['sources']}=={
        '/site/SASHome/install.properties','/capture/hostname','/capture/hostname-fqdn'}
    assert evidence==before
    result=generate_report(evidence,tmp_path/'observed-installer.docx')
    assert any(row.get('normalized_field')=='servers[].installation.media_host' and row['value']==HOST
               for row in result['coverage']['fields'])


@pytest.mark.parametrize('change',['unobserved_short','missing_fqdn','conflicting_short',
                                 'foreign_capture','reused_short','different_source',
                                 'recorded_alias_only','foreign_file_scope','unbound_installer',
                                 'unbound_identity'])
def test_unproven_machine_pair_does_not_bind_installer_location(change):
    evidence=inputs()
    short=next(row for row in evidence['facts'] if row['key']=='system.hostname')
    fqdn=next(row for row in evidence['facts'] if row['key']=='system.fqdn')
    identity=next(row for row in evidence['facts'] if row['key']=='configuration.os.localhost.host.name')
    location=next(row for row in evidence['facts'] if row['key']=='configuration.sas.startup.location')
    if change=='unobserved_short':short['value']='node-b'
    elif change=='missing_fqdn':evidence['facts'].remove(fqdn)
    elif change=='conflicting_short':short['status']='conflict'
    elif change=='foreign_capture':short['scope']['host']='node-b.example.test'
    elif change=='reused_short':
        other=deepcopy(short);other['scope']['host']='node-a.other.test';evidence['facts'].append(other)
        evidence['hosts'].append({'hostname':'node-a.other.test','fqdn':'node-a.other.test'})
    elif change=='different_source':
        identity['source']=dict(identity['source'],source_id='foreign',path='/other/install.properties')
    elif change=='recorded_alias_only':short['evidence_class']='file_configuration'
    elif change=='foreign_file_scope':location['scope']['host']='node-b.example.test'
    elif change=='unbound_installer':location['scope']['host']=None
    elif change=='unbound_identity':identity['scope']['host']=None
    record=DistributionData(Resolver(evidence,{})).recorded_media(HOST)
    assert record['value'] is None


def test_same_file_configured_pair_can_match_independently_captured_machine_fqdn(tmp_path):
    evidence=inputs(fqdn_hostname=True,configured_fqdn=HOST)
    values=DistributionData(Resolver(evidence,{})).host(HOST)['values']
    assert values['media_location']['value']=='/installation/depot'
    assert values['media_host']['value']==HOST
    assert values['media_location']['recorded_hostname']=='node-a'
    assert {source['locator'] for source in values['media_host']['sources']}=={
        'system.hostname','system.fqdn','configuration.os.localhost.host.name',
        'configuration.os.localhost.fqdn.host.name','configuration.sas.startup.location'}
    generate_report(evidence,tmp_path/'same-file-machine-pair.docx')


@pytest.mark.parametrize('change',['service_alias','conflicting_property','other_capture',
                                 'unbound_property','different_live_short'])
def test_configured_fqdn_is_not_accepted_as_machine_identity_by_itself(change):
    evidence=inputs(fqdn_hostname=True,configured_fqdn=HOST)
    configured=next(row for row in evidence['facts'] if row['key']=='configuration.os.localhost.fqdn.host.name')
    if change=='service_alias':configured['value']='service.example.test'
    elif change=='conflicting_property':configured['status']='conflict'
    elif change=='other_capture':
        configured['source']=dict(configured['source'],source_id='other-source',path='/elsewhere/install.properties')
    elif change=='unbound_property':configured['scope']['host']=None
    elif change=='different_live_short':
        next(row for row in evidence['facts'] if row['key']=='system.hostname')['value']='another-machine'
    assert DistributionData(Resolver(evidence,{})).recorded_media(HOST)['value'] is None


@pytest.mark.parametrize('alias_status',['confirmed','conflict'])
@pytest.mark.parametrize('configured_pair',[False,True])
def test_unused_alias_cannot_demote_or_contaminate_observed_installer_identity(alias_status,configured_pair):
    evidence=inputs(fqdn_hostname=configured_pair,configured_fqdn=HOST if configured_pair else None,
                    alias_status=alias_status)
    record=DistributionData(Resolver(evidence,{})).recorded_media(HOST)
    assert record['value']=='/installation/depot' and record['status']=='confirmed'
    assert all(source['path']!='/operator/aliases.json' for source in record['sources'])
    alias=next(fact for fact in evidence['facts'] if fact['key']=='system.host_aliases')
    assert alias['id'] not in record['fact_ids']
