"""Additional SAS94 information follows the same revision and Word workflow."""
from io import BytesIO
from zipfile import ZipFile
from lxml import etree
from fastapi.testclient import TestClient
from app.main import app
from app import db
from .support import authenticate, csrf, wait_ready
from .test_web_platforms import sas_packages


def test_added_rows_preserve_edits_are_host_scoped_and_reach_word(isolated_data,tmp_path):
    packages=sas_packages(tmp_path,1)
    with TestClient(app) as client:
        authenticate(client);token=csrf(client.get('/'))
        response=client.post('/installations',data={'csrf':token,'platform':'sas94','topology':'single'},
            files=[('archive',(name,raw,'application/zip')) for name,raw in packages])
        ident=str(response.url).split('/')[-1];wait_ready(client,ident)
        original=client.get(f'/installations/{ident}/reports/1').content
        job=db.get(ident);host=job['extracted']['hosts'][0]['hostname']
        # A forged host cannot create a physical machine or lose unsaved edits.
        bad=client.post(f'/installations/{ident}/rows',data={'csrf':token,'revision':job['revision'],
            'table':'services','host':'invented.invalid','document.author':'Unsaved Author'})
        assert bad.status_code==400 and 'Unsaved Author' in bad.text
        assert db.get(ident)['revision']==job['revision']
        keys=[]
        for index in range(2):
            job=db.get(ident)
            response=client.post(f'/installations/{ident}/rows',data={'csrf':token,'revision':job['revision'],
                'table':'services','host':host,'document.author':'Synthetic Row Reviewer','note:document.author':'Preserved while appending'})
            assert response.status_code==200,response.text
            new=db.get(ident)
            assert new['answers']['document.author']['value']=='Synthetic Row Reviewer'
            assert new['answers']['document.author']['note']=='Preserved while appending'
            own=[key for key in new['answers'] if '.services.item.service_type@row:manual-' in key and key not in keys]
            assert len(own)==1
            key=own[0];keys.append(key)
            result=client.post(f'/installations/{ident}/save',data={'csrf':token,'revision':new['revision'],
                key:'Synthetic additional service '+str(index),'note:'+key:'Declared from synthetic runbook'})
            assert result.status_code==200
        job=db.get(ident)
        result=client.post(f'/installations/{ident}/generate',data={'csrf':token,'revision':job['revision']})
        assert result.status_code==200;wait_ready(client,ident)
        assert db.get(ident)['generation']==2
        assert client.get(f'/installations/{ident}/reports/1').content==original
        with ZipFile(BytesIO(client.get(f'/installations/{ident}/reports/2').content)) as archive:
            text=''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        assert 'Synthetic Row Reviewer' in text
        for index in range(2):
            assert 'Synthetic additional service '+str(index) in text
        assert len(db.get(ident)['extracted']['hosts'])==1
        stale=client.post(f'/installations/{ident}/rows',data={'csrf':token,'revision':0,'table':'libraries'})
        assert stale.status_code==409
        assert client.get(f'/installations/{ident}/answers.json').json()['answers'][keys[0]]['note']=='Declared from synthetic runbook'
