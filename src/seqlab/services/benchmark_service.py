"""Algoritmaların artan dizi uzunluğunda süre ölçümü (US-07, US-08).

Uç nokta herkese açık ve karesel iş yaptığından istek başına sert sınırlar
uygulanır; her koşum ortak ağır istek havuzundan bir yer alır (ADR-10). Ayrıca
aynı anda tek benchmark çalışır: eşzamanlı koşumlar birbirinin süresini şişirir.
"""

from __future__ import annotations

import random
import statistics
import threading
from dataclasses import dataclass

from sqlalchemy.orm import Session

from seqlab.algorithms import align
from seqlab.core.matrices import default_scheme
from seqlab.core.types import AlignmentMode, SequenceType
from seqlab.db import repository
from seqlab.services.alignment_service import InvalidParameterError
from seqlab.services.limits import (
    CellLimitError,
    ResourceBusyError,
    effective_cells,
    format_count,
    heavy_request_slot,
)

_ALPHABET = "ARNDCQEGHILKMFPSTWYV"
_MUTATION_RATE = 0.1

# Kaynak için değil, ölçümlerin karşılaştırılabilir kalması için.
_running = threading.Lock()


@dataclass(frozen=True, slots=True)
class BenchmarkLimits:
    """İstek başına üst sınırlar."""

    max_modes: int
    max_lengths: int
    max_length: int
    max_repetitions: int
    max_total_cells: int


@dataclass(frozen=True, slots=True)
class BenchmarkPoint:
    """Grafikte tek bir nokta."""

    length: int
    mean_elapsed_ms: float
    stddev_ms: float
    cells_computed: int
    cells_per_ms: float


@dataclass(frozen=True, slots=True)
class BenchmarkSeries:
    """Bir modun uzunluğa göre ölçümleri."""

    mode: AlignmentMode
    points: list[BenchmarkPoint]


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Benchmark koşumunun tamamı."""

    lengths: list[int]
    repetitions: int
    seed: int
    series: list[BenchmarkSeries]


def generate_pair(length: int, seed: int) -> tuple[str, str]:
    """Yinelenebilir bir protein çifti üretir.

    İkinci dizi birincinin %10 ikameli kopyasıdır. Bağımsız rastgele dizilerde
    heuristik çoğu kez tohum bulamaz ve ölçülecek iş kalmaz.
    """
    rng = random.Random(f"{seed}:{length}")
    first = "".join(rng.choices(_ALPHABET, k=length))
    second = "".join(
        rng.choice(_ALPHABET) if rng.random() < _MUTATION_RATE else residue for residue in first
    )
    return first, second


def _check_limits(
    modes: list[AlignmentMode], lengths: list[int], repetitions: int, limits: BenchmarkLimits
) -> None:
    distinct = set(lengths)
    if len(modes) > limits.max_modes:
        raise InvalidParameterError(f"En fazla {limits.max_modes} mod seçilebilir.", "modes")
    if len(distinct) > limits.max_lengths:
        raise InvalidParameterError(
            f"En fazla {limits.max_lengths} farklı uzunluk ölçülebilir.", "lengths"
        )
    if max(distinct) > limits.max_length:
        raise InvalidParameterError(f"Uzunluk en fazla {limits.max_length} olabilir.", "lengths")
    if repetitions > limits.max_repetitions:
        raise InvalidParameterError(
            f"Tekrar sayısı en fazla {limits.max_repetitions} olabilir.", "repetitions"
        )
    total = repetitions * sum(
        effective_cells(mode, length, length) for mode in set(modes) for length in distinct
    )
    if total > limits.max_total_cells:
        raise CellLimitError(
            f"Bu benchmark {format_count(total)} etkin hücre gerektiriyor; sınır "
            f"{format_count(limits.max_total_cells)}. Uzunlukları, mod sayısını veya "
            "tekrarı azaltın."
        )


def _measure(mode: AlignmentMode, length: int, repetitions: int, seed: int) -> BenchmarkPoint:
    seq1, seq2 = generate_pair(length, seed)
    scheme = default_scheme(SequenceType.PROTEIN, mode)
    results = [align(mode, seq1, seq2, scheme, keep_matrix=False) for _ in range(repetitions)]
    times = [result.elapsed_ms for result in results]
    mean = statistics.fmean(times)
    cells = results[0].cells_computed
    return BenchmarkPoint(
        length=length,
        mean_elapsed_ms=mean,
        stddev_ms=statistics.stdev(times) if repetitions > 1 else 0.0,
        cells_computed=cells,
        cells_per_ms=cells / mean if mean > 0 else 0.0,
    )


def run_benchmark(
    db: Session,
    modes: list[AlignmentMode],
    lengths: list[int],
    repetitions: int,
    seed: int,
    *,
    limits: BenchmarkLimits,
    max_concurrent_heavy_requests: int,
) -> BenchmarkReport:
    """Her (mod, uzunluk) çifti için süre ölçer ve ``benchmark_runs``'a yazar.

    Args:
        db: Veritabanı oturumu.
        modes: Ölçülecek modlar.
        lengths: Dizi uzunlukları; yinelenenler bir kez ölçülür.
        repetitions: Her ölçümün tekrar sayısı.
        seed: Dizi üretimi tohumu.
        limits: Üst sınırlar.
        max_concurrent_heavy_requests: Ortak ağır istek havuzunun büyüklüğü.

    Returns:
        Mod başına, uzunluğa göre artan noktalar.

    Raises:
        InvalidParameterError: İstek sınırlarından biri aşılırsa (hesap yapılmadan).
        CellLimitError: Toplam etkin hücre tavanı aşılırsa (hesap yapılmadan).
        ResourceBusyError: Ağır istek havuzunda yer yoksa veya başka benchmark sürüyorsa.
    """
    _check_limits(modes, lengths, repetitions, limits)
    ordered = sorted(set(lengths))
    # Sıra: önce ortak havuz, sonra tekli kilit.
    with heavy_request_slot(max_concurrent_heavy_requests):
        if not _running.acquire(blocking=False):
            raise ResourceBusyError("Şu anda başka bir benchmark çalışıyor; birazdan yineleyin.")
        try:
            series = []
            for mode in dict.fromkeys(modes):
                points = []
                for length in ordered:
                    point = _measure(mode, length, repetitions, seed)
                    repository.create_benchmark_run(
                        db,
                        mode=mode.value,
                        sequence_length=length,
                        repetitions=repetitions,
                        mean_elapsed_ms=point.mean_elapsed_ms,
                        stddev_ms=point.stddev_ms,
                        cells_computed=point.cells_computed,
                        cells_per_ms=point.cells_per_ms,
                    )
                    points.append(point)
                series.append(BenchmarkSeries(mode, points))
        finally:
            _running.release()
    return BenchmarkReport(ordered, repetitions, seed, series)
