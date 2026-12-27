"""services.limits birim testleri."""

from __future__ import annotations

import pytest

from seqlab.core.types import AlignmentMode
from seqlab.services.limits import ResourceBusyError, effective_cells, heavy_request_slot


@pytest.mark.parametrize(
    ("mode", "factor"),
    [
        (AlignmentMode.GLOBAL, 1),
        (AlignmentMode.LOCAL, 1),
        (AlignmentMode.GLOBAL_AFFINE, 3),
        (AlignmentMode.LOCAL_AFFINE, 3),
        (AlignmentMode.SEED_EXTEND, 1),
    ],
)
def test_etkin_hucre(mode: AlignmentMode, factor: int) -> None:
    assert effective_cells(mode, 100, 200) == factor * 100 * 200


def test_yuva_siniri_ve_iadesi() -> None:
    with heavy_request_slot(1), pytest.raises(ResourceBusyError), heavy_request_slot(1):
        pass
    with heavy_request_slot(1):
        pass
