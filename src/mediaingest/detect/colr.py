"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/colr.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO

from . import Detection, register
from .boxes import open_boxes, read_payload

__all__ = ["ColrDetector", "detect_profile"]

# ISO/IEC 23001-8 colour primaries / transfer characteristics we can interpret.
_PRIMARIES: dict[int, str] = {1: "rec709", 9: "bt2020"}
_TRANSFER: dict[int, str] = {1: "rec709", 16: "pq", 18: "hlg"}


def _first_video_colr(fh: BinaryIO, start: int, end: int, depth: int = 0) -> tuple[int, int] | None:
    """``(primaries, transfer)`` of the first video trak's ``colr`` box."""
    if depth > 8:
        return None
    for box in open_boxes(fh, start, end):
        if box.btype in (b"moov", b"trak", b"mdia", b"minf"):
            found = _first_video_colr(fh, box.payload, box.end, depth + 1)
            if found:
                return found
        elif box.btype == b"stbl":
            for child in open_boxes(fh, box.payload, box.end):
                if child.btype != b"stsd":
                    continue
                payload = read_payload(fh, child, limit=16 * 1024 * 1024)
                codes = _scan_colr(payload, child.end)
                if codes:
                    return codes
    return None


def _scan_colr(payload: bytes, limit_end: int) -> tuple[int, int] | None:
    """Find a well-formed ``colr`` box inside the raw ``stsd`` payload.

    Sample entries (``avc1``, ``apcn``, …) carry reserved zero bytes before
    child boxes, which defeats box-header parsing — so we look for the literal
    type and validate the preceding size field instead.
    """
    pos = payload.find(b"colr")
    while pos >= 0:
        if pos >= 4:
            size = int.from_bytes(payload[pos - 4 : pos], "big")
            if size >= 10 and pos - 4 + size <= len(payload):
                body = payload[pos + 4 : pos - 4 + size]
                if body[:4] in (b"nclc", b"nclx") and len(body) >= 10:
                    primaries, transfer = struct.unpack(">HH", body[4:8])
                    return primaries, transfer
        pos = payload.find(b"colr", pos + 1)
    return None


def detect_profile(path: str | Path) -> tuple[str, str] | None:
    """``(gamma_token, primaries_token)`` from the container colr/CICP, or ``None``."""
    try:
        with Path(path).open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return None
            codes = _first_video_colr(fh, 0, end)
    except OSError:
        return None
    if codes is None:
        return None
    primaries, transfer = codes
    if primaries not in _PRIMARIES or transfer not in _TRANSFER:
        return None
    return _TRANSFER[transfer], _PRIMARIES[primaries]


class ColrDetector:
    vendor = "colr/CICP"
    family_id = "colr"

    def detect(self, path: Path) -> Detection:
        profile = detect_profile(path)
        if profile is None:
            return Detection(None, None, None, None)
        gamma, primaries = profile
        return Detection("colr/CICP", gamma, primaries, "colr")


register(ColrDetector())
