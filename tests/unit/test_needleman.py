"""Needleman-Wunsch birim testleri."""

from __future__ import annotations

import random
from itertools import pairwise

import pytest

from seqlab.algorithms.needleman import align_global
from seqlab.core.types import AlignmentResult, ScoringScheme

SCHEME = ScoringScheme(match_score=1, mismatch_score=-1, gap_extend=-1)


def _check_invariants(result: AlignmentResult, seq1: str, seq2: str) -> None:
    path = result.traceback_path
    assert path[0] == (0, 0)
    assert path[-1] == (len(seq1), len(seq2))
    for (i, j), (next_i, next_j) in pairwise(path):
        assert (next_i - i, next_j - j) in {(1, 1), (1, 0), (0, 1)}
    assert result.pair.aligned_seq1.replace("-", "") == seq1
    assert result.pair.aligned_seq2.replace("-", "") == seq2


def test_klasik_ornek() -> None:
    result = align_global("GATTACA", "GCATGCU", SCHEME)
    assert result.stats.score == 0
    assert result.score_matrix[-1][-1] == 0
    assert result.cells_computed == 49
    assert result.metadata == {"algorithm": "Needleman-Wunsch", "gap_model": "linear"}
    _check_invariants(result, "GATTACA", "GCATGCU")


def test_ozdes_diziler() -> None:
    scheme = ScoringScheme(match_score=2)
    result = align_global("ACGTACGT", "ACGTACGT", scheme)
    assert result.stats.score == 8 * 2
    assert result.stats.identity_pct == 100.0


def test_tamamen_farkli_diziler() -> None:
    assert align_global("AAAA", "CCCC", SCHEME).stats.score < 0


def test_gap_open_yok_sayilir() -> None:
    scheme = ScoringScheme(gap_open=-100, gap_extend=-1)
    assert align_global("AAAA", "AA", scheme).stats.score == 2 * 2 - 2


@pytest.mark.parametrize(
    ("seq1", "seq2", "score"),
    [("", "", 0), ("A", "", -1), ("", "ACG", -3), ("A", "A", 1), ("A", "C", -1)],
)
def test_sinir_durumlari(seq1: str, seq2: str, score: int) -> None:
    result = align_global(seq1, seq2, SCHEME)
    assert result.stats.score == score
    _check_invariants(result, seq1, seq2)


def test_matris_tutulmaz() -> None:
    full = align_global("GATTACA", "GCATGCU", SCHEME)
    light = align_global("GATTACA", "GCATGCU", SCHEME, keep_matrix=False)
    assert light.score_matrix is None
    assert light.pair == full.pair
    assert light.traceback_path == full.traceback_path
    assert light.stats == full.stats


@pytest.mark.oracle
@pytest.mark.parametrize("seed", range(25))
def test_biopython_ile_ayni_skor(seed: int) -> None:
    align = pytest.importorskip("Bio.Align")
    rng = random.Random(seed)
    seq1, seq2 = (
        "".join(rng.choices("ARNDCQEGHILKMFPSTWYV", k=rng.randint(1, 60))) for _ in range(2)
    )
    reference = align.PairwiseAligner(mode="global")
    reference.substitution_matrix = align.substitution_matrices.load("BLOSUM62")
    reference.open_gap_score = reference.extend_gap_score = -8

    scheme = ScoringScheme(matrix_name="BLOSUM62", use_matrix=True, gap_extend=-8)
    result = align_global(seq1, seq2, scheme)
    assert result.stats.score == reference.score(seq1, seq2)
    _check_invariants(result, seq1, seq2)
