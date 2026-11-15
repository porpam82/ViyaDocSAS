"""HTTP routes, uploaded files and report downloads."""
from pathlib import Path
import secrets

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, Response, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.datastructures import UploadFile

from .. import db, config
from ..platforms.viya4.collector import resolve
from ..platforms.viya4.fields import FIELDS, BY_KEY
from ..platforms.viya4.questionnaire import export_workbook, import_workbook, merge_answers
from .security import form_data

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent/'templates')


def render(request,name,**values):
    return templates.TemplateResponse(request=request,name=name,context={'csrf':request.state.csrf,**values})


async def http_error(request,exc):
    if request.url.path.endswith('/status') or request.url.path=='/health':
        return JSONResponse({'detail':exc.detail},status_code=exc.status_code)
    response=render(request,'error.html',message=exc.detail,status=exc.status_code)
    response.status_code=exc.status_code
    return response


def own_job(request,ident):
    job=db.get(ident,request.state.workspace)
    if not job:
        raise HTTPException(404,'Esta instalação não está disponível neste navegador, ou o prazo de conservação terminou.')
    return job


def filename(value):
    return Path(str(value).replace('\\','/')).name[:180] or 'ficheiro'


async def save_upload(upload,path,limit):
    size=0
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    try:
        with path.open('wb') as out:
            while chunk:=await upload.read(1024*1024):
                size+=len(chunk)
                if size>limit:
                    raise HTTPException(413,'O ficheiro excede o tamanho permitido.')
                out.write(chunk)
        path.chmod(0o600)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return size


async def supplementary(form,folder,answers,attachments):
    excel=form.get('excel')
    if isinstance(excel,UploadFile) and excel.filename:
        data=await excel.read(5*1024*1024+1)
        if len(data)>5*1024*1024:
            raise HTTPException(413,'O Excel pode ter, no máximo, 5 MB.')
        try:
            imported=import_workbook(data)
        except Exception as exc:
            raise HTTPException(400,str(exc) if isinstance(exc,ValueError) else 'Não foi possível ler este Excel.') from exc
        answers = merge_answers(answers, imported)
        stored='complement-'+secrets.token_hex(8)+'.xlsx'
        (folder/stored).write_bytes(data)
        (folder/stored).chmod(0o600)
        attachments['excel']={'stored':stored,'name':filename(excel.filename)}
    deployments=[item for item in form.getlist('deployment') if isinstance(item,UploadFile) and item.filename]
    kinds=set()
    for deployment in deployments:
        ext=Path(filename(deployment.filename)).suffix.lower()
        if ext not in {'.txt','.log','.md','.html','.htm','.pdf','.docx','.json'}:
            raise HTTPException(400,'Selecione um relatório TXT, HTML, PDF ou DOCX e, opcionalmente, o ficheiro de dados JSON produzido pelo viya4-ark.')
        kind='deployment_data' if ext=='.json' else 'deployment'
        if kind in kinds:
            raise HTTPException(400,'Envie apenas um relatório de deployment e um ficheiro de dados viya4-ark por vez.')
        kinds.add(kind)
    for deployment in deployments:
        ext=Path(filename(deployment.filename)).suffix.lower()
        kind='deployment_data' if ext=='.json' else 'deployment'
        stored=kind+'-'+secrets.token_hex(8)+ext
        await save_upload(deployment,folder/stored,(25 if kind=='deployment_data' else 20)*1024*1024)
        attachments[kind]={'stored':stored,'name':filename(deployment.filename)}
    return answers,attachments


