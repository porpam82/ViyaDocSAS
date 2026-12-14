"""Word acceptance checks on the shared paragraph and table renderers."""
from zipfile import ZipFile

from lxml import etree
import pytest

from app.platforms.sas94.report import NS, text_of, Resolver, DEFAULT_TEMPLATE, keep_heading
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.remaining_data import rec
from app.platforms.sas94.shell_collection import _agent_stat_up
from app.platforms.sas94.web_routes import configured_routes, proxy_urls
from tests.test_sas94_service_configuration import file_evidence, model


def cells(section, data):
    nodes, _ = render(section, data, 'node-a')
    table = next(n for n in nodes if n.tag.endswith('tbl'))
    return table.findall('w:tr', NS)[1].findall('w:tc', NS)


@pytest.mark.parametrize('up', [True, False])
def test_agent_word_operands_and_administration(up):
    script = b'''agent_stat () {
if [ "$1" != "up" ] && [ "$1" != "down" ] ; then
exit 1
fi
}
case "$1" in
stat)
shift
read_pid
agent_stat "$@" "-v"
;;
esac'''
    path = '/home/example/SASDeploymentAgent/9.4/agentadmin.sh'
    actions = {'actions':['start','stop','stat'],'scope':'declared_argument_case_labels',
               'stat_up_handler':_agent_stat_up(script if up else script.replace(b'up',b'other'))}
    data = model([file_evidence(path),
                  dict(key='sas.service.actions',value=actions,host='node-a',status='confirmed',
                       source={'file':path},evidence_class='literal_source_not_executed'),
                  dict(key='sas.installer_account',value='admin27',host='node-a',status='confirmed',
                       source={'file':'registry.xml'},evidence_class='installation_registry')])
    row = cells('services',data)
    assert text_of(row[2]) == ('start, stop, stat up' if up else 'start, stop, stat')
    assert text_of(row[3]) == 'admin27'


@pytest.mark.parametrize('name,line,purpose', [
    ('level_env_usermods.sh','export SASMAKEHOMEDIR=1','Enable automatic user home directory creation.'),
    ('setenv.sh','xmx 987m\nxms 321m','Configure JVM heap memory.'),
    ('ConnectSpawner_usermods.sh','USERMODS_OPTIONS="-netencryptalgorithm SSL"','Enable TLS encryption for SAS/CONNECT communications.'),
    ('sasauth.conf','methods=pam','Enable PAM authentication.'),
    ('autoexec_usermods.sas','options DATESTYLE=DMY;','Configure day-month-year date interpretation.'),
    ('other.cfg','# -memsize 10M','Custom configuration'),
])
def test_word_purpose(name,line,purpose):
    data = model([])
    row = {k:rec(v,{'source':{'path':'synthetic'}}) for k,v in
           dict(type='Current setting',directory='/config/ConnectSpawner',filename=name,change=line,reason=None).items()}
    row['change']['highlight'] = name=='setenv.sh'
    data.custom = lambda host:[row]
    rendered = cells('custom',data)
    assert text_of(rendered[4]) == purpose
    assert bool(rendered[4].findall('.//w:highlight',NS)) == (purpose=='Custom configuration')
    assert bool(rendered[3].findall('.//w:highlight',NS)) == (name=='setenv.sh')


def test_share_net_is_a_literal_product_only(tmp_path):
    from app.platforms.sas94.raw_sas_results import parse_sas_results
    from app.platforms.sas94.evidence import _adapt_collection
    from app.platforms.sas94.licensing import LicenseData
    from tests.test_sas94_raw_sas_results import query_group, replace_member, HOST
    from tests.test_sas94_setinit_products import HEADER, PRODUCTS
    payload, entries = query_group(tmp_path/'query')
    for product in ('SAS/SHARE*NET','Other*Name'):
        log = (HEADER+PRODUCTS.replace('Synthetic Runtime Product Two',product)).encode()
        replace_member(payload,entries,'setinit.log',log)
        facts, _ = parse_sas_results(payload, entries)
        bundle = _adapt_collection(dict(schema='sas94-collection-v1',hostname=HOST,collection_id='synthetic',
                                         client='Sample',environment='TEST',facts=facts),
                                   {'path':'synthetic.json','sha256':'f'*64})
        licences = LicenseData(Resolver(bundle,{}))
        rows = licences.products(licences.groups[0])
        if product=='Other*Name':
            assert not rows[0]['value']
        else:
            assert rows[1]['value']==product and rows[1]['sources'][0]['line']==9


