"""Smith-Waterman birim testleri."""

from __future__ import annotations

import random
from itertools import pairwise

import pytest

from seqlab.algorithms.needleman import align_global
from seqlab.algorithms.smith import align_local
from seqlab.core.types import AlignmentResult, ScoringScheme

SCHEME = ScoringScheme(match_score=3, mismatch_score=-3, gap_extend=-2)
BLOSUM = ScoringScheme(matrix_name="BLOSUM62", use_matrix=True, gap_extend=-8)


def _random_pair(seed: int, alphabet: str) -> tuple[str, str]:
    rng = random.Random(seed)
    first, second = ("".join(rng.choices(alphabet, k=rng.randint(1, 60))) for _ in range(2))
    return first, second


def _check_invariants(result: AlignmentResult, seq1: str, seq2: str) -> None:
    assert result.stats.score >= 0
    assert seq1[result.seq1_start : result.seq1_end] == result.pair.aligned_seq1.replace("-", "")
    assert seq2[result.seq2_start : result.seq2_end] == result.pair.aligned_seq2.replace("-", "")

    path = result.traceback_path
    assert path[0] == (result.seq1_start, result.seq2_start)
    assert path[-1] == (result.seq1_end, result.seq2_end)
    for (i, j), (next_i, next_j) in pairwise(path):
        assert (next_i - i, next_j - j) in {(1, 1), (1, 0), (0, 1)}


def test_kanonik_ornek() -> None:
    result = align_local("GGTTGACTA", "TGTTACGG", SCHEME)
    assert result.stats.score == 13
    assert result.pair.aligned_seq1 == "GTTGAC"
    assert result.pair.aligned_seq2 == "GTT-AC"
    assert (result.seq1_start, result.seq1_end) == (1, 7)
    assert (result.seq2_start, result.seq2_end) == (1, 6)
    assert result.metadata == {"algorithm": "Smith-Waterman", "gap_model": "linear"}
    assert min(min(row) for row in result.score_matrix) == 0
    _check_invariants(result, "GGTTGACTA", "TGTTACGG")


def test_ortak_karakter_yoksa_sifir() -> None:
    result = align_local("AAAA", "CCCC", SCHEME)
    assert result.stats.score == 0
    assert result.pair.aligned_seq1 == result.pair.aligned_seq2 == ""
    _check_invariants(result, "AAAA", "CCCC")


@pytest.mark.parametrize(
    ("seq1", "seq2", "score"),
    [("", "", 0), ("A", "", 0), ("", "ACG", 0), ("A", "A", 3), ("A", "C", 0)],
)
def test_sinir_durumlari(seq1: str, seq2: str, score: int) -> None:
    result = align_local(seq1, seq2, SCHEME)
    assert result.stats.score == score
    _check_invariants(result, seq1, seq2)


def test_ozdes_diziler() -> None:
    result = align_local("ACGTACGT", "ACGTACGT", SCHEME)
    assert result.stats.score == 8 * 3
    assert (result.seq1_start, result.seq1_end) == (0, 8)
    assert result.stats.identity_pct == 100.0


def test_matris_tutulmaz() -> None:
    full = align_local("GGTTGACTA", "TGTTACGG", SCHEME)
    light = align_local("GGTTGACTA", "TGTTACGG", SCHEME, keep_matrix=False)
    assert light.score_matrix is None
    assert light.pair == full.pair
    assert light.traceback_path == full.traceback_path
    assert light.stats == full.stats


@pytest.mark.parametrize("seed", range(25))
def test_konumlar_hizalanan_bolgeyi_verir(seed: int) -> None:
    seq1, seq2 = _random_pair(seed, "ACGT")
    _check_invariants(align_local(seq1, seq2, SCHEME), seq1, seq2)


@pytest.mark.parametrize("seed", range(25))
def test_yerel_skor_global_skordan_kucuk_olamaz(seed: int) -> None:
    seq1, seq2 = _random_pair(seed, "ACGT")
    local = align_local(seq1, seq2, SCHEME).stats.score
    assert local >= align_global(seq1, seq2, SCHEME).stats.score


@pytest.mark.oracle
@pytest.mark.parametrize("seed", range(25))
def test_biopython_ile_ayni_skor(seed: int) -> None:
    align = pytest.importorskip("Bio.Align")
    seq1, seq2 = _random_pair(seed, "ARNDCQEGHILKMFPSTWYV")
    reference = align.PairwiseAligner(mode="local")
    reference.substitution_matrix = align.substitution_matrices.load("BLOSUM62")
    reference.open_gap_score = reference.extend_gap_score = -8

    result = align_local(seq1, seq2, BLOSUM)
    assert result.stats.score == reference.score(seq1, seq2)
    _check_invariants(result, seq1, seq2)
