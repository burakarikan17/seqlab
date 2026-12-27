"""k-mer tohumlamalı heuristik hizalama birim testleri."""

from __future__ import annotations

import inspect
import random
import tracemalloc

import pytest

from seqlab.algorithms.seed_extend import (
    align_seed_extend,
    build_kmer_index,
    chain_seeds,
    find_seeds,
)
from seqlab.algorithms.smith import align_local
from seqlab.core.types import AlignmentMode, AlignmentResult, ScoringScheme

SCHEME = ScoringScheme(match_score=5, mismatch_score=-4, gap_extend=-1)
BLOSUM = ScoringScheme(matrix_name="BLOSUM62", use_matrix=True, gap_extend=-8)
PROTEIN = "ARNDCQEGHILKMFPSTWYV"


def _random_pair(seed: int, alphabet: str, low: int = 20, high: int = 80) -> tuple[str, str]:
    rng = random.Random(seed)
    first, second = ("".join(rng.choices(alphabet, k=rng.randint(low, high))) for _ in range(2))
    return first, second


def _check_slices(result: AlignmentResult, seq1: str, seq2: str) -> None:
    assert seq1[result.seq1_start : result.seq1_end] == result.pair.aligned_seq1.replace("-", "")
    assert seq2[result.seq2_start : result.seq2_end] == result.pair.aligned_seq2.replace("-", "")
    assert result.traceback_path[0] == (result.seq1_start, result.seq2_start)
    assert result.traceback_path[-1] == (result.seq1_end, result.seq2_end)


# Yardımcı fonksiyonlar


def test_kmer_indeksi() -> None:
    assert build_kmer_index("ACGACG", 3) == {"ACG": [0, 3], "CGA": [1], "GAC": [2]}
    assert build_kmer_index("ACG", 3) == {"ACG": [0]}


@pytest.mark.parametrize("k", [0, -1, 4])
def test_kmer_indeksi_gecersiz_k(k: int) -> None:
    with pytest.raises(ValueError, match="k"):
        build_kmer_index("ACG", k)


def test_tohumlar() -> None:
    assert list(find_seeds("TTACGT", "ACGACG", 3)) == [(2, 0), (2, 3)]
    assert list(find_seeds("AC", "ACGT", 3)) == []
    assert list(find_seeds("ACGT", "AC", 3)) == []
    with pytest.raises(ValueError, match="pozitif"):
        find_seeds("ACGT", "ACGT", 0)


def test_zincirleme() -> None:
    # Köşegen 0: örtüşen iki tohum (4 kalıntı). Köşegen 5: ayrık iki tohum (6 kalıntı).
    seeds = [(0, 0), (1, 1), (5, 0), (20, 15), (9, 2)]
    assert chain_seeds(seeds, 3) == [(5, 2, 6), (0, 2, 4), (7, 1, 3)]
    assert chain_seeds([], 3) == []


def test_tohumlar_uretec() -> None:
    seeds = find_seeds("AAAA", "AAAA", 3)
    assert inspect.isgenerator(seeds)
    assert list(seeds) == [(0, 0), (0, 1), (1, 0), (1, 1)]


def test_bitisik_ve_ortusen_tohumlarda_kapsama() -> None:
    # Köşegen 2: [2,5), [3,6) örtüşür; [6,9) bitişik; [12,15) ayrık.
    seeds = [(2, 0), (3, 1), (6, 4), (12, 10)]
    assert chain_seeds(iter(seeds), 3) == [(2, 4, 4 + 3 + 3)]


def test_zincirleme_sirasiz_girdiyi_reddeder() -> None:
    with pytest.raises(ValueError, match="artan"):
        chain_seeds([(5, 5), (1, 1)], 3)


@pytest.mark.slow
def test_tekrarli_dizide_bellek_sinirli() -> None:
    """Regresyon: tohumlar listede tutulurken bu girdi 280 MB kullanıyordu.

    50 MB eşiği ölçülen değerin çok üstünde, eski davranışın çok altındadır.
    """
    sequence = "A" * 2000
    tracemalloc.start()
    try:
        result = align_seed_extend(sequence, sequence, SCHEME, keep_matrix=False)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert result.metadata["seed_count"] == 1998 * 1998
    assert result.stats.score == 2000 * 5
    assert peak < 50 * 2**20


# Değişmezler


