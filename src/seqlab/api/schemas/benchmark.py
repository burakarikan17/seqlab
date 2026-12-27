"""Benchmark şemaları."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from seqlab.core.types import AlignmentMode


class BenchmarkRequest(BaseModel):
    """``POST /api/v1/benchmark`` gövdesi. Üst sınırlar ayarlardan uygulanır (400)."""

    model_config = ConfigDict(extra="forbid")

    modes: list[AlignmentMode] = Field(min_length=1, max_length=100)
    lengths: list[Annotated[int, Field(ge=1)]] = Field(min_length=1, max_length=100)
    repetitions: int = Field(default=3, ge=1)
    seed: int = 42


class BenchmarkPoint(BaseModel):
    """Tek ölçüm noktası."""

    model_config = ConfigDict(from_attributes=True)

    length: int
    mean_elapsed_ms: float
    stddev_ms: float
    cells_computed: int
    cells_per_ms: float


class BenchmarkSeries(BaseModel):
    """Grafikte bir çizgi."""

    model_config = ConfigDict(from_attributes=True)

    mode: AlignmentMode
    points: list[BenchmarkPoint]


class BenchmarkResponse(BaseModel):
    """Benchmark sonucu."""

    model_config = ConfigDict(from_attributes=True)

    lengths: list[int]
    repetitions: int
    seed: int
    series: list[BenchmarkSeries]
