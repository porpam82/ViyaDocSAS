"""Export a PDF and pagination facts without saving or rewriting the DOCX.

Run with /usr/bin/python3 (system UNO). Only the isolated Writer process is used.
"""
import argparse
import hashlib
import json
import shutil
import signal
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import uno
from com.sun.star.beans import PropertyValue


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh(document):
    # Keep the existing TOC and all field caches as rendered in the master.
    # Updating Writer indexes would change layout and invalidate measured pages.
    document.refresh()
    cursor = document.getCurrentController().getViewCursor()
    cursor.jumpToLastPage()
    return [{'pages': cursor.getPage(), 'indexes_updated': False}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('docx', type=Path)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('--measure-only', action='store_true',
                        help='Measure a private document without exporting PDF or field presentations.')
    args = parser.parse_args()
    source = args.docx.resolve(strict=True)
    target = args.pdf.resolve()
    report = args.report.resolve()
    assert len({source, target, report}) == 3
    assert not target.exists() and not report.exists(), 'Refusing to overwrite an export.'
    before = sha(source)
    executable = shutil.which('soffice') or shutil.which('libreoffice')
    assert executable
    document = desktop = process = None
    result = {'source': str(source), 'source_sha256': before,
              'policy': 'PDF export only; no DOCX save, index refresh, macro or external-link update.'}
    if args.measure_only:
        result['policy'] = 'Private bookmark measurement only. No PDF, field export or updates.'
    with tempfile.TemporaryDirectory(prefix='sas94-pagination-') as directory:
        temp = Path(directory)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reservation:
            reservation.bind(('127.0.0.1', 0))
            port = reservation.getsockname()[1]
        accept = f'socket,host=127.0.0.1,port={port};urp;StarOffice.ComponentContext'
        with (temp / 'listener.log').open('w+b') as log:
            try:
                process = subprocess.Popen([
                    executable, f'-env:UserInstallation={(temp / "profile").as_uri()}',
                    '--headless', '--nologo', '--nodefault', '--norestore',
                    '--nofirststartwizard', f'--accept={accept}',
                ], stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                local = uno.getComponentContext()
                resolver = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
                deadline = time.monotonic() + 45
                while True:
                    try:
                        context = resolver.resolve(f'uno:{accept}')
                        break
                    except Exception:
                        if process.poll() is not None or time.monotonic() >= deadline:
                            log.seek(0)
                            raise RuntimeError(log.read().decode(errors='replace'))
                        time.sleep(0.2)
                desktop = context.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', context)
                document = desktop.loadComponentFromURL(source.as_uri(), '_blank', 0, (
                    prop('Hidden', True), prop('ReadOnly', True),
                    prop('MacroExecutionMode', uno.getConstantByName('com.sun.star.document.MacroExecMode.NEVER_EXECUTE')),
                    prop('UpdateDocMode', uno.getConstantByName('com.sun.star.document.UpdateDocMode.NO_UPDATE')),
                ))
                assert document is not None and document.supportsService('com.sun.star.text.TextDocument')
                result['refresh_rounds'] = refresh(document)
                cursor = document.getCurrentController().getViewCursor()
                cursor.jumpToLastPage()
                result['pages'] = cursor.getPage()
                # The first body table follows the explicit cover page break.
                tables = document.getTextTables()
                if tables.getCount():
                    first = tables.getByIndex(0)
                    cursor.gotoRange(first.getCellByName(first.getCellNames()[0]).getStart(), False)
                    result['first_table_page'] = cursor.getPage()
                bookmarks = document.getBookmarks()
                pages = {}
                for name in bookmarks.getElementNames():
                    cursor.gotoRange(bookmarks.getByName(name).getAnchor().getStart(), False)
                    pages[name] = cursor.getPage()
                result['bookmark_pages'] = pages
                if not args.measure_only:
                    textfields = document.getTextFields().createEnumeration()
                    presentation = []
                    while textfields.hasMoreElements():
                        field = textfields.nextElement()
                        item = {'services': list(field.getSupportedServiceNames())}
                        info = field.getPropertySetInfo()
                        for key in ['SourceName', 'CurrentPresentation', 'ReferenceFieldPart', 'ReferenceFieldSource']:
                            if info.hasPropertyByName(key):
                                value = field.getPropertyValue(key)
                                if isinstance(value, (str, int, bool, float)):
                                    item[key] = value
                        presentation.append(item)
                    result['field_presentations'] = presentation
                    document.storeToURL(target.as_uri(), (
                        prop('FilterName', 'writer_pdf_Export'), prop('Overwrite', False),
                        prop('FilterData', (prop('ExportBookmarks', True),)),
                    ))
                assert sha(source) == before, 'Source Word was modified during preview.'
                result['source_unchanged'] = True
                result['pdf_sha256'] = None if args.measure_only else sha(target)
                result['status'] = 'passed'
            finally:
                if document is not None:
                    try:
                        document.close(True)
                    except Exception:
                        pass
                if desktop is not None:
                    try:
                        desktop.terminate()
                    except Exception:
                        pass
                if process is not None:
                    try:
                        result['listener_exit'] = process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        import os
                        os.killpg(process.pid, signal.SIGTERM)
                        try:
                            process.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait(timeout=3)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['status', 'pages', 'source_unchanged', 'pdf_sha256']}))


if __name__ == '__main__':
    main()
