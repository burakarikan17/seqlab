"""Gotoh afin boşluk cezalı hizalama birim testleri."""

from __future__ import annotations

import random
import re
from itertools import pairwise

import pytest

from seqlab.algorithms.gotoh import align_affine
from seqlab.algorithms.needleman import align_global
from seqlab.algorithms.scoring import Scorer
from seqlab.algorithms.smith import align_local
from seqlab.core.types import AlignmentMode, AlignmentResult, ScoringScheme

PROTEIN = "ARNDCQEGHILKMFPSTWYV"
BLOSUM = ScoringScheme(matrix_name="BLOSUM62", use_matrix=True, gap_open=-12, gap_extend=-1)
# Ucuz boşluk, ağır uyumsuzluk: karşı dizilerde bitişik boşlukların optimal olduğu durum.
HARSH = ScoringScheme(match_score=3, mismatch_score=-6, gap_open=-2, gap_extend=-1)
AFFINE = ScoringScheme(match_score=5, mismatch_score=-4, gap_open=-10, gap_extend=-1)


def _random_pair(seed: int, alphabet: str) -> tuple[str, str]:
    rng = random.Random(seed)
    first, second = ("".join(rng.choices(alphabet, k=rng.randint(1, 60))) for _ in range(2))
    return first, second


def _rescore(result: AlignmentResult) -> int:
    """Hizalanmış dizilerin skorunu afin sözleşmeyle baştan hesaplar."""
    scheme, scorer = result.scoring, Scorer(result.scoring)
    total, previous_gap = 0, None
    for a, b in zip(result.pair.aligned_seq1, result.pair.aligned_seq2, strict=True):
        gap = 1 if a == "-" else 2 if b == "-" else None
        if gap is None:
            total += scorer.score(a, b)
        else:
            total += scheme.gap_extend if gap == previous_gap else scheme.gap_open
        previous_gap = gap
    return total


def _check_invariants(result: AlignmentResult, seq1: str, seq2: str) -> None:
    assert seq1[result.seq1_start : result.seq1_end] == result.pair.aligned_seq1.replace("-", "")
    assert seq2[result.seq2_start : result.seq2_end] == result.pair.aligned_seq2.replace("-", "")
    assert result.stats.score == _rescore(result)

    path = result.traceback_path
    assert path[0] == (result.seq1_start, result.seq2_start)
    assert path[-1] == (result.seq1_end, result.seq2_end)
    for (i, j), (next_i, next_j) in pairwise(path):
        assert (next_i - i, next_j - j) in {(1, 1), (1, 0), (0, 1)}


# 1. Doğrusala indirgenme


@pytest.mark.parametrize("seed", range(20))
@pytest.mark.parametrize(("mismatch", "g"), [(-1, -2), (-3, -1), (-6, -2)])
def test_acma_uzatmaya_esitse_dogrusal_modelle_ayni(mismatch: int, g: int, seed: int) -> None:
    scheme = ScoringScheme(match_score=3, mismatch_score=mismatch, gap_open=g, gap_extend=g)
    seq1, seq2 = _random_pair(seed, "ACGT")
    for local, linear in ((False, align_global), (True, align_local)):
        affine = align_affine(seq1, seq2, scheme, local=local)
        assert affine.stats.score == linear(seq1, seq2, scheme).stats.score


def test_karsi_dizilerde_bitisik_bosluk() -> None:
    scheme = ScoringScheme(match_score=3, mismatch_score=-3, gap_open=-1, gap_extend=-1)
    result = align_affine("A", "C", scheme)
    assert result.stats.score == -2
    _check_invariants(result, "A", "C")


def test_varsayilan_cezalarda_uzun_karsit_bosluklar() -> None:
    """BLOSUM62 (-12/-1) ile de karşıt yönlü bitişik boşluk optimal olabilir (ADR-08)."""
    result = align_affine("G" * 20, "I" * 20, BLOSUM)
    assert result.stats.score == 2 * (-12 - 19)
    assert result.stats.gap_count == 40
    _check_invariants(result, "G" * 20, "I" * 20)


# 2. Afin modelin tanımlayıcı davranışı


def test_tek_uzun_bosluk_dagitik_bosluklardan_iyidir() -> None:
    seq1 = "ACDEFGHIKLMNPQRS"
    one_block = "ACDEFGMNPQRS"  # HIKL birlikte silinmiş
    scattered = "ACEFHIKMNPRS"  # D, G, L, Q ayrı ayrı silinmiş

    block = align_affine(seq1, one_block, AFFINE)
    spread = align_affine(seq1, scattered, AFFINE)

    assert re.findall("-+", block.pair.aligned_seq2) == ["----"]
    assert block.stats.score == 12 * 5 - 10 - 3 * 1
    assert spread.stats.gap_count == 4
    assert spread.stats.score == 12 * 5 - 4 * 10
    assert block.stats.score > spread.stats.score


