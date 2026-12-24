"""Skorlama matrisleri: BLOSUM62, PAM250 ve EDNAFULL (NCBI sürümleri).

Matrisler metin blok olarak gömülüdür; ilk erişimde sözlüğe açılır ve
önbelleklenir.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from types import MappingProxyType

from seqlab.core.types import AlignmentMode, ScoringScheme, SequenceType

Matrix = Mapping[str, Mapping[str, int]]

_BLOSUM62 = """
   A  R  N  D  C  Q  E  G  H  I  L  K  M  F  P  S  T  W  Y  V  B  Z  X  *
A  4 -1 -2 -2  0 -1 -1  0 -2 -1 -1 -1 -1 -2 -1  1  0 -3 -2  0 -2 -1  0 -4
R -1  5  0 -2 -3  1  0 -2  0 -3 -2  2 -1 -3 -2 -1 -1 -3 -2 -3 -1  0 -1 -4
N -2  0  6  1 -3  0  0  0  1 -3 -3  0 -2 -3 -2  1  0 -4 -2 -3  3  0 -1 -4
D -2 -2  1  6 -3  0  2 -1 -1 -3 -4 -1 -3 -3 -1  0 -1 -4 -3 -3  4  1 -1 -4
C  0 -3 -3 -3  9 -3 -4 -3 -3 -1 -1 -3 -1 -2 -3 -1 -1 -2 -2 -1 -3 -3 -2 -4
Q -1  1  0  0 -3  5  2 -2  0 -3 -2  1  0 -3 -1  0 -1 -2 -1 -2  0  3 -1 -4
E -1  0  0  2 -4  2  5 -2  0 -3 -3  1 -2 -3 -1  0 -1 -3 -2 -2  1  4 -1 -4
G  0 -2  0 -1 -3 -2 -2  6 -2 -4 -4 -2 -3 -3 -2  0 -2 -2 -3 -3 -1 -2 -1 -4
H -2  0  1 -1 -3  0  0 -2  8 -3 -3 -1 -2 -1 -2 -1 -2 -2  2 -3  0  0 -1 -4
I -1 -3 -3 -3 -1 -3 -3 -4 -3  4  2 -3  1  0 -3 -2 -1 -3 -1  3 -3 -3 -1 -4
L -1 -2 -3 -4 -1 -2 -3 -4 -3  2  4 -2  2  0 -3 -2 -1 -2 -1  1 -4 -3 -1 -4
K -1  2  0 -1 -3  1  1 -2 -1 -3 -2  5 -1 -3 -1  0 -1 -3 -2 -2  0  1 -1 -4
M -1 -1 -2 -3 -1  0 -2 -3 -2  1  2 -1  5  0 -2 -1 -1 -1 -1  1 -3 -1 -1 -4
F -2 -3 -3 -3 -2 -3 -3 -3 -1  0  0 -3  0  6 -4 -2 -2  1  3 -1 -3 -3 -1 -4
P -1 -2 -2 -1 -3 -1 -1 -2 -2 -3 -3 -1 -2 -4  7 -1 -1 -4 -3 -2 -2 -1 -2 -4
S  1 -1  1  0 -1  0  0  0 -1 -2 -2  0 -1 -2 -1  4  1 -3 -2 -2  0  0  0 -4
T  0 -1  0 -1 -1 -1 -1 -2 -2 -1 -1 -1 -1 -2 -1  1  5 -2 -2  0 -1 -1  0 -4
W -3 -3 -4 -4 -2 -2 -3 -2 -2 -3 -2 -3 -1  1 -4 -3 -2 11  2 -3 -4 -3 -2 -4
Y -2 -2 -2 -3 -2 -1 -2 -3  2 -1 -1 -2 -1  3 -3 -2 -2  2  7 -1 -3 -2 -1 -4
V  0 -3 -3 -3 -1 -2 -2 -3 -3  3  1 -2  1 -1 -2 -2  0 -3 -1  4 -3 -2 -1 -4
B -2 -1  3  4 -3  0  1 -1  0 -3 -4  0 -3 -3 -2  0 -1 -4 -3 -3  4  1 -1 -4
Z -1  0  0  1 -3  3  4 -2  0 -3 -3  1 -1 -3 -1  0 -1 -3 -2 -2  1  4 -1 -4
X  0 -1 -1 -1 -2 -1 -1 -1 -1 -1 -1 -1 -1 -1 -2  0  0 -2 -1 -1 -1 -1 -1 -4
* -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4 -4  1
"""

_PAM250 = """
   A  R  N  D  C  Q  E  G  H  I  L  K  M  F  P  S  T  W  Y  V  B  Z  X  *
