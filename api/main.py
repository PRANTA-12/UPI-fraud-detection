"""SENTINEL API application factory.

Wires together: structured logging, request-id + security-header + latency middleware, CORS allow-list,
centralised error handling, Redis connections, first-admin seeding, the Redis->WebSocket alert relay,
all routers and the static dashboard.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from api.errors import internal_error_response, register_exception_handlers
from api.routers import analytics, auth, dashboard, legacy, models, settings as settings_router
from api.routers import system, transactions
from api.ws import manager, pubsub_listener, router as ws_router
from core import db
from core.config import get_settings
from core.logging_config import setup_logging
from core.metrics import api_latency
from core.redis_client import get_async_redis, get_sync_redis
from core.security import hash_password

log = logging.getLogger("api")
BASE_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = BASE_DIR / "static"
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# The dashboard is same-origin and loads nothing remotely; Swagger UI (/docs) needs a CDN, so it is exempt.
_CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
        "connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
_CSP_EXEMPT = ("/docs", "/redoc", "/openapi.json")


def seed_admin() -> None:
    """Create the first admin from ADMIN_USERNAME / ADMIN_PASSWORD if (and only if) it does not exist."""
    s = get_settings()
    if not s.admin_password:
        return
    created = db.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, 'admin') ON CONFLICT (username) DO NOTHING",
        (s.admin_username, hash_password(s.admin_password)))
    if created:
        log.info("seeded initial admin user", extra={"username": s.admin_username})


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    app.state.redis = get_async_redis()
    app.state.sync_redis = get_sync_redis()
    try:                                     # Redis being down at boot must not prevent the API from starting
        await app.state.redis.ping()
    except Exception as e:
        log.warning("Redis unavailable at startup; live features degraded until it returns", extra={"error": str(e)})
    try:
        await run_in_threadpool(seed_admin)
    except Exception as e:
        log.warning("admin seeding skipped (database unavailable?)", extra={"error": type(e).__name__})
    listener = asyncio.create_task(pubsub_listener(app), name="alert-relay")
    log.info("SENTINEL API started", extra={"env": s.app_env})
    try:
        yield
    finally:
        listener.cancel()
        try:
            await listener
        except asyncio.CancelledError:
            pass
        await app.state.redis.aclose()
        app.state.sync_redis.close()
        db.close_pool()
        log.info("SENTINEL API stopped")


def create_app() -> FastAPI:
    s = get_settings()
    setup_logging(s.log_level)
    app = FastAPI(
        title="UPI SENTINEL - Fraud Intelligence API",
        description="Real-time UPI-style fraud detection: XGBoost, PostgreSQL, Redis Streams, WebSockets.",
        version="2.0.0", lifespan=lifespan,
        docs_url="/docs", redoc_url="/redoc",
    )
    register_exception_handlers(app)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
                       expose_headers=["X-Request-ID"], max_age=600)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id", "")
        request.state.request_id = rid if _REQUEST_ID_RE.match(rid) else uuid.uuid4().hex
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error", extra={"path": request.url.path, "request_id": request.state.request_id})
            response = internal_error_response(request)
        ms = (time.perf_counter() - t0) * 1000
        api_latency.record(ms, response.status_code)
        h = response.headers
        h["X-Request-ID"] = request.state.request_id
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        h["Cache-Control"] = "no-cache" if request.url.path.startswith("/static") else "no-store"
        if not request.url.path.startswith(_CSP_EXEMPT):
            h["Content-Security-Policy"] = _CSP
        if s.app_env == "production":
            h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path not in ("/health", "/system/health"):
            log.info("request", extra={"method": request.method, "path": request.url.path,
                                       "status": response.status_code, "ms": round(ms, 1),
                                       "request_id": request.state.request_id})
        return response

    for r in (legacy.router, auth.router, settings_router.router, dashboard.router, system.router,
              analytics.router, models.router, transactions.router, ws_router):
        app.include_router(r)

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/app", include_in_schema=False)
        def dashboard_redirect():
            return RedirectResponse("/app/")

        @app.get("/app/", include_in_schema=False)
        def dashboard_page():
            return FileResponse(STATIC_DIR / "index.html")
    return app


app = create_app()
__all__ = ["app", "create_app", "manager", "get_async_redis", "get_sync_redis"]
