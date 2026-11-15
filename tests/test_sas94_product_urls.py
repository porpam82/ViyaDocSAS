"""Configured product URLs and portable projection; no live SAS/HTTP tests."""
import csv,json
from html import escape
import pytest
from app.platforms.sas94.evidence import analyze_sources,consolidate,_adapt_collection
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.product_urls import valid_url
from tests.test_sas94_key_configuration import sample
from tests.test_sas94_shell_sas import metadata_files,parse,PREFIX


def model(tmp_path,properties,urls=(),cls='custom'):
    p=tmp_path/'DocB.xml'
    notes='&#10;'.join(escape(k+'='+v,quote=True) for k,v in properties.items())
    p.write_text(f'''<GetMetadataObjects><Objects>
    <SoftwareComponent Id="APP" Name="Recorded Product" ClassIdentifier="{cls}">
    <AssociatedMachine><Machine Id="M" DNSName="node-a"/></AssociatedMachine>
    <Notes><TextStore StoredText="{notes}"/></Notes></SoftwareComponent>
    </Objects></GetMetadataObjects>''')
    log=tmp_path/'GetTCPConnections.log'
    log.write_text(''.join('External URI '+url+'\n' for url in urls))
    return RemainingData(Resolver(consolidate([sample(topology='Multi-Machine Deployment'),
        analyze_sources(p,client='Example',environment='TEST'),
        analyze_sources(log,client='Example',environment='TEST')]),{}))


def properties():
    return {'webapp.custom.contextroot':'CustomRoot','webapp.custom.legal.name':'Custom Application',
            'webapp.custom.host':'node-a','webapp.custom.protocol':'https','webapp.custom.port':'8443'}


def test_builds_context_from_own_four_fields_and_merges_exact_log(tmp_path):
    m=model(tmp_path,properties(),['https://node-a:8443/CustomRoot'])
    rows=m.urls();assert len(rows)==1
    assert rows[0]['product']['value']=='Custom Application'
    url=rows[0]['url'];assert url['value']=='https://node-a:8443/CustomRoot'
    assert {s.get('property') for s in url['sources']} >= {
        'webapp.custom.host','webapp.custom.port','webapp.custom.protocol','webapp.custom.contextroot'}
    assert any(s['path'].endswith('GetTCPConnections.log') for s in url['sources'])


@pytest.mark.parametrize('key,value',[('webapp.custom.port',''),('webapp.custom.port','65536'),
    ('webapp.custom.protocol',''),('webapp.custom.host','remote.example'),('webapp.custom.is_enabled','false')])
def test_missing_invalid_or_disabled_parts_never_get_defaults(tmp_path,key,value):
    props=properties();props[key]=value
    assert model(tmp_path,props).urls()==[]


def test_relative_url_requires_unique_origin_and_context_boundary(tmp_path):
    props={'webapp.custom.contextroot':'CustomRoot','webapp.custom.url':'/CustomRoot/entry.do',
           'webapp.custom.legal.name':'Custom Application'}
    m=model(tmp_path,props,['https://node-a:8443/CustomRoot'])
    entry=next(r for r in m.urls() if r['url'].get('value','').endswith('entry.do'))
    assert entry['url']['value']=='https://node-a:8443/CustomRoot/entry.do'
    for urls in (['https://node-a:8443/CustomRootOther'],['https://remote.example:8443/CustomRoot'],
                 ['https://node-a:8443/CustomRoot','https://node-a:9443/CustomRoot']):
        m=model(tmp_path,props,urls)
        assert any(r['url']['value'] is None and r['url']['sources'] for r in m.urls())


def test_environment_manager_url_uses_own_typed_property_not_port_guess(tmp_path):
    m=model(tmp_path,{'vfabrchyperc.server.url':'https://node-a:7444/'},
            ['https://node-a:7444/','https://node-a:7444/other'],cls='vfabrchyperc')
    rows=m.urls()
    assert len(rows)==2
    known=next(r for r in rows if r['product']['value'])
    assert known['product']['value']=='SAS Environment Manager Configuration'
    assert known['url']['value']=='https://node-a:7444/'
    assert next(r for r in rows if r['url']['value'].endswith('/other'))['product']['value'] is None
    assert model(tmp_path,{'vfabrchyperc.server.url':'https://node-a:7444/'},cls='custom').urls()==[]


@pytest.mark.parametrize('url',['https://user:secret@node/app','https://node:0/app',
    'https://node:99999/app','https://node/app?token=secret','https://node/app#private',
    'https://node\\other/app','https://node/line\nbreak','//node/app'])
def test_unsafe_or_incomplete_urls_rejected(url):
    assert not valid_url(url)


def test_portable_manager_url_projection_retains_source_and_class_scope(tmp_path):
    files=metadata_files(tmp_path)
    with (tmp_path/'metadata-attributes.csv').open('a',newline='') as f:
        writer=csv.writer(f)
        for oid,cls in [('EV','vfabrchyperc'),('OTHER','custom')]:
            writer.writerow(PREFIX+['SoftwareComponent',oid,'ClassIdentifier',cls,'0','ok'])
            writer.writerow(PREFIX+['SoftwareComponent',oid,'ReportProperty:vfabrchyperc.server.url','https://node-a:7444/','0','ok'])
        writer.writerow(PREFIX+['SoftwareComponent','EV','ReportProperty:password','PRIVATE_SENTINEL','0','ok'])
    result,facts=parse('metadata',files,salvage=True)
    assert result.returncode==0 and 'PRIVATE_SENTINEL' not in result.stdout
    b=_adapt_collection({'schema':'sas94-collection-v1','client':'Example','environment':'TEST','hostname':'node-a','facts':facts},
                        {'path':'collector.json','sha256':'a'*64})
    m=RemainingData(Resolver(b,{}))
    assert m.m.prop('EV','vfabrchyperc.server.url')['value']=='https://node-a:7444/'
    assert m.m.prop('OTHER','vfabrchyperc.server.url')['value'] is None
    rows=[r for r in m.urls() if r['product'].get('value')=='SAS Environment Manager Configuration']
    assert len(rows)==1 and rows[0]['url']['sources']


def test_owner_name_confirmation_is_persistent_and_exact_url_scoped(tmp_path):
    from app.platforms.sas94.evidence import add_manual_answers
    from app.platforms.sas94.url_audience import select_web_interfaces
    m=model(tmp_path,{},['https://node-a:8443/SASTemplateEditor','https://other:8443/SASTemplateEditor'])
    b=add_manual_answers(m.r.bundle,{'report.url_product_names':
        'Approved Template Editor | https://node-a:8443/SASTemplateEditor; Missing | https://absent:8443/SASTemplateEditor'})
    rows=RemainingData(Resolver(b,{})).urls()
    assert len(rows)==2
    approved=next(r for r in rows if r['url']['value'].startswith('https://node-a:'))
    assert approved['product']['value']=='Approved Template Editor'
    assert approved['product']['status']=='provided' and approved['product']['sources']
    selected,_=select_web_interfaces(rows)
    assert not next(r for r in selected if r['url']['value'].startswith('https://node-a:'))['product'].get('highlight')
    assert next(r for r in rows if r['url']['value'].startswith('https://other:'))['product']['value'] is None
