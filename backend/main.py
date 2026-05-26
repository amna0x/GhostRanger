"""GhostRanger FastAPI app — thin shell that wires routers + middleware.

Service singletons live in `backend.app_context`. Each domain has its own
router under `backend.api.routes`. Adding a new endpoint = create or extend
the appropriate router and add it to `_ROUTERS` below.

Run:
    uvicorn backend.main:app --reload --port 8000
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import (
    admin as admin_routes,
    assistant as assistant_routes,
    breach_intel as breach_intel_routes,
    datasets as dataset_routes,
    events as event_routes,
    health as health_routes,
    monitoring as monitoring_routes,
    simulation as sim_routes,
    users as user_routes,
    websocket as ws_routes,
)
from backend.app_context import broker, sim_controller
from backend.config import ALLOWED_ORIGINS


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("ghostranger")


async def _periodic_cleanup() -> None:
    """Phase 12 — bound memory growth: prune stale suppression buckets +
    long-idle endpoint baselines. Runs every 60s while the app is alive."""
    from backend.services.ingestion import suppression_engine
    while True:
        try:
            removed = suppression_engine.cleanup(max_age_sec=600.0)
            if removed:
                log.info("suppression cleanup: removed %d stale buckets", removed)
        except Exception as exc:
            log.warning("cleanup tick failed: %s", exc)
        await asyncio.sleep(60.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # `get_running_loop` works under the lifespan; the older
    # `get_event_loop` raises DeprecationWarning on Python 3.12+ and can
    # return a closed loop in some uvicorn configs.
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.get_event_loop()
    broker.bind_loop(loop)
    cleanup_task = asyncio.create_task(_periodic_cleanup())
    log.info("GhostRanger API starting on http://0.0.0.0:8000 (docs at /docs)")
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except (asyncio.CancelledError, Exception):
            pass
        if sim_controller:
            await sim_controller.stop()
        log.info("GhostRanger API stopped")


def _truthy(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


# Disable interactive docs in production-style runs. Defaults: docs ON in
# dev (helpful) but OFF whenever GHOSTRANGER_PROD=1 is set.
_DOCS_ENABLED = _truthy("GHOSTRANGER_DOCS", default=not _truthy("GHOSTRANGER_PROD"))

app = FastAPI(
    title="GhostRanger API",
    description="Behavioral anomaly detection — real-time trust scoring + breach intelligence + WS streaming.",
    version="3.1.0",
    lifespan=lifespan,
    docs_url="/docs" if _DOCS_ENABLED else None,
    redoc_url="/redoc" if _DOCS_ENABLED else None,
    openapi_url="/openapi.json" if _DOCS_ENABLED else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    # Whitelist only what the frontend actually issues — wildcards on
    # credentialed requests are a footgun even with a fixed origin list.
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def request_logger(request: Request, call_next):
    start = time.time()
    try:
        response = await call_next(request)
    except Exception as exc:
        log.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
        raise
    elapsed_ms = (time.time() - start) * 1000.0
    log.info("%s %s -> %d (%.1fms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # `jsonable_encoder` strips bytes / non-serializable ctx values that
    # Pydantic v2 can stash inside `errors()`.
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "detail": jsonable_encoder(exc.errors()),
            "path": request.url.path,
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": "http_error", "detail": exc.detail, "path": request.url.path})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Log the full traceback server-side but never leak `str(exc)` to the
    # client — exception messages frequently contain absolute paths, env
    # values, or third-party SDK internals.
    log.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "detail": "Internal server error.", "path": request.url.path},
    )


_ROUTERS = [
    health_routes.router,
    event_routes.router,
    user_routes.router,
    monitoring_routes.router,
    dataset_routes.router,
    breach_intel_routes.router,
    sim_routes.router,
    assistant_routes.router,
    admin_routes.router,
]
for r in _ROUTERS:
    app.include_router(r)

# WebSocket router registered separately so the path is reachable at /ws/stream.
app.include_router(ws_routes.router)
