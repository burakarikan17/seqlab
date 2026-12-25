"""Alan tipleri: hizalama algoritmalarının ortak veri yapıları."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import Any


class AlignmentMode(StrEnum):
    """Desteklenen hizalama modları."""

    GLOBAL = "global"
    LOCAL = "local"
    GLOBAL_AFFINE = "global_affine"
    LOCAL_AFFINE = "local_affine"
    SEED_EXTEND = "seed_extend"


class SequenceType(StrEnum):
    """Biyolojik dizi türü."""

    DNA = "dna"
    RNA = "rna"
    PROTEIN = "protein"


class TracebackStep(IntEnum):
    """Geri izleme yönü.

    Sıcak döngülerde enum erişimi yerine tamsayı değerini yerel değişkende tutun.
    """

    STOP = 0
    DIAGONAL = 1
    UP = 2
    LEFT = 3


@dataclass(frozen=True, slots=True)
class ScoringScheme:
    """Skorlama parametreleri.

    Boşluk cezaları sıfır veya negatiftir ve moda göre şöyle kullanılır:

    - Doğrusal boşluk cezalı modlar (``global``, ``local``, ``seed_extend``)
      yalnızca ``gap_extend`` alanını kullanır; ``gap_open`` yok sayılır.
      ``L`` uzunluğundaki boşluk = ``gap_extend * L``.
    - Afin modlar (``global_affine``, ``local_affine``) her ikisini de kullanır:
      ``L`` uzunluğundaki boşluk = ``gap_open + gap_extend * (L - 1)``.

    Bu projenin sözleşmesi ``gap_open + gap_extend * (L - 1)`` olup BLAST'ın
    ``open + extend * L`` sözleşmesinden farklıdır.

    Attributes:
        matrix_name: Skorlama matrisinin adı; matris kullanılmıyorsa ``"simple"``.
        use_matrix: ``True`` ise matris, ``False`` ise match/mismatch skorları geçerlidir.
        match_score: Eşleşme skoru (matris kullanılmadığında).
        mismatch_score: Uyumsuzluk skoru (matris kullanılmadığında).
        gap_open: Boşluk açma cezası.
        gap_extend: Boşluk uzatma cezası.
    """

    matrix_name: str = "simple"
    use_matrix: bool = False
    match_score: int = 2
    mismatch_score: int = -1
    gap_open: int = -10
    gap_extend: int = -1

    def __post_init__(self) -> None:
        if self.gap_open > 0 or self.gap_extend > 0:
            raise ValueError("Boşluk cezaları pozitif olamaz.")


@dataclass(frozen=True, slots=True)
class AlignedPair:
    """Hizalanmış dizi çifti.

    Attributes:
        aligned_seq1: Boşluk (``-``) eklenmiş birinci dizi.
        aligned_seq2: Boşluk (``-``) eklenmiş ikinci dizi.
        match_line: Sütun bazında eşleşme işaretleri.
    """

    aligned_seq1: str
    aligned_seq2: str
    match_line: str


@dataclass(frozen=True, slots=True)
class AlignmentStatistics:
    """Hizalama istatistikleri. Yüzdeler 0-100 aralığındadır."""

    score: float
    identity_pct: float
    similarity_pct: float
    gap_pct: float
    match_count: int
    mismatch_count: int
    gap_count: int
    alignment_length: int
    seq1_coverage_pct: float
    seq2_coverage_pct: float


@dataclass(slots=True)
class AlignmentResult:
    """Bir hizalama koşumunun tam sonucu.

    Konumlar 0 tabanlı ve yarı açıktır: ``seq[start:end]`` hizalanan bölgeyi verir.

    Attributes:
        mode: Kullanılan hizalama modu.
        pair: Hizalanmış dizi çifti.
        stats: Hizalama istatistikleri.
        scoring: Kullanılan skorlama şeması.
        seq1_start: Birinci dizide hizalamanın başlangıcı.
        seq1_end: Birinci dizide hizalamanın bitişi (hariç).
        seq2_start: İkinci dizide hizalamanın başlangıcı.
        seq2_end: İkinci dizide hizalamanın bitişi (hariç).
        score_matrix: DP matrisi; ``keep_matrix=False`` ise ``None``.
        traceback_path: Geri izleme yolundaki ``(satır, sütun)`` hücreleri.
        elapsed_ms: Hesaplama süresi (milisaniye).
        cells_computed: Hesaplanan DP hücresi sayısı.
        metadata: Algoritmaya özgü ek alanlar.
    """

    mode: AlignmentMode
    pair: AlignedPair
    stats: AlignmentStatistics
    scoring: ScoringScheme
    seq1_start: int
    seq1_end: int
    seq2_start: int
    seq2_end: int
    score_matrix: list[list[float]] | None = None
    traceback_path: list[tuple[int, int]] = field(default_factory=list)
    elapsed_ms: float = 0.0
    cells_computed: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
