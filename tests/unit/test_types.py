"""core.types birim testleri."""

from __future__ import annotations

import pytest

from seqlab.core.types import AlignmentMode, ScoringScheme


def test_hizalama_modlari() -> None:
    """Mod değerleri API sözleşmesiyle aynı olmalıdır."""
    assert [mode.value for mode in AlignmentMode] == [
        "global",
        "local",
        "global_affine",
        "local_affine",
        "seed_extend",
    ]


@pytest.mark.parametrize("field_name", ["gap_open", "gap_extend"])
def test_pozitif_bosluk_cezasi_reddedilir(field_name: str) -> None:
    with pytest.raises(ValueError, match="pozitif olamaz"):
        ScoringScheme(**{field_name: 1})
