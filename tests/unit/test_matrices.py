"""core.matrices birim testleri."""

from __future__ import annotations

import pytest

from seqlab.core.matrices import (
    AVAILABLE_MATRICES,
    DEFAULT_GAP_PENALTIES,
    default_matrix_for,
    default_scheme,
    get_matrix,
)
from seqlab.core.types import AlignmentMode, SequenceType


@pytest.mark.parametrize("name", AVAILABLE_MATRICES)
def test_matris_kare_ve_simetrik(name: str) -> None:
    matrix = get_matrix(name)
    for a, row in matrix.items():
        assert set(row) == set(matrix)
        for b, score in row.items():
            assert matrix[b][a] == score


def test_bilinen_degerler() -> None:
    assert get_matrix("BLOSUM62")["W"]["W"] == 11
    assert get_matrix("PAM250")["C"]["C"] == 12
    assert get_matrix("EDNAFULL")["A"]["A"] == 5
    assert get_matrix("EDNAFULL")["U"]["U"] == 5


def test_onbellek_ve_buyuk_kucuk_harf() -> None:
    assert get_matrix("blosum62") is get_matrix("BLOSUM62")


def test_matris_salt_okunur() -> None:
    with pytest.raises(TypeError):
        get_matrix("BLOSUM62")["A"]["A"] = 0  # type: ignore[index]


def test_bilinmeyen_matris() -> None:
    with pytest.raises(ValueError, match="Bilinmeyen"):
        get_matrix("BLOSUM99")


@pytest.mark.parametrize(
    ("seq_type", "expected"),
    [
        (SequenceType.DNA, "EDNAFULL"),
        (SequenceType.RNA, "EDNAFULL"),
        (SequenceType.PROTEIN, "BLOSUM62"),
    ],
)
def test_varsayilan_matris(seq_type: SequenceType, expected: str) -> None:
    assert default_matrix_for(seq_type) == expected


@pytest.mark.oracle
@pytest.mark.parametrize(
    ("name", "reference_name"),
    [("BLOSUM62", "BLOSUM62"), ("PAM250", "PAM250"), ("EDNAFULL", "NUC.4.4")],
)
def test_biopython_ile_ayni(name: str, reference_name: str) -> None:
    """Gömülü matrisler Biopython'daki NCBI matrisleriyle birebir aynı olmalıdır."""
    align = pytest.importorskip("Bio.Align")
    reference = align.substitution_matrices.load(reference_name)
    matrix = get_matrix(name)
    for a in reference.alphabet:
        for b in reference.alphabet:
            assert matrix[a][b] == reference[a][b], f"{name}[{a}][{b}]"
    assert set(matrix) - {"U"} == set(reference.alphabet)


_AFFINE = [AlignmentMode.GLOBAL_AFFINE, AlignmentMode.LOCAL_AFFINE]
_LINEAR = [AlignmentMode.GLOBAL, AlignmentMode.LOCAL, AlignmentMode.SEED_EXTEND]

# (matris adı, dizi türü, use_matrix, afin (open, extend), doğrusal extend)
# PAM250 hiçbir dizi türünün varsayılanı olmadığı için ayrıca tablodan sınanır.
_DEFAULTS = [
    ("BLOSUM62", SequenceType.PROTEIN, True, (-12, -1), -8),
    ("EDNAFULL", SequenceType.DNA, True, (-10, -1), -5),
    ("EDNAFULL", SequenceType.RNA, True, (-10, -1), -5),
    ("simple", SequenceType.DNA, False, (-5, -1), -2),
]


def test_bosluk_cezasi_tablosu() -> None:
    assert DEFAULT_GAP_PENALTIES == {
        "BLOSUM62": {"affine": (-12, -1), "linear": -8},
        "PAM250": {"affine": (-10, -1), "linear": -8},
        "EDNAFULL": {"affine": (-10, -1), "linear": -5},
        "simple": {"affine": (-5, -1), "linear": -2},
    }


@pytest.mark.parametrize("mode", _AFFINE)
@pytest.mark.parametrize(("name", "seq_type", "use_matrix", "affine", "linear"), _DEFAULTS)
def test_afin_varsayilan(name, seq_type, use_matrix, affine, linear, mode) -> None:
    scheme = default_scheme(seq_type, mode, use_matrix)
    assert scheme.matrix_name == name
    assert scheme.use_matrix is use_matrix
    assert (scheme.gap_open, scheme.gap_extend) == affine


@pytest.mark.parametrize("mode", _LINEAR)
@pytest.mark.parametrize(("name", "seq_type", "use_matrix", "affine", "linear"), _DEFAULTS)
def test_dogrusal_varsayilan(name, seq_type, use_matrix, affine, linear, mode) -> None:
    scheme = default_scheme(seq_type, mode, use_matrix)
    assert scheme.matrix_name == name
    assert scheme.gap_extend == linear == DEFAULT_GAP_PENALTIES[name]["linear"]
    assert scheme.gap_open == affine[0]


@pytest.mark.parametrize("seq_type", list(SequenceType))
def test_matrissiz_varsayilan(seq_type: SequenceType) -> None:
    scheme = default_scheme(seq_type, AlignmentMode.GLOBAL, use_matrix=False)
    assert scheme.matrix_name == "simple"
    assert scheme.use_matrix is False
    assert (scheme.match_score, scheme.mismatch_score) == (2, -1)
    assert scheme.gap_extend == -2


def test_bilinmeyen_matris_icin_ceza_yok() -> None:
    with pytest.raises(KeyError):
        DEFAULT_GAP_PENALTIES["BLOSUM99"]
