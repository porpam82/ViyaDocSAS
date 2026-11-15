"""Stable ASGI entry point: ``uvicorn app.main:app``."""
from .web.application import app

__all__ = ['app']
