"""Hesaplama uç noktalarının ortak kaynak sınırları (ADR-10)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from seqlab.core.types import AlignmentMode

_AFFINE_MODES = frozenset({AlignmentMode.GLOBAL_AFFINE, AlignmentMode.LOCAL_AFFINE})

_heavy_lock = threading.Lock()
_active_heavy = 0


class ResourceBusyError(RuntimeError):
    """Ağır istek havuzu dolu; istek daha sonra yinelenmeli."""

    code = "server_busy"
    retry_after_seconds = 30


class CellLimitError(ValueError):
    """İstek etkin hücre tavanını aşıyor."""

    field: str | None = None


def effective_cells(mode: AlignmentMode, n: int, m: int) -> int:
    """Bir hizalamanın etkin hücre sayısı.

    Afin modlar üç matris doldurduğu için ``3 * n * m``, diğerleri ``n * m``'dir.
    Heuristik mod için de ``n * m`` sayılır: tohum sayısı en kötü durumda ``n * m``'ye
    yaklaşır.
    """
    return (3 if mode in _AFFINE_MODES else 1) * n * m


def format_count(value: int) -> str:
    """Tamsayıyı Türkçe binlik ayırıcıyla yazar."""
    return f"{value:,}".replace(",", ".")


@contextmanager
def heavy_request_slot(limit: int) -> Iterator[None]:
    """Ağır bir istek için ortak havuzdan yer ayırır; süreç içinde geçerlidir.

    Büyük hizalamalar ve benchmark koşumları aynı havuzu kullanır (ADR-10).

    Args:
        limit: Aynı anda çalışabilecek en fazla ağır istek sayısı.

    Raises:
        ResourceBusyError: Boş yer yoksa (beklemeden).
    """
    global _active_heavy
    with _heavy_lock:
        if _active_heavy >= limit:
            raise ResourceBusyError(
                "Sunucu şu anda başka ağır hesaplamalarla meşgul; birazdan yineleyin."
            )
        _active_heavy += 1
    try:
        yield
    finally:
        with _heavy_lock:
            _active_heavy -= 1
