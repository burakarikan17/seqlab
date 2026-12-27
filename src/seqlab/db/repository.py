"""Veri erişim fonksiyonları.

Yazan her genel fonksiyon kendi işlemini ``commit`` eder. Sorgular motordan
bağımsızdır (ADR-05).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Select, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from seqlab.core.types import AlignmentResult, ScoringScheme
from seqlab.db.models import (
    AlignmentResultRecord,
    Analysis,
    Base,
    BenchmarkRun,
    SampleSequence,
    ScoringSchemeRecord,
    UserSession,
)

_WITH_DETAILS = (selectinload(Analysis.result), selectinload(Analysis.scoring_scheme))


def _insert_or_recover[T: Base](db: Session, statement: Select[tuple[T]], record: T) -> T:
    """Kaydı ekler; eşzamanlı bir istek önce eklemişse onun kaydını döndürür.

    Raises:
        IntegrityError: Ekleme başarısız olduğu halde kayıt bulunamıyorsa.
    """
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(statement)
        if existing is None:
            raise
        return existing
    return record


def get_or_create_session(db: Session, token: str) -> UserSession:
    """Belirtece ait oturumu döndürür, yoksa oluşturur; son görülme zamanını günceller."""
    statement = select(UserSession).where(UserSession.token == token)
    record = db.scalar(statement)
    if record is None:
        return _insert_or_recover(db, statement, UserSession(token=token))
    record.last_seen_at = datetime.now(UTC)
    db.commit()
    return record


def get_or_create_scoring_scheme(db: Session, scheme: ScoringScheme) -> ScoringSchemeRecord:
    """Aynı parametreli şema kaydını döndürür, yoksa oluşturur."""
    parameters = {
        "matrix_name": scheme.matrix_name,
        "use_matrix": scheme.use_matrix,
        "match_score": scheme.match_score,
        "mismatch_score": scheme.mismatch_score,
        "gap_open": scheme.gap_open,
        "gap_extend": scheme.gap_extend,
    }
    statement = select(ScoringSchemeRecord).filter_by(**parameters)
    record = db.scalar(statement)
    if record is None:
        return _insert_or_recover(db, statement, ScoringSchemeRecord(**parameters))
    return record


def create_analysis(
    db: Session,
    *,
    session_token: str,
    result: AlignmentResult,
    seq1_label: str,
    seq2_label: str,
    seq1_residues: str,
    seq2_residues: str,
    sequence_type: str,
    sample_sequence_id: uuid.UUID | None = None,
) -> Analysis:
    """Analizi ve hizalama sonucunu kaydeder.

    Oturum ve skorlama şeması önce ayrı işlemlerde oluşturulur (yarış koşuluna karşı);
    analiz ile sonucu tek işlemde yazılır.

    Args:
        db: Veritabanı oturumu.
        session_token: Tarayıcı oturum belirteci.
        result: Hizalama sonucu; skor matrisi ve geri izleme yolu saklanmaz.
        seq1_label: Birinci dizinin etiketi.
        seq2_label: İkinci dizinin etiketi.
        seq1_residues: Birinci dizi.
        seq2_residues: İkinci dizi.
        sequence_type: ``dna``, ``rna`` veya ``protein``.
        sample_sequence_id: Kaynak örnek dizi (varsa).

    Returns:
        Kaydedilen analiz.
    """
    stats, pair = result.stats, result.pair
    session_record = get_or_create_session(db, session_token)
    scheme_record = get_or_create_scoring_scheme(db, result.scoring)
    analysis = Analysis(
        session=session_record,
        scoring_scheme=scheme_record,
        sample_sequence_id=sample_sequence_id,
        mode=result.mode.value,
        seq1_label=seq1_label,
        seq2_label=seq2_label,
        seq1_residues=seq1_residues,
        seq2_residues=seq2_residues,
        sequence_type=sequence_type,
        seq1_length=len(seq1_residues),
        seq2_length=len(seq2_residues),
        result=AlignmentResultRecord(
            score=stats.score,
            identity_pct=stats.identity_pct,
            similarity_pct=stats.similarity_pct,
            gap_pct=stats.gap_pct,
            seq1_coverage_pct=stats.seq1_coverage_pct,
            seq2_coverage_pct=stats.seq2_coverage_pct,
            match_count=stats.match_count,
            mismatch_count=stats.mismatch_count,
            gap_count=stats.gap_count,
            alignment_length=stats.alignment_length,
            aligned_seq1=pair.aligned_seq1,
            aligned_seq2=pair.aligned_seq2,
            match_line=pair.match_line,
            seq1_start=result.seq1_start,
            seq1_end=result.seq1_end,
            seq2_start=result.seq2_start,
            seq2_end=result.seq2_end,
            elapsed_ms=result.elapsed_ms,
            cells_computed=result.cells_computed,
            result_metadata=dict(result.metadata),
        ),
    )
    db.add(analysis)
    db.commit()
    return analysis


def list_analyses(
    db: Session, session_token: str, limit: int = 20, offset: int = 0
) -> list[Analysis]:
    """Oturumun analizlerini en yeniden eskiye sayfalı döndürür."""
    statement = (
        select(Analysis)
        .join(Analysis.session)
        .where(UserSession.token == session_token)
        .options(*_WITH_DETAILS)
        .order_by(Analysis.created_at.desc(), Analysis.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(statement))


def get_analysis(
    db: Session, analysis_id: uuid.UUID, session_token: str | None = None
) -> Analysis | None:
    """Analizi sonucu ve skorlama şemasıyla döndürür.

    Args:
        db: Veritabanı oturumu.
        analysis_id: Analiz kimliği.
        session_token: Verilirse yalnızca bu oturumun analizi döner.

    Returns:
        Analiz; yoksa veya başka oturuma aitse ``None``.
    """
    statement = select(Analysis).where(Analysis.id == analysis_id).options(*_WITH_DETAILS)
    if session_token is not None:
        statement = statement.join(Analysis.session).where(UserSession.token == session_token)
    return db.scalar(statement)


def delete_analysis(db: Session, analysis_id: uuid.UUID, session_token: str | None = None) -> bool:
    """Analizi ve sonucunu siler.

    Args:
        db: Veritabanı oturumu.
        analysis_id: Analiz kimliği.
        session_token: Verilirse yalnızca bu oturumun analizi silinir.

    Returns:
        Silindiyse ``True``; kayıt yoksa veya başka oturuma aitse ``False``.
    """
    analysis = get_analysis(db, analysis_id, session_token)
    if analysis is None:
        return False
    db.delete(analysis)
    db.commit()
    return True


def create_benchmark_run(
    db: Session,
    *,
    mode: str,
    sequence_length: int,
    repetitions: int,
    mean_elapsed_ms: float,
    stddev_ms: float,
    cells_computed: int,
    cells_per_ms: float,
    analysis_id: uuid.UUID | None = None,
) -> BenchmarkRun:
    """Bir benchmark ölçümünü kaydeder."""
    run = BenchmarkRun(
        analysis_id=analysis_id,
        mode=mode,
        sequence_length=sequence_length,
        repetitions=repetitions,
        mean_elapsed_ms=mean_elapsed_ms,
        stddev_ms=stddev_ms,
        cells_computed=cells_computed,
        cells_per_ms=cells_per_ms,
    )
    db.add(run)
    db.commit()
    return run


def ping(db: Session) -> None:
    """Veritabanı bağlantısını ``SELECT 1`` ile sınar."""
    db.execute(text("SELECT 1"))


def list_sample_sequences(db: Session) -> list[SampleSequence]:
    """Örnek dizileri ada göre sıralı döndürür."""
    return list(db.scalars(select(SampleSequence).order_by(SampleSequence.name)))


def get_sample_sequence(db: Session, name: str) -> SampleSequence | None:
    """Adı verilen örnek diziyi döndürür; yoksa ``None``."""
    return db.scalar(select(SampleSequence).where(SampleSequence.name == name))
