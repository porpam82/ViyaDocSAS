"""Browser session, CSRF and upload-size controls."""
import hashlib
import hmac
import re
import secrets
from urllib.parse import urlsplit

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import auth, config


class UploadLimit:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        if scope['type']!='http':
            return await self.app(scope,receive,send)
        size=0
        maximum=config.MAX_UPLOAD_BYTES+55*1024*1024
        async def limited_receive():
            nonlocal size
            message=await receive()
            size+=len(message.get('body',b''))
            if size>maximum:
                raise StarletteHTTPException(413,'O envio excede o limite permitido.')
            return message
        return await self.app(scope,limited_receive,send)


async def browser_context(request,call_next):
    session_token=request.cookies.get(auth.SESSION_COOKIE,'')
    user=auth.session_user(session_token)
    request.state.user=user
    request.state.session_token=session_token if user else ''
    login_token=request.cookies.get(auth.LOGIN_CSRF_COOKIE,'')
    new_login_token=not re.fullmatch(r'[A-Za-z0-9_-]{43}',login_token)
    if new_login_token:
        login_token=secrets.token_urlsafe(32)
    request.state.csrf=auth.csrf(session_token if user else login_token)
    # A stable user-backed workspace is only a storage compatibility key.
    # Authorization always checks owner_id. Never replace the legacy cookie.
    request.state.workspace=hashlib.sha256(('user:'+user['id']).encode()).hexdigest() if user else None
    path=request.url.path
    public=path in {'/login','/health'} or path.startswith('/static/')
    wants_json=path.endswith('/status') or path.startswith('/api/') or 'application/json' in request.headers.get('accept','')
    length=request.headers.get('content-length','0')
    if length.isdigit() and int(length)>config.MAX_UPLOAD_BYTES+55*1024*1024:
        response=JSONResponse({'detail':'O envio excede o limite permitido.'},status_code=413)
    elif not user and not public:
        response=JSONResponse({'detail':'Autenticação necessária.'},status_code=401) if wants_json or request.method not in {'GET','HEAD'} else RedirectResponse('/login',status_code=303)
    elif user and user['must_change_password'] and not public and path not in {'/account/password','/logout'}:
        response=JSONResponse({'detail':'Altere a palavra-passe temporária antes de continuar.','code':'password_change_required'},status_code=403) if wants_json or request.method not in {'GET','HEAD'} else RedirectResponse('/account/password',status_code=303)
    else:
        response=await call_next(request)
    if path=='/login' and new_login_token and not user and request.method=='GET':
        response.set_cookie(auth.LOGIN_CSRF_COOKIE,login_token,max_age=3600,httponly=True,secure=config.COOKIE_SECURE,samesite='lax')
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    # A no-referrer policy makes Chromium send Origin: null on native form
    # navigations. Preserve the origin for same-site forms; omit it externally.
    response.headers['Referrer-Policy']='same-origin'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response


async def form_data(request):
    form=await request.form(max_files=config.MAX_UPLOAD_FILES,max_fields=config.MAX_FORM_FIELDS,max_part_size=64*1024)
    origin=request.headers.get('origin')
    if origin and (urlsplit(origin).netloc != request.url.netloc or urlsplit(origin).scheme != request.url.scheme):
        raise HTTPException(403,'A origem do pedido não é válida.')
    if not hmac.compare_digest(str(form.get('csrf','')).encode(),request.state.csrf.encode()):
        raise HTTPException(403,'A sessão mudou. Atualize a página e tente novamente.')
    return form