def test_exact_proxy_and_configured_service_endpoints():
    from app.platforms.sas94.service_dependencies import configured_targets
    data = model([])
    base = '/test/Web/WebAppServer/Example/'
    configs = {base+'conf/server.xml':b'''<Server>
      <Connector port="${nio.https.port}" scheme="https" proxyName="public.example" proxyPort="9443"/>
      <Resource name="jdbc/SharedServices" url="jdbc:postgresql://node-a:9356/db"/>
      </Server>''',base+'conf/catalina.properties':b'nio.https.port=8754',
      '/test/Web/WebServer/conf/sas.conf':b'''<Proxy balancer://app>
BalancerMember https://node-a:8754
</Proxy>
ProxyPass /Frontend balancer://app/Frontend'''}
    for path,raw in configs.items():
        for value,ref in configured_routes(path,raw):
            data.r.facts.append(dict(key='inventory.web_routes',value=value,status='confirmed',
                evidence_class='file_configuration',scope={'host':'node-a'},
                source=dict(source_id=path,path=path,**ref)))
    rows = [{'url':{'value':'https://node-a:8543/'+app}} for app in ('Frontend','FrontendOther')]
    rows.append({'url':{'value':'https://node-a:8543/Example',
                        'external_connections':['https://public.example:9443/Example']}})
    proxy_urls(data,rows)
    assert [r['url']['value'] for r in rows[:2]]==['https://public.example:9443/Frontend','https://node-a:8543/FrontendOther']
    data._service_members={'node-a':[{'type':{'value':'SAS Web Server Configuration'},
                                      'script':{'value':'/test/Web/WebServer/bin/httpdctl'}},
                                     {'type':{'value':'SAS Web Infrastructure Platform Data Server'},
                                      'script':{'value':'/test/webinfdsvrc.sh'}}]}
    instance={'script':{'value':base+'bin/tcruntime-ctl.sh'}}
    port = dict(key='configuration.iomsrv.webinfdsvrc.port',value=9356,status='confirmed',
                evidence_class='file_configuration',scope={'host':'node-a'})
    data.r.facts.append(port)
    assert len(list(configured_targets(data,instance,'node-a')))==2
    port['value']=9357
    assert len(list(configured_targets(data,instance,'node-a')))==1


def test_keep_only_linked_heading_and_occupied_label():
    from app.platforms.sas94.software_order import _order_table,hide_site_rows
    with ZipFile(DEFAULT_TEMPLATE) as z:
        doc=etree.fromstring(z.read('word/document.xml'))
    title=next(p for p in doc.findall('w:body/w:p',NS) if text_of(p)=='Licensed Software Components')
    keep_heading(title)
    assert title.find('w:pPr/w:keepNext',NS) is not None
    table=_order_table(doc)
    hide_site_rows(table,size={'value':'42G (occupied)'})
    assert 'Software Depot Size' in text_of(table)
    hide_site_rows(table,size={'value':'52G'})
    assert 'Software Depot Size' in text_of(table)


def test_table_chapter_spacer_retains_bookmark_and_real_content():
    from app.platforms.sas94.report import _remove_chapter_spacers
    body = etree.fromstring(f'''<w:body xmlns:w="{NS['w']}"><w:tbl/>
      <w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr><w:bookmarkStart w:id="14"/></w:p>
      <w:p><w:pPr><w:pStyle w:val="DocBHead1"/></w:pPr></w:p>
      <w:tbl/><w:p><w:r><w:t>Content</w:t></w:r></w:p>
      <w:p><w:pPr><w:pStyle w:val="DocBHead1"/></w:pPr></w:p></w:body>''')
    _remove_chapter_spacers(body)
    assert len(body)==5 and body[1].find('w:bookmarkStart',NS) is not None
    assert text_of(body[3])=='Content'


def test_saved_service_answer_survives_new_administration_evidence():
    from app.platforms.sas94.engagement import missing
    data = model([])
    row = {k:rec(v,{'source':{'path':'synthetic'}}) for k,v in
           dict(type='SAS Deployment Agent',script='/control',operands='start',depends_on='').items()}
    row['run_as'] = missing('Account unknown.')
    data.services = lambda host:[row]
    _, mapping = render('services',data,'node-a')
    data.r.manual[mapping['cells'][3]['answer_key']] = 'operator27'
    row['run_as'] = dict(rec('admin27',{'source':{'path':'registry.xml'}}),previous_identity=row['run_as'])
    assert text_of(cells('services',data)[3])=='operator27'


def test_instance_prerequisite_requires_exact_owner_path_and_configured_port():
    from app.platforms.sas94.service_dependencies import configured_targets
    data = model([])
    base = '/level/Web/WebAppServer/Example/'
    path = base+'conf/startup.prerequisites'
    raw = (b'# host port timeout description\nnode-a 7345 60 The database server for ExampleResource\n'
           b'node-a 99999 1 SAS JMS Broker\nnode-a 3456 60 unknown\n')
    (value, ref), = configured_routes(path, raw)
    assert ref == {'line':2} and value['timeout']==60
    fact = dict(key='inventory.web_routes',value=value,status='confirmed',
                evidence_class='file_configuration',scope={'host':'node-a'},
                source=dict(source_id='verification',path=path,sha256='a'*64,**ref))
    port = dict(key='configuration.iomsrv.webinfdsvrc.port',value=7345,status='confirmed',
                evidence_class='file_configuration',scope={'host':'node-a'})
    data.r.facts.extend([fact,port])
    service = 'SAS Web Infrastructure Platform Data Server'
    data._service_members={'node-a':[{'type':{'value':service,'status':'confirmed'},
                                      'script':{'value':'/level/webinfdsvrc.sh','status':'confirmed'}}]}
    instance={'script':{'value':base+'bin/tcruntime-ctl.sh'}}
    (name, refs), = configured_targets(data,instance,'node-a')
    assert name==service and fact in refs
    assert not list(configured_targets(data,{'script':{'value':'/other/bin/tcruntime-ctl.sh'}},'node-a'))
    port['value']=60
    assert not list(configured_targets(data,instance,'node-a'))
