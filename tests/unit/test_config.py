"""config.Settings birim testleri."""

from __future__ import annotations

from pathlib import Path

import pytest

from seqlab.config import IN_MEMORY_SQLITE_URL, Settings, get_settings

ENV_EXAMPLE = Path(__file__).resolve().parents[2] / ".env.example"


def test_alanlar_env_example_ile_ayni() -> None:
    keys = {
        line.split("=", 1)[0].lower()
        for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    }
    assert set(Settings.model_fields) == keys


def test_veritabani_adresi_yoksa_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert Settings(_env_file=None).database_url == IN_MEMORY_SQLITE_URL


@pytest.mark.parametrize("prefix", ["postgres", "postgresql", "postgresql+psycopg"])
def test_postgresql_surucusu(monkeypatch: pytest.MonkeyPatch, prefix: str) -> None:
    monkeypatch.setenv("DATABASE_URL", f"{prefix}://u:p@h:5432/d")
    assert Settings(_env_file=None).database_url == "postgresql+psycopg://u:p@h:5432/d"


@pytest.mark.parametrize("value", [None, ""])
def test_uretimde_veritabani_zorunlu(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    if value is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", value)
    with pytest.raises(ValueError, match="DATABASE_URL tanımlanmalıdır"):
        Settings(_env_file=None)


@pytest.mark.parametrize("environment", ["development", "test"])
def test_uretim_disinda_sqlite(monkeypatch: pytest.MonkeyPatch, environment: str) -> None:
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert Settings(_env_file=None).database_url == IN_MEMORY_SQLITE_URL


def test_ayarlar_onbelleklenir() -> None:
    assert get_settings() is get_settings()
