"""Engine ve veritabanı oturumu fabrikaları."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from seqlab.config import get_settings
from seqlab.db.models import Base


def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
    # SQLite yabancı anahtarları varsayılan olarak denetlemez.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database_url: str) -> Engine:
    """Verilen adres için engine oluşturur.

    Args:
        database_url: SQLAlchemy bağlantı adresi.

    Returns:
        Engine. Bellek içi SQLite'ta tüm iş parçacıkları tek bağlantıyı paylaşır.
    """
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True)

    options: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
    if url.database in (None, "", ":memory:"):
        options["poolclass"] = StaticPool
    engine = create_engine(url, **options)
    event.listen(engine, "connect", _enable_foreign_keys)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Engine'e bağlı sessionmaker döndürür."""
    return sessionmaker(bind=engine, expire_on_commit=False)


@lru_cache
def get_engine() -> Engine:
    """``DATABASE_URL`` ayarından tek bir engine oluşturur."""
    return create_db_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Uygulamanın sessionmaker'ını döndürür."""
    return create_session_factory(get_engine())


def get_session() -> Iterator[Session]:
    """İstek başına bir oturum veren bağımlılık üreteci.

    Kaydetme işlemini repository yapar; hata halinde kapanışta geri alınır.
    """
    with get_session_factory()() as session:
        yield session


def init_db(engine: Engine | None = None) -> None:
    """Eksik tabloları oluşturur.

    Args:
        engine: Hedef engine; verilmezse ayarlardaki kullanılır.
    """
    Base.metadata.create_all(engine or get_engine())
