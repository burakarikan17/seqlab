"""Skorlama matrisleri."""

from __future__ import annotations

from fastapi import APIRouter

from seqlab.api.schemas import MatrixInfo
from seqlab.services import alignment_service

router = APIRouter(prefix="/api/v1")


@router.get("/matrices", response_model=list[MatrixInfo])
def matrices() -> list[MatrixInfo]:
    """Kullanılabilir matrisler, alfabeleri ve varsayılan boşluk cezaları."""
    return [MatrixInfo.model_validate(m) for m in alignment_service.describe_matrices()]
