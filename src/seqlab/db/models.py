"""ORM modelleri (bkz. ``docs/02_ARCHITECTURE.md``, veritabanı şeması)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(UTC)


def _timestamp() -> Mapped[datetime]:
    # Python varsayılanı mikrosaniye verir; SQLite'ın CURRENT_TIMESTAMP'i saniye
    # çözünürlüklü olduğundan "en yeni önce" sıralamasına yetmez.
    return mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())


class Base(DeclarativeBase):
    """Tüm modellerin tabanı."""


class UserSession(Base):
    """Kimliksiz tarayıcı oturumu."""

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    token: Mapped[str] = mapped_column(String(), unique=True)
    created_at: Mapped[datetime] = _timestamp()
    last_seen_at: Mapped[datetime] = _timestamp()

    analyses: Mapped[list[Analysis]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ScoringSchemeRecord(Base):
    """Normalleştirilmiş skorlama şeması."""

    __tablename__ = "scoring_schemes"
    __table_args__ = (
        UniqueConstraint(
            "matrix_name",
            "use_matrix",
            "match_score",
            "mismatch_score",
            "gap_open",
            "gap_extend",
            name="uq_scoring_scheme_parameters",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    matrix_name: Mapped[str] = mapped_column(String(32))
    use_matrix: Mapped[bool]
    match_score: Mapped[int]
    mismatch_score: Mapped[int]
    gap_open: Mapped[int]
    gap_extend: Mapped[int]

    analyses: Mapped[list[Analysis]] = relationship(back_populates="scoring_scheme")


class SampleSequence(Base):
    """Hazır örnek dizi."""

    __tablename__ = "sample_sequences"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(), unique=True)
    accession: Mapped[str] = mapped_column(String())
    organism: Mapped[str] = mapped_column(String())
    sequence_type: Mapped[str] = mapped_column(String(16))
    residues: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(String())

    analyses: Mapped[list[Analysis]] = relationship(back_populates="sample_sequence")


class Analysis(Base):
    """Tek bir hizalama isteği."""

    __tablename__ = "analyses"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), index=True
    )
    scoring_scheme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("scoring_schemes.id"))
    sample_sequence_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sample_sequences.id", ondelete="SET NULL")
    )
    mode: Mapped[str] = mapped_column(String(32))
    seq1_label: Mapped[str] = mapped_column(String())
    seq2_label: Mapped[str] = mapped_column(String())
    seq1_residues: Mapped[str] = mapped_column(Text)
    seq2_residues: Mapped[str] = mapped_column(Text)
    sequence_type: Mapped[str] = mapped_column(String(16))
    seq1_length: Mapped[int]
    seq2_length: Mapped[int]
    created_at: Mapped[datetime] = _timestamp()

    session: Mapped[UserSession] = relationship(back_populates="analyses")
    scoring_scheme: Mapped[ScoringSchemeRecord] = relationship(back_populates="analyses")
    sample_sequence: Mapped[SampleSequence | None] = relationship(back_populates="analyses")
    result: Mapped[AlignmentResultRecord | None] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    # Ölçümler analizden bağımsız değer taşır; analiz silinince bağlantı boşaltılır.
    benchmark_runs: Mapped[list[BenchmarkRun]] = relationship(back_populates="analysis")


class AlignmentResultRecord(Base):
    """Bir analizin hizalama çıktısı (bire bir). DP matrisi saklanmaz."""

    __tablename__ = "alignment_results"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analyses.id", ondelete="CASCADE"), unique=True
    )
    score: Mapped[float]
    identity_pct: Mapped[float]
    similarity_pct: Mapped[float]
    gap_pct: Mapped[float]
    seq1_coverage_pct: Mapped[float]
    seq2_coverage_pct: Mapped[float]
    match_count: Mapped[int]
    mismatch_count: Mapped[int]
    gap_count: Mapped[int]
    alignment_length: Mapped[int]
    aligned_seq1: Mapped[str] = mapped_column(Text)
    aligned_seq2: Mapped[str] = mapped_column(Text)
    match_line: Mapped[str] = mapped_column(Text)
    seq1_start: Mapped[int]
    seq1_end: Mapped[int]
    seq2_start: Mapped[int]
    seq2_end: Mapped[int]
    elapsed_ms: Mapped[float]
    cells_computed: Mapped[int] = mapped_column(BigInteger)
    # "metadata" adı SQLAlchemy'de ayrılmıştır; sütun adı ERD'deki gibi kalır.
    result_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSON().with_variant(JSONB, "postgresql"), default=dict
    )

    analysis: Mapped[Analysis] = relationship(back_populates="result")


class BenchmarkRun(Base):
    """Bir mod ve uzunluk için süre ölçümü."""

    __tablename__ = "benchmark_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("analyses.id", ondelete="SET NULL")
    )
    mode: Mapped[str] = mapped_column(String(32))
    sequence_length: Mapped[int]
    repetitions: Mapped[int]
    mean_elapsed_ms: Mapped[float]
    stddev_ms: Mapped[float]
    cells_computed: Mapped[int] = mapped_column(BigInteger)
    cells_per_ms: Mapped[float]
    created_at: Mapped[datetime] = _timestamp()

    analysis: Mapped[Analysis | None] = relationship(back_populates="benchmark_runs")
