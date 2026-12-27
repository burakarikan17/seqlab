"""``POST /api/v1/align`` testleri."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from seqlab.core.types import AlignmentMode
from seqlab.services import alignment_service
from seqlab.services.limits import heavy_request_slot

URL = "/api/v1/align"


def _body(**overrides: object) -> dict:
    return {"seq1": ">a\nGATTACA", "seq2": ">b\nGATTTACA", "mode": "global"} | overrides


def test_dokumandaki_ornek(client: TestClient) -> None:
    body = {
        "seq1": ">human_HBA\nMVLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHF",
        "seq2": ">mouse_HBA\nMVLSGEDKSNIKAAWGKIGGHGAEYGAEALERMFASFPTTKTYFPHF",
        "mode": "global_affine",
        "scoring": {
            "matrix_name": "BLOSUM62",
            "use_matrix": True,
            "gap_open": -11,
            "gap_extend": -1,
        },
        "include_matrix": True,
    }
    response = client.post(URL, json=body)
    data = response.json()

    assert response.status_code == 200
    assert data["analysis_id"]
    assert data["mode"] == "global_affine"
    assert {"aligned_seq1", "aligned_seq2", "match_line"} <= set(data["alignment"])
    assert {"score", "identity", "similarity", "gap_count", "alignment_length"} <= set(
        data["statistics"]
    )
    assert data["performance"]["cells_computed"] == 3 * 47 * 47
    assert data["statistics"]["alignment_length"] == 47
    assert data["scoring"]["gap_open"] == -11
    assert (data["matrix"]["rows"], data["matrix"]["cols"]) == (48, 48)
    assert data["traceback_path"][0] == [0, 0]


@pytest.mark.parametrize("mode", list(AlignmentMode))
def test_bes_mod(client: TestClient, mode: AlignmentMode) -> None:
    response = client.post(URL, json=_body(mode=mode.value))
    assert response.status_code == 200
    assert response.json()["mode"] == mode.value


def test_matris_istege_bagli(client: TestClient) -> None:
    included = client.post(URL, json=_body(include_matrix=True)).json()["matrix"]
    assert included["included"] is True
    assert len(included["values"]) == 8
    assert len(included["values"][0]) == 9

    omitted = client.post(URL, json=_body()).json()
    assert omitted["matrix"]["included"] is False
    assert omitted["matrix"]["values"] is None
    assert "include_matrix" in omitted["matrix"]["reason"]
    assert omitted["traceback_path"]


@pytest.mark.parametrize(("length", "included"), [(200, True), (201, False)])
def test_matris_boyut_siniri(client: TestClient, length: int, included: bool) -> None:
    body = _body(seq1="A" * length, seq2="ACGT", include_matrix=True)
    data = client.post(URL, json=body).json()
    assert data["matrix"]["included"] is included
    assert (data["traceback_path"] is not None) is included
    if not included:
        assert "200" in data["matrix"]["reason"]


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"seq1": "ACGTXZ", "sequence_type": "dna"}, "seq1"),
        ({"seq2": "ACG!T"}, "seq2"),
        ({"seq2": ">bos"}, "seq2"),
        ({"seq1": ">a\nAC\n>b\nGT"}, "seq1"),
    ],
)
def test_gecersiz_dizi_400(client: TestClient, overrides: dict, field: str) -> None:
    response = client.post(URL, json=_body(**overrides))
    assert response.status_code == 400
    assert response.json()["error"] == "validation_error"
    assert response.json()["field"] == field


def test_cok_uzun_dizi_413(client: TestClient) -> None:
    response = client.post(URL, json=_body(seq2="A" * 5001))
    assert response.status_code == 413
    assert response.json()["field"] == "seq2"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"content": "{bozuk", "headers": {"Content-Type": "application/json"}},
        {"json": {"seq1": "ACGT"}},
        {"json": _body(mode="semi_global")},
        {"json": _body(scoring={"gap_opne": -1})},
        {"json": _body(scoring={"gap_open": -(10**12)})},
    ],
)
def test_bozuk_govde_422(client: TestClient, kwargs: dict) -> None:
    response = client.post(URL, **kwargs)
    assert response.status_code == 422
    assert response.json()["error"] == "schema_error"


@pytest.mark.parametrize(
    ("scoring", "error"),
    [
        ({"matrix_name": "BLOSUM99"}, "unknown_matrix"),
        ({"matrix_name": "BLOSUM62"}, "validation_error"),  # DNA ile protein matrisi
        ({"matrix_name": "simple", "use_matrix": True}, "validation_error"),
        ({"gap_extend": 1}, "validation_error"),
    ],
)
def test_tutarsiz_skorlama_400(client: TestClient, scoring: dict, error: str) -> None:
    response = client.post(URL, json=_body(scoring=scoring))
    assert response.status_code == 400
    assert response.json()["error"] == error


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({}, ("EDNAFULL", True, -5)),
        ({"mode": "global_affine"}, ("EDNAFULL", True, -1)),
        ({"scoring": {"use_matrix": False}}, ("simple", False, -2)),
        ({"scoring": {"match_score": 3}}, ("simple", False, -2)),
        ({"seq1": "MVLSPADK", "seq2": "MVLSGEDK"}, ("BLOSUM62", True, -8)),
        (
            {"seq1": "MVLSPADK", "seq2": "MVLSGEDK", "scoring": {"matrix_name": "pam250"}},
            ("PAM250", True, -8),
        ),
    ],
)
def test_varsayilan_skorlama(client: TestClient, overrides: dict, expected: tuple) -> None:
    scoring = client.post(URL, json=_body(**overrides)).json()["scoring"]
    assert (scoring["matrix_name"], scoring["use_matrix"], scoring["gap_extend"]) == expected


def test_oturum_belirteci(client: TestClient) -> None:
    generated = client.post(URL, json=_body()).headers["X-Session-Token"]
    assert generated
    echoed = client.post(URL, json=_body(), headers={"X-Session-Token": "benim"})
    assert echoed.headers["X-Session-Token"] == "benim"


def _sized(length: int, mode: str) -> dict:
    return _body(seq1="A" * length, seq2="C" * length, mode=mode)


@pytest.mark.parametrize("mode", ["global_affine", "local_affine"])
def test_tavani_asan_afin_istek_413(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise AssertionError("tavan aşımında hizalama başlamamalı")

    monkeypatch.setattr(alignment_service, "align", fail)
    response = client.post(URL, json=_sized(3200, mode))
    message = response.json()["message"]

    assert response.status_code == 413
    assert response.json()["error"] == "too_many_cells"
    assert "30.720.000" in message and "30.000.000" in message
    assert "global veya local" in message and "kısaltın" in message


def test_ayni_boyutta_dogrusal_istek_gecer(app: FastAPI, client: TestClient) -> None:
    app.state.settings.max_effective_cells = 20_000
    assert client.post(URL, json=_sized(100, "global_affine")).status_code == 413
    assert client.post(URL, json=_sized(100, "global")).status_code == 200


def test_buyuk_hizalama_siniri_429(app: FastAPI, client: TestClient) -> None:
    app.state.settings.large_alignment_cell_threshold = 5_000
    large, small = _sized(100, "global"), _sized(50, "global")

    with heavy_request_slot(2):
        assert client.post(URL, json=large).status_code == 200  # ikinci yuva boş
        with heavy_request_slot(2):
            response = client.post(URL, json=large)
            assert client.post(URL, json=small).status_code == 200  # küçükler etkilenmez

    assert response.status_code == 429
    assert response.json()["error"] == "server_busy"
    assert int(response.headers["Retry-After"]) > 0
    assert client.post(URL, json=large).status_code == 200


def test_hata_sonrasi_yuva_bosalir(
    app: FastAPI, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.state.settings.large_alignment_cell_threshold = 0
    app.state.settings.max_concurrent_heavy_requests = 1
    original = alignment_service.align

    def explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("patladı")

    monkeypatch.setattr(alignment_service, "align", explode)
    assert client.post(URL, json=_body()).status_code == 500
    monkeypatch.setattr(alignment_service, "align", original)
    assert client.post(URL, json=_body()).status_code == 200
