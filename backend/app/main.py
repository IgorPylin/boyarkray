"""Боярский Край Фреш API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app import __version__
from app.config import get_settings
from app.db import init_db
from app.deps import Db
from app.routers import admin, auth, catalog, health, me, orders, price_requests, recurring
from app.security import new_token, tokens_equal
from sqlalchemy import text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("boyarskiy")

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


class CSRFMiddleware(BaseHTTPMiddleware):
    """Double-submit CSRF when a session cookie is present, plus Origin check."""

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if request.method in UNSAFE:
            origin = request.headers.get("origin")
            allowed = set(settings.cors_origin_list)
            if origin and allowed and origin.rstrip("/") not in allowed:
                return JSONResponse({"detail": "Недопустимый Origin"}, status_code=403)
            if request.cookies.get(settings.cookie_name):
                cookie = request.cookies.get(settings.csrf_cookie_name, "")
                header = request.headers.get("x-csrf-token", "")
                if not cookie or not header or not tokens_equal(cookie, header):
                    return JSONResponse({"detail": "Недействительный CSRF-токен"}, status_code=403)
        response = await call_next(request)
        if request.method in {"GET", "HEAD"} and settings.csrf_cookie_name not in request.cookies:
            if not _sets_cookie(response, settings.csrf_cookie_name):
                response.set_cookie(
                    key=settings.csrf_cookie_name,
                    value=new_token(),
                    httponly=False,
                    secure=settings.cookie_secure,
                    samesite="lax",
                    path="/",
                    max_age=settings.session_ttl_hours * 3600,
                )
        return response


def _sets_cookie(response, name: str) -> bool:
    headers = response.headers.getlist("set-cookie") if hasattr(response.headers, "getlist") else []
    prefix = f"{name}="
    return any(item.startswith(prefix) for item in headers)


def _mount_media(app: FastAPI) -> None:
    root = Path(get_settings().media_root)
    try:
        (root / "products").mkdir(parents=True, exist_ok=True)
    except OSError:
        logger.warning("media directory %s is not available", root)
        return
    if not any(getattr(route, "name", None) == "media" for route in app.router.routes):
        app.mount("/media", StaticFiles(directory=str(root)), name="media")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _mount_media(app)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Боярский Край Фреш",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    app.add_middleware(CSRFMiddleware)
    origins = settings.cors_origin_list
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["*"],
        )

    @app.get("/")
    def root():
        return {"service": "Боярский Край Фреш", "api": "/api/v1"}

    @app.get("/health")
    def health_root(db: Db):
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    api_routers = (
        health.router,
        catalog.router,
        price_requests.router,
        auth.router,
        me.router,
        orders.router,
        recurring.router,
        admin.router,
    )
    for item in api_routers:
        app.include_router(item, prefix="/api/v1")
    return app


app = create_app()
