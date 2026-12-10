"""FastAPI construction and worker lifetime for the web interface."""
from contextlib import asynccontextmanager
import asyncio
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import auth, db
from ..jobs import Worker
from .routes import http_error, router
from .security import UploadLimit, browser_context
from .auth_routes import router as auth_router

worker = Worker()


@asynccontextmanager
async def lifespan(app):
    app.state.write_lock = asyncio.Lock()
    db.init()
    auth.bootstrap()
    worker.start()
    yield
    worker.close()


app = FastAPI(title='Viya Installation Reports', lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)
app.state.worker = worker
app.mount('/static', StaticFiles(directory=Path(__file__).resolve().parent/'static'), name='static')
app.add_middleware(UploadLimit)
app.middleware('http')(browser_context)
app.add_exception_handler(StarletteHTTPException, http_error)
app.include_router(router)
app.include_router(auth_router)
