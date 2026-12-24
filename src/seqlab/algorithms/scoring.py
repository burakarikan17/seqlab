"""Skorlama stratejisi, eşleşme satırı ve hizalama istatistikleri."""

from __future__ import annotations

from seqlab.core.matrices import get_matrix
from seqlab.core.types import AlignedPair, AlignmentStatistics, ScoringScheme

GAP_CHAR = "-"


class Scorer:
    """Sembol çiftlerini skorlar (Strategy deseni).

    Algoritmalar yalnızca :meth:`score` çağırır; matris veya match/mismatch
    kipinden hangisinin kullanıldığını bilmez. Semboller büyük harf beklenir.
    """

    __slots__ = ("_match", "_matrix", "_mismatch", "_unknown")

    def __init__(self, scheme: ScoringScheme) -> None:
        """Skorlayıcıyı kurar.

        Args:
            scheme: Skorlama parametreleri.

        Raises:
            ValueError: Matris kipinde matris adı bilinmiyorsa.
        """
        self._match = scheme.match_score
        self._mismatch = scheme.mismatch_score
        self._matrix = get_matrix(scheme.matrix_name) if scheme.use_matrix else None
        # Protein matrislerinde bilinmeyen sembol X'tir; EDNAFULL'da X yoktur, N kullanılır.
        self._unknown = "X" if self._matrix is None or "X" in self._matrix else "N"

    def score(self, a: str, b: str) -> int:
        """İki sembolün ikame skorunu döndürür.

        Matriste bulunmayan sembol ``X`` (EDNAFULL için ``N``) gibi skorlanır.
        """
        matrix = self._matrix
        if matrix is None:
            return self._match if a == b else self._mismatch
        try:
            return matrix[a][b]
        except KeyError:
            unknown = self._unknown
            return matrix[a if a in matrix else unknown][b if b in matrix else unknown]

    def is_positive(self, a: str, b: str) -> bool:
        """İkame skorunun sıfırdan büyük olup olmadığını döndürür."""
        return self.score(a, b) > 0


def build_match_line(aligned1: str, aligned2: str, scorer: Scorer) -> str:
    """EMBOSS biçiminde eşleşme satırı üretir.

    ``|`` özdeş, ``:`` pozitif skorlu uyumsuzluk, ``.`` pozitif olmayan (sıfır
    veya negatif) skorlu uyumsuzluk, boşluk karakteri ise boşluk içeren konumdur.

    Args:
        aligned1: Hizalanmış birinci dizi.
        aligned2: Hizalanmış ikinci dizi.
        scorer: Skorlayıcı.

    Returns:
        Hizalama uzunluğunda işaret dizisi.
    """
    marks = []
    for a, b in zip(aligned1, aligned2, strict=True):
        if GAP_CHAR in (a, b):
            marks.append(" ")
        elif a == b:
            marks.append("|")
        else:
            marks.append(":" if scorer.is_positive(a, b) else ".")
    return "".join(marks)


def _percent(part: int, whole: int) -> float:
    return round(100.0 * part / whole, 2) if whole else 0.0


def compute_statistics(
    pair: AlignedPair,
    score: float,
    scorer: Scorer,
    seq1_length: int,
    seq2_length: int,
) -> AlignmentStatistics:
    """Hizalama istatistiklerini hesaplar.

    Özdeşlik, benzerlik ve boşluk yüzdeleri hizalama uzunluğuna; kapsam
    yüzdeleri ilgili dizinin özgün uzunluğuna oranlanır.

    Args:
        pair: Hizalanmış dizi çifti.
        score: Hizalama skoru.
        scorer: Skorlayıcı.
        seq1_length: Birinci dizinin özgün uzunluğu.
        seq2_length: İkinci dizinin özgün uzunluğu.

    Returns:
        İstatistikler; boş hizalamada sayılar ve yüzdeler sıfırdır.
    """
    matches = mismatches = gaps = positives = 0
    for a, b in zip(pair.aligned_seq1, pair.aligned_seq2, strict=True):
        if GAP_CHAR in (a, b):
            gaps += 1
        elif a == b:
            matches += 1
        else:
            mismatches += 1
            positives += scorer.is_positive(a, b)

    length = len(pair.aligned_seq1)
    residues1 = length - pair.aligned_seq1.count(GAP_CHAR)
    residues2 = length - pair.aligned_seq2.count(GAP_CHAR)
    return AlignmentStatistics(
        score=score,
        identity_pct=_percent(matches, length),
        similarity_pct=_percent(matches + positives, length),
        gap_pct=_percent(gaps, length),
        match_count=matches,
        mismatch_count=mismatches,
        gap_count=gaps,
        alignment_length=length,
        seq1_coverage_pct=_percent(residues1, seq1_length),
        seq2_coverage_pct=_percent(residues2, seq2_length),
    )
