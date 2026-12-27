"""k-mer tohumlamalı heuristik yerel hizalama (BLAST benzeri).

Tam dinamik programlama O(nm) zaman alır ve uzun dizilerde pratik değildir.
BLAST'ın üç aşamalı fikri, matrisin yalnızca umut vadeden kısmını hesaplamaktır:

1. **Tohumlama:** iki dizide ortak olan k uzunluğundaki alt diziler (k-mer) bulunur.
2. **Zincirleme:** tohumlar köşegenlerine (``i - j``) göre gruplanır; en çok
   kalıntı kapsayan köşegen seçilir.
3. **Genişletme:** yalnızca o köşegenin ``±band_width`` şeridinde yerel DP çalışır.

Bu modül BLAST'ın sadeleştirilmiş bir biçimidir: tek köşegen genişletilir, komşu
(benzer ama özdeş olmayan) k-mer'ler tohum sayılmaz.

Şerit içindeki yineleme (Smith-Waterman kuralları, ``g = gap_extend``)::

    F(i, j) = max(0,
                  F(i-1, j-1) + s(a_i, b_j),
                  F(i-1, j) + g,
                  F(i, j-1) + g),      |(i - j) - d| <= band_width

Şerit dışındaki hücreler 0 kabul edilir; ``d`` seçilen köşegendir.

Beklenen karmaşıklık (sabit k, ``w = band_width``, ``S`` tohum sayısı): tohumlama
O(n + m + S), zincirleme O(S + D log D) (``D <= n + m`` köşegen sayısı),
genişletme O(n w). Rastgele dizilerde ``S ≈ nm / |Σ|^k`` olduğundan küçük alfabe
ve küçük k için tohum aşamasının süresi hâlâ karesel büyür. Tohumlar saklanmadığı
için bellek O(n w + m + n); ``keep_matrix=True`` görselleştirme için O(nm) matris
ayırır.

Ödünleşim: hız, duyarlılık (sensitivity) karşılığında kazanılır. k büyüdükçe
tohum sayısı azalır ve tohumlama/zincirleme hızlanır, ama uzak homologları
kaçırma olasılığı artar. Genişletilen hücre sayısını k değil ``band_width``
belirler. Sonuç optimal olmayabilir; skor Smith-Waterman skorunu hiçbir zaman
aşmaz.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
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


def build_kmer_index(sequence: str, k: int) -> dict[str, list[int]]:
    """Her k-mer'i dizideki başlangıç konumlarına eşler.

    Sabit k için O(n) zaman alır.

    Args:
        sequence: Dizi.
        k: k-mer uzunluğu.

    Returns:
        ``k-mer -> artan sırada 0 tabanlı konumlar`` sözlüğü.

    Raises:
        ValueError: ``k`` pozitif değilse veya dizi uzunluğunu aşıyorsa.
    """
    if k <= 0:
        raise ValueError("k pozitif bir tamsayı olmalıdır.")
    if k > len(sequence):
        raise ValueError(f"k={k}, dizi uzunluğunu ({len(sequence)}) aşıyor.")
    index: dict[str, list[int]] = {}
    for start in range(len(sequence) - k + 1):
        index.setdefault(sequence[start : start + k], []).append(start)
    return index


def find_seeds(seq1: str, seq2: str, k: int) -> Iterator[tuple[int, int]]:
    """İki dizideki ortak k-mer'lerin konum çiftlerini tembel olarak üretir.

    Tekrarlı dizilerde çift sayısı ``n * m``'ye yaklaşır; bu yüzden liste
    kurulmaz. Ek bellek yalnızca ``seq2`` indeksidir, O(m).

    Args:
        seq1: Birinci dizi.
        seq2: İkinci dizi.
        k: k-mer uzunluğu.

    Returns:
        ``(i, j)`` çiftlerini ``i`` artan (eşit ``i``'de ``j`` artan) sırada veren
        üreteç; dizilerden biri k'dan kısaysa boştur.

    Raises:
        ValueError: ``k`` pozitif değilse (çağrı anında).
    """
    if k <= 0:
        raise ValueError("k pozitif bir tamsayı olmalıdır.")
    index = build_kmer_index(seq2, k) if k <= len(seq2) else {}
    return ((i, j) for i in range(len(seq1) - k + 1) for j in index.get(seq1[i : i + k], ()))


def chain_seeds(seeds: Iterable[tuple[int, int]], k: int) -> list[tuple[int, int, int]]:
    """Tohumları köşegene göre gruplar.

    Girdi bir kez tüketilir ve köşegen başına yalnızca üç sayı tutulur, yani bellek
    tohum sayısından bağımsız olarak O(n + m)'dir.

    Args:
        seeds: ``(i, j)`` tohum konumları; aynı köşegendekiler ``i`` artan sırada
            gelmelidir (:func:`find_seeds` bunu sağlar).
        k: k-mer uzunluğu.

    Returns:
        ``(köşegen, tohum_sayısı, kapsanan_kalıntı)`` üçlüleri; kapsamaya, sonra
        tohum sayısına göre azalan, eşitlikte köşegene göre artan sırada.
        Örtüşen tohumların ortak kalıntıları bir kez sayılır.

    Raises:
        ValueError: Bir köşegendeki tohumlar artan sırada değilse.
    """
    # köşegen -> [tohum_sayısı, kapsanan_toplam, son_kapsanan_bitiş]
    states: dict[int, list[int]] = {}
    for i, j in seeds:
        state = states.get(i - j)
        if state is None:
            states[i - j] = [1, k, i + k]
            continue
        end = i + k
        if end < state[2]:
            raise ValueError("Aynı köşegendeki tohumlar i artan sırada verilmelidir.")
        state[0] += 1
        state[1] += end - max(i, state[2])
        state[2] = end

    chains = [(diagonal, count, covered) for diagonal, (count, covered, _) in states.items()]
    chains.sort(key=lambda chain: (-chain[2], -chain[1], chain[0]))
    return chains


def align_seed_extend(
    seq1: str,
    seq2: str,
    scheme: ScoringScheme,
    *,
    k: int = 3,
    band_width: int = 16,
    keep_matrix: bool = True,
) -> AlignmentResult:
    """En çok tohum kapsayan köşegen çevresinde şeritli yerel hizalama yapar.

    Args:
        seq1: Birinci dizi (doğrulanmış).
        seq2: İkinci dizi (doğrulanmış).
        scheme: Skorlama şeması; boşluk için yalnızca ``gap_extend`` kullanılır.
        k: Tohum uzunluğu.
        band_width: Seçilen köşegenin her iki yanındaki köşegen sayısı.
            ``max(n, m)`` veya daha büyükse tüm matris hesaplanır.
        keep_matrix: ``False`` ise skor matrisi döndürülmez.

    Returns:
        Hizalama sonucu. Ortak k-mer yoksa hizalama boş, skor sıfırdır ve hiç
        hücre hesaplanmaz. ``metadata["band_count"]`` tohum içeren aday köşegen
        sayısıdır; yalnızca en iyisi genişletilir. Hücre hesaplanmadıysa
        ``speedup_ratio`` ``None``'dır.

    Raises:
        ValueError: ``k`` pozitif değilse veya ``band_width`` negatifse.
    """
    if band_width < 0:
        raise ValueError("band_width negatif olamaz.")
    started = perf_counter()
    seq1, seq2 = seq1.upper(), seq2.upper()
    n, m = len(seq1), len(seq2)
    gap = scheme.gap_extend
    scorer = Scorer(scheme)
    score_of = scorer.score

    chains = chain_seeds(find_seeds(seq1, seq2, k), k)
    seed_count = sum(count for _, count, _ in chains)
    diagonal = chains[0][0] if chains else None
    # Köşegen uçtaysa +-max(n, m) matrisi örtmeye yetmez; n + m her zaman yeter.
    reach = n + m if band_width >= max(n, m) else band_width

    matrix = [[0] * (m + 1) for _ in range(n + 1)] if keep_matrix else None
    previous = [0] * (m + 1)
    current = [0] * (m + 1)
    stale = range(0)  # current içinde iki satır öncesinden kalan sütunlar
    previous_span = range(0)
    directions: list[tuple[int, bytearray]] = [(0, bytearray())]
    best_score, best_i, best_j = 0, 0, 0
    cells = 0

    for i in range(1, n + 1):
        if diagonal is None:
            break
        for j in stale:
            current[j] = 0
        low = max(1, i - diagonal - reach)
        high = min(m, i - diagonal + reach)
        span = range(low, high + 1)
        row = bytearray(len(span))
        a = seq1[i - 1]
        for j in span:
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
            row[j - low] = step
            if best > best_score:
                best_score, best_i, best_j = best, i, j
        cells += len(span)
        directions.append((low, row))
        if matrix is not None and span:
            matrix[i][low : high + 1] = current[low : high + 1]
        previous, current = current, previous
        stale, previous_span = previous_span, span

    aligned1: list[str] = []
    aligned2: list[str] = []
    i, j = best_i, best_j
    path = [(i, j)]
    while True:
        low, row = directions[i]
        step = row[j - low] if 0 <= j - low < len(row) else _STOP
        if step == _STOP:
            break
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
        mode=AlignmentMode.SEED_EXTEND,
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
        cells_computed=cells,
        metadata={
            "algorithm": "Seed-and-Extend",
            "gap_model": "linear",
            "k": k,
            "band_width": band_width,
            "seed_count": seed_count,
            "band_count": len(chains),
            "chosen_diagonal": diagonal,
            "full_dp_cells": n * m,
            "speedup_ratio": n * m / cells if cells else None,
        },
    )