@router.get('/',response_class=HTMLResponse)
def index(request:Request):
    return render(request,'index.html',installations=db.listing(request.state.workspace),max_upload=config.MAX_UPLOAD_BYTES//1024//1024)


@router.get('/health')
def health(request:Request):
    worker=request.app.state.worker
    return {'status':'ok' if worker.thread and worker.thread.is_alive() else 'starting'}


@router.get('/modelo.xlsx')
def workbook_template():
    return Response(export_workbook(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="informacao-complementar.xlsx"'})


@router.post('/installations')
async def upload(request:Request):
    form=await form_data(request)
    archive=form.get('archive')
    if not isinstance(archive,UploadFile) or not archive.filename:
        raise HTTPException(400,'Selecione o TGZ gerado pela recolha do cluster.')
    ident=db.create(request.state.workspace,str(form.get('name','')).strip()[:160] or filename(archive.filename),filename(archive.filename))
    db.update(ident,state='receiving')
    folder=config.DATA_DIR/ident/'input'
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    try:
        await save_upload(archive,folder/'archive.tgz',config.MAX_UPLOAD_BYTES)
        answers,attachments=await supplementary(form,folder,{}, {})
        db.update(ident,answers=answers,attachments=attachments,state='queued')
    except Exception:
        db.update(ident,state='error',error='O envio não foi concluído. Volte a tentar com os ficheiros corretos.')
        raise
    return RedirectResponse('/installations/'+ident,status_code=303)


@router.get('/installations/{ident}',response_class=HTMLResponse)
def detail(request:Request,ident:str):
    job=own_job(request,ident)
    records=resolve(job['extracted'],job['answers'])
    groups={}
    for field in FIELDS:
        rec=records[field.key]
        # The questionnaire contains only gaps, ambiguity or fields already supplied by this technician.
        if rec['status'] in {'missing','review','optional'} or field.key in job['answers']:
            groups.setdefault(field.group,[]).append({'field':field,'record':rec,'answer':job['answers'].get(field.key,{})})
    return render(request,'detail.html',job=job,groups=groups,records=records,fields=FIELDS,
                  pending=sum(r['status'] in {'missing','review'} for r in records.values()))


@router.get('/installations/{ident}/status')
def status(request:Request,ident:str):
    job=own_job(request,ident)
    return {'state':job['state'],'generation':job['generation'],'error':job['error']}


@router.post('/installations/{ident}/generate')
async def regenerate(request:Request,ident:str):
    job=own_job(request,ident)
    form=await form_data(request)
    with db.connect() as conn:
        result=conn.execute("UPDATE installations SET state='editing' WHERE id=? AND state IN ('ready','error')",(ident,))
        if not result.rowcount:
            raise HTTPException(409,'O relatório está a ser processado. Aguarde a conclusão para guardar novas respostas.')
    try:
        answers=job['answers'].copy()
        for key in BY_KEY:
            if key in form:
                value=str(form[key]).strip()
                note=str(form.get('note:'+key,'')).strip()
                if len(value)>12000 or len(note)>4000:
                    raise HTTPException(400,'Uma resposta é demasiado longa.')
                answers[key]={'value':value,'note':note}
        answers,attachments=await supplementary(form,config.DATA_DIR/ident/'input',answers,job['attachments'].copy())
        title=answers.get('customer.name',{}).get('value','').strip()
        db.update(ident,answers=answers,attachments=attachments,state='regenerate' if job['extracted'] else 'queued',
                  updated_at=db.now(),expires_at=db.expiry(),name=title[:160] or job['name'])
    except Exception:
        db.update(ident,state=job['state'])
        raise
    return RedirectResponse('/installations/'+ident,status_code=303)


@router.get('/installations/{ident}/complement.xlsx')
def download_workbook(request:Request,ident:str):
    job=own_job(request,ident)
    return Response(export_workbook(job['answers'],resolve(job['extracted'],job['answers'])),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="informacao-complementar.xlsx"'})


@router.get('/installations/{ident}/reports/{version}')
def download_report(request:Request,ident:str,version:int):
    job=own_job(request,ident)
    found=next((v for v in job['versions'] if v['number']==version),None)
    if not found:
        raise HTTPException(404,'Esta versão não está disponível.')
    path=config.DATA_DIR/ident/'reports'/found['filename']
    if not path.exists():
        raise HTTPException(404,'O ficheiro desta versão não está disponível.')
    return FileResponse(path,filename=f'relatorio-instalacao-v{version}.docx',media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')


@router.get('/installations/{ident}/original')
def original(request:Request,ident:str):
    job=own_job(request,ident)
    path=config.DATA_DIR/ident/'input'/'archive.tgz'
    if not path.exists():
        raise HTTPException(404,'O ficheiro original não está disponível.')
    return FileResponse(path,filename=job['archive_name'],media_type='application/gzip')


@router.get('/installations/{ident}/attachments/{kind}')
def download_attachment(request:Request,ident:str,kind:str):
    job=own_job(request,ident)
    attachment=job['attachments'].get(kind)
    if not attachment:
        raise HTTPException(404,'O anexo não está disponível.')
    # Always force downloads; never render uploaded HTML in the application's origin.
    return FileResponse(config.DATA_DIR/ident/'input'/attachment['stored'],filename=attachment['name'],media_type='application/octet-stream')
