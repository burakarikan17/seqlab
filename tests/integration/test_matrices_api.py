"""``GET /api/v1/matrices`` testleri."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_matrisler(client: TestClient) -> None:
    response = client.get("/api/v1/matrices")
    matrices = {m["name"]: m for m in response.json()}
    assert response.status_code == 200
    assert set(matrices) == {"BLOSUM62", "PAM250", "EDNAFULL"}
    blosum = matrices["BLOSUM62"]
    assert "W" in blosum["alphabet"]
    assert (blosum["affine_gap_open"], blosum["affine_gap_extend"]) == (-12, -1)
    assert blosum["linear_gap_extend"] == -8
