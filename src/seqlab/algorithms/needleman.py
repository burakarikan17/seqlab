"""Needleman-Wunsch global hizalama (doğrusal boşluk cezası).

Yineleme bağıntısı (``g = gap_extend``, ``s`` ikame skoru)::

    F(i, 0) = i * g
    F(0, j) = j * g
    F(i, j) = max(F(i-1, j-1) + s(a_i, b_j),
                  F(i-1, j) + g,
                  F(i, j-1) + g)

Optimal skor ``F(n, m)``'dir. ``gap_open`` yok sayılır (ADR-07).

Karmaşıklık: zaman O(nm), bellek O(nm). Tam matris bilinçli olarak tutulur,
Hirschberg uygulanmaz (ADR-04). ``keep_matrix=False`` iken yalnızca iki skor
satırı ve hücre başına bir baytlık yön matrisi saklanır; bellek yine O(nm)'dir.
"""

from __future__ import annotations

from time import perf_counter

from seqlab.algorithms.scoring import (
    GAP_CHAR,
    Scorer,
    build_match_line,
    compute_statistics,
)
from seqlab.core.types import AlignedPair, AlignmentMode, AlignmentResult, ScoringScheme

# Değerler core.types.TracebackStep ile aynıdır.
_DIAG = 1
_UP = 2
_LEFT = 3


def align_global(
    seq1: str,
    seq2: str,
    scheme: ScoringScheme,
    *,
    keep_matrix: bool = True,
) -> AlignmentResult:
    """İki diziyi uçtan uca hizalar.

    Eşit skorlu yollarda öncelik sırası köşegen, yukarı, soldur.

    Args:
        seq1: Birinci dizi (doğrulanmış; matris satırlarına karşılık gelir).
        seq2: İkinci dizi (doğrulanmış; matris sütunlarına karşılık gelir).
        scheme: Skorlama şeması.
        keep_matrix: ``False`` ise skor matrisi döndürülmez.

    Returns:
        Hizalama sonucu. ``traceback_path`` ``(0, 0)``'dan ``(n, m)``'ye sıralıdır.
    """
    started = perf_counter()
    seq1, seq2 = seq1.upper(), seq2.upper()
    n, m = len(seq1), len(seq2)
    gap = scheme.gap_extend
    scorer = Scorer(scheme)
    score_of = scorer.score

    previous = [j * gap for j in range(m + 1)]
    matrix = [previous] if keep_matrix else None
    directions = [bytearray([_LEFT]) * (m + 1)]

    for i in range(1, n + 1):
        a = seq1[i - 1]
        current = [i * gap] * (m + 1)
        row = bytearray([_UP]) * (m + 1)
        for j in range(1, m + 1):
            best = previous[j - 1] + score_of(a, seq2[j - 1])
            step = _DIAG
            up = previous[j] + gap
            if up > best:
                best, step = up, _UP
            left = current[j - 1] + gap
            if left > best:
                best, step = left, _LEFT
            current[j] = best
            row[j] = step
        directions.append(row)
        if matrix is not None:
            matrix.append(current)
        previous = current

    aligned1: list[str] = []
    aligned2: list[str] = []
    i, j = n, m
    path = [(i, j)]
    while i or j:
        step = directions[i][j]
        if step == _DIAG:
            i, j = i - 1, j - 1
            aligned1.append(seq1[i])
            aligned2.append(seq2[j])
        elif step == _UP:
            i -= 1
            aligned1.append(seq1[i])
            aligned2.append(GAP_CHAR)
        else:
            j -= 1
            aligned1.append(GAP_CHAR)
            aligned2.append(seq2[j])
        path.append((i, j))
    path.reverse()

    top = "".join(reversed(aligned1))
    bottom = "".join(reversed(aligned2))
    pair = AlignedPair(top, bottom, build_match_line(top, bottom, scorer))
    return AlignmentResult(
        mode=AlignmentMode.GLOBAL,
        pair=pair,
        stats=compute_statistics(pair, previous[m], scorer, n, m),
        scoring=scheme,
        seq1_start=0,
        seq1_end=n,
        seq2_start=0,
        seq2_end=m,
        score_matrix=matrix,
        traceback_path=path,
        elapsed_ms=(perf_counter() - started) * 1000.0,
        cells_computed=n * m,
        metadata={"algorithm": "Needleman-Wunsch", "gap_model": "linear"},
    )
