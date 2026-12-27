"""Hizalama ve analiz şemaları."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from seqlab.core.types import AlignmentMode, SequenceType

_SCORE_LIMIT = 10_000


def _score_field() -> Any:
    return Field(default=None, ge=-_SCORE_LIMIT, le=_SCORE_LIMIT)


class ScoringParams(BaseModel):
    """İsteğe bağlı skorlama parametreleri."""

    model_config = ConfigDict(extra="forbid")

    matrix_name: str | None = None
    use_matrix: bool | None = None
    match_score: int | None = _score_field()
    mismatch_score: int | None = _score_field()
    gap_open: int | None = _score_field()
    gap_extend: int | None = _score_field()


class AlignRequest(BaseModel):
    """``POST /api/v1/align`` gövdesi."""

    model_config = ConfigDict(extra="forbid")

    seq1: str
    seq2: str
    mode: AlignmentMode
    sequence_type: SequenceType | None = None
    scoring: ScoringParams | None = None
    include_matrix: bool = False


class Alignment(BaseModel):
    """Hizalanmış diziler ve özgün dizideki konumları (0 tabanlı, bitiş hariç)."""

    aligned_seq1: str
    aligned_seq2: str
    match_line: str
    seq1_start: int
    seq1_end: int
    seq2_start: int
    seq2_end: int


class Statistics(BaseModel):
    """Hizalama istatistikleri; oranlar yüzdedir."""

    score: float
    identity: float
    similarity: float
    gap_count: int
    alignment_length: int
    gap_percentage: float
    match_count: int
    mismatch_count: int
    seq1_coverage: float
    seq2_coverage: float


class Performance(BaseModel):
    """Hesaplama maliyeti."""

    elapsed_ms: float
    cells_computed: int


class Matrix(BaseModel):
    """DP skor matrisi; gönderilmediyse ``reason`` nedenini açıklar."""

    included: bool
    rows: int
    cols: int
    values: list[list[float]] | None = None
    reason: str | None = None


class Scoring(BaseModel):
    """Uygulanan skorlama şeması."""

    matrix_name: str
    use_matrix: bool
    match_score: int
    mismatch_score: int
    gap_open: int
    gap_extend: int


class _AlignmentBody(BaseModel):
    analysis_id: uuid.UUID
    mode: AlignmentMode
    sequence_type: SequenceType
    alignment: Alignment
    statistics: Statistics
    performance: Performance
    scoring: Scoring
    metadata: dict[str, Any]


class AlignResponse(_AlignmentBody):
    """``POST /api/v1/align`` yanıtı."""

    matrix: Matrix
    traceback_path: list[tuple[int, int]] | None


class AnalysisDetail(_AlignmentBody):
    """Kayıtlı bir analizin tamamı; DP matrisi ve geri izleme yolu saklanmaz."""

    seq1_label: str
    seq2_label: str
    seq1_residues: str
    seq2_residues: str
    created_at: datetime


class AnalysisSummary(BaseModel):
    """Geçmiş listesindeki bir satır."""

    analysis_id: uuid.UUID
    mode: AlignmentMode
    sequence_type: SequenceType
    seq1_label: str
    seq2_label: str
    seq1_length: int
    seq2_length: int
    score: float
    identity: float
    created_at: datetime
