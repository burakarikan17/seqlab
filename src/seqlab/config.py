"""Uygulama yapılandırması: ortam değişkenleri ve ``.env`` dosyası."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

IN_MEMORY_SQLITE_URL = "sqlite+pysqlite:///:memory:"


class Settings(BaseSettings):
    """``.env.example`` ile birebir aynı alanları taşıyan ayarlar."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = IN_MEMORY_SQLITE_URL
    environment: str = "development"
    log_level: str = "INFO"
    app_version: str = "1.0.0"
    max_sequence_length: int = 5000
    max_matrix_dimension: int = 200
    benchmark_max_modes: int = 5
    benchmark_max_lengths: int = 5
    benchmark_max_length: int = 1500
    benchmark_max_repetitions: int = 5
    max_effective_cells: int = 30_000_000
    max_concurrent_heavy_requests: int = 2
    large_alignment_cell_threshold: int = 4_000_000
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = ""

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Boş değeri SQLite'a düşürür, PostgreSQL adresine psycopg sürücüsünü ekler.

        Render'ın verdiği ``postgresql://`` adresi SQLAlchemy'de kurulu olmayan
        psycopg2 sürücüsünü seçer.
        """
        if not value.strip():
            return IN_MEMORY_SQLITE_URL
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @model_validator(mode="after")
    def _require_database_in_production(self) -> Settings:
        """Üretimde bellek içi veritabanına sessizce düşülmesini engeller."""
        is_production = self.environment.strip().lower() == "production"
        if is_production and self.database_url == IN_MEMORY_SQLITE_URL:
            raise ValueError(
                "ENVIRONMENT=production iken DATABASE_URL tanımlanmalıdır; aksi halde "
                "analiz geçmişi her yeniden başlatmada silinir."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Önbelleklenmiş ayar nesnesini döndürür."""
    return Settings()
