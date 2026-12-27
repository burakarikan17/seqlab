"""Analiz geçmişi uç noktaları."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

OWNER = {"X-Session-Token": "sahip"}
STRANGER = {"X-Session-Token": "yabanci"}


def _create(client: TestClient) -> dict:
    body = {"seq1": ">a\nGATTACA", "seq2": ">b\nGATTTACA", "mode": "local"}
    return client.post("/api/v1/align", json=body, headers=OWNER).json()


def test_kalicilasir_ve_listelenir(client: TestClient) -> None:
    created = _create(client)
    listed = client.get("/api/v1/analyses", headers=OWNER).json()
    assert [a["analysis_id"] for a in listed] == [created["analysis_id"]]
    assert listed[0]["created_at"].endswith(("Z", "+00:00"))

    detail = client.get(f"/api/v1/analyses/{created['analysis_id']}", headers=OWNER).json()
    for key in ("alignment", "statistics", "performance", "scoring", "metadata"):
        assert detail[key] == created[key]
    assert detail["seq2_residues"] == "GATTTACA"


def test_sayfalama(client: TestClient) -> None:
    for _ in range(3):
        _create(client)
    page = client.get("/api/v1/analyses?limit=2&offset=2", headers=OWNER).json()
    assert len(page) == 1
    assert client.get("/api/v1/analyses?limit=0", headers=OWNER).status_code == 422


def test_baglantiyla_okunur(client: TestClient) -> None:
    created = _create(client)
    url = f"/api/v1/analyses/{created['analysis_id']}"
    for headers in (STRANGER, {}):
        response = client.get(url, headers=headers)
        assert response.status_code == 200
        assert response.json()["alignment"] == created["alignment"]
        assert "sahip" not in response.text  # sahibin belirteci sızmaz


def test_yalnizca_sahibi_siler(client: TestClient) -> None:
    url = f"/api/v1/analyses/{_create(client)['analysis_id']}"
    assert client.delete(url, headers=STRANGER).status_code == 404
    assert client.delete(url).status_code == 404  # belirteçsiz istek
    assert client.get(url).status_code == 200


def test_liste_yalnizca_kendi_analizleri(client: TestClient) -> None:
    mine = _create(client)["analysis_id"]
    body = {"seq1": "ACGT", "seq2": "ACGT", "mode": "global"}
    theirs = client.post("/api/v1/align", json=body, headers=STRANGER).json()["analysis_id"]

    for headers, expected in ((OWNER, [mine]), (STRANGER, [theirs]), ({}, [])):
        listed = client.get("/api/v1/analyses", headers=headers).json()
        assert [a["analysis_id"] for a in listed] == expected


def test_silme(client: TestClient) -> None:
    url = f"/api/v1/analyses/{_create(client)['analysis_id']}"
    deleted = client.delete(url, headers=OWNER)
    assert deleted.status_code == 204
    assert deleted.headers["X-Session-Token"] == "sahip"
    second = client.delete(url, headers=OWNER)
    assert second.status_code == 404
    assert second.json()["error"] == "not_found"


def test_olmayan_ve_bozuk_kimlik(client: TestClient) -> None:
    assert client.get(f"/api/v1/analyses/{uuid.uuid4()}", headers=OWNER).status_code == 404
    assert client.get("/api/v1/analyses/abc", headers=OWNER).status_code == 422
