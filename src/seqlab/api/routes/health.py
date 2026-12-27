"""Sağlık kontrolü."""

from __future__ import annotations

from time import monotonic

from fastapi import APIRouter, Request

from seqlab.api.dependencies import AppSettings, DbSession
from seqlab.services import alignment_service

router = APIRouter()


@router.get("/health")
def health(request: Request, db: DbSession, settings: AppSettings) -> dict[str, str | float]:
    """Sürüm, çalışma süresi, veritabanı durumu ve ortam adı.

    Veritabanı erişilemese de 200 döner; durum ``degraded`` olur.
    """
    connected = alignment_service.database_is_available(db)
    return {
        "status": "ok" if connected else "degraded",
        "version": settings.app_version,
        "environment": settings.environment,
        "uptime_seconds": round(monotonic() - request.app.state.started_at, 3),
        "database": "connected" if connected else "unavailable",
    }
