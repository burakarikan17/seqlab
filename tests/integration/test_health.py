"""Sağlık kontrolü, ara katman ve uygulama kurulumu testleri."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from seqlab.api.app import create_app
from seqlab.api.logging import JsonFormatter
from seqlab.config import Settings
from seqlab.services import alignment_service


def test_saglik(client: TestClient) -> None:
    response = client.get("/health")
    body = response.json()
    assert response.status_code == 200
    assert (body["status"], body["database"]) == ("ok", "connected")
    assert (body["version"], body["environment"]) == ("1.0.0", "test")
    assert body["uptime_seconds"] >= 0
    assert response.headers["X-Request-ID"]


def test_veritabani_erisilemezse_degraded(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(alignment_service, "database_is_available", lambda db: False)
    body = client.get("/health").json()
    assert (body["status"], body["database"]) == ("degraded", "unavailable")


def test_beklenmeyen_hata_ayrinti_sizdirmaz(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode() -> None:
        raise KeyError("gizli-ayrinti")

    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append
    logger = logging.getLogger("seqlab")
    logger.addHandler(handler)
    monkeypatch.setattr(alignment_service, "describe_matrices", explode)
    try:
        response = client.get("/api/v1/matrices")
    finally:
        logger.removeHandler(handler)

    body = response.json()
    assert response.status_code == 500
    assert body["error"] == "internal_error"
    assert "gizli" not in response.text
    assert body["request_id"] == response.headers["X-Request-ID"]
    error = next(r for r in records if r.levelname == "ERROR")
    assert error.request_id == body["request_id"]
    assert "gizli-ayrinti" in JsonFormatter().format(error)


def test_bilinmeyen_yol_ortak_bicim(client: TestClient) -> None:
    body = client.get("/api/v1/yok").json()
    assert set(body) == {"error", "message", "field", "request_id"}
    assert body["error"] == "not_found"


def test_statik_dosya_yoksa_cokmez(app: FastAPI, client: TestClient) -> None:
    assert client.get("/").status_code == 404


def test_statik_dosya_varsa_servis_edilir(settings: Settings, tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<h1>SeqLab</h1>", encoding="utf-8")
    with TestClient(create_app(settings, static_dir=str(tmp_path))) as client:
        assert "SeqLab" in client.get("/").text
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize(("origins", "allowed"), [("", None), ("http://a.test", "http://a.test")])
def test_cors_yalnizca_tanimliysa(
    settings: Settings, tmp_path: Path, origins: str, allowed: str | None
) -> None:
    configured = settings.model_copy(update={"cors_origins": origins})
    with TestClient(create_app(configured, static_dir=str(tmp_path / "yok"))) as client:
        response = client.get("/health", headers={"Origin": "http://a.test"})
    assert response.headers.get("access-control-allow-origin") == allowed