# 3. Oracle


def _biopython_aligner(mode: str, scheme: ScoringScheme):
    align = pytest.importorskip("Bio.Align")
    aligner = align.PairwiseAligner(mode=mode)
    if scheme.use_matrix:
        aligner.substitution_matrix = align.substitution_matrices.load(scheme.matrix_name)
    else:
        aligner.match_score = scheme.match_score
        aligner.mismatch_score = scheme.mismatch_score
    aligner.open_gap_score = scheme.gap_open
    aligner.extend_gap_score = scheme.gap_extend
    return aligner


@pytest.mark.oracle
@pytest.mark.parametrize("length", [1, 2, 3, 4])
def test_biopython_bosluk_sozlesmesi(length: int) -> None:
    """Biopython da L uzunluğundaki boşluğu ``open + extend*(L-1)`` skorlar.

    Sözleşme aynı olduğu için oracle testlerinde parametre dönüşümü gerekmez.
    """
    flank1, flank2 = "ACDEFG", "MNPQRS"
    aligner = _biopython_aligner("global", AFFINE)
    score = aligner.score(flank1 + "W" * length + flank2, flank1 + flank2)
    assert 12 * 5 - score == 10 + 1 * (length - 1)


@pytest.mark.oracle
@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize("mode", ["global", "local"])
@pytest.mark.parametrize("scheme", [BLOSUM, HARSH], ids=["blosum62", "agir-uyumsuzluk"])
def test_biopython_ile_ayni_skor(scheme: ScoringScheme, mode: str, seed: int) -> None:
    seq1, seq2 = _random_pair(seed, PROTEIN if scheme.use_matrix else "ACGT")
    result = align_affine(seq1, seq2, scheme, local=mode == "local")
    assert result.stats.score == _biopython_aligner(mode, scheme).score(seq1, seq2)
    _check_invariants(result, seq1, seq2)


# 4. Sınır durumları


@pytest.mark.parametrize(
    ("seq1", "seq2", "global_score", "local_score"),
    [
        ("", "", 0, 0),
        ("A", "", -10, 0),
        ("", "ACG", -12, 0),
        ("A", "A", 5, 5),
        ("A", "C", -4, 0),
    ],
)
def test_sinir_durumlari(seq1: str, seq2: str, global_score: int, local_score: int) -> None:
    for local, expected in ((False, global_score), (True, local_score)):
        result = align_affine(seq1, seq2, AFFINE, local=local)
        assert result.stats.score == expected
        assert result.cells_computed == 3 * len(seq1) * len(seq2)
        _check_invariants(result, seq1, seq2)


@pytest.mark.parametrize("local", [False, True])
def test_ozdes_diziler(local: bool) -> None:
    result = align_affine("ACGTACGT", "ACGTACGT", AFFINE, local=local)
    assert result.stats.score == 8 * 5
    assert result.stats.identity_pct == 100.0
    assert result.mode is (AlignmentMode.LOCAL_AFFINE if local else AlignmentMode.GLOBAL_AFFINE)
    assert result.metadata == {
        "algorithm": "Gotoh",
        "gap_model": "affine",
        "matrices": ["M", "Ix", "Iy"],
    }


@pytest.mark.parametrize("local", [False, True])
def test_pahali_bosluk_acilmaz(local: bool) -> None:
    scheme = ScoringScheme(gap_open=-10_000, gap_extend=-1)
    result = align_affine("ACGTTGCA", "AGTTCGCA", scheme, local=local)
    assert result.stats.gap_count == 0


def test_skor_matrisi() -> None:
    full = align_affine("ACG", "AG", AFFINE)
    assert full.score_matrix[0] == [0, -10, -11]
    assert [row[0] for row in full.score_matrix] == [0, -10, -11, -12]
    light = align_affine("ACG", "AG", AFFINE, keep_matrix=False)
    assert light.score_matrix is None
    assert light.pair == full.pair
    assert light.stats == full.stats
    assert light.traceback_path == full.traceback_path


# 5. Dilim değişmezi


@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize("local", [False, True])
def test_dilim_degismezi(local: bool, seed: int) -> None:
    seq1, seq2 = _random_pair(seed, "ACGT")
    _check_invariants(align_affine(seq1, seq2, AFFINE, local=local), seq1, seq2)
