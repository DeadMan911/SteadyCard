"""Vendored from steady-color commit 6ed09b6
(`src/steadycolor/detect/canon.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO, Final

from . import Detection, register
from .boxes import Box, open_boxes, read_payload, walk

__all__ = ["CanonDetector", "detect_profile"]

_CANON_UUID: Final[bytes] = bytes.fromhex("85c0b687820f11e08111f4ce462b6a48")
_GAMMA_BY_ENUM: Final[dict[int, str]] = {
    1: "canon-log",
    2: "canon-log2",
    3: "canon-log3",
}
_CINEMA_GAMUT: Final[tuple[int, int]] = (1, 1)


def _pair(fh: BinaryIO, box: Box) -> tuple[int, int] | None:
    payload = read_payload(fh, box, limit=64)
    if len(payload) < 8:
        return None
    enabled, enum = struct.unpack(">II", payload[:8])
    return enabled, enum


def _cnop_pair(fh: BinaryIO, uuid_box: Box, wanted: bytes) -> tuple[int, int] | None:
    """One CNOP child's ``[enabled, enum]`` pair from a Canon uuid box."""
    for box in open_boxes(fh, uuid_box.payload + 16, uuid_box.end):
        if box.btype != b"CNOP":
            continue
        for child in open_boxes(fh, box.payload, box.end):
            if child.btype == wanted:
                return _pair(fh, child)
    return None


def detect_profile(path: str | Path) -> Detection:
    """Canon Log profile from the uuid/CNOP atoms, or an empty Detection."""
    empty = Detection(None, None, None, None)
    if Path(path).suffix.lower() == ".crm":
        # Canon RAW Light: fixed Cinema Gamut / Canon Log 2 decode (vendor
        # docs + live Resolve importer assignment, see module docstring).
        return Detection("Canon", "canon-log2", "canon-cinema-gamut", "crm")
    try:
        with Path(path).open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return empty
            for box in walk(fh, 0, end):
                if box.btype != b"uuid" or box.size < 16:
                    continue
                fh.seek(box.payload)
                if fh.read(16) != _CANON_UUID:
                    continue
                cnl = _cnop_pair(fh, box, b"CNLG")
                if cnl is None:
                    continue
                enabled, enum = cnl
                gamma = _GAMMA_BY_ENUM.get(enum) if enabled == 1 else None
                if gamma is None:
                    # Log off (or an enum we cannot name): the colr family
                    # may still prove a standard/HDR profile on this file.
                    return empty
                primaries = "canon-cinema-gamut" if _cnop_pair(fh, box, b"CNLC") == _CINEMA_GAMUT else None
                return Detection("Canon", gamma, primaries, "cnop")
    except OSError:
        return empty
    return empty


class CanonDetector:
    vendor = "Canon"
    family_id = "canon"

    def detect(self, path: Path) -> Detection:
        return detect_profile(path)


register(CanonDetector())
