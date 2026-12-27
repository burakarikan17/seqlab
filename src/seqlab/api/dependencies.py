"""FastAPI bağımlılıkları."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, Request, Response
from sqlalchemy.orm import Session

from seqlab.config import Settings

SESSION_HEADER = "X-Session-Token"


def get_db(request: Request) -> Iterator[Session]:
    """Uygulamanın veritabanından istek başına bir oturum verir."""
    with request.app.state.session_factory() as session:
        yield session


def get_app_settings(request: Request) -> Settings:
    """Uygulamanın kurulduğu ayarları döndürür."""
    return request.app.state.settings


def get_session_token(
    response: Response,
    x_session_token: Annotated[str | None, Header(max_length=128)] = None,
) -> str:
    """İstemcinin oturum belirtecini döndürür; yoksa üretir ve yanıta yazar."""
    token = (x_session_token or "").strip() or str(uuid.uuid4())
    response.headers[SESSION_HEADER] = token
    return token


DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_app_settings)]
SessionToken = Annotated[str, Depends(get_session_token)]
