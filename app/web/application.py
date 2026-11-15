"""FastAPI construction and worker lifetime for the web interface."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import db
from ..jobs import Worker
from .routes import http_error, router
from .security import UploadLimit, browser_context

worker = Worker()


@asynccontextmanager
async def lifespan(app):
    db.init()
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
