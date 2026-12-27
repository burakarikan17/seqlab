"""Hizalama uç noktası."""

from __future__ import annotations

from fastapi import APIRouter

from seqlab.api.dependencies import AppSettings, DbSession, SessionToken
from seqlab.api.mappers import align_response
from seqlab.api.schemas import AlignRequest, AlignResponse
from seqlab.services import alignment_service

router = APIRouter(prefix="/api/v1")


@router.post("/align", response_model=AlignResponse)
def create_alignment(
    body: AlignRequest, db: DbSession, settings: AppSettings, token: SessionToken
) -> AlignResponse:
    """İki diziyi hizalar ve sonucu kaydeder."""
    scoring = body.scoring.model_dump() if body.scoring else {}
    outcome = alignment_service.run_alignment(
        db,
        session_token=token,
        seq1=body.seq1,
        seq2=body.seq2,
        mode=body.mode,
        overrides=alignment_service.ScoringOverrides(**scoring),
        sequence_type=body.sequence_type,
        include_matrix=body.include_matrix,
        max_sequence_length=settings.max_sequence_length,
        max_matrix_dimension=settings.max_matrix_dimension,
        max_effective_cells=settings.max_effective_cells,
        large_alignment_cell_threshold=settings.large_alignment_cell_threshold,
        max_concurrent_heavy_requests=settings.max_concurrent_heavy_requests,
    )
    return align_response(outcome, body.include_matrix, settings.max_matrix_dimension)
