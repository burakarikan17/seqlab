"""Gotoh (1982) afin boşluk cezalı hizalama (global ve yerel).

Yineleme bağıntıları (``s`` ikame skoru, ``open = gap_open``,
``extend = gap_extend``)::

    M(i,j)  = s(a_i,b_j) + max(M(i-1,j-1), Ix(i-1,j-1), Iy(i-1,j-1))
    Ix(i,j) = max(M(i-1,j) + open, Ix(i-1,j) + extend, Iy(i-1,j) + open)
    Iy(i,j) = max(M(i,j-1) + open, Iy(i,j-1) + extend, Ix(i,j-1) + open)

``M``: ``a_i`` ile ``b_j``'nin eşleştiği en iyi skor; ``Ix``: ``seq2``'de boşlukla
(dikey hareket), ``Iy``: ``seq1``'de boşlukla (yatay hareket) biten en iyi skor.

``Ix`` ile ``Iy`` arasındaki geçişler, bir dizideki boşluğun hemen ardından
diğerinde boşluk açılmasına izin verir. Bu terimler olmadan ağır uyumsuzluk
cezalarında optimal hizalama kaçırılır ve ``open == extend`` iken model doğrusal
modele indirgenmez.
Durbin ve ark.'nın üç durumlu sunumunda bu geçişler yoktur; o biçim yalnızca
``min s(a,b) >= 2*extend`` iken (``open <= extend``) yeterlidir (ADR-08).

Başlangıç koşulları:

* Global: ``M(0,0) = 0``; ``Ix(i,0) = Iy(0,i) = open + extend*(i-1)`` (``i > 0``);
  diğer kenar hücreleri ``-inf``.
* Yerel: ``M`` kenarları 0, boşluk matrislerinin kenarları ``-inf``;
  ``M(i,j)`` negatifse 0 yazılır.

Neden afin: doğrusal ceza biyolojik olarak gerçekçi değildir, çünkü tek bir indel
olayı çoğu zaman birden fazla kalıntıyı birlikte siler veya ekler. Afin model
boşluk açmayı pahalı, uzatmayı ucuz yapar; ``L`` uzunluğundaki boşluk
``open + extend*(L-1)`` skorlanır (ADR-07).

Karmaşıklık: her boşluk uzunluğunu denemek O(nm(n+m)) zaman alır. Gotoh'un
katkısı, üç matrisle bunu O(nm) zamana indirmesidir. Bellek O(nm)'dir (ADR-04);
``keep_matrix=False`` iken skorlar için yalnızca iki satır, geri izleme için
hücre başına üç bayt saklanır.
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

NEG_INF = float("-inf")

# Geri izleme durumları: hücreye hangi matristen gelindiği.
_STOP = 0
_M = 1
_IX = 2
_IY = 3


def _cell_max(m_row: list[float], x_row: list[float], y_row: list[float]) -> list[float]:
    """Üç matris satırının hücre bazında maksimumu; ``-inf`` yerine 0.0 yazılır."""
    best = map(max, m_row, x_row, y_row)
    return [0.0 if value == NEG_INF else value for value in best]


def align_affine(
    seq1: str,
    seq2: str,
    scheme: ScoringScheme,
    *,
    local: bool = False,
    keep_matrix: bool = True,
) -> AlignmentResult:
    """İki diziyi afin boşluk cezasıyla hizalar.

    Eşit skorlu yollarda öncelik sırası ``M``, ``Ix``, ``Iy``'dir. Yerel modda en
    yüksek skor birden çok hücredeyse satır sırasına göre ilki seçilir.

    Args:
        seq1: Birinci dizi (doğrulanmış; matris satırlarına karşılık gelir).
        seq2: İkinci dizi (doğrulanmış; matris sütunlarına karşılık gelir).
        scheme: Skorlama şeması; ``gap_open`` ve ``gap_extend`` kullanılır.
        local: ``True`` ise yerel, ``False`` ise global hizalama.
        keep_matrix: ``False`` ise skor matrisi döndürülmez.

    Returns:
        Hizalama sonucu. Konumlar 0 tabanlı ve bitiş hariçtir. ``score_matrix``
        üç matrisin hücre bazında maksimumudur.
    """
    started = perf_counter()
    seq1, seq2 = seq1.upper(), seq2.upper()
    n, m = len(seq1), len(seq2)
    gap_open, gap_extend = scheme.gap_open, scheme.gap_extend
    scorer = Scorer(scheme)
    score_of = scorer.score

    # 0. satır
    from_m = [bytearray(m + 1)]
    from_x = [bytearray(m + 1)]
    from_y = [bytearray(m + 1)]
    prev_x = [NEG_INF] * (m + 1)
    if local:
        prev_m = [0] * (m + 1)
        prev_y = [NEG_INF] * (m + 1)
    else:
        prev_m = [0] + [NEG_INF] * m
        prev_y = [NEG_INF] + [gap_open + gap_extend * (j - 1) for j in range(1, m + 1)]
        for j in range(1, m + 1):
            from_y[0][j] = _M if j == 1 else _IY

    matrix = [_cell_max(prev_m, prev_x, prev_y)] if keep_matrix else None
    best_score, best_i, best_j = 0, 0, 0

    for i in range(1, n + 1):
        a = seq1[i - 1]
        cur_m = [NEG_INF] * (m + 1)
        cur_x = [NEG_INF] * (m + 1)
        cur_y = [NEG_INF] * (m + 1)
        row_m = bytearray(m + 1)
        row_x = bytearray(m + 1)
        row_y = bytearray(m + 1)
        if local:
            cur_m[0] = 0
        else:
            cur_x[0] = gap_open + gap_extend * (i - 1)
            row_x[0] = _M if i == 1 else _IX

        for j in range(1, m + 1):
            # M: köşegen
            best, state = prev_m[j - 1], _M
            if prev_x[j - 1] > best:
                best, state = prev_x[j - 1], _IX
            if prev_y[j - 1] > best:
                best, state = prev_y[j - 1], _IY
            best += score_of(a, seq2[j - 1])
            if local and best <= 0:
                best, state = 0, _STOP
            cur_m[j] = best
            row_m[j] = state
            if local and best > best_score:
                best_score, best_i, best_j = best, i, j

            # Ix: dikey (seq2'de boşluk)
            best, state = prev_m[j] + gap_open, _M
            value = prev_x[j] + gap_extend
            if value > best:
                best, state = value, _IX
            value = prev_y[j] + gap_open
            if value > best:
                best, state = value, _IY
            cur_x[j] = best
            row_x[j] = state

            # Iy: yatay (seq1'de boşluk)
            best, state = cur_m[j - 1] + gap_open, _M
            value = cur_x[j - 1] + gap_open
            if value > best:
                best, state = value, _IX
            value = cur_y[j - 1] + gap_extend
            if value > best:
                best, state = value, _IY
            cur_y[j] = best
            row_y[j] = state

        from_m.append(row_m)
        from_x.append(row_x)
        from_y.append(row_y)
        if matrix is not None:
            matrix.append(_cell_max(cur_m, cur_x, cur_y))
        prev_m, prev_x, prev_y = cur_m, cur_x, cur_y

    if local:
        score, end_i, end_j, state = best_score, best_i, best_j, _M
    else:
        end_i, end_j = n, m
        score, state = prev_m[m], _M
        if prev_x[m] > score:
            score, state = prev_x[m], _IX
        if prev_y[m] > score:
            score, state = prev_y[m], _IY

    aligned1: list[str] = []
    aligned2: list[str] = []
    i, j = end_i, end_j
    path = [(i, j)]
    while True:
        if state == _M:
            state = from_m[i][j]
            if state == _STOP:
                break
            i, j = i - 1, j - 1
            aligned1.append(seq1[i])
            aligned2.append(seq2[j])
        elif state == _IX:
            state = from_x[i][j]
            i -= 1
            aligned1.append(seq1[i])
            aligned2.append(GAP_CHAR)
        else:
            state = from_y[i][j]
            j -= 1
            aligned1.append(GAP_CHAR)
            aligned2.append(seq2[j])
        path.append((i, j))
    path.reverse()

    top = "".join(reversed(aligned1))
    bottom = "".join(reversed(aligned2))
    pair = AlignedPair(top, bottom, build_match_line(top, bottom, scorer))
    return AlignmentResult(
        mode=AlignmentMode.LOCAL_AFFINE if local else AlignmentMode.GLOBAL_AFFINE,
        pair=pair,
        stats=compute_statistics(pair, score, scorer, n, m),
        scoring=scheme,
        seq1_start=i,
        seq1_end=end_i,
        seq2_start=j,
        seq2_end=end_j,
        score_matrix=matrix,
        traceback_path=path,
        elapsed_ms=(perf_counter() - started) * 1000.0,
        cells_computed=3 * n * m,
        metadata={"algorithm": "Gotoh", "gap_model": "affine", "matrices": ["M", "Ix", "Iy"]},
    )
