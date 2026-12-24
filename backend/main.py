"""QBankCTU V3 Final Composition Root — Single Authoritative `/api/v3/*` Namespace (FIX-08, FIX-09).

Mounts ONLY:
- `/health/live` (liveness probe — no external dependencies)
- `/health/ready` (readiness probe — verifies PostgreSQL + pgvector)
- `/api/v3/*` (all authoritative V3 application routes)

Legacy `/api/v1/*`, `/api/v2/*`, `/api/v1/v3/*` routes, MongoDB, ChromaDB, and Firebase
runtime dependencies are completely disabled in the active V3 Final runtime.
"""
from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from v3_platform.telemetry import configure_logging, mark, provider

from v3_platform.config import get_v3_settings
from v3_platform.db import check_db_ready
from v3_platform.router import router as v3_router

API_PREFIX = "/api/v3"

configure_logging()
logger = structlog.get_logger("qbankctu.api")
tracer = provider.get_tracer("qbankctu.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cfg = get_v3_settings()
    logger.info("qbankctu_v3_api_starting", version=cfg.app_version, api_prefix=API_PREFIX)
    yield
    logger.info("qbankctu_v3_api_shutdown")


app = FastAPI(
    title="QBankCTU V3 Final API",
    version="3.1.0",
    description="Dual-LLM Human-in-the-loop Question Bank & Assessment Platform (Single Authoritative /api/v3 Namespace)",
    openapi_url=f"{API_PREFIX}/openapi.json",
    docs_url=f"{API_PREFIX}/docs",
    lifespan=lifespan,
)

cors_origins = [
    o.strip()
    for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:8080,http://localhost:5173,http://localhost,http://127.0.0.1:8080",
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "Last-Event-ID"],
)


@app.middleware("http")
async def request_context_and_security_headers(request: Request, call_next):
    req_id = uuid4().hex
    t0 = time.perf_counter()
    with tracer.start_as_current_span(request.method) as span:
        trace_id = format(span.get_span_context().trace_id, "032x")
        span.set_attribute("request.id", req_id)
        response = await call_next(request)
        route = getattr(request.scope.get("route"), "path", "unmatched")
        span.set_attribute("http.route", route)
        span.set_attribute("http.response.status_code", response.status_code)
        mark("HTTP_" + str(response.status_code), error=response.status_code >= 500)
    dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Trace-ID"] = trace_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    logger.info(
        "http_request",
        request_id=req_id,
        trace_id=trace_id,
        method=request.method,
        path=route,
        status=response.status_code,
        duration_ms=dur_ms,
    )
    return response


@app.get("/health/live", tags=["Health"])
def health_live() -> dict[str, str]:
    return {"status": "alive", "service": "qbankctu-backend", "version": "3.1.0"}


@app.get("/health/ready", tags=["Health"])
def health_ready():
    try:
        info = check_db_ready()
        if not info.get("pgvector_version"):
            return JSONResponse(status_code=503, content={"status": "not_ready", "reason": "pgvector extension missing"})
        return {"status": "ready", **info}
    except Exception as exc:
        logger.error("readiness_check_failed", error=type(exc).__name__)
        return JSONResponse(status_code=503, content={"status": "not_ready", "reason": "database unavailable"})


app.include_router(v3_router, prefix=API_PREFIX)
