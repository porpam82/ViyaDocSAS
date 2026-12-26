"""Authenticated installation, source, review and immutable report workflows."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
from urllib.parse import quote
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, Response, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.datastructures import UploadFile
from starlette.concurrency import run_in_threadpool
from .. import db, config
from ..platform_service import PLATFORMS, TOPOLOGIES, contained, field_groups, fields_and_records, installation_summary
from ..platforms.viya4.collector import resolve
from ..platforms.viya4.questionnaire import export_workbook, import_workbook, merge_answers
from .security import form_data

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent/'templates')
BUSY = {'receiving','editing','queued','regenerate','extracting','generating'}


def render(request, name, **values):
    return templates.TemplateResponse(request=request, name=name, context={
        'csrf': getattr(request.state, 'csrf', ''), 'user': getattr(request.state, 'user', None),
        'platforms': PLATFORMS, 'topologies': TOPOLOGIES, 'active_page': request.url.path,
        **values})


async def http_error(request, exc):
    if request.url.path.endswith('/status') or request.url.path == '/health' or 'application/json' in request.headers.get('accept',''):
        return JSONResponse({'detail': exc.detail}, status_code=exc.status_code)
    response = render(request, 'error.html', message=exc.detail, status=exc.status_code)
    response.status_code = exc.status_code
    return response


def own_job(request, ident, *, include_extracted=True):
    job = db.get_for_user(ident, request.state.user['id'], include_extracted=include_extracted)
    if not job:
        raise HTTPException(404, 'Esta instalação não está disponível para a sua conta.')
    return job


def filename(value):
    return Path(str(value).replace('\\','/')).name[:180] or 'ficheiro'


def _revision(form):
    try:
        value = int(form['revision'])
        if value < 0:
            raise ValueError
        return value
    except (KeyError, ValueError, TypeError):
        raise HTTPException(428, 'A revisão da página é necessária. Atualize a página antes de guardar.')


def _admit(incoming=0):
    with db.connect() as conn:
        count = conn.execute("SELECT count(*) FROM installations WHERE state IN ('receiving','queued','regenerate','extracting','generating') AND lifecycle='active'").fetchone()[0]
    if count >= int(os.environ.get('MAX_QUEUED_JOBS', '20')):
        raise HTTPException(429, 'A fila está ocupada. Aguarde antes de enviar novas recolhas.')
    minimum = int(os.environ.get('MIN_FREE_SPACE_MB', '256')) * 1024**2
    reservation = incoming + (count + 1) * config.MAX_JOB_DISK_BYTES
    if shutil.disk_usage(config.DATA_DIR).free < minimum + reservation:
        raise HTTPException(507, 'O armazenamento precisa de atenção antes de receber mais ficheiros.')
    used = 0
    for path in config.DATA_DIR.rglob('*'):
        try:
            if path.is_file() and not path.is_symlink():
                used += path.stat().st_size
        except FileNotFoundError:
            continue  # Retention may remove an already claimed expired file.
    if used + reservation > config.MAX_STORAGE_BYTES:
        raise HTTPException(507, 'O limite de armazenamento foi atingido. Reveja a conservação ou a capacidade disponível.')


async def save_upload(upload, path, limit):
    size = 0
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        with path.open('xb') as out:
            while chunk := await upload.read(1024*1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, 'O ficheiro excede o tamanho permitido.')
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        path.chmod(0o600)
    except Exception:
        # This is only the uncommitted file created by this request.
        path.unlink(missing_ok=True)
        raise
    return size


async def optional_logo(form, folder, attachments):
    item = form.get('customer_logo')
    if isinstance(item, UploadFile) and item.filename:
        stored = 'logo-' + secrets.token_hex(16)
        size = await save_upload(item, folder/stored, 4 * 1024 * 1024)
        attachments['customer_logo'] = {'name': filename(item.filename), 'stored': stored, 'size': size}


async def supplementary(form, folder, answers, attachments):
    excel = form.get('excel')
    if isinstance(excel, UploadFile) and excel.filename:
        data = await excel.read(5*1024*1024+1)
        if len(data) > 5*1024*1024:
            raise HTTPException(413, 'O Excel pode ter, no máximo, 5 MB.')
        try:
            imported = await run_in_threadpool(import_workbook, data)
        except Exception as exc:
            raise HTTPException(400, 'Não foi possível validar este Excel de compatibilidade.') from exc
        answers = merge_answers(answers, imported)
        stored = 'complement-' + secrets.token_hex(8) + '.xlsx'
        (folder/stored).write_bytes(data)
        (folder/stored).chmod(0o600)
        attachments['excel'] = {'stored': stored, 'name': filename(excel.filename),
            'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data), 'uploaded_at': db.now()}
    deployments = [item for item in form.getlist('deployment') if isinstance(item, UploadFile) and item.filename]
    kinds = set()
    for item in deployments:
        ext = Path(filename(item.filename)).suffix.lower()
        if ext not in {'.txt','.log','.md','.html','.htm','.pdf','.docx','.json'}:
            raise HTTPException(400, 'O formato do complemento não é suportado.')
        kind = 'deployment_data' if ext == '.json' else 'deployment'
        if kind in kinds:
            raise HTTPException(400, 'Envie apenas um relatório e um ficheiro de dados ARK por revisão.')
        kinds.add(kind)
    for item in deployments:
        ext = Path(filename(item.filename)).suffix.lower()
        kind = 'deployment_data' if ext == '.json' else 'deployment'
        stored = kind + '-' + secrets.token_hex(8) + ext
        size = await save_upload(item, folder/stored, (25 if kind == 'deployment_data' else 20)*1024*1024)
        from ..platform_service import digest
        attachments[kind] = {'stored': stored, 'name': filename(item.filename), 'size': size,
            'sha256': await run_in_threadpool(digest, folder/stored), 'uploaded_at': db.now()}
    from ..platforms.viya4.web_sources import UPLOAD_LIMITS
    allowed = {'project_zip': {'.zip'}, 'license': {'.jwt','.txt'}, 'procsetinit': {'.txt','.log'}}
    for kind, extensions in allowed.items():
        item = form.get(kind)
        if not isinstance(item, UploadFile) or not item.filename:
            continue
        ext = Path(filename(item.filename)).suffix.lower()
        if ext not in extensions:
            raise HTTPException(400, 'O formato do complemento Viya não é suportado.')
        stored = kind + '-' + secrets.token_hex(8) + ext
        size = await save_upload(item, folder/stored, UPLOAD_LIMITS[kind])
        from ..platform_service import digest
        attachments[kind] = {'stored': stored, 'name': filename(item.filename), 'size': size,
            'sha256': await run_in_threadpool(digest, folder/stored), 'uploaded_at': db.now()}
    replacement_project = form.get('project_zip')
    if ('selected_project' in form and attachments.get('project_zip')
            and not (isinstance(replacement_project,UploadFile) and replacement_project.filename)):
        # The worker validates this stable ID against the exact immutable ZIP
        # and primary collection before any candidate facts can be used.
        attachments['project_zip']['selected_project'] = str(form['selected_project'])[:100] or None
    return answers, attachments


async def collection_uploads(form, folder, platform, existing=()):
    uploads = [item for key in ('archive','collections') for item in form.getlist(key)
               if isinstance(item, UploadFile) and item.filename]
    result = deepcopy(list(existing))
    excluded = set(form.getlist('exclude_collection'))
    active_ids = {row.get('id') for row in result if row.get('active', True)}
    if excluded - active_ids or (excluded and excluded == active_ids and not uploads):
        raise HTTPException(400, 'Conserve pelo menos uma recolha desta instalação ou carregue uma substituição.')
    for row in result:
        if row.get('id') in excluded:
            row['active'] = False
    if uploads and (platform == 'viya4' or form.get('replace_sources') == '1'):
        for row in result:
            row['active'] = False
    total = 0
    from ..platform_service import digest
    for upload in uploads:
        name = filename(upload.filename)
        low = name.lower()
        valid = low.endswith(('.tgz','.tar.gz')) or (platform == 'sas94' and low.endswith(('.tar','.7z','.json','.zip')))
        if not valid:
            raise HTTPException(400, 'Viya: selecione uma recolha TGZ/TAR.GZ. SAS94: selecione recolhas TAR, TAR.GZ, TGZ, ZIP, 7Z ou JSON de evidência suportado.')
        ext = '.tar.gz' if low.endswith('.tar.gz') else Path(low).suffix
        ident = secrets.token_hex(16)
        stored = 'collection-' + ident + ext
        size = await save_upload(upload, folder/stored, config.MAX_UPLOAD_BYTES-total)
        total += size
        result.append({'id': ident, 'stored': stored, 'name': name, 'size': size, 'active': True,
            'sha256': await run_in_threadpool(digest, folder/stored), 'uploaded_at': db.now(), 'platform': platform})
    return result, bool(uploads or excluded)


def _catalog(request):
    try:
        page = max(1, int(request.query_params.get('page', '1')))
    except ValueError:
        page = 1
    search = request.query_params.get('q','')[:160]
    platform = request.query_params.get('platform')
    if platform not in PLATFORMS:
        platform = None
    rows = db.list_for_user(request.state.user['id'], limit=26, offset=(page-1)*25, search=search, platform=platform)
    return dict(installations=rows[:25], page=page, has_next=len(rows)>25, query=search,
                selected_platform=platform or '', max_upload=config.MAX_UPLOAD_BYTES//1024//1024)


@router.get('/', response_class=HTMLResponse)
def index(request: Request):
    return render(request, 'index.html', **_catalog(request))


@router.get('/installations', response_class=HTMLResponse)
def installation_catalog(request: Request):
    return render(request, 'index.html', **_catalog(request))


@router.get('/installations/new', response_class=HTMLResponse)
def new_installation(request: Request):
    return render(request, 'new.html', max_upload=config.MAX_UPLOAD_BYTES//1024//1024)


@router.get('/reports', response_class=HTMLResponse)
def reports(request: Request):
    try:
        page = max(1, int(request.query_params.get('page', '1')))
    except ValueError:
        page = 1
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute('''SELECT v.installation_id,v.number,v.created_at,v.unresolved,
            v.confidentiality_policy,i.name,i.platform FROM versions v JOIN installations i ON i.id=v.installation_id
            WHERE i.owner_id=? AND i.lifecycle='active' ORDER BY v.created_at DESC LIMIT 26 OFFSET ?''',
            (request.state.user['id'], (page-1)*25))]
    return render(request, 'reports.html', reports=rows[:25], page=page, has_next=len(rows)>25)


@router.get('/collectors', response_class=HTMLResponse)
def collectors(request: Request):
    return render(request, 'collectors.html')


@router.get('/collectors/sas94/download')
def collector_download(request: Request):
    from ..collector_download import package
    name, content, checksum = package()
    return Response(content, media_type='application/gzip',
        headers={'Content-Disposition': f'attachment; filename="{name}"', 'X-Content-SHA256': checksum})


@router.get('/collectors/sas94/checksum')
def collector_checksum(request: Request):
    from ..collector_download import package
    name, _, checksum = package()
    return Response(checksum + '  ' + name + '\n', media_type='text/plain',
        headers={'Content-Disposition': f'attachment; filename="{name}.sha256"'})


@router.get('/help', response_class=HTMLResponse)
def help_page(request: Request):
    return render(request, 'help.html')


@router.get('/settings', response_class=HTMLResponse)
def settings(request: Request):
    with db.connect() as conn:
        events = [dict(row) for row in conn.execute('SELECT created_at,event,installation_id FROM audit_events WHERE actor=? ORDER BY id DESC LIMIT 25', (request.state.user['id'],))]
    return render(request, 'settings.html', audit_events=events)


@router.get('/health')
def health(request: Request):
    worker = request.app.state.worker
    return {'status': 'ok' if worker.thread and worker.thread.is_alive() else 'starting'}


@router.get('/modelo.xlsx')
def workbook_template():
    return Response(export_workbook(), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename="informacao-complementar.xlsx"'})


@router.post('/installations')
async def upload(request: Request):
    async with request.app.state.write_lock:
        return await _upload(request)


async def _upload(request):
    form = await form_data(request)
    platform = str(form.get('platform','viya4'))
    if platform not in PLATFORMS:
        raise HTTPException(400, 'Selecione SAS Viya 4 ou SAS 9.4 Linux.')
    incoming = sum(item.size or 0 for _,item in form.multi_items() if isinstance(item,UploadFile))
    await run_in_threadpool(_admit, incoming)
    uploads = [item for key in ('archive','collections') for item in form.getlist(key) if isinstance(item,UploadFile) and item.filename]
    if not uploads:
        raise HTTPException(400, 'Selecione pelo menos uma recolha.')
    ident = db.create(request.state.workspace, str(form.get('name','')).strip()[:160] or filename(uploads[0].filename),
        filename(uploads[0].filename), owner_id=request.state.user['id'], platform=platform)
    folder = config.DATA_DIR/ident/'input'
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        collections, _ = await collection_uploads(form, folder, platform)
        answers, attachments = {}, {}
        if platform == 'viya4':
            answers, attachments = await supplementary(form, folder, answers, attachments)
        elif isinstance(form.get('excel'), UploadFile) and form['excel'].filename:
            raise HTTPException(400, 'SAS94 utiliza o editor web; não existe importação Excel nesta interface.')
        if platform == 'sas94':
            await optional_logo(form, folder, attachments)
        db.update_revision(ident, 0, owner_id=request.state.user['id'], answers=answers, attachments=attachments,
                           collections=collections, state='queued', stage='queued')
    except Exception:
        db.update(ident, state='error', error='O envio não foi concluído. Pode corrigir as fontes e repetir.')
        raise
    db.audit('installation.created',actor=request.state.user['id'],installation_id=ident,
             details={'platform':platform,'source_count':len(collections)})
    return RedirectResponse('/installations/'+ident, status_code=303)


def _processing_progress(job):
    state = job['state']
    titles = {
        'queued': 'Na fila de processamento', 'regenerate': 'Na fila para gerar nova versão',
        'receiving': 'A receber ficheiros', 'editing': 'A guardar informação',
        'extracting': 'A validar e extrair as recolhas', 'generating': 'A gerar o relatório Word',
    }
    title = titles.get(state, '')
    elapsed = None
    if state in {'extracting', 'generating'}:
        title = {
            'starting': 'A iniciar o processamento das recolhas',
            'verification': 'A verificar a confidencialidade e a integridade do Word',
            'evidence': 'A guardar as evidências da versão',
            'publication': 'A publicar o relatório Word',
            'publication_recovery': 'A recuperar a publicação do relatório Word',
        }.get(job.get('stage'), title)
        started = (job.get('progress') or {}).get('started_at')
        if started:
            seconds = max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds()))
            minutes, seconds = divmod(seconds, 60)
            elapsed = f'{minutes}:{seconds:02d}'
    return {'stage_label': title, 'elapsed': elapsed}


def _detail(request, job, *, submitted=None, conflict=False, validation_error=None):
    groups, records, fields = field_groups(job)
    from ..platforms.sas94.web_editing import web_row_schemas
    response = render(request, 'detail.html', job=job, progress=_processing_progress(job), groups=groups, records=records, fields=fields,
        summary=installation_summary(job), submitted=submitted or {}, conflict=conflict,
        validation_error=validation_error,
        row_schemas=web_row_schemas(job.get('extracted') or {}) if job['platform']=='sas94' else [],
        pending=sum(row.get('status') in {'missing','review','not_found','conflict'} for row in records.values()))
    if conflict:
        response.status_code = 409
    elif validation_error:
        response.status_code = 400
    return response


@router.get('/installations/{ident}', response_class=HTMLResponse)
def detail(request: Request, ident: str):
    return _detail(request, own_job(request, ident))


@router.get('/installations/{ident}/status')
def status(request: Request, ident: str):
    job = own_job(request, ident, include_extracted=False)
    return {**{key: job.get(key) for key in ('state','generation','error','stage','heartbeat','revision')},
            **_processing_progress(job)}


async def _edit(request, ident, generate):
    async with request.app.state.write_lock:
        return await _edit_locked(request, ident, generate)


async def _edit_locked(request, ident, generate, append_schema=None):
    job = own_job(request, ident)
    form = await form_data(request)
    revision = _revision(form)
    # Preserve submitted values in the response; never reapply stale changes automatically.
    submitted = {key: str(value) for key, value in form.multi_items() if not isinstance(value, UploadFile) and key != 'csrf'}
    if revision != job['revision'] or job['state'] in BUSY:
        return _detail(request, job, submitted=submitted, conflict=True)
    answers = deepcopy(job['answers'])
    fields, records = fields_and_records(job)
    for field in fields:
        key = field.key
        if key not in form and 'note:'+key not in form and 'clear:'+key not in form:
            continue
        previous = answers.get(key, {})
        previous = deepcopy(previous) if isinstance(previous,dict) else {'value': previous}
        value = str(form.get(key, previous.get('value',''))).strip()
        note = str(form.get('note:'+key, previous.get('note',''))).strip()
        from ..platform_service import source_controlled
        if (source_controlled(job['platform'],key) or records.get(key,{}).get('editable') is False
                or records.get(key,{}).get('method') == 'template_standard') and key in form:
            if value not in {'',str(records.get(key,{}).get('value') or ''),str(previous.get('value') or '')}:
                return _detail(request,job,submitted=submitted,validation_error='Este campo depende de evidência verificada ou de texto controlado. Corrija as fontes; pode acrescentar uma nota.')
            value = str(previous.get('value') or '')
        if len(value)>12000 or len(note)>4000:
            return _detail(request, job, submitted=submitted, validation_error='Uma resposta ou nota excede o limite permitido.')
        from ..platform_service import validate_web_answer
        try:
            validate_web_answer(job['platform'],key,value,note,job.get('extracted'))
        except ValueError as exc:
            return _detail(request, job, submitted=submitted, validation_error=str(exc))
        clear = form.get('clear:'+key) == '1'
        if not value and not note and not clear and not previous:
            continue
        old_value, old_note = previous.get('value', ''), previous.get('note', '')
        old_source = deepcopy(previous.get('source'))
        # Empty optional form fields preserve previous data. Clearing is explicit.
        if value or clear:
            previous['value'] = '' if clear else value
        if note or form.get('clear_note:'+key) == '1':
            previous['note'] = '' if form.get('clear_note:'+key) == '1' else note
        if previous.get('value', '') != old_value:
            previous.setdefault('response_history', []).append({'value': old_value, 'note': old_note,
                'changed_at': db.now(), 'source': old_source})
            previous.update(provided_by=request.state.user['username'], provided_at=db.now(),
                source='Web · ' + request.state.user['username'] + ' · revisão ' + str(revision + 1))
        if previous.get('note', '') != old_note:
            previous['note_source'] = {'type':'web_note', 'actor':request.state.user['username'], 'at':db.now()}
        if 'resolution:'+key in form:
            decision = str(form['resolution:'+key]) or 'unresolved'
            if decision not in {'manual','observed','unresolved'}:
                return _detail(request, job, submitted=submitted, validation_error='A decisão selecionada não é válida.')
            if decision != 'unresolved' and not note:
                return _detail(request, job, submitted=submitted, validation_error='Explique a decisão ao resolver um conflito de evidências.')
            previous.update(decision=decision, decision_reason=note)
        if form.get('confirm_scope:'+key) == '1':
            previous['scope_review_required'] = False
        answers[key] = previous
    if append_schema:
        row_id = 'manual-' + secrets.token_hex(12)
        for column in append_schema['columns']:
            answers[column['field']+'@row:'+row_id] = {'value':'','note':'',
                'provided_by':request.state.user['username'],'provided_at':db.now(),
                'web_table':append_schema['id'],'web_label':column['label'], 'web_row':row_id,
                'source':'Linha acrescentada na web · '+request.state.user['username']}
    folder = config.DATA_DIR/ident/'input'
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        incoming = sum(item.size or 0 for _,item in form.multi_items() if isinstance(item,UploadFile))
        if generate or incoming:
            await run_in_threadpool(_admit, incoming)
        collections, source_changed = await collection_uploads(form, folder, job['platform'], job['collections'])
        attachments = deepcopy(job['attachments'])
        if job['platform'] == 'viya4':
            answers, attachments = await supplementary(form, folder, answers, attachments)
        else:
            await optional_logo(form, folder, attachments)
    except HTTPException as exc:
        return _detail(request,job,submitted=submitted,validation_error=str(exc.detail))
    if source_changed and job['platform'] == 'sas94':
        for value in answers.values():
            if isinstance(value,dict):
                value['scope_review_required'] = True
    name = str(form.get('installation_name', job['name'])).strip()[:160] or job['name']
    values = dict(answers=answers, attachments=attachments, collections=collections, name=name,
        state='queued' if generate else ('ready' if job.get('extracted') else 'error'),
        stage='queued' if generate else 'saved', expires_at=db.expiry(), error=None)
    if not db.update_revision(ident, revision, owner_id=request.state.user['id'], **values):
        return _detail(request, own_job(request,ident), submitted=submitted, conflict=True)
    db.audit('report.queued' if generate else 'installation.saved',actor=request.state.user['id'],
             installation_id=ident,details={'revision':revision+1,'source_count':len(collections)})
    return RedirectResponse('/installations/'+ident, status_code=303)


@router.post('/installations/{ident}/generate')
async def regenerate(request: Request, ident: str):
    return await _edit(request, ident, True)


@router.post('/installations/{ident}/save')
async def save_answers(request: Request, ident: str):
    return await _edit(request, ident, False)


@router.post('/installations/{ident}/rows')
async def append_row(request: Request, ident: str):
    async with request.app.state.write_lock:
        job = own_job(request, ident)
        form = await form_data(request)
        revision = _revision(form)
        submitted = {key:str(value) for key,value in form.multi_items() if not isinstance(value,UploadFile) and key!='csrf'}
        if job['platform'] != 'sas94':
            raise HTTPException(404, 'As linhas adicionais aplicam-se ao editor SAS94.')
        if revision != job['revision'] or job['state'] in BUSY:
            return _detail(request,job,submitted=submitted,conflict=True)
        from ..platforms.sas94.web_editing import row_schema
        try:
            schema = row_schema(job.get('extracted') or {}, str(form.get('table','')),
                                str(form.get('host','')).strip() or None)
        except ValueError:
            return _detail(request,job,submitted=submitted,validation_error='Selecione uma tabela e, quando aplicável, uma máquina identificada nas fontes.')
        return await _edit_locked(request,ident,False,append_schema=schema)


@router.get('/installations/{ident}/answers.json')
def answers_json(request: Request, ident: str):
    job = own_job(request, ident)
    extracted = job.get('extracted') or {}
    context = {'namespace':extracted.get('summary',{}).get('namespace')}
    if job['platform']=='viya4':
        context['order_number'] = extracted.get('facts',{}).get('software.order_number',{}).get('value')
    context = {key:value for key,value in context.items() if value}
    return JSONResponse({'schema':'viyadocsas-answers-v1','platform':job['platform'],
        'installation_id':ident,'revision':job['revision'],
        'context': context,
        'answers':job['answers']},
        headers={'Content-Disposition':'attachment; filename="respostas.json"'})


@router.get('/installations/{ident}/complement.xlsx')
def download_workbook(request: Request, ident: str):
    job = own_job(request, ident)
    if job['platform'] != 'viya4':
        raise HTTPException(404, 'Esta opção de compatibilidade aplica-se a instalações Viya.')
    return Response(export_workbook(job['answers'], resolve(job['extracted'], job['answers'])),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition':'attachment; filename="informacao-complementar.xlsx"'})


def _version(job, version):
    row = next((value for value in job['versions'] if value['number']==version), None)
    if not row:
        raise HTTPException(404, 'Esta versão não está disponível.')
    return row


@router.get('/installations/{ident}/reports/{version}.pdf')
def download_pdf_report(request: Request, ident: str, version: str):
    """Download the PDF generated from the same immutable DOCX publication."""
    job = own_job(request, ident, include_extracted=False)
    try:
        version_number = int(version)
    except ValueError:
        raise HTTPException(404, 'Esta versão não está disponível.') from None
    found = _version(job, version_number)
    if job['platform'] != 'sas94':
        raise HTTPException(404, 'O PDF desta plataforma não está disponível.')
    report = contained(config.DATA_DIR/ident/'reports', found['filename'])
    path = report.with_name('report.pdf')
    if not path.is_file():
        raise HTTPException(404, 'O PDF desta versão não está disponível.')
    from ..documents.pdf import validate_pdf
    try:
        checked = validate_pdf(path)
        manifest = found.get('manifest') or {}
        expected = [item for item in manifest.get('files', []) if item.get('path') == 'report.pdf']
        if (len(expected) != 1 or expected[0].get('size') != path.stat().st_size
                or expected[0].get('sha256') != checked['pdf_sha256']):
            raise ValueError('Publication PDF manifest mismatch')
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(409, 'A integridade deste PDF não pôde ser confirmada. Gere uma nova versão.') from None
    safe_name = ''.join(c if c.isalnum() or c in '-_ ' else '-' for c in job['name'])[:100]
    filename = f'{safe_name}-v{version_number}.pdf'
    return FileResponse(path, filename=filename, media_type='application/pdf',
                        headers={'X-Artifact-Policy': found.get('confidentiality_policy') or 'legacy-unverified'})



@router.get('/installations/{ident}/reports/{version}')
def download_report(request: Request, ident: str, version: int):
    job = own_job(request, ident, include_extracted=False)
    found = _version(job, version)
    path = contained(config.DATA_DIR/ident/'reports', found['filename'])
    if not path.is_file():
        raise HTTPException(404, 'O ficheiro desta versão não está disponível.')
    from ..documents.integrity import DocxIntegrityError, validate_docx_integrity
    manifest = found.get('manifest') or {}
    try:
        # Serve the validated SAS 9.4 snapshot, without reopening its path.
        sas94 = job['platform'] == 'sas94'
        snapshot = path.read_bytes() if sas94 else None
        integrity = (validate_docx_integrity(snapshot, require_core_timestamps=True)
                     if sas94 else validate_docx_integrity(path))
        if sas94 and manifest['document_integrity']['document_sha256'] != integrity['document_sha256']:
            raise ValueError('Publication integrity mismatch')
        if manifest:
            expected = [item for item in manifest.get('files', []) if item.get('path') == 'report.docx']
            if (manifest.get('installation_id') != ident or manifest.get('number') != version
                    or len(expected) != 1 or expected[0].get('size') != (len(snapshot) if sas94 else path.stat().st_size)
                    or expected[0].get('sha256') != integrity['document_sha256']):
                raise ValueError('Publication manifest mismatch')
    except (DocxIntegrityError, OSError, ValueError, KeyError, TypeError):
        raise HTTPException(409, 'A integridade desta versão não pôde ser confirmada. Gere uma nova versão.') from None
    safe_name = ''.join(c if c.isalnum() or c in '-_ ' else '-' for c in job['name'])[:100]
    filename = f'{safe_name}-v{version}.docx'
    media_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    headers = {'X-Artifact-Policy': found.get('confidentiality_policy') or 'legacy-unverified'}
    if sas94:
        headers['Content-Disposition'] = (f"attachment; filename*=utf-8''{quote(filename)}"
                                          if quote(filename) != filename else f'attachment; filename="{filename}"')
        return Response(snapshot, media_type=media_type, headers=headers)
    return FileResponse(path, filename=filename, media_type=media_type, headers=headers)


@router.get('/installations/{ident}/versions/{version}/provenance')
def download_provenance(request: Request, ident: str, version: int):
    job = own_job(request, ident, include_extracted=False)
    found = _version(job, version)
    report = contained(config.DATA_DIR/ident/'reports', found['filename'])
    path = report.parent/'provenance.json' if found.get('confidentiality_policy') else report.parent/f'v{version}-provenance.json'
    from ..json_storage import artifact_path
    path = artifact_path(path)
    if not path.is_file():
        raise HTTPException(404, 'A proveniência desta versão não está disponível.')
    headers = {'X-Artifact-Policy':'restricted-evidence-not-a-sanitized-delivery'}
    if path.suffix == '.gz':
        headers['Content-Encoding'] = 'gzip'
    return FileResponse(path, filename=f'proveniencia-v{version}.json', media_type='application/json', headers=headers)


@router.get('/installations/{ident}/collections/{collection_id}')
def download_collection(request: Request, ident: str, collection_id: str):
    job = own_job(request, ident, include_extracted=False)
    row = next((r for r in job['collections'] if r['id']==collection_id), None)
    if not row:
        raise HTTPException(404, 'Esta recolha não está disponível.')
    return FileResponse(contained(config.DATA_DIR/ident/'input', row['stored']), filename=row['name'],
                        media_type='application/octet-stream', headers={'X-Artifact-Policy':'restricted-original'})


@router.get('/installations/{ident}/original')
def original(request: Request, ident: str):
    job = own_job(request, ident)
    if job['collections']:
        return download_collection(request, ident, job['collections'][-1]['id'])
    path = config.DATA_DIR/ident/'input'/'archive.tgz'
    if not path.is_file():
        raise HTTPException(404, 'O ficheiro original não está disponível.')
    return FileResponse(path, filename=job['archive_name'], media_type='application/gzip',
                        headers={'X-Artifact-Policy':'restricted-original'})


@router.get('/installations/{ident}/attachments/{kind}')
def download_attachment(request: Request, ident: str, kind: str):
    job = own_job(request, ident)
    attachment = job['attachments'].get(kind)
    if not attachment:
        raise HTTPException(404, 'O anexo não está disponível.')
    return FileResponse(contained(config.DATA_DIR/ident/'input', attachment['stored']), filename=attachment['name'],
        media_type='application/octet-stream', headers={'X-Artifact-Policy':'restricted-original'})
