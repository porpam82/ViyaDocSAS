"""Exercise native forms and JavaScript against a separate, disposable server."""
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx
import pytest

from ..support import ark_files, package_bytes


@pytest.mark.e2e
def test_native_report_workflow(pytestconfig):
    from playwright.sync_api import sync_playwright

    root = pytestconfig.rootpath
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    test_runs = root/'diagnostics'/'tests'
    test_runs.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-'), dir=test_runs))
    screenshots=run/'browser'
    screenshots.mkdir(parents=True,exist_ok=True)
    print(f'Browser diagnostics: {run}')
    with tempfile.TemporaryDirectory(prefix='viya-browser-') as data, (run/'server.log').open('wb') as server_log:
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],
                                cwd=root,env={**os.environ,'DATA_DIR':data,'COOKIE_SECURE':'false'},stdout=server_log,stderr=subprocess.STDOUT)
        try:
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                try:
                    if httpx.get(base+'/health').status_code==200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError('Test server did not start')
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                page=browser.new_page(viewport={'width':1440,'height':1050},accept_downloads=True)
                errors=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.goto(base)
                page.screenshot(path=str(screenshots/'desktop.png'),full_page=True)
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                page.locator('#archive').set_input_files({'name':'cluster.tgz','mimeType':'application/gzip','buffer':package_bytes()})
                html, data = ark_files()
                page.locator('details.extras summary').click()
                page.locator('#deployment').set_input_files([
                    {'name':'deployment.html','mimeType':'text/html','buffer':html},
                    {'name':'data.json','mimeType':'application/json','buffer':data},
                ])
                page.get_by_role('button',name='Criar relatório').click()
                page.wait_for_url('**/installations/*',timeout=30000)
                page.get_by_role('link',name='Descarregar Word').wait_for(timeout=30000)
                with page.expect_download() as download:
                    page.get_by_role('link',name='Descarregar Word').click()
                assert download.value.suggested_filename.endswith('.docx')
                assert page.locator('a[href$="/attachments/deployment"]').count()==1
                assert page.locator('a[href$="/attachments/deployment_data"]').count()==1
                page.locator('details.question-group').filter(has=page.locator('summary span',has_text='Intervenientes')).locator('summary').click()
                people=page.locator('[data-repeat="engagement.sas_personnel"]')
                people.get_by_label('Intervenientes SAS: Nome').fill('Técnico de demonstração')
                people.get_by_label('Intervenientes SAS: Função').fill('Consultor')
                assert page.locator('[name="engagement.support_cases"]').input_value()==''
                page.get_by_role('button',name='Guardar e gerar nova versão').click()
                page.get_by_role('link',name='Descarregar Word v2').wait_for(timeout=30000)
                page.get_by_role('button',name='Histórico').click()
                assert page.get_by_role('link',name='Descarregar Word').count()==3
                assert not errors,errors
                page.set_viewport_size({'width':390,'height':844})
                page.goto(base)
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                page.screenshot(path=str(screenshots/'mobile.png'),full_page=True)
                browser.close()
                print('PASS: TGZ + viya4-ark HTML/data upload, Word download, native form, optional blank support cases, v2 history, desktop/mobile layout and JavaScript.')
        finally:
            server.terminate()
            server.wait(timeout=20)
