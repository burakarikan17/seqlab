"""core.sequence birim testleri."""

from __future__ import annotations

import pytest

from seqlab.core.sequence import (
    MAX_SEQUENCE_LENGTH,
    FastaRecord,
    SequenceError,
    SequenceTooLongError,
    composition,
    detect_sequence_type,
    gc_content,
    parse_fasta,
    reverse_complement,
    validate_sequence,
)
from seqlab.core.types import SequenceType


def test_cok_kayitli_fasta() -> None:
    text = "\ufeff>a insan\r\nacg t\r\nACGT\r\n\r\n; yorum\n>b\nMVLS"
    assert parse_fasta(text) == [FastaRecord("a insan", "ACGTACGT"), FastaRecord("b", "MVLS")]


def test_basliksiz_duz_metin() -> None:
    assert parse_fasta("1 acgt\n5 ttaa") == [FastaRecord("dizi", "ACGTTTAA")]


@pytest.mark.parametrize("text", ["", "  \n ", ">a", ">a\n>b\nACGT", "ACGT\n>a\nACGT"])
def test_gecersiz_fasta(text: str) -> None:
    with pytest.raises(SequenceError):
        parse_fasta(text)


@pytest.mark.parametrize(
    ("sequence", "expected"),
    [
        ("ACGTNACGT", SequenceType.DNA),
        ("ACGTACGTAR", SequenceType.DNA),
        ("ACGUACGU", SequenceType.RNA),
        ("MVLSPADKTN", SequenceType.PROTEIN),
    ],
)
def test_tur_tespiti(sequence: str, expected: SequenceType) -> None:
    assert detect_sequence_type(sequence) is expected


def test_uzunluk_siniri() -> None:
    assert len(validate_sequence("A" * MAX_SEQUENCE_LENGTH)) == MAX_SEQUENCE_LENGTH
    with pytest.raises(SequenceTooLongError):
        validate_sequence("A" * (MAX_SEQUENCE_LENGTH + 1))


@pytest.mark.parametrize(
    ("sequence", "seq_type"),
    [("ACGTXZ", SequenceType.DNA), ("AC-GT", None), ("ACGTU", None), ("   ", None)],
)
def test_gecersiz_dizi(sequence: str, seq_type: SequenceType | None) -> None:
    with pytest.raises(SequenceError):
        validate_sequence(sequence, seq_type)


def test_gc_orani() -> None:
    assert gc_content("GGCCAATT") == 50.0
    assert gc_content("GCNN") == 100.0
    assert gc_content("") == 0.0


def test_ters_tumleyen() -> None:
    assert reverse_complement("aacgtr") == "YACGTT"
    assert reverse_complement("AACGU") == "ACGUU"
    with pytest.raises(SequenceError):
        reverse_complement("MVLS", SequenceType.PROTEIN)


def test_kompozisyon() -> None:
    assert composition("tga ca") == {"A": 2, "C": 1, "G": 1, "T": 1}