A  2 -2  0  0 -2  0  0  1 -1 -1 -2 -1 -1 -3  1  1  1 -6 -3  0  0  0  0 -8
R -2  6  0 -1 -4  1 -1 -3  2 -2 -3  3  0 -4  0  0 -1  2 -4 -2 -1  0 -1 -8
N  0  0  2  2 -4  1  1  0  2 -2 -3  1 -2 -3  0  1  0 -4 -2 -2  2  1  0 -8
D  0 -1  2  4 -5  2  3  1  1 -2 -4  0 -3 -6 -1  0  0 -7 -4 -2  3  3 -1 -8
C -2 -4 -4 -5 12 -5 -5 -3 -3 -2 -6 -5 -5 -4 -3  0 -2 -8  0 -2 -4 -5 -3 -8
Q  0  1  1  2 -5  4  2 -1  3 -2 -2  1 -1 -5  0 -1 -1 -5 -4 -2  1  3 -1 -8
E  0 -1  1  3 -5  2  4  0  1 -2 -3  0 -2 -5 -1  0  0 -7 -4 -2  3  3 -1 -8
G  1 -3  0  1 -3 -1  0  5 -2 -3 -4 -2 -3 -5  0  1  0 -7 -5 -1  0  0 -1 -8
H -1  2  2  1 -3  3  1 -2  6 -2 -2  0 -2 -2  0 -1 -1 -3  0 -2  1  2 -1 -8
I -1 -2 -2 -2 -2 -2 -2 -3 -2  5  2 -2  2  1 -2 -1  0 -5 -1  4 -2 -2 -1 -8
L -2 -3 -3 -4 -6 -2 -3 -4 -2  2  6 -3  4  2 -3 -3 -2 -2 -1  2 -3 -3 -1 -8
K -1  3  1  0 -5  1  0 -2  0 -2 -3  5  0 -5 -1  0  0 -3 -4 -2  1  0 -1 -8
M -1  0 -2 -3 -5 -1 -2 -3 -2  2  4  0  6  0 -2 -2 -1 -4 -2  2 -2 -2 -1 -8
F -3 -4 -3 -6 -4 -5 -5 -5 -2  1  2 -5  0  9 -5 -3 -3  0  7 -1 -4 -5 -2 -8
P  1  0  0 -1 -3  0 -1  0  0 -2 -3 -1 -2 -5  6  1  0 -6 -5 -1 -1  0 -1 -8
S  1  0  1  0  0 -1  0  1 -1 -1 -3  0 -2 -3  1  2  1 -2 -3 -1  0  0  0 -8
T  1 -1  0  0 -2 -1  0  0 -1  0 -2  0 -1 -3  0  1  3 -5 -3  0  0 -1  0 -8
W -6  2 -4 -7 -8 -5 -7 -7 -3 -5 -2 -3 -4  0 -6 -2 -5 17  0 -6 -5 -6 -4 -8
Y -3 -4 -2 -4  0 -4 -4 -5  0 -1 -1 -4 -2  7 -5 -3 -3  0 10 -2 -3 -4 -2 -8
V  0 -2 -2 -2 -2 -2 -2 -1 -2  4  2 -2  2 -1 -1 -1  0 -6 -2  4 -2 -2 -1 -8
B  0 -1  2  3 -4  1  3  0  1 -2 -3  1 -2 -4 -1  0  0 -5 -3 -2  3  2 -1 -8
Z  0  0  1  3 -5  3  3  0  2 -2 -3  0 -2 -5  0  0 -1 -6 -4 -2  2  3 -1 -8
X  0 -1  0 -1 -3 -1 -1 -1 -1 -1 -1 -1 -1 -2 -1  0  0 -4 -2 -1 -1 -1 -1 -8
* -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8 -8  1
"""

_EDNAFULL = """
   A  T  G  C  S  W  R  Y  K  M  B  V  H  D  N
