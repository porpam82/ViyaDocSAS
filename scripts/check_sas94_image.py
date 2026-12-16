"""One private HTTP acceptance run against the built image (Docker or Podman).

Usage: python scripts/check_sas94_image.py IMAGE ARCHIVE [--runtime podman]
Requires httpx on the test host. Uses a disposable container and no production volume.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time


def verify(ident):
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile
    from lxml import etree
    from app.documents.integrity import validate_docx_integrity
    from app.json_storage import read_json_artifact
    from app.platforms.sas94.toc import refresh_pages, NS, W
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        doc = folder/'download.docx'
        doc.write_bytes(sys.stdin.buffer.read())
        validate_docx_integrity(doc, require_core_timestamps=True)
        report = next((Path('/data')/ident/'reports').glob('*/report.docx'))
        assert doc.read_bytes() == report.read_bytes()
        manifest = json.loads(next((Path('/data')/ident/'input/branding').glob('*/manifest.json')).read_text())
        assert manifest['origin'] == 'official_website_asset' and manifest['locator']
        substitutions = read_json_artifact(report.parent/'engine-provenance.json')['substitutions']
        assert any(row.get('field') == 'customer.logo' and any(
            source.get('sha256') == manifest['sha256'] for source in row.get('sources', []))
            for row in substitutions)
        page_fields = read_json_artifact(report.parent/'engine-validation.json')['page_fields']
        assert page_fields['cached_page_numbers_verified'] and not page_fields['automatic_update_on_open']
        assert not any(key.startswith(('OPENAI_', 'AZURE_OPENAI_', 'ANTHROPIC_', 'GEMINI_', 'HF_TOKEN'))
                       for key in os.environ)
        subprocess.run(['/usr/bin/python3','scripts/render_sas94_pagination.py',str(doc),
                        str(folder/'proof.pdf'),str(folder/'pages.json')], check=True)
        measured = json.loads((folder/'pages.json').read_text())
        with ZipFile(doc) as z:
            assert hashlib.sha256(z.read('word/media/image4.png')).hexdigest() == manifest['sha256']
            root = etree.fromstring(z.read('word/document.xml'))
            styles = {s.get(W+'styleId'):s for s in etree.fromstring(z.read('word/styles.xml')).findall(W+'style')}
        links = refresh_pages(root, measured)
        assert links
        for record in links:
            assert record['previous_page'] == str(record['page']), record['anchor']
        for p in root.iter(W+'p'):
            if ''.join(n.text or '' for n in p.iter(W+'t')).strip():
                continue
            style = p.find('w:pPr/w:pStyle', NS)
            level = p.find('w:pPr/w:outlineLvl', NS)
            seen = set()
            while level is None and style is not None:
                key = style.get(W+'val')
                if key in seen or key not in styles:
                    break
                seen.add(key)
                level = styles[key].find('w:pPr/w:outlineLvl', NS)
                style = styles[key].find(W+'basedOn')
            assert level is None or level.get(W+'val') == '9', root.getroottree().getpath(p)
        print(f'{len(links)} clickable page references verified; {measured["pages"]} Writer pages; logo and outline verified.')


def run(image, archive, runtime, timeout):
    import httpx
    name = 'sas94-acceptance-' + secrets.token_hex(5)
    password = secrets.token_urlsafe(24)
    env = {**os.environ,'AUTH_BOOTSTRAP_PASSWORD':password}
    subprocess.run([runtime,'run','-d','--rm','--name',name,'-p','127.0.0.1::8000',
                    '-e','AUTH_BOOTSTRAP_PASSWORD','-e','COOKIE_SECURE=false','-e',f'JOB_TIMEOUT_SECONDS={timeout}',image],check=True,env=env)
    try:
        port = subprocess.check_output([runtime,'port',name,'8000/tcp'],text=True).strip().split(':')[-1]
        with httpx.Client(base_url='http://127.0.0.1:'+port,timeout=120) as client:
            for _ in range(60):
                try:
                    if client.get('/health').is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(1)
            def token(page):
                return re.search(r'name="csrf"\s+value="([^"]+)"',client.get(page).text)[1]
            def login(secret):
                return client.post('/login',data={'csrf':token('/login'),'username':'sas','password':secret})
            assert login(password).status_code == 303
            new = secrets.token_urlsafe(24)
            assert client.post('/account/password',data={'csrf':token('/account/password'),
                'current_password':password,'new_password':new,'confirm_password':new}).status_code == 303
            assert login(new).status_code == 303
            with archive.open('rb') as upload:
                response = client.post('/installations',data={'csrf':token('/'),'name':'SAS Test Environment - Production',
                    'platform':'sas94','topology':'single','customer':'SAS Test Environment','environment':'Production'},
                    files={'archive':(archive.name,upload)})
            assert response.status_code == 303, response.status_code
            path = response.headers['location']
            for _ in range(timeout // 3 + 30):
                state = client.get(path+'/status').json()
                if state['state'] in {'error','ready'}:
                    break
                time.sleep(3)
            assert state['state'] == 'ready', state
            result = client.get(path+'/reports/1')
            result.raise_for_status()
            subprocess.run([runtime,'cp',str(Path(__file__)),name+':/tmp/check.py'],check=True)
            subprocess.run([runtime,'exec','-i','-e','PYTHONPATH=/app',name,'python','/tmp/check.py',
                            '--verify',path.split('/')[-1]],input=result.content,check=True)
    finally:
        subprocess.run([runtime,'rm','-f',name],check=True)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--verify']:
        verify(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('image')
        parser.add_argument('archive',type=Path)
        parser.add_argument('--runtime',default='docker')
        parser.add_argument('--timeout',type=int,default=1800,help='Worker time limit for this disposable run')
        args = parser.parse_args()
        run(args.image,args.archive,args.runtime,args.timeout)
