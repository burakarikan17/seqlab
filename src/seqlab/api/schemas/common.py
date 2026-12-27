"""Ortak şemalar."""

from __future__ import annotations

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Tüm hataların ortak biçimi."""

    error: str
    message: str
    field: str | None = None
    request_id: str
