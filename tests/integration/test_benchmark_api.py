"""``POST /api/v1/benchmark`` testleri."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from seqlab.api.app import create_app
from seqlab.config import Settings
from seqlab.core.types import AlignmentMode
from seqlab.db.models import BenchmarkRun
from seqlab.services import alignment_service, benchmark_service
from seqlab.services.limits import ResourceBusyError, heavy_request_slot

URL = "/api/v1/benchmark"


def _body(**overrides: object) -> dict:
    return {"modes": ["global"], "lengths": [20, 40], "repetitions": 2} | overrides


def _runs(app: FastAPI) -> list[BenchmarkRun]:
    with app.state.session_factory() as db:
        return list(db.scalars(select(BenchmarkRun)))


def test_her_mod_ve_uzunluk_icin_olcum(client: TestClient) -> None:
    modes = [mode.value for mode in AlignmentMode]
    response = client.post(URL, json=_body(modes=modes, lengths=[60, 30, 30]))
    data = response.json()

    assert response.status_code == 200
    assert data["lengths"] == [30, 60]
    assert [series["mode"] for series in data["series"]] == modes
    for series in data["series"]:
        assert [point["length"] for point in series["points"]] == [30, 60]
        for point in series["points"]:
            assert point["cells_computed"] > 0
            assert point["mean_elapsed_ms"] > 0
            assert point["cells_per_ms"] > 0
            assert point["stddev_ms"] >= 0


def test_sureler_uzunlukla_artar(client: TestClient) -> None:
    data = client.post(URL, json=_body(lengths=[40, 160, 640])).json()
    times = [point["mean_elapsed_ms"] for point in data["series"][0]["points"]]
    assert times[0] < times[1] < times[2]


@pytest.mark.parametrize(
    ("overrides", "status", "field"),
    [
        ({"lengths": [10, 11, 12, 13, 14, 15]}, 400, "lengths"),
        ({"lengths": [1501]}, 400, "lengths"),
        ({"repetitions": 6}, 400, "repetitions"),
        ({"modes": ["global"] * 6}, 400, "modes"),
        ({"modes": ["global_affine"], "lengths": [1500], "repetitions": 5}, 413, None),
    ],
    ids=["uzunluk-sayisi", "uzunluk", "tekrar", "mod-sayisi", "toplam-hucre"],
)
def test_sinir_asimi(
    app: FastAPI,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    overrides: dict,
    status: int,
    field: str | None,
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise AssertionError("sınır aşımında hizalama yapılmamalı")

    monkeypatch.setattr(benchmark_service, "align", fail)
    response = client.post(URL, json=_body(**overrides))
    assert response.status_code == status
    assert response.json()["field"] == field
    assert _runs(app) == []


@pytest.mark.parametrize(
    "overrides", [{"modes": []}, {"lengths": [0]}, {"repetitions": 0}, {"modes": ["x"]}]
)
def test_bozuk_istek_422(client: TestClient, overrides: dict) -> None:
    assert client.post(URL, json=_body(**overrides)).status_code == 422


def test_ayni_seed_ayni_diziler(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, str]] = []
    original = benchmark_service.align

    def spy(mode, seq1, seq2, scheme, **kwargs):
        seen.append((seq1, seq2))
        assert kwargs == {"keep_matrix": False}
        return original(mode, seq1, seq2, scheme, **kwargs)

    monkeypatch.setattr(benchmark_service, "align", spy)
    for seed in (7, 7, 8):
        client.post(URL, json=_body(lengths=[50], repetitions=1, seed=seed))
    assert seen[0] == seen[1] != seen[2]


def test_olcumler_kaydedilir(app: FastAPI, client: TestClient) -> None:
    client.post(URL, json=_body(modes=["global", "local"]))
    runs = _runs(app)
    assert sorted((run.mode, run.sequence_length) for run in runs) == [
        ("global", 20),
        ("global", 40),
        ("local", 20),
        ("local", 40),
    ]
    assert all(run.repetitions == 2 and run.analysis_id is None for run in runs)


def test_iki_buyuk_hizalama_calisirken_429(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Eşzamanlı yazım için bellek içi tek bağlantı yerine dosya veritabanı.
    configured = settings.model_copy(
        update={
            "database_url": f"sqlite:///{(tmp_path / 'es.db').as_posix()}",
            "large_alignment_cell_threshold": 0,
        }
    )
    original = alignment_service.align
    started = threading.Semaphore(0)
    gates = {"ACGT": threading.Event(), "GGCC": threading.Event()}

    def blocking(mode, seq1, seq2, scheme, **kwargs):
        started.release()
        assert gates[seq1].wait(timeout=10)
        return original(mode, seq1, seq2, scheme, **kwargs)

    monkeypatch.setattr(alignment_service, "align", blocking)
    with (
        TestClient(create_app(configured, static_dir=str(tmp_path / "yok"))) as client,
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        running = {
            seq: pool.submit(
                client.post, "/api/v1/align", json={"seq1": seq, "seq2": seq, "mode": "global"}
            )
            for seq in gates
        }
        try:
            assert started.acquire(timeout=10) and started.acquire(timeout=10)
            busy = client.post(URL, json=_body())
        finally:
            # Sırayla bırakılır; aynı skorlama şeması aynı anda eklenmesin.
            for seq, gate in gates.items():
                gate.set()
                assert running[seq].result(timeout=10).status_code == 200
        after = client.post(URL, json=_body())

    assert busy.status_code == 429
    assert busy.json()["error"] == "server_busy"
    assert int(busy.headers["Retry-After"]) > 0
    assert after.status_code == 200


def test_benchmark_havuzdan_yer_alir(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    original = benchmark_service.align
    statuses: list[int] = []

    def probe(mode, seq1, seq2, scheme, **kwargs):
        # Benchmark sürerken havuzda yalnızca bir yer kalmış olmalı.
        with heavy_request_slot(2):
            try:
                with heavy_request_slot(2):
                    statuses.append(200)
            except ResourceBusyError:
                statuses.append(429)
        return original(mode, seq1, seq2, scheme, **kwargs)

    monkeypatch.setattr(benchmark_service, "align", probe)
    assert client.post(URL, json=_body(lengths=[20], repetitions=1)).status_code == 200
    assert statuses == [429]


def test_ikinci_benchmark_429(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    original = benchmark_service.align
    started, release = threading.Event(), threading.Event()

    def blocking(mode, seq1, seq2, scheme, **kwargs):
        started.set()
        assert release.wait(timeout=10)
        return original(mode, seq1, seq2, scheme, **kwargs)

    monkeypatch.setattr(benchmark_service, "align", blocking)
    body = _body(lengths=[20], repetitions=1)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, URL, json=body)
        try:
            assert started.wait(timeout=10)
            second = client.post(URL, json=body)  # ortak havuzda hâlâ bir yer var
        finally:
            release.set()
        assert first.result(timeout=10).status_code == 200

    assert second.status_code == 429
    assert "benchmark" in second.json()["message"]
    assert int(second.headers["Retry-After"]) > 0
    # Reddedilen istek havuzdaki yeri iade etmiş olmalı.
    with heavy_request_slot(2), heavy_request_slot(2):
        pass
    assert client.post(URL, json=body).status_code == 200
