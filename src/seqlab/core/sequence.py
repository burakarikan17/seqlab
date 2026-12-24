"""Dizi ayrıştırma, doğrulama ve temel dizi analizi."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from seqlab.core.types import SequenceType

MAX_SEQUENCE_LENGTH = 5000
DEFAULT_LABEL = "dizi"

# Alfabeler skorlama matrislerinin sembolleriyle uyumludur.
_ALPHABETS = {
    SequenceType.DNA: frozenset("ACGTRYSWKMBDHVN"),
    SequenceType.RNA: frozenset("ACGURYSWKMBDHVN"),
    SequenceType.PROTEIN: frozenset("ARNDCQEGHILKMFPSTWYVBZX*"),
}

# Belirsizlik kodlu nükleik asidi proteinden ayırmak için gereken en düşük A/C/G/T/U/N oranı.
_NUCLEOTIDE_THRESHOLD = 0.9

_DNA_COMPLEMENT = str.maketrans("ACGTRYSWKMBDHVN", "TGCAYRSWMKVHDBN")
_RNA_COMPLEMENT = str.maketrans("ACGURYSWKMBDHVN", "UGCAYRSWMKVHDBN")


class SequenceError(ValueError):
    """Geçersiz dizi girdisi."""


class SequenceTooLongError(SequenceError):
    """Dizi uzunluk sınırını aşıyor."""


@dataclass(frozen=True, slots=True)
class FastaRecord:
    """Tek bir FASTA kaydı."""

    label: str
    residues: str


def clean_sequence(raw: str) -> str:
    """Boşluk ve rakamları atıp diziyi büyük harfe çevirir.

    Args:
        raw: Ham dizi metni (satır numaralı biçimler dahil).

    Returns:
        Temizlenmiş dizi.
    """
    return "".join(ch for ch in raw if not ch.isspace() and not ch.isdigit()).upper()


def parse_fasta(text: str) -> list[FastaRecord]:
    """FASTA veya başlıksız düz metin girdisini ayrıştırır.

    ``;`` ile başlayan satırlar yorum sayılır. Alfabe doğrulaması yapılmaz;
    bunun için :func:`validate_sequence` kullanılır.

    Args:
        text: Bir veya daha çok FASTA kaydı ya da düz dizi metni.

    Returns:
        Kayıt listesi. Başlıksız girdi tek kayıt olarak döner.

    Raises:
        SequenceError: Girdi boşsa, bir başlığın dizisi yoksa veya ilk
            başlıktan önce dizi verisi varsa.
    """
    records: list[FastaRecord] = []
    label: str | None = None
    chunks: list[str] = []

    def flush() -> None:
        residues = clean_sequence("".join(chunks))
        if not residues:
            if label is not None:
                raise SequenceError(f"'{label}' kaydında dizi verisi yok.")
            return
        if label is None and records:
            raise SequenceError("Dizi verisi bir başlığa ait değil.")
        records.append(FastaRecord(label or DEFAULT_LABEL, residues))

    # Windows düzenleyicilerinden gelen BOM karakteri atılır.
    for line in text.removeprefix("\ufeff").splitlines():
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith(">"):
            if label is None and chunks:
                raise SequenceError("İlk FASTA başlığından önce dizi verisi var.")
            if label is not None:
                flush()
            label = line[1:].strip() or f"{DEFAULT_LABEL}_{len(records) + 1}"
            chunks = []
        else:
            chunks.append(line)

    flush()
    if not records:
        raise SequenceError("Dizi boş.")
    return records


def detect_sequence_type(sequence: str) -> SequenceType:
    """Dizi türünü içeriğe bakarak tahmin eder.

    Tüm karakterler IUPAC nükleotit kodu ve en az %90'ı A/C/G/T/U/N ise
    dizi nükleik asit (U içeriyorsa RNA), aksi halde protein sayılır.
    Yalnızca A, C, G içeren kısa peptitler DNA olarak algılanır.

    Args:
        sequence: Dizi metni.

    Returns:
        Tahmin edilen dizi türü.

    Raises:
        SequenceError: Dizi boşsa.
    """
    cleaned = clean_sequence(sequence)
    if not cleaned:
        raise SequenceError("Dizi boş.")

    symbols = set(cleaned)
    core_count = sum(cleaned.count(base) for base in "ACGTUN")
    if core_count / len(cleaned) >= _NUCLEOTIDE_THRESHOLD:
        for seq_type in (SequenceType.DNA, SequenceType.RNA):
            if symbols <= _ALPHABETS[seq_type]:
                return seq_type
    return SequenceType.PROTEIN


def validate_sequence(sequence: str, seq_type: SequenceType | None = None) -> str:
    """Diziyi temizler ve doğrular.

    Args:
        sequence: Dizi metni.
        seq_type: Beklenen tür; verilmezse otomatik tespit edilir.

    Returns:
        Temizlenmiş dizi.

    Raises:
        SequenceError: Dizi boşsa veya alfabe dışı karakter içeriyorsa.
        SequenceTooLongError: Dizi ``MAX_SEQUENCE_LENGTH`` sınırını aşıyorsa.
    """
    cleaned = clean_sequence(sequence)
    if not cleaned:
        raise SequenceError("Dizi boş.")
    if len(cleaned) > MAX_SEQUENCE_LENGTH:
        raise SequenceTooLongError(
            f"Dizi uzunluğu {len(cleaned)}, izin verilen en fazla {MAX_SEQUENCE_LENGTH}."
        )

    seq_type = seq_type or detect_sequence_type(cleaned)
    invalid = sorted(set(cleaned) - _ALPHABETS[seq_type])
    if invalid:
        raise SequenceError(
            f"{seq_type.value} alfabesinde geçersiz karakter(ler): {', '.join(invalid)}"
        )
    return cleaned


def gc_content(sequence: str) -> float:
    """GC yüzdesini hesaplar.

    Yalnızca GC durumu belli olan semboller (A, C, G, T, U, S, W) sayılır.

    Args:
        sequence: Nükleik asit dizisi.

    Returns:
        0-100 aralığında GC yüzdesi; sayılabilir sembol yoksa 0.
    """
    counts = Counter(clean_sequence(sequence))
    gc = sum(counts[base] for base in "GCS")
    total = gc + sum(counts[base] for base in "ATUW")
    return 100.0 * gc / total if total else 0.0


def reverse_complement(sequence: str, seq_type: SequenceType | None = None) -> str:
    """Ters tümleyen diziyi döndürür.

    Args:
        sequence: DNA veya RNA dizisi.
        seq_type: Dizi türü; verilmezse U içeren dizi RNA, diğerleri DNA sayılır.

    Returns:
        Ters tümleyen dizi.

    Raises:
        SequenceError: Tür protein ise veya dizi geçersizse.
    """
    if seq_type is None:
        seq_type = SequenceType.RNA if "U" in sequence.upper() else SequenceType.DNA
    if seq_type is SequenceType.PROTEIN:
        raise SequenceError("Protein dizisinin ters tümleyeni alınamaz.")

    cleaned = validate_sequence(sequence, seq_type)
    table = _RNA_COMPLEMENT if seq_type is SequenceType.RNA else _DNA_COMPLEMENT
    return cleaned.translate(table)[::-1]


def composition(sequence: str) -> dict[str, int]:
    """Dizideki her sembolün sayısını döndürür.

    Args:
        sequence: Dizi metni.

    Returns:
        Sembole göre sıralı ``sembol -> adet`` sözlüğü.
    """
    return dict(sorted(Counter(clean_sequence(sequence)).items()))
