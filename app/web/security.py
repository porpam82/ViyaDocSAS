"""Browser session, CSRF and upload-size controls."""
import hashlib
import hmac
import re
import secrets
from urllib.parse import urlsplit

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import config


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
    cookie=request.cookies.get('viya_workspace','')
    new=not re.fullmatch(r'[A-Za-z0-9_-]{43}',cookie)
    token=secrets.token_urlsafe(32) if new else cookie
    request.state.workspace=hashlib.sha256(token.encode()).hexdigest()
    request.state.csrf=hashlib.sha256(('csrf:'+token).encode()).hexdigest()
    length=request.headers.get('content-length','0')
    if length.isdigit() and int(length)>config.MAX_UPLOAD_BYTES+55*1024*1024:
        response=JSONResponse({'detail':'O envio excede o limite permitido.'},status_code=413)
    else:
        response=await call_next(request)
    response.set_cookie('viya_workspace',token,max_age=60*60*24*366,httponly=True,secure=config.COOKIE_SECURE,samesite='strict')
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    # A no-referrer policy makes Chromium send Origin: null on native form
    # navigations. Preserve the origin for same-site forms; omit it externally.
    response.headers['Referrer-Policy']='same-origin'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response


async def form_data(request):
    form=await request.form(max_files=4,max_fields=200,max_part_size=64*1024)
    origin=request.headers.get('origin')
    if origin and (urlsplit(origin).netloc != request.url.netloc or urlsplit(origin).scheme != request.url.scheme):
        raise HTTPException(403,'A origem do pedido não é válida.')
    if not hmac.compare_digest(str(form.get('csrf','')),request.state.csrf):
        raise HTTPException(403,'A sessão mudou. Atualize a página e tente novamente.')
    return form

