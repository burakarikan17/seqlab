"""Hizalama iş akışı ve API'nin kullandığı diğer servis işlemleri."""

from __future__ import annotations

import uuid
from contextlib import nullcontext
from dataclasses import dataclass, replace

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from seqlab.algorithms import align
from seqlab.core.matrices import (
    AVAILABLE_MATRICES,
    DEFAULT_GAP_PENALTIES,
    default_scheme,
    get_matrix,
)
from seqlab.core.sequence import (
    FastaRecord,
    SequenceError,
    SequenceTooLongError,
    composition,
    detect_sequence_type,
    gc_content,
    parse_fasta,
    validate_sequence,
)
from seqlab.core.types import AlignmentMode, AlignmentResult, ScoringScheme, SequenceType
from seqlab.db import repository
from seqlab.db.models import Analysis, SampleSequence
from seqlab.services.limits import (
    CellLimitError,
    effective_cells,
    format_count,
    heavy_request_slot,
)

_SIMPLE = "simple"
_PROTEIN_MATRICES = frozenset({"BLOSUM62", "PAM250"})


class InvalidParameterError(ValueError):
    """Tutarsız istek parametresi."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class UnknownMatrixError(KeyError):
    """Bilinmeyen skorlama matrisi."""

    field = "scoring.matrix_name"


@dataclass(frozen=True, slots=True)
class ScoringOverrides:
    """İstemcinin verdiği skorlama parametreleri; ``None`` olanlar varsayılandan gelir."""

    matrix_name: str | None = None
    use_matrix: bool | None = None
    match_score: int | None = None
    mismatch_score: int | None = None
    gap_open: int | None = None
    gap_extend: int | None = None


@dataclass(frozen=True, slots=True)
class AlignmentOutcome:
    """Kaydedilmiş bir hizalama."""

    analysis_id: uuid.UUID
    sequence_type: SequenceType
    result: AlignmentResult
    matrix_within_limit: bool
    rows: int
    cols: int


@dataclass(frozen=True, slots=True)
class SequenceSummary:
    """Tek dizi analizi."""

    label: str
    sequence_type: SequenceType
    length: int
    gc_content: float | None
    composition: dict[str, int]


@dataclass(frozen=True, slots=True)
class MatrixDescription:
    """Bir skorlama matrisinin tanımı ve varsayılan cezaları."""

    name: str
    description: str
    alphabet: list[str]
    affine_gap_open: int
    affine_gap_extend: int
    linear_gap_extend: int


def _parse_single(text: str, field: str) -> FastaRecord:
    try:
        records = parse_fasta(text)
    except SequenceError as error:
        error.field = field
        raise
    if len(records) != 1:
        raise InvalidParameterError("Her alanda tek bir FASTA kaydı beklenir.", field)
    return records[0]


def _validate(residues: str, seq_type: SequenceType, field: str, max_length: int) -> str:
    try:
        if len(residues) > max_length:
            raise SequenceTooLongError(
                f"Dizi uzunluğu {len(residues)}, izin verilen en fazla {max_length}."
            )
        return validate_sequence(residues, seq_type)
    except SequenceError as error:
        error.field = field
        raise


def _resolve_scheme(
    seq_type: SequenceType, mode: AlignmentMode, overrides: ScoringOverrides
) -> ScoringScheme:
    name = overrides.matrix_name
    if name is not None:
        name = _SIMPLE if name.lower() == _SIMPLE else name.upper()
        if name != _SIMPLE and name not in AVAILABLE_MATRICES:
            raise UnknownMatrixError(f"Bilinmeyen skorlama matrisi: {overrides.matrix_name}")

    use_matrix = overrides.use_matrix
    if use_matrix is None:
        gave_scores = overrides.match_score is not None or overrides.mismatch_score is not None
        use_matrix = name != _SIMPLE and not (name is None and gave_scores)

    scheme = default_scheme(seq_type, mode, use_matrix)
    changes: dict[str, object] = {}
    if use_matrix and name is not None:
        if name == _SIMPLE:
            raise InvalidParameterError("use_matrix=true iken 'simple' seçilemez.", "scoring")
        if (name in _PROTEIN_MATRICES) != (seq_type is SequenceType.PROTEIN):
            raise InvalidParameterError(
                f"{name} matrisi {seq_type.value} dizileriyle kullanılamaz.",
                "scoring.matrix_name",
            )
        penalties = DEFAULT_GAP_PENALTIES[name]
        gap_open, gap_extend = penalties["affine"]
        if mode not in (AlignmentMode.GLOBAL_AFFINE, AlignmentMode.LOCAL_AFFINE):
            gap_extend = penalties["linear"]
        changes = {"matrix_name": name, "gap_open": gap_open, "gap_extend": gap_extend}
    elif not use_matrix:
        for key in ("match_score", "mismatch_score"):
            if (value := getattr(overrides, key)) is not None:
                changes[key] = value

    for key in ("gap_open", "gap_extend"):
        if (value := getattr(overrides, key)) is not None:
            changes[key] = value
    try:
        return replace(scheme, **changes)
    except ValueError as error:
        raise InvalidParameterError(str(error), "scoring") from error


def _check_cell_limit(mode: AlignmentMode, cells: int, limit: int) -> None:
    if cells <= limit:
        return
    advice = "Dizileri kısaltın."
    if mode in (AlignmentMode.GLOBAL_AFFINE, AlignmentMode.LOCAL_AFFINE):
        advice = (
            "Doğrusal boşluk cezalı bir moda (global veya local) geçin ya da dizileri kısaltın."
        )
    raise CellLimitError(
        f"Bu hizalama {format_count(cells)} etkin hücre gerektiriyor; sınır "
        f"{format_count(limit)}. {advice}"
    )


def run_alignment(
    db: Session,
    *,
    session_token: str,
    seq1: str,
    seq2: str,
    mode: AlignmentMode,
    overrides: ScoringOverrides,
    sequence_type: SequenceType | None,
    include_matrix: bool,
    max_sequence_length: int,
    max_matrix_dimension: int,
    max_effective_cells: int,
    large_alignment_cell_threshold: int,
    max_concurrent_heavy_requests: int,
) -> AlignmentOutcome:
    """Girdileri ayrıştırır, doğrular, hizalar ve sonucu kaydeder.

    Tür verilmemişse iki dizi birlikte değerlendirilerek tek tür seçilir. Dizilerden
    biri ``max_matrix_dimension``'dan uzunsa skor matrisi hiç tutulmaz (ADR-04).

    Raises:
        SequenceError: Dizi geçersizse (``field`` özniteliği dolu).
        InvalidParameterError: Parametreler tutarsızsa.
        UnknownMatrixError: Matris adı bilinmiyorsa.
        CellLimitError: Etkin hücre tavanı aşılırsa (hesaplama başlamadan).
        ResourceBusyError: Büyük bir istek için ortak havuzda yer yoksa.
    """
    first, second = _parse_single(seq1, "seq1"), _parse_single(seq2, "seq2")
    seq_type = sequence_type or detect_sequence_type(first.residues + second.residues)
    residues1 = _validate(first.residues, seq_type, "seq1", max_sequence_length)
    residues2 = _validate(second.residues, seq_type, "seq2", max_sequence_length)
    scheme = _resolve_scheme(seq_type, mode, overrides)

    cells = effective_cells(mode, len(residues1), len(residues2))
    _check_cell_limit(mode, cells, max_effective_cells)

    within_limit = max(len(residues1), len(residues2)) <= max_matrix_dimension
    slot = (
        heavy_request_slot(max_concurrent_heavy_requests)
        if cells > large_alignment_cell_threshold
        else nullcontext()
    )
    with slot:
        result = align(
            mode, residues1, residues2, scheme, keep_matrix=include_matrix and within_limit
        )
    analysis = repository.create_analysis(
        db,
        session_token=session_token,
        result=result,
        seq1_label=first.label,
        seq2_label=second.label,
        seq1_residues=residues1,
        seq2_residues=residues2,
        sequence_type=seq_type.value,
    )
    return AlignmentOutcome(
        analysis.id, seq_type, result, within_limit, len(residues1) + 1, len(residues2) + 1
    )


def list_analyses(db: Session, session_token: str, limit: int, offset: int) -> list[Analysis]:
    """Oturumun analiz geçmişini döndürür."""
    return repository.list_analyses(db, session_token, limit, offset)


def get_analysis(db: Session, analysis_id: uuid.UUID) -> Analysis | None:
    """Analizi oturumdan bağımsız döndürür; kimliği bilmek yeterlidir (ADR-09)."""
    return repository.get_analysis(db, analysis_id)


def delete_analysis(db: Session, analysis_id: uuid.UUID, session_token: str) -> bool:
    """Oturuma ait analizi siler."""
    return repository.delete_analysis(db, analysis_id, session_token=session_token)


def list_samples(db: Session) -> list[SampleSequence]:
    """Örnek dizi kütüphanesini döndürür."""
    return repository.list_sample_sequences(db)


def database_is_available(db: Session) -> bool:
    """Veritabanına erişilip erişilemediğini döndürür."""
    try:
        repository.ping(db)
    except SQLAlchemyError:
        return False
    return True


def analyze_sequence(
    text: str, sequence_type: SequenceType | None, max_length: int
) -> SequenceSummary:
    """Tek bir dizinin tür, uzunluk, GC ve kompozisyon özetini çıkarır."""
    record = _parse_single(text, "sequence")
    seq_type = sequence_type or detect_sequence_type(record.residues)
    residues = _validate(record.residues, seq_type, "sequence", max_length)
    return SequenceSummary(
        label=record.label,
        sequence_type=seq_type,
        length=len(residues),
        gc_content=None if seq_type is SequenceType.PROTEIN else round(gc_content(residues), 2),
        composition=composition(residues),
    )


def describe_matrices() -> list[MatrixDescription]:
    """Kullanılabilir matrisleri, alfabelerini ve varsayılan cezalarını döndürür."""
    descriptions = []
    for name, description in AVAILABLE_MATRICES.items():
        penalties = DEFAULT_GAP_PENALTIES[name]
        gap_open, gap_extend = penalties["affine"]
        descriptions.append(
            MatrixDescription(
                name=name,
                description=description,
                alphabet=list(get_matrix(name)),
                affine_gap_open=gap_open,
                affine_gap_extend=gap_extend,
                linear_gap_extend=penalties["linear"],
            )
        )
    return descriptions
