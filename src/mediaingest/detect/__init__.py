"""Vendored from steady-color commit 6ed09b6
(`src/steadycolor/detect/__init__.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final, Protocol

from .registry import FAMILIES

__all__ = ["Detection", "Detector", "detect", "register", "registry"]


@dataclass(frozen=True)
class Detection:
    vendor: str | None
    gamma: str | None
    primaries: str | None
    source: str | None  # e.g. 'nrt' (container NRT XML), 'colr', 'xmp'
    skip_reason: str | None = None  # why nothing was found (family gating)
    note: str | None = None  # human-readable profile name (vendor wording)

    @property
    def detected(self) -> bool:
        return self.gamma is not None or self.primaries is not None


EMPTY: Final[Detection] = Detection(None, None, None, None)


class Detector(Protocol):
    vendor: str
    family_id: str

    def detect(self, path: Path) -> Detection: ...


_REGISTRY: list[Detector] = []


def register(detector: Detector) -> Detector:
    _REGISTRY.append(detector)
    return detector


def registry() -> tuple[Detector, ...]:
    return tuple(_REGISTRY)


def _family_label(family_id: str) -> str:
    info = FAMILIES.get(family_id)
    return info.label if info is not None else family_id


def detect(
    path: str | Path,
    *,
    enabled_families: frozenset[str] | None = None,
) -> Detection:
    """First detector of an enabled family that proves a profile wins.

    ``enabled_families=None`` runs every registered detector.  When no
    detector qualifies, the returned ``Detection`` carries a human-readable
    ``skip_reason`` (search off, or which families were active).
    """
    p = Path(path)
    active = [det for det in _REGISTRY if enabled_families is None or det.family_id in enabled_families]
    if not active:
        return Detection(None, None, None, None, "поиск профиля выключен (нет активных семейств)")
    labels = ", ".join(_family_label(det.family_id) for det in active)
    for det in active:
        try:
            result = det.detect(p)
        except Exception:  # noqa: BLE001 - one broken file/detector must not kill the scan
            continue
        if result.detected:
            return result
    return Detection(None, None, None, None, f"профиль не найден (семейства: {labels})")


# ---- built-in vendors (import order = priority) ---------------------------
from . import sony as _sony  # noqa: E402,F401,I001  isort: skip (priority)
from . import panasonic as _panasonic  # noqa: E402,F401,I001  isort: skip
from . import dji as _dji  # noqa: E402,F401,I001  isort: skip
from . import bmd as _bmd  # noqa: E402,F401,I001  isort: skip
from . import canon as _canon  # noqa: E402,F401,I001  isort: skip
from . import colr as _colr  # noqa: E402,F401,I001  isort: skip (generic fallback, last)
