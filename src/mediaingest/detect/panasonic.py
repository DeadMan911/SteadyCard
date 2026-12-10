"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/panasonic.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from . import Detection, register
from .boxes import open_boxes, read_payload

__all__ = ["PanasonicP2Detector", "detect_profile"]

_P2_NS: Final[str] = "urn:schemas-Professional-Plug-in:P2:CameraMetadata"
_GAMMA_RE: Final[re.Pattern[str]] = re.compile(r"<CaptureGamma>\s*([^<\s]+)\s*</CaptureGamma>", re.IGNORECASE)
_GAMUT_RE: Final[re.Pattern[str]] = re.compile(r"<CaptureGamut>\s*([^<\s]+)\s*</CaptureGamut>", re.IGNORECASE)


def _canon(value: str | None) -> str | None:
    if not value:
        return None
    return value.strip().lower().replace("_", "-").replace(".", "")


def detect_profile(path: str | Path) -> tuple[str | None, str | None] | None:
    """Read ``(gamma, gamut)`` from the P2 XML payload, or ``None``."""
    try:
        with Path(path).open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return None
            for box in open_boxes(fh, 0, end):
                if box.btype != b"meta":
                    continue
                child_start = box.payload + 4
                for inner in open_boxes(fh, child_start, box.end):
                    if inner.btype != b"xml " or inner.size > 1024 * 1024:
                        continue
                    text = read_payload(fh, inner).decode("utf-8", "replace")
                    if _P2_NS not in text and "Panasonic" not in text:
                        continue
                    gamma = _GAMMA_RE.search(text)
                    gamut = _GAMUT_RE.search(text)
                    if gamma is None and gamut is None:
                        continue
                    return _canon(gamma.group(1) if gamma else None), _canon(
                        gamut.group(1) if gamut else None
                    )
    except OSError:
        return None
    return None


class PanasonicP2Detector:
    vendor = "Panasonic"
    family_id = "panasonic"

    def detect(self, path: Path) -> Detection:
        profile = detect_profile(path)
        if profile is None:
            return Detection(None, None, None, None)
        gamma, gamut = profile
        if gamma is None and gamut is None:
            return Detection(None, None, None, None)
        return Detection("Panasonic", gamma, gamut, "p2-xml")


register(PanasonicP2Detector())
