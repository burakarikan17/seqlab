"""db.repository ve db.seed entegrasyon testleri."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import event, func, inspect, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from seqlab.algorithms import align
from seqlab.core.sequence import validate_sequence
from seqlab.core.types import AlignmentMode, ScoringScheme, SequenceType
from seqlab.db import models, repository
from seqlab.db.seed import SAMPLE_SEQUENCES, seed_sample_sequences
from seqlab.db.session import create_db_engine, create_session_factory, init_db


def _create(db: Session, token: str = "t1", label: str = "a") -> models.Analysis:
    result = align(AlignmentMode.SEED_EXTEND, "GATTACA", "GATTTACA", ScoringScheme())
    return repository.create_analysis(
        db,
        session_token=token,
        result=result,
        seq1_label=label,
        seq2_label="b",
        seq1_residues="GATTACA",
        seq2_residues="GATTTACA",
        sequence_type="dna",
    )


def _count(db: Session, model: type[models.Base]) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _benchmark(db: Session, analysis_id: uuid.UUID | None = None) -> models.BenchmarkRun:
    return repository.create_benchmark_run(
        db,
        mode="global",
        sequence_length=100,
        repetitions=3,
        mean_elapsed_ms=4.2,
        stddev_ms=0.1,
        cells_computed=10_000,
        cells_per_ms=2380.0,
        analysis_id=analysis_id,
    )


def test_alti_tablo_olusur(db: Session) -> None:
    assert set(inspect(db.get_bind()).get_table_names()) == {
        "sessions",
        "analyses",
        "scoring_schemes",
        "alignment_results",
        "benchmark_runs",
        "sample_sequences",
    }


def test_postgresql_metadata_sutunu_jsonb() -> None:
    table = models.AlignmentResultRecord.__table__
    ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
    assert "metadata JSONB" in ddl


def test_oturum_bir_kez_olusur(db: Session) -> None:
    first = repository.get_or_create_session(db, "t1")
    # Saat çözünürlüğüne bağlı kalmamak için eski bir zaman verilir.
    seen = first.last_seen_at = datetime(2000, 1, 1, tzinfo=UTC)
    db.commit()
    second = repository.get_or_create_session(db, "t1")
    assert second.id == first.id
    assert second.last_seen_at.replace(tzinfo=UTC) > seen
    assert _count(db, models.UserSession) == 1


def test_skorlama_semasi_normallestirilir(db: Session) -> None:
    first = repository.get_or_create_scoring_scheme(db, ScoringScheme())
    second = repository.get_or_create_scoring_scheme(db, ScoringScheme())
    other = repository.get_or_create_scoring_scheme(db, ScoringScheme(gap_extend=-2))
    assert first.id == second.id != other.id
    assert _count(db, models.ScoringSchemeRecord) == 2


def test_analiz_ve_sonucu_kaydedilir(db: Session) -> None:
    analysis_id = _create(db).id
    db.expunge_all()

    analysis = repository.get_analysis(db, analysis_id)
    assert analysis.mode == "seed_extend"
    assert (analysis.seq1_length, analysis.seq2_length) == (7, 8)
    assert analysis.scoring_scheme.matrix_name == "simple"
    assert analysis.result.score > 0
    assert analysis.result.result_metadata["k"] == 3
    assert analysis.result.seq1_coverage_pct > 0


def test_olmayan_analiz(db: Session) -> None:
    assert repository.get_analysis(db, uuid.uuid4()) is None


def test_listeleme_filtreler_ve_sayfalar(db: Session) -> None:
    for day, label in enumerate(("bir", "iki", "üç"), start=1):
        _create(db, "t1", label).created_at = datetime(2026, 1, day, tzinfo=UTC)
    db.commit()
    _create(db, "t2", "yabancı")

    def labels(**kwargs: int) -> list[str]:
        return [a.seq1_label for a in repository.list_analyses(db, "t1", **kwargs)]

    assert labels() == ["üç", "iki", "bir"]
    assert labels(limit=2) == ["üç", "iki"]
    assert labels(limit=2, offset=2) == ["bir"]
    assert repository.list_analyses(db, "yok") == []
    assert _count(db, models.ScoringSchemeRecord) == 1


def test_silme_sonucu_da_siler_olcumu_korur(db: Session) -> None:
    analysis = _create(db)
    run = _benchmark(db, analysis.id)

    assert repository.delete_analysis(db, analysis.id) is True
    db.expire_all()
    assert _count(db, models.Analysis) == 0
    assert _count(db, models.AlignmentResultRecord) == 0
    assert db.get(models.BenchmarkRun, run.id).analysis_id is None
    assert _count(db, models.ScoringSchemeRecord) == 1


def test_olmayan_analizi_silme(db: Session) -> None:
    assert repository.delete_analysis(db, uuid.uuid4()) is False


def test_baska_oturum_erisemez_ve_silemez(db: Session) -> None:
    analysis = _create(db, "sahip")
    repository.get_or_create_session(db, "yabanci")

    assert repository.get_analysis(db, analysis.id, session_token="yabanci") is None
    assert repository.delete_analysis(db, analysis.id, session_token="yabanci") is False
    assert repository.get_analysis(db, analysis.id, session_token="sahip") is not None
    assert repository.delete_analysis(db, analysis.id, session_token="sahip") is True


def test_benchmark_analizsiz_kaydedilir(db: Session) -> None:
    run = _benchmark(db)
    assert run.analysis_id is None
    assert run.created_at is not None


def test_bire_bir_iliski_ihlal_edilemez(db: Session) -> None:
    analysis = _create(db)
    original = analysis.result
    columns = {
        column.key: getattr(original, column.key)
        for column in inspect(models.AlignmentResultRecord).column_attrs
        if column.key != "id"
    }
    db.add(models.AlignmentResultRecord(**columns))
    with pytest.raises(IntegrityError):
        db.flush()


def test_seed_idempotent(db: Session) -> None:
    assert seed_sample_sequences(db) == len(SAMPLE_SEQUENCES) >= 6
    assert seed_sample_sequences(db) == 0
    assert _count(db, models.SampleSequence) == len(SAMPLE_SEQUENCES)


def test_ornek_diziler_sorgulanir(db: Session) -> None:
    seed_sample_sequences(db)
    names = [sample.name for sample in repository.list_sample_sequences(db)]
    assert names == sorted(names)
    assert repository.get_sample_sequence(db, "İnsan hemoglobin alfa").accession == "P69905"
    assert repository.get_sample_sequence(db, "yok") is None


@pytest.mark.parametrize("sample", SAMPLE_SEQUENCES, ids=lambda s: s["accession"])
def test_ornek_dizi_gecerli(sample: dict[str, str]) -> None:
    assert all(sample.values())
    assert len(sample["residues"]) <= 300
    seq_type = SequenceType(sample["sequence_type"])
    assert validate_sequence(sample["residues"], seq_type) == sample["residues"]


def _rival_inserts_first(db_url: str, action) -> tuple:
    """``action``'ı, birinci oturum arama ile ekleme arasındayken rakip oturumda koşar."""
    engine = create_db_engine(db_url)
    init_db(engine)
    factory = create_session_factory(engine)
    first = factory()

    pending = [action]

    def insert_rival(*_: object) -> None:
        if pending:  # rakip yalnızca ilk eklemeden önce araya girer
            with factory() as rival:
                pending.pop()(rival)

    event.listen(first, "before_flush", insert_rival)
    return engine, first