@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize(("scheme", "alphabet", "k"), [(SCHEME, "ACGT", 3), (BLOSUM, "AILV", 2)])
def test_tam_bant_smith_waterman_ile_ayni(
    scheme: ScoringScheme, alphabet: str, k: int, seed: int
) -> None:
    seq1, seq2 = _random_pair(seed, alphabet)
    heuristic = align_seed_extend(seq1, seq2, scheme, k=k, band_width=max(len(seq1), len(seq2)))
    exact = align_local(seq1, seq2, scheme)
    assert heuristic.metadata["seed_count"] > 0  # tohum yoksa eşitlik beklenemez
    assert heuristic.stats.score == exact.stats.score
    assert heuristic.score_matrix == exact.score_matrix
    assert heuristic.pair == exact.pair
    assert heuristic.cells_computed == len(seq1) * len(seq2)


def test_tam_bant_uctaki_kosegende_de_matrisi_orter() -> None:
    """Tohum köşegeni bir uçta, optimal bölge öteki uçtadır (uzaklık > max(n, m))."""
    seq1 = "IIVIIVIIVIIVIIV" + "P" * 10 + "HWC"
    seq2 = "HWC" + "G" * 10 + "VVIVVIVVIVVIVVI"
    heuristic = align_seed_extend(seq1, seq2, BLOSUM, band_width=28)
    assert heuristic.metadata["chosen_diagonal"] == 25
    assert heuristic.stats.score == align_local(seq1, seq2, BLOSUM).stats.score


@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize("band_width", [0, 2, 8])
def test_dar_bant_optimali_asamaz(band_width: int, seed: int) -> None:
    seq1, seq2 = _random_pair(seed, "ACGT")
    heuristic = align_seed_extend(seq1, seq2, SCHEME, band_width=band_width)
    assert heuristic.stats.score <= align_local(seq1, seq2, SCHEME).stats.score
    _check_slices(heuristic, seq1, seq2)


@pytest.mark.parametrize("seed", range(10))
def test_matris_tutulmadan_ayni_sonuc(seed: int) -> None:
    seq1, seq2 = _random_pair(seed, "ACGT", 100, 200)
    full = align_seed_extend(seq1, seq2, SCHEME, band_width=4)
    light = align_seed_extend(seq1, seq2, SCHEME, band_width=4, keep_matrix=False)
    assert light.score_matrix is None
    assert light.pair == full.pair
    assert light.stats == full.stats
    assert light.cells_computed == full.cells_computed


# Hız


def test_uzun_dizilerde_hizlanma() -> None:
    seq1, seq2 = _random_pair(0, PROTEIN, 800, 900)
    result = align_seed_extend(seq1, seq2, BLOSUM, keep_matrix=False)
    assert result.metadata["speedup_ratio"] > 5
    assert result.cells_computed <= len(seq1) * 33
    assert result.metadata["full_dp_cells"] == len(seq1) * len(seq2)


# Duyarlılık


def test_iki_kosegene_yayilan_optimal_kacirilir() -> None:
    """Heuristiğin tanımlı davranışıdır, hata değildir.

    Optimal hizalama 20 kalıntılık eklemenin iki yanındaki bölgeleri birleştirir;
    dar bant yalnızca tek köşegenin çevresini gördüğü için birini kaçırır.
    """
    left, right = "ACDEFGHIKLMNPQRSTVY", "YVTSRQPNMLKIHGFEDCA"
    seq1, seq2 = left + right, left + "W" * 20 + right
    heuristic = align_seed_extend(seq1, seq2, SCHEME, band_width=4)
    exact = align_local(seq1, seq2, SCHEME)
    assert exact.stats.score == 38 * 5 - 20
    assert heuristic.stats.score == 19 * 5


# Sınır durumları


@pytest.mark.parametrize(
    ("seq1", "seq2", "k"),
    [("AAAAAA", "CCCCCC", 3), ("", "", 3), ("", "ACGT", 3), ("ACGT", "", 3), ("ACG", "ACG", 4)],
)
def test_tohum_yoksa_bos_hizalama(seq1: str, seq2: str, k: int) -> None:
    result = align_seed_extend(seq1, seq2, SCHEME, k=k)
    assert result.mode is AlignmentMode.SEED_EXTEND
    assert result.stats.score == 0
    assert result.pair.aligned_seq1 == ""
    assert result.cells_computed == 0
    assert result.metadata["chosen_diagonal"] is None
    assert result.metadata["speedup_ratio"] is None
    _check_slices(result, seq1, seq2)


@pytest.mark.parametrize("kwargs", [{"k": 0}, {"band_width": -1}])
def test_gecersiz_parametre(kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        align_seed_extend("ACGT", "ACGT", SCHEME, **kwargs)
