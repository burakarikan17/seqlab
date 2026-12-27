"""Örnek dizi, dizi analizi ve matris şemaları."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from seqlab.core.types import SequenceType


class SampleSequence(BaseModel):
    """Hazır örnek dizi."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    accession: str
    organism: str
    sequence_type: SequenceType
    residues: str
    description: str


class SequenceAnalyzeRequest(BaseModel):
    """``POST /api/v1/sequences/analyze`` gövdesi."""

    model_config = ConfigDict(extra="forbid")

    sequence: str
    sequence_type: SequenceType | None = None


class SequenceStats(BaseModel):
    """Tek dizi özeti; ``gc_content`` proteinlerde ``null``'dır."""

    model_config = ConfigDict(from_attributes=True)

    label: str
    sequence_type: SequenceType
    length: int
    gc_content: float | None
    composition: dict[str, int]


class MatrixInfo(BaseModel):
    """Skorlama matrisi tanımı."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    description: str
    alphabet: list[str]
    affine_gap_open: int
    affine_gap_extend: int
    linear_gap_extend: int