@pytest.mark.parametrize(
    ("action", "model"),
    [
        (lambda db: repository.get_or_create_session(db, "t1"), models.UserSession),
        (
            lambda db: repository.get_or_create_scoring_scheme(db, ScoringScheme()),
            models.ScoringSchemeRecord,
        ),
    ],
    ids=["oturum", "sema"],
)
def test_es_zamanli_ekleme_kurtarilir(tmp_path: Path, action, model) -> None:
    ids: list[uuid.UUID] = []
    url = f"sqlite:///{(tmp_path / 'yaris.db').as_posix()}"
    engine, first = _rival_inserts_first(url, lambda rival: ids.append(action(rival).id))
    with first:
        assert action(first).id == ids[0]
        assert _count(first, model) == 1
    engine.dispose()


def test_es_zamanli_analiz_kaydi(tmp_path: Path) -> None:
    """API'nin kullandığı yol: iki istek aynı yeni oturum ve şemayla gelir."""
    url = f"sqlite:///{(tmp_path / 'yaris.db').as_posix()}"
    engine, first = _rival_inserts_first(url, _create)
    with first:
        _create(first)
        assert _count(first, models.Analysis) == 2
        assert _count(first, models.UserSession) == 1
        assert _count(first, models.ScoringSchemeRecord) == 1
    engine.dispose()


@pytest.mark.parametrize(
    "action",
    [
        lambda db: repository.get_or_create_session(db, "t1"),
        lambda db: repository.get_or_create_scoring_scheme(db, ScoringScheme()),
    ],
    ids=["oturum", "sema"],
)
def test_baska_butunluk_hatasi_yutulmaz(
    db: Session, monkeypatch: pytest.MonkeyPatch, action
) -> None:
    def fail() -> None:
        raise IntegrityError("INSERT", {}, Exception("başka kısıt"))

    monkeypatch.setattr(db, "commit", fail)
    with pytest.raises(IntegrityError):
        action(db)
