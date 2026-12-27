"""Benchmark uç noktası."""

from __future__ import annotations

from fastapi import APIRouter

from seqlab.api.dependencies import AppSettings, DbSession
from seqlab.api.schemas import BenchmarkRequest, BenchmarkResponse
from seqlab.services import benchmark_service

router = APIRouter(prefix="/api/v1")


@router.post("/benchmark", response_model=BenchmarkResponse)
def benchmark(body: BenchmarkRequest, db: DbSession, settings: AppSettings) -> BenchmarkResponse:
    """Seçilen modlar için artan uzunlukta süre ölçümü."""
    limits = benchmark_service.BenchmarkLimits(
        max_modes=settings.benchmark_max_modes,
        max_lengths=settings.benchmark_max_lengths,
        max_length=settings.benchmark_max_length,
        max_repetitions=settings.benchmark_max_repetitions,
        max_total_cells=settings.max_effective_cells,
    )
    report = benchmark_service.run_benchmark(
        db,
        body.modes,
        body.lengths,
        body.repetitions,
        body.seed,
        limits=limits,
        max_concurrent_heavy_requests=settings.max_concurrent_heavy_requests,
    )
    return BenchmarkResponse.model_validate(report)
