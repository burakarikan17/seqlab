"""Uygulama fabrikası.

Çalıştırma: ``uvicorn seqlab.api.app:create_app --factory``
"""

from __future__ import annotations

import logging
import os
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from time import monotonic

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from seqlab.api.dependencies import SESSION_HEADER
from seqlab.api.errors import error_response, register_error_handlers
from seqlab.api.logging import LOGGER_NAME, configure_logging
from seqlab.api.routes import align, analyses, benchmark, health, matrices, sequences
from seqlab.config import Settings, get_settings
from seqlab.db.seed import seed_sample_sequences
from seqlab.db.session import create_db_engine, create_session_factory, init_db

REQUEST_ID_HEADER = "X-Request-ID"
STATIC_DIR = os.path.join("web", "dist")

logger = logging.getLogger(LOGGER_NAME)


async def _request_context(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """İsteğe kimlik atar, loglar ve beklenmeyen hataları 500'e çevirir."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    started = monotonic()
    context = {"request_id": request_id, "method": request.method, "path": request.url.path}
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Beklenmeyen hata", extra=context)
        response = error_response(request, 500, "internal_error", "Beklenmeyen bir hata oluştu.")
    response.headers[REQUEST_ID_HEADER] = request_id
    logger.info(
        "İstek tamamlandı",
        extra={
            **context,
            "status": response.status_code,
            "duration_ms": round((monotonic() - started) * 1000, 2),
        },
    )
    return response


def create_app(settings: Settings | None = None, static_dir: str = STATIC_DIR) -> FastAPI:
    """FastAPI uygulamasını kurar.

    Args:
        settings: Ayarlar; verilmezse ortamdan okunur.
        static_dir: Derlenmiş React varlıkları; dizin yoksa servis edilmez (ADR-06).

    Returns:
        Yapılandırılmış uygulama.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(settings.database_url)
        init_db(engine)
        app.state.session_factory = create_session_factory(engine)
        with app.state.session_factory() as db:
            seed_sample_sequences(db)
        app.state.started_at = monotonic()
        yield
        engine.dispose()

    app = FastAPI(title="SeqLab", version=settings.app_version, lifespan=lifespan)
    app.state.settings = settings

    app.middleware("http")(_request_context)
    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
    if origins:
        # Son eklenen ara katman en dıştadır; 500 yanıtları da CORS başlığı alır.
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST", "DELETE"],
            allow_headers=["Content-Type", SESSION_HEADER],
            expose_headers=[SESSION_HEADER, REQUEST_ID_HEADER, "Retry-After"],
        )
    register_error_handlers(app)

    for module in (health, align, analyses, benchmark, sequences, matrices):
        app.include_router(module.router)

    if os.path.exists(static_dir):
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
    return app
