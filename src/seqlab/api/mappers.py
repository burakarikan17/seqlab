"""Alan ve ORM nesnelerini yanıt şemalarına eşler (ADR-02)."""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime

from seqlab.api.schemas.alignment import (
    Alignment,
    AlignResponse,
    AnalysisDetail,
    AnalysisSummary,
    Matrix,
    Performance,
    Scoring,
    Statistics,
)
from seqlab.db.models import Analysis
from seqlab.services.alignment_service import AlignmentOutcome


def _utc(value: datetime) -> datetime:
    # SQLite saat dilimini saklamaz; kayıtlar UTC yazılır.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def align_response(
    outcome: AlignmentOutcome, include_matrix: bool, max_dimension: int
) -> AlignResponse:
    """Yeni hizalamanın yanıtını kurar."""
    result, stats, pair = outcome.result, outcome.result.stats, outcome.result.pair
    reason = None
    if not outcome.matrix_within_limit:
        reason = f"Dizilerden biri {max_dimension} karakterden uzun; matris gönderilmez."
    elif not include_matrix:
        reason = "Matris istenmedi (include_matrix=false)."
    return AlignResponse(
        analysis_id=outcome.analysis_id,
        mode=result.mode,
        sequence_type=outcome.sequence_type,
        alignment=Alignment(
            **asdict(pair),
            seq1_start=result.seq1_start,
            seq1_end=result.seq1_end,
            seq2_start=result.seq2_start,
            seq2_end=result.seq2_end,
        ),
        statistics=Statistics(
            score=stats.score,
            identity=stats.identity_pct,
            similarity=stats.similarity_pct,
            gap_count=stats.gap_count,
            alignment_length=stats.alignment_length,
            gap_percentage=stats.gap_pct,
            match_count=stats.match_count,
            mismatch_count=stats.mismatch_count,
            seq1_coverage=stats.seq1_coverage_pct,
            seq2_coverage=stats.seq2_coverage_pct,
        ),
        performance=Performance(elapsed_ms=result.elapsed_ms, cells_computed=result.cells_computed),
        scoring=Scoring(**asdict(result.scoring)),
        metadata=result.metadata,
        matrix=Matrix(
            included=result.score_matrix is not None,
            rows=outcome.rows,
            cols=outcome.cols,
            values=result.score_matrix,
            reason=reason,
        ),
        traceback_path=result.traceback_path if outcome.matrix_within_limit else None,
    )


def analysis_summary(analysis: Analysis) -> AnalysisSummary:
    """Geçmiş listesi satırı."""
    return AnalysisSummary(
        analysis_id=analysis.id,
        mode=analysis.mode,
        sequence_type=analysis.sequence_type,
        seq1_label=analysis.seq1_label,
        seq2_label=analysis.seq2_label,
        seq1_length=analysis.seq1_length,
        seq2_length=analysis.seq2_length,
        score=analysis.result.score,
        identity=analysis.result.identity_pct,
        created_at=_utc(analysis.created_at),
    )


def analysis_detail(analysis: Analysis) -> AnalysisDetail:
    """Kayıtlı analizin tam görünümü."""
    result, scheme = analysis.result, analysis.scoring_scheme
    return AnalysisDetail(
        analysis_id=analysis.id,
        mode=analysis.mode,
        sequence_type=analysis.sequence_type,
        alignment=Alignment.model_validate(result, from_attributes=True),
        statistics=Statistics(
            score=result.score,
            identity=result.identity_pct,
            similarity=result.similarity_pct,
            gap_count=result.gap_count,
            alignment_length=result.alignment_length,
            gap_percentage=result.gap_pct,
            match_count=result.match_count,
            mismatch_count=result.mismatch_count,
            seq1_coverage=result.seq1_coverage_pct,
            seq2_coverage=result.seq2_coverage_pct,
        ),
        performance=Performance(elapsed_ms=result.elapsed_ms, cells_computed=result.cells_computed),
        scoring=Scoring.model_validate(scheme, from_attributes=True),
        metadata=result.result_metadata,
        seq1_label=analysis.seq1_label,
        seq2_label=analysis.seq2_label,
        seq1_residues=analysis.seq1_residues,
        seq2_residues=analysis.seq2_residues,
        created_at=_utc(analysis.created_at),
    )
