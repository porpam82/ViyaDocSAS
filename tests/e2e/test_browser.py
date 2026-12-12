"""Exercise authenticated native forms against a separate, disposable server."""
from datetime import datetime, timezone
import hashlib
import io
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

from zipfile import ZipFile

from lxml import etree
import httpx
import pytest

from ..support import ark_files, package_bytes


def _login(page, base, password):
    page.goto(base + '/login')
    page.get_by_label('Utilizador', exact=True).fill('sas')
    page.get_by_label('Palavra-passe', exact=True).fill(password)
    page.get_by_role('button', name='Iniciar sessão', exact=True).click()


def _word_rows(raw):
    namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(io.BytesIO(raw)) as package:
        document = etree.fromstring(package.read('word/document.xml'))
    return [[''.join(cell.xpath('.//w:t/text()', namespaces=namespace))
             for cell in row.findall('w:tc', namespace)]
            for row in document.findall('.//w:tbl/w:tr', namespace)]


@pytest.mark.e2e
def test_native_report_workflow(pytestconfig):
    from playwright.sync_api import expect, sync_playwright

    root = pytestconfig.rootpath
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    test_runs = root / 'diagnostics' / 'tests'
    test_runs.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-'), dir=test_runs))
    screenshots = run / 'browser'
    screenshots.mkdir(parents=True, exist_ok=True)
    print(f'Browser diagnostics: {run}')
    initial_password = 'synthetic-initial-' + secrets.token_urlsafe(24)
    personal_password = 'synthetic-changed-' + secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory(prefix='viya-browser-') as data_dir, (run / 'server.log').open('wb') as server_log:
        server = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port)],
            cwd=root, env={**os.environ, 'DATA_DIR': data_dir, 'COOKIE_SECURE': 'false',
                           'REQUIRE_EXISTING_DATA': 'false', 'AUTH_BOOTSTRAP_USERNAME': 'sas',
                           'AUTH_BOOTSTRAP_PASSWORD': initial_password},
            stdout=server_log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                try:
                    if httpx.get(base + '/health').status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError('Test server did not start')
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                context = browser.new_context(viewport={'width': 1440, 'height': 1050}, accept_downloads=True)
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base)
                expect(page).to_have_url(base + '/login')
                _login(page, base, initial_password)
                expect(page).to_have_url(base + '/account/password')
                # A temporary password must not unlock the installation catalogue.
                page.goto(base + '/installations')
                expect(page).to_have_url(base + '/account/password')
                page.get_by_label('Palavra-passe atual', exact=True).fill(initial_password)
                page.get_by_label('Nova palavra-passe', exact=True).fill(personal_password)
                page.get_by_label('Confirmar nova palavra-passe', exact=True).fill(personal_password)
                page.get_by_role('button', name='Guardar palavra-passe', exact=True).click()
                expect(page).to_have_url(base + '/login')
                _login(page, base, personal_password)
                expect(page).to_have_url(base + '/')
                navigation = page.get_by_role('navigation', name='Navegação principal')
                expect(navigation.get_by_role('link')).to_have_text(
                    ['Início', 'Instalações', 'Relatórios', 'Coletores', 'Ajuda', 'Definições'])
                page.screenshot(path=str(screenshots / 'desktop.png'), full_page=True)
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                page.get_by_role('link', name='Nova instalação', exact=True).click()
                page.locator('#name').fill('Browser synthetic Viya installation')
                page.locator('#archive').set_input_files(
                    {'name': 'cluster.tgz', 'mimeType': 'application/gzip', 'buffer': package_bytes()})
                page.get_by_role('button', name='Carregar e processar', exact=True).click()
                first_download = page.get_by_role('link', name='Descarregar Word v1', exact=True)
                expect(first_download).to_be_visible(timeout=60000)
                installation_url = page.url
                with page.expect_download() as download:
                    first_download.click()
                assert download.value.suggested_filename.endswith('.docx')
                original_report = Path(download.value.path()).read_bytes()
                assert _word_rows(original_report)
                first_hash = hashlib.sha256(original_report).hexdigest()
                page.locator('details.question-group').filter(has=page.locator('#deployment')).locator(':scope > summary').click()
                html, ark_data = ark_files()
                page.locator('#deployment').set_input_files([
                    {'name': 'deployment.html', 'mimeType': 'text/html', 'buffer': html},
                    {'name': 'data.json', 'mimeType': 'application/json', 'buffer': ark_data},
                ])
                people_group = page.locator('details.question-group').filter(
                    has=page.locator('summary span', has_text='Intervenientes'))
                people_group.locator(':scope > summary').click()
                # The approved generic native editor accepts one Name | Role per line.
                page.locator('[name="engagement.sas_personnel"]').fill('Técnico de demonstração | Consultor')
                assert page.locator('[name="engagement.support_cases"]').input_value() == ''
                page.get_by_role('button', name='Guardar e gerar Word', exact=True).click()
                second_download = page.get_by_role('link', name='Descarregar Word v2', exact=True)
                expect(second_download).to_be_visible(timeout=60000)
                with page.expect_download() as download:
                    second_download.click()
                second_report = Path(download.value.path()).read_bytes()
                assert ['Técnico de demonstração', 'Consultor'] in _word_rows(second_report)
                page.get_by_role('tab', name='Fontes e servidores', exact=True).click()
                for kind, original in [('deployment', html), ('deployment_data', ark_data)]:
                    link = page.locator(f'a[href$="/attachments/{kind}"]')
                    expect(link).to_be_visible()
                    response = page.request.get(base + link.get_attribute('href'))
                    assert response.status == 200 and response.body() == original
                page.get_by_role('tab', name='Rever e completar', exact=True).click()
                page.get_by_role('tab', name='Versões', exact=False).click()
                versions = page.locator('#versions')
                expect(versions.get_by_role('link', name='Word v1', exact=True)).to_be_visible()
                expect(versions.get_by_role('link', name='Word v2', exact=True)).to_be_visible()
                assert versions.locator('tbody tr').count() == 2
                historical = page.request.get(installation_url + '/reports/1')
                assert historical.status == 200
                assert hashlib.sha256(historical.body()).hexdigest() == first_hash
                page.set_viewport_size({'width': 390, 'height': 844})
                page.goto(base)
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                page.locator('[data-menu-toggle]').click()
                expect(navigation.get_by_role('link', name='Instalações', exact=True)).to_be_visible()
                page.keyboard.press('Escape')
                page.screenshot(path=str(screenshots / 'mobile.png'), full_page=True)
                page.goto(installation_url)
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                page.screenshot(path=str(screenshots / 'mobile-installation.png'), full_page=True)
                # Native form navigation, notes and history remain usable without JS.
                nojs_context = browser.new_context(java_script_enabled=False, viewport={'width': 390, 'height': 844})
                nojs = nojs_context.new_page()
                nojs.on('pageerror', lambda error: errors.append(str(error)))
                _login(nojs, base, personal_password)
                expect(nojs).to_have_url(base + '/')
                nojs.get_by_role('navigation', name='Navegação principal').get_by_role(
                    'link', name='Instalações', exact=True).click()
                nojs.get_by_role('link', name='Browser synthetic Viya installation', exact=True).click()
                expect(nojs.locator('#sources')).to_be_visible()
                expect(nojs.locator('#versions')).to_be_visible()
                nojs.locator('details.question-group').filter(
                    has=nojs.locator('summary span', has_text='Intervenientes')).locator(':scope > summary').click()
                expect(nojs.locator('[name="engagement.sas_personnel"]')).to_have_value(
                    'Técnico de demonstração | Consultor')
                nojs.locator('[name="note:engagement.sas_personnel"]').fill('Nota sintética guardada sem JavaScript.')
                nojs.get_by_role('button', name='Guardar alterações', exact=True).click()
                expect(nojs.locator('[name="note:engagement.sas_personnel"]')).to_have_value(
                    'Nota sintética guardada sem JavaScript.')
                expect(nojs.locator('[name="engagement.support_cases"]')).to_have_value('')
                assert nojs.locator('#versions tbody tr').count() == 2
                # Saving notes does not rewrite either published Word version.
                for version, expected in [(1, original_report), (2, second_report)]:
                    preserved = nojs.request.get(installation_url + f'/reports/{version}')
                    assert preserved.status == 200
                    assert hashlib.sha256(preserved.body()).digest() == hashlib.sha256(expected).digest()
                nojs.screenshot(path=str(screenshots / 'no-javascript.png'), full_page=True)
                assert not errors, errors
                nojs_context.close()
                browser.close()
                print('PASS: first-login password change, TGZ + ARK HTML/data, exact original downloads, '
                      'actual Word personnel Name/Role, optional blank support cases, unchanged v1 and v2 history, '
                      'desktop/mobile layout, JavaScript and native no-JS save.')
        finally:
            server.terminate()
            server.wait(timeout=20)
