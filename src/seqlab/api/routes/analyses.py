"""Analiz uç noktaları. Listeleme ve silme oturuma bağlıdır, okuma değildir (ADR-09)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from seqlab.api.dependencies import DbSession, SessionToken
from seqlab.api.mappers import analysis_detail, analysis_summary
from seqlab.api.schemas import AnalysisDetail, AnalysisSummary
from seqlab.services import alignment_service

router = APIRouter(prefix="/api/v1/analyses")


@router.get("", response_model=list[AnalysisSummary])
def list_analyses(
    db: DbSession,
    token: SessionToken,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AnalysisSummary]:
    """Oturumun analizlerini en yeniden eskiye döndürür."""
    records = alignment_service.list_analyses(db, token, limit, offset)
    return [analysis_summary(record) for record in records]


@router.get("/{analysis_id}", response_model=AnalysisDetail)
def get_analysis(analysis_id: uuid.UUID, db: DbSession) -> AnalysisDetail:
    """Tek analizin tam sonucu; bağlantıya sahip herkes okuyabilir."""
    record = alignment_service.get_analysis(db, analysis_id)
    if record is None:
        raise HTTPException(404)
    return analysis_detail(record)


@router.delete("/{analysis_id}", status_code=204, response_model=None)
def delete_analysis(analysis_id: uuid.UUID, db: DbSession, token: SessionToken) -> None:
    """Analizi siler."""
    if not alignment_service.delete_analysis(db, analysis_id, token):
        raise HTTPException(404)
