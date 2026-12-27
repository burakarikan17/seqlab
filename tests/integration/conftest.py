"""Entegrasyon testleri için ortak fixture'lar."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from seqlab.api.app import create_app
from seqlab.config import IN_MEMORY_SQLITE_URL, Settings
from seqlab.db.session import create_db_engine, create_session_factory, init_db


@pytest.fixture
def db() -> Iterator[Session]:
    """Her test için boş, bellek içi SQLite veritabanı."""
    engine = create_db_engine("sqlite+pysqlite:///:memory:")
    init_db(engine)
    with create_session_factory(engine)() as session:
        yield session
    engine.dispose()


@pytest.fixture
def settings() -> Settings:
    """Ortamdan ve ``.env`` dosyasından yalıtılmış test ayarları."""
    return Settings(
        _env_file=None,
        database_url=IN_MEMORY_SQLITE_URL,
        environment="test",
        max_sequence_length=5000,
        max_matrix_dimension=200,
        cors_origins="",
    )


@pytest.fixture
def app(settings: Settings, tmp_path: Path) -> FastAPI:
    """Statik dosyasız test uygulaması."""
    return create_app(settings, static_dir=str(tmp_path / "yok"))


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """Lifespan çalıştırılmış test istemcisi."""
    with TestClient(app) as test_client:
        yield test_client
