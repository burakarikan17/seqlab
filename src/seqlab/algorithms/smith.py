"""Smith-Waterman yerel hizalama (1981, doğrusal boşluk cezası).

Yineleme bağıntısı (``g = gap_extend``, ``s`` ikame skoru)::

    F(i, 0) = 0
    F(0, j) = 0
    F(i, j) = max(0,
                  F(i-1, j-1) + s(a_i, b_j),
                  F(i-1, j) + g,
                  F(i, j-1) + g)

Optimal skor ``max F(i, j)``'dir. ``gap_open`` yok sayılır (ADR-07).

Needleman-Wunsch'tan iki farkı vardır:

1. Hücre değeri hiçbir zaman negatif olmaz (``max`` içindeki ``0``).
2. Geri izleme sağ alt köşeden değil, en yüksek skorlu hücreden başlar ve ilk
   sıfır hücresinde durur.

Sıfır tabanı kötü bir önekin cezasını sonraki bölgeye taşımaz, en yüksek hücreden
başlamak da kötü bir soneki dışarıda bırakır; böylece dizilerin geri kalanından
bağımsız olarak korunmuş bölge (domain/motif) bulunur.

Karmaşıklık: zaman O(nm), bellek O(nm). Tam matris bilinçli olarak tutulur
(ADR-04). ``keep_matrix=False`` iken yalnızca iki skor satırı ve hücre başına bir
baytlık yön matrisi saklanır; bellek yine O(nm)'dir.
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
_STOP = 0
_DIAG = 1
_UP = 2
_LEFT = 3


def align_local(
    seq1: str,
    seq2: str,
    scheme: ScoringScheme,
    *,
    keep_matrix: bool = True,
) -> AlignmentResult:
    """İki dizinin en yüksek skorlu yerel bölgesini hizalar.

    Eşit skorlu yollarda öncelik sırası köşegen, yukarı, soldur. En yüksek skor
    birden çok hücrede görülüyorsa satır sırasına göre ilki seçilir.

    Args:
        seq1: Birinci dizi (doğrulanmış; matris satırlarına karşılık gelir).
        seq2: İkinci dizi (doğrulanmış; matris sütunlarına karşılık gelir).
        scheme: Skorlama şeması.
        keep_matrix: ``False`` ise skor matrisi döndürülmez.

    Returns:
        Hizalama sonucu. Konumlar 0 tabanlı ve bitiş hariçtir. ``traceback_path``
        durulan sıfır hücresinden en yüksek skorlu hücreye sıralıdır. Pozitif
        skorlu bölge yoksa hizalama boş, skor ve konumlar sıfırdır.
    """
    started = perf_counter()
    seq1, seq2 = seq1.upper(), seq2.upper()
    n, m = len(seq1), len(seq2)
    gap = scheme.gap_extend
    scorer = Scorer(scheme)
    score_of = scorer.score

    previous = [0] * (m + 1)
    matrix = [previous] if keep_matrix else None
    directions = [bytearray(m + 1)]  # sıfırlar _STOP demektir
    best_score, best_i, best_j = 0, 0, 0

    for i in range(1, n + 1):
        a = seq1[i - 1]
        current = [0] * (m + 1)
        row = bytearray(m + 1)
        for j in range(1, m + 1):
            best, step = 0, _STOP
            diag = previous[j - 1] + score_of(a, seq2[j - 1])
            if diag > best:
                best, step = diag, _DIAG
            up = previous[j] + gap
            if up > best:
                best, step = up, _UP
            left = current[j - 1] + gap
            if left > best:
                best, step = left, _LEFT
            current[j] = best
            row[j] = step
            if best > best_score:
                best_score, best_i, best_j = best, i, j
        directions.append(row)
        if matrix is not None:
            matrix.append(current)
        previous = current

    aligned1: list[str] = []
    aligned2: list[str] = []
    i, j = best_i, best_j
    path = [(i, j)]
    while (step := directions[i][j]) != _STOP:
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
        mode=AlignmentMode.LOCAL,
        pair=pair,
        stats=compute_statistics(pair, best_score, scorer, n, m),
        scoring=scheme,
        seq1_start=i,
        seq1_end=best_i,
        seq2_start=j,
        seq2_end=best_j,
        score_matrix=matrix,
        traceback_path=path,
        elapsed_ms=(perf_counter() - started) * 1000.0,
        cells_computed=n * m,
        metadata={"algorithm": "Smith-Waterman", "gap_model": "linear"},
    )
