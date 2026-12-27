"""Örnek diziler ve tek dizi analizi."""

from __future__ import annotations

from fastapi import APIRouter

from seqlab.api.dependencies import AppSettings, DbSession
from seqlab.api.schemas import SampleSequence, SequenceAnalyzeRequest, SequenceStats
from seqlab.services import alignment_service

router = APIRouter(prefix="/api/v1/sequences")


@router.get("/samples", response_model=list[SampleSequence])
def samples(db: DbSession) -> list[SampleSequence]:
    """Hazır örnek dizi kütüphanesi."""
    return [SampleSequence.model_validate(s) for s in alignment_service.list_samples(db)]


@router.post("/analyze", response_model=SequenceStats)
def analyze(body: SequenceAnalyzeRequest, settings: AppSettings) -> SequenceStats:
    """Tek dizi için uzunluk, tür, GC yüzdesi ve kompozisyon."""
    summary = alignment_service.analyze_sequence(
        body.sequence, body.sequence_type, settings.max_sequence_length
    )
    return SequenceStats.model_validate(summary)
