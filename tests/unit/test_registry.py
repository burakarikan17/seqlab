"""algorithms.registry birim testleri."""

from __future__ import annotations

import pytest

from seqlab.algorithms import ALIGNERS, align
from seqlab.algorithms.gotoh import align_affine
from seqlab.algorithms.needleman import align_global
from seqlab.algorithms.smith import align_local
from seqlab.core.types import AlignmentMode, ScoringScheme

SCHEME = ScoringScheme(gap_open=-5, gap_extend=-2)
SEQ1, SEQ2 = "TTTTGATTACAGGG", "CCGATCACCCCC"

# (mod, beklenen algoritma adı, doğrudan çağrı)
_CASES = [
    (AlignmentMode.GLOBAL, "Needleman-Wunsch", lambda a, b, s: align_global(a, b, s)),
    (AlignmentMode.LOCAL, "Smith-Waterman", lambda a, b, s: align_local(a, b, s)),
    (AlignmentMode.GLOBAL_AFFINE, "Gotoh", lambda a, b, s: align_affine(a, b, s, local=False)),
    (AlignmentMode.LOCAL_AFFINE, "Gotoh", lambda a, b, s: align_affine(a, b, s, local=True)),
]


@pytest.mark.parametrize(("mode", "algorithm", "direct"), _CASES)
def test_dogru_algoritma_cagrilir(mode, algorithm, direct) -> None:
    result = align(mode, SEQ1, SEQ2, SCHEME)
    expected = direct(SEQ1, SEQ2, SCHEME)
    assert result.mode is mode
    assert result.metadata["algorithm"] == algorithm
    assert result.stats.score == expected.stats.score
    assert result.pair == expected.pair


@pytest.mark.parametrize("mode", [case[0] for case in _CASES])
def test_secenekler_aktarilir(mode: AlignmentMode) -> None:
    assert align(mode, SEQ1, SEQ2, SCHEME, keep_matrix=False).score_matrix is None


def test_tum_modlar_kayitli() -> None:
    assert set(ALIGNERS) == set(AlignmentMode)


def test_seed_extend_henuz_yok() -> None:
    with pytest.raises(NotImplementedError, match="henüz uygulanmadı"):
        align(AlignmentMode.SEED_EXTEND, SEQ1, SEQ2, SCHEME)


def test_bilinmeyen_mod() -> None:
    with pytest.raises(ValueError, match="Bilinmeyen hizalama modu"):
        align("semi_global", SEQ1, SEQ2, SCHEME)
