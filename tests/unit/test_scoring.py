"""algorithms.scoring birim testleri."""

from __future__ import annotations

import pytest

from seqlab.algorithms.scoring import Scorer, build_match_line, compute_statistics
from seqlab.core.types import AlignedPair, ScoringScheme

BLOSUM = Scorer(ScoringScheme(matrix_name="BLOSUM62", use_matrix=True))


def test_iki_kip() -> None:
    simple = Scorer(ScoringScheme(match_score=3, mismatch_score=-2))
    assert (simple.score("A", "A"), simple.score("A", "C")) == (3, -2)
    assert BLOSUM.score("W", "W") == 11
    assert BLOSUM.is_positive("Y", "F")
    assert not BLOSUM.is_positive("A", "G")  # skor 0


def test_bilinmeyen_sembol() -> None:
    assert BLOSUM.score("J", "A") == BLOSUM.score("X", "A")
    dna = Scorer(ScoringScheme(matrix_name="EDNAFULL", use_matrix=True))
    assert dna.score("A", "?") == dna.score("A", "N")


def test_eslesme_satiri() -> None:
    assert build_match_line("WYA-", "WFGA", BLOSUM) == "|:. "


def test_istatistikler() -> None:
    pair = AlignedPair("WYA-", "WFGA", "|:. ")
    stats = compute_statistics(pair, 7, BLOSUM, seq1_length=6, seq2_length=4)
    assert (stats.match_count, stats.mismatch_count, stats.gap_count) == (1, 2, 1)
    assert stats.alignment_length == 4
    assert (stats.identity_pct, stats.similarity_pct, stats.gap_pct) == (25.0, 50.0, 25.0)
    assert (stats.seq1_coverage_pct, stats.seq2_coverage_pct) == (50.0, 100.0)


def test_yuvarlama() -> None:
    stats = compute_statistics(AlignedPair("AAA", "ACC", "|.."), 0, BLOSUM, 3, 3)
    assert stats.identity_pct == pytest.approx(33.33)


def test_bos_hizalama() -> None:
    stats = compute_statistics(AlignedPair("", "", ""), 0, BLOSUM, 0, 0)
    assert stats.alignment_length == 0
    assert stats.identity_pct == stats.gap_pct == stats.seq1_coverage_pct == 0.0
