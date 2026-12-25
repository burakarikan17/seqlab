"""Hizalama modlarını algoritmalara eşleyen kayıt defteri."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from seqlab.algorithms.gotoh import align_affine
from seqlab.algorithms.needleman import align_global
from seqlab.algorithms.smith import align_local
from seqlab.core.types import AlignmentMode, AlignmentResult, ScoringScheme

AlignerFn = Callable[..., AlignmentResult]


def _align_global_affine(
    seq1: str, seq2: str, scheme: ScoringScheme, *, keep_matrix: bool = True
) -> AlignmentResult:
    return align_affine(seq1, seq2, scheme, local=False, keep_matrix=keep_matrix)


def _align_local_affine(
    seq1: str, seq2: str, scheme: ScoringScheme, *, keep_matrix: bool = True
) -> AlignmentResult:
    return align_affine(seq1, seq2, scheme, local=True, keep_matrix=keep_matrix)


def _align_seed_extend(
    seq1: str, seq2: str, scheme: ScoringScheme, *, keep_matrix: bool = True
) -> AlignmentResult:
    raise NotImplementedError("k-mer tohumlamalı hizalama (seed_extend) henüz uygulanmadı.")


ALIGNERS: dict[AlignmentMode, AlignerFn] = {
    AlignmentMode.GLOBAL: align_global,
    AlignmentMode.LOCAL: align_local,
    AlignmentMode.GLOBAL_AFFINE: _align_global_affine,
    AlignmentMode.LOCAL_AFFINE: _align_local_affine,
    AlignmentMode.SEED_EXTEND: _align_seed_extend,
}


def align(
    mode: AlignmentMode,
    seq1: str,
    seq2: str,
    scheme: ScoringScheme,
    **kwargs: Any,
) -> AlignmentResult:
    """İstenen moda uygun algoritmayı çalıştırır.

    Args:
        mode: Hizalama modu.
        seq1: Birinci dizi.
        seq2: İkinci dizi.
        scheme: Skorlama şeması.
        **kwargs: Algoritmaya aktarılan seçenekler (ör. ``keep_matrix``).

    Returns:
        Hizalama sonucu.

    Raises:
        ValueError: Mod bilinmiyorsa.
        NotImplementedError: Mod henüz uygulanmadıysa.
    """
    aligner = ALIGNERS.get(mode)
    if aligner is None:
        choices = ", ".join(ALIGNERS)
        raise ValueError(f"Bilinmeyen hizalama modu: {mode}. Seçenekler: {choices}")
    return aligner(seq1, seq2, scheme, **kwargs)
