"""Exercise the real collection controls in Chromium without starting a preview."""
from contextlib import contextmanager
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from ..support import authenticate


def _file(name):
    return {'name': name, 'mimeType': 'application/octet-stream',
            'buffer': b'synthetic upload control fixture'}


@contextmanager
def _browser(client):
    from playwright.sync_api import sync_playwright
    root = Path(__file__).resolve().parents[2] / 'app' / 'web' / 'static'
    submissions, errors = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))

        def handle(route):
            request = route.request
            path = urlsplit(request.url).path
            if request.method == 'POST':
                message = BytesParser(policy=default).parsebytes(
                    ('Content-Type: ' + request.headers['content-type'] + '\r\n\r\n').encode()
                    + request.post_data_buffer)
                submissions.append([(part.get_param('name', header='content-disposition'),
                                     part.get_filename()) for part in message.iter_parts()
                                    if part.get_filename()])
                # These files exercise browser transport only. Backend tests use
                # valid Collector archives and verify extraction independently.
                route.fulfill(status=400, content_type='application/json',
                              body='{"detail":"Synthetic transport inspected."}')
            elif path.startswith('/static/'):
                asset = root / path.removeprefix('/static/')
                kind = {'.js': 'application/javascript', '.css': 'text/css',
                        '.svg': 'image/svg+xml'}.get(asset.suffix, 'application/octet-stream')
                route.fulfill(status=200, content_type=kind, body=asset.read_bytes())
            else:
                response = client.get(path)
                route.fulfill(status=response.status_code, content_type='text/html', body=response.content)

        page.route('http://viyadocsas.test/**', handle)
        try:
            yield page, submissions
            assert errors == []
        finally:
            browser.close()


def _drop(page, name):
    page.locator('[data-dropzone]').evaluate('''(zone, name) => {
      const transfer = new DataTransfer();
      transfer.items.add(new File(['synthetic drop fixture'], name));
      zone.dispatchEvent(new DragEvent('drop', {dataTransfer: transfer, bubbles: true, cancelable: true}));
    }''', name)


@pytest.mark.e2e
def test_sas94_picker_drop_append_remove_and_viya_mode(isolated_data):
    from playwright.sync_api import expect
    with TestClient(app) as client:
        authenticate(client)
        with _browser(client) as (page, submissions):
            page.goto('http://viyadocsas.test/installations/new')
            archive = page.locator('#archive')
            assert archive.evaluate('(input) => input.multiple')
            page.locator('#platform').select_option('sas94')
            page.locator('#name').fill('Synthetic installation')
            assert archive.evaluate('(input) => input.multiple')
            assert set(archive.get_attribute('accept').split(',')) == {
                '.7z', '.tar', '.tar.gz', '.tgz', '.zip', '.json'}
            archive.set_input_files([_file('metadata.7z'), _file('compute.tar')])
            archive.set_input_files(_file('midtier.tar.gz'))
            _drop(page, 'shared.zip')
            expect(page.locator('[data-file-list] li')).to_have_count(4)
            page.get_by_role('button', name='Remover compute.tar', exact=True).click()
            expect(page.locator('[data-file-list] li')).to_have_count(3)
            assert archive.evaluate('(input) => [...input.files].map(file => file.name)') == [
                'metadata.7z', 'midtier.tar.gz', 'shared.zip']
            page.get_by_role('button', name='Carregar e processar', exact=True).click()
            expect(page.locator('[data-form-error]')).to_contain_text('Synthetic transport inspected.')
            assert submissions == [[('archive', 'metadata.7z'), ('archive', 'midtier.tar.gz'),
                                    ('archive', 'shared.zip')]]
            # Changing platform must not silently discard selected SAS files.
            page.locator('#platform').select_option('viya4')
            assert archive.evaluate('(input) => input.multiple')
            expect(page.locator('[data-file-list] li')).to_have_count(3)
            expect(page.locator('[data-selection-error]')).to_be_visible()
            assert not archive.evaluate('(input) => input.checkValidity()')
            for name in ('metadata.7z', 'midtier.tar.gz', 'shared.zip'):
                page.get_by_role('button', name='Remover ' + name, exact=True).click()
            archive.set_input_files(_file('viya.tgz'))
            expect(page.locator('[data-file-list] li')).to_have_count(1)
            expect(page.locator('[data-selection-error]')).to_be_hidden()
            assert archive.get_attribute('accept') == '.tgz,.tar.gz'
            archive.set_input_files(_file('replacement.tar.gz'))
            assert archive.evaluate('(input) => [...input.files].map(file => file.name)') == ['viya.tgz', 'replacement.tar.gz']


@pytest.mark.e2e
def test_existing_sas94_installation_uses_same_additive_controls(isolated_data):
    from playwright.sync_api import expect
    with TestClient(app) as client:
        authenticate(client)
        with db.connect() as conn:
            user = conn.execute('SELECT id FROM users').fetchone()
        ident = db.create('synthetic-browser', 'Synthetic SAS94 controls', 'original.7z',
                          owner_id=user['id'], platform='sas94', topology='grid')
        db.update(ident, state='error')
        with _browser(client) as (page, submissions):
            page.goto('http://viyadocsas.test/installations/' + ident)
            page.get_by_text('Corrigir ou acrescentar fontes', exact=True).click()
            archive = page.locator('#replacement')
            assert archive.evaluate('(input) => input.multiple')
            assert '.7z' in archive.get_attribute('accept').split(',')
            archive.set_input_files(_file('grid-control.7z'))
            archive.set_input_files([_file('grid-node-1.7z'), _file('grid-node-2.7z')])
            _drop(page, 'grid-node-3.tar')
            expect(page.locator('[data-file-list] li')).to_have_count(4)
            page.get_by_role('button', name='Remover grid-node-2.7z', exact=True).click()
            page.get_by_role('button', name='Guardar alterações', exact=True).click()
            page.wait_for_url('**/save')
            assert submissions == [[('archive', 'grid-control.7z'), ('archive', 'grid-node-1.7z'),
                                    ('archive', 'grid-node-3.tar')]]


def test_native_sas94_multiple_selection_does_not_require_javascript(isolated_data):
    from lxml import html
    with TestClient(app) as client:
        authenticate(client)
        page = html.fromstring(client.get('/installations/new').text)
        archive = page.xpath('//input[@id="archive"]')[0]
        assert 'multiple' in archive.attrib
        assert '.7z' in archive.attrib['accept'].split(',')
