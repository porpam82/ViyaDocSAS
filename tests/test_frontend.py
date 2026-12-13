"""Accessible rendering contracts for the approved, authenticated interface."""
from fastapi.testclient import TestClient
from lxml import html
from app.main import app
from app import db
from .support import authenticate,csrf,package_bytes,wait_ready


def test_every_approved_page_renders_and_navigation_has_no_primary_excel(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        for path in ['/', '/installations', '/installations/new', '/reports', '/collectors', '/help', '/settings']:
            response=client.get(path)
            assert response.status_code==200
            document=html.fromstring(response.text)
            assert document.attrib['lang']=='pt-PT'
            navigation=document.xpath('//nav[@aria-label="Navegação principal"]')[0]
            assert [a.text_content().strip() for a in navigation.xpath('./a')]==['Início','Instalações','Relatórios','Coletores','Ajuda','Definições']
            assert not navigation.xpath('.//a[contains(@href,"xlsx")]')
            assert document.xpath('//*[@id="main-content"]')
            assert document.xpath('//a[@href="#main-content"]')
            assert document.xpath('//select[@data-theme-select]/option[@value="system"]')
            # The theme is the only external preference script; no inline JS or event handlers.
            assert not document.xpath('//script[not(@src)]')
            assert not document.xpath('//*[@onclick or @onload]')


def test_conflict_renders_both_versions_escaped_and_requires_explicit_reapply(isolated_data):
    with TestClient(app) as client:
        authenticate(client);token=csrf(client.get('/'))
        uploaded=client.post('/installations',data={'csrf':token,'name':'UI fixture'},files={'archive':('fixture.tgz',package_bytes())})
        ident=str(uploaded.url).split('/')[-1];wait_ready(client,ident)
        initial=db.get(ident)
        assert db.update_revision(ident,initial['revision'],answers={'customer.name':{'value':'Current customer','note':'Current note'}})
        response=client.post(f'/installations/{ident}/save',data={'csrf':token,'revision':initial['revision'],
            'customer.name':'<script>window.pwned=true</script>','note:customer.name':'My unsaved note'})
        assert response.status_code==409
        document=html.fromstring(response.text)
        assert not document.xpath('//script[not(@src)]')
        assert 'Current customer' in document.text_content()
        assert 'My unsaved note' in document.text_content()
        assert document.xpath('//fieldset[@data-conflict-fieldset and @disabled]')
        assert document.xpath('//button[@data-confirm-reapply]')
        assert document.xpath('//textarea[@name="note:customer.name"]')[0].text=='My unsaved note'
        assert document.xpath('//input[@name="customer.name"]')[0].attrib['value']=='<script>window.pwned=true</script>'
        assert db.get(ident)['answers']['customer.name']['value']=='Current customer'


def test_detail_keeps_notes_sources_and_explicit_save_generate_actions(isolated_data):
    with TestClient(app) as client:
        authenticate(client);token=csrf(client.get('/'))
        uploaded=client.post('/installations',data={'csrf':token},files={'archive':('fixture.tgz',package_bytes())})
        ident=str(uploaded.url).split('/')[-1];wait_ready(client,ident)
        response=client.get('/installations/'+ident)
        document=html.fromstring(response.text)
        form=document.xpath('//form[@data-complement-form]')[0]
        assert form.attrib['action'].endswith('/save')
        assert form.xpath('.//button[contains(@formaction,"/generate")]')
        assert form.xpath('.//input[@name="revision"]')
        assert len(form.xpath('.//textarea[starts-with(@name,"note:")]'))>30
        assert document.xpath('//td[@data-label="Origem"]')
        tabs=document.xpath('//*[@role="tab"]')
        assert len(tabs)==4 and all(document.xpath('//*[@id=$id]',id=tab.attrib['aria-controls']) for tab in tabs)
        compatibility=document.xpath('//details[.//input[@name="excel"]]')
        assert len(compatibility)==1
        assert compatibility[0].xpath('./summary')[0].text=='Opções avançadas'
        assert compatibility[0].xpath('.//h3')[0].text=='Excel — Compatibilidade'


def test_validation_error_preserves_inputs_without_stale_revision_reapply_gate():
    from starlette.requests import Request
    from app.web.routes import _processing_progress, templates
    request=Request({'type':'http','scheme':'http','server':('testserver',80),'path':'/installations/example','root_path':'','query_string':b'','headers':[]})
    job={'id':'example','name':'Current name','platform':'sas94','environment':'TEST','customer':'Example',
         'created_at':'2026-12-10T00:00:00Z','expires_at':'2027-06-10T00:00:00Z','revision':2,'versions':[],
         'state':'ready','answers':{},'collections':[],'attachments':{},'extracted':None,'topology':'single'}
    field={'key':'document.version','label':'Versão do documento','group':'Documento','hint':'Versão numérica','optional':False,'multiline':False}
    record={'status':'missing','value':'','source':'','note':''}
    values={'request':request,'csrf':'synthetic-token','user':{'username':'sas','must_change_password':False},
        'job':job,'progress':_processing_progress(job),
        'groups':{'Documento':[{'field':field,'record':record,'answer':{}}]},'summary':{},'pending':1,
        'fields':[field],'records':{'document.version':record},'topologies':{'single':'Single Machine'},'conflict':False,
        'validation_error':'A versão deve ser numérica.','submitted':{'document.version':'invalid <value>',
        'note:document.version':'Nota que deve continuar disponível','installation_name':'Nome ainda por guardar'}}
    document=html.fromstring(templates.get_template('detail.html').render(**values))
    assert 'A versão deve ser numérica.' in document.text_content()
    assert document.xpath('//input[@name="document.version"]')[0].attrib['value']=='invalid <value>'
    assert document.xpath('//textarea[@name="note:document.version"]')[0].text=='Nota que deve continuar disponível'
    assert document.xpath('//input[@name="installation_name"]')[0].attrib['value']=='Nome ainda por guardar'
    assert not document.xpath('//fieldset[@disabled]')
    assert not document.xpath('//button[@data-confirm-reapply]')