A  5 -4 -4 -4 -4  1  1 -4 -4  1 -4 -1 -1 -1 -2
T -4  5 -4 -4 -4  1 -4  1  1 -4 -1 -4 -1 -1 -2
G -4 -4  5 -4  1 -4  1 -4  1 -4 -1 -1 -4 -1 -2
C -4 -4 -4  5  1 -4 -4  1 -4  1 -1 -1 -1 -4 -2
S -4 -4  1  1 -1 -4 -2 -2 -2 -2 -1 -1 -3 -3 -1
W  1  1 -4 -4 -4 -1 -2 -2 -2 -2 -3 -3 -1 -1 -1
R  1 -4  1 -4 -2 -2 -1 -4 -2 -2 -3 -1 -3 -1 -1
Y -4  1 -4  1 -2 -2 -4 -1 -2 -2 -1 -3 -1 -3 -1
K -4  1  1 -4 -2 -2 -2 -2 -1 -4 -1 -3 -3 -1 -1
M  1 -4 -4  1 -2 -2 -2 -2 -4 -1 -3 -1 -1 -3 -1
B -4 -1 -1 -1 -1 -3 -3 -1 -1 -3 -1 -2 -2 -2 -1
V -1 -4 -1 -1 -1 -3 -1 -3 -3 -1 -2 -1 -2 -2 -1
H -1 -1 -4 -1 -3 -1 -3 -1 -3 -1 -2 -2 -1 -2 -1
D -1 -1 -1 -4 -3 -1 -1 -3 -1 -3 -2 -2 -2 -1 -1
N -2 -2 -2 -2 -1 -1 -1 -1 -1 -1 -1 -1 -1 -1 -1
"""

_MATRIX_TEXTS = {"BLOSUM62": _BLOSUM62, "PAM250": _PAM250, "EDNAFULL": _EDNAFULL}

AVAILABLE_MATRICES: dict[str, str] = {
    "BLOSUM62": "Protein; genel amaçlı, orta düzeyde benzer diziler",
    "PAM250": "Protein; evrimsel olarak uzak diziler",
    "EDNAFULL": "DNA/RNA; IUPAC belirsizlik kodları dahil",
}

# Boşluk cezası kuralı için bkz. ScoringScheme. Bu tablo yalnızca ön değerdir.
DEFAULT_GAP_PENALTIES: dict[str, dict] = {
    "BLOSUM62": {"affine": (-12, -1), "linear": -8},
    "PAM250": {"affine": (-10, -1), "linear": -8},
    "EDNAFULL": {"affine": (-10, -1), "linear": -5},
    "simple": {"affine": (-5, -1), "linear": -2},
}

_AFFINE_MODES = frozenset({AlignmentMode.GLOBAL_AFFINE, AlignmentMode.LOCAL_AFFINE})


@lru_cache
def _load(name: str) -> Matrix:
    lines = _MATRIX_TEXTS[name].strip().splitlines()
    symbols = lines[0].split()
    table: dict[str, dict[str, int]] = {}
    for line in lines[1:]:
        symbol, *scores = line.split()
        table[symbol] = dict(zip(symbols, map(int, scores), strict=True))

    if name == "EDNAFULL":
        # RNA dizileri için U, T ile aynı skorlanır.
        for row in table.values():
            row["U"] = row["T"]
        table["U"] = table["T"]

    return MappingProxyType({symbol: MappingProxyType(row) for symbol, row in table.items()})


def get_matrix(name: str) -> Matrix:
    """Adı verilen skorlama matrisini döndürür.

    Args:
        name: Matris adı (büyük/küçük harf duyarsız).

    Returns:
        ``matris[a][b]`` biçiminde erişilen, salt okunur sözlük.

    Raises:
        ValueError: Matris adı bilinmiyorsa.
    """
    key = name.upper()
    if key not in _MATRIX_TEXTS:
        choices = ", ".join(AVAILABLE_MATRICES)
        raise ValueError(f"Bilinmeyen skorlama matrisi: {name}. Seçenekler: {choices}")
    return _load(key)


def default_matrix_for(seq_type: SequenceType) -> str:
    """Dizi türü için varsayılan matris adını döndürür.

    Args:
        seq_type: Dizi türü.

    Returns:
        Protein için ``"BLOSUM62"``, nükleik asitler için ``"EDNAFULL"``.
    """
    return "BLOSUM62" if seq_type is SequenceType.PROTEIN else "EDNAFULL"


def default_scheme(
    seq_type: SequenceType, mode: AlignmentMode, use_matrix: bool = True
) -> ScoringScheme:
    """Dizi türü ve hizalama moduna uygun varsayılan skorlama şemasını döndürür.

    Doğrusal modlarda ``gap_extend`` tablodaki doğrusal cezadır; ``gap_open``
    tablodaki afin değerle doldurulur ve algoritma tarafından yok sayılır.

    Args:
        seq_type: Dizi türü; matris kullanılıyorsa matrisi belirler.
        mode: Hizalama modu; boşluk modelini (afin veya doğrusal) belirler.
        use_matrix: ``False`` ise basit match/mismatch skorlaması kullanılır.

    Returns:
        Varsayılan değerlerle doldurulmuş skorlama şeması.
    """
    name = default_matrix_for(seq_type) if use_matrix else "simple"
    penalties = DEFAULT_GAP_PENALTIES[name]
    gap_open, gap_extend = penalties["affine"]
    if mode not in _AFFINE_MODES:
        gap_extend = penalties["linear"]
    return ScoringScheme(
        matrix_name=name,
        use_matrix=use_matrix,
        match_score=2,
        mismatch_score=-1,
        gap_open=gap_open,
        gap_extend=gap_extend,
    )
