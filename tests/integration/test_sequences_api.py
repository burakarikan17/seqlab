"""Örnek dizi ve tek dizi analizi uç noktaları."""

from __future__ import annotations

from fastapi.testclient import TestClient

ANALYZE = "/api/v1/sequences/analyze"


def test_ornekler_acilista_yuklenir(client: TestClient) -> None:
    samples = client.get("/api/v1/sequences/samples").json()
    assert len(samples) >= 6
    assert all(sample["residues"] and sample["accession"] for sample in samples)


def test_dna_analizi(client: TestClient) -> None:
    body = client.post(ANALYZE, json={"sequence": ">x\nGGCCAATT"}).json()
    assert body == {
        "label": "x",
        "sequence_type": "dna",
        "length": 8,
        "gc_content": 50.0,
        "composition": {"A": 2, "C": 2, "G": 2, "T": 2},
    }


def test_proteinde_gc_yok(client: TestClient) -> None:
    body = client.post(ANALYZE, json={"sequence": "MVLSPADK"}).json()
    assert (body["sequence_type"], body["gc_content"]) == ("protein", None)


def test_gecersiz_dizi(client: TestClient) -> None:
    response = client.post(ANALYZE, json={"sequence": "AC?GT"})
    assert response.status_code == 400
    assert response.json()["field"] == "sequence"
