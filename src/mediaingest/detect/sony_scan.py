"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/sony_scan.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Final

__all__ = ["NrtProfile", "detect_profile", "read_nrt_xml"]

# Container boxes whose children must be walked (QuickTime/MP4 structure).
_CONTAINER_BOXES: Final[frozenset[bytes]] = frozenset(
    {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"udta", b"ilst", b"edts", b"dinf", b"mvex"}
)
_NRT_BOXES: Final[frozenset[bytes]] = frozenset({b"nrtm", b"NRTM"})
_XML_HINTS: Final[tuple[bytes, ...]] = (
    b"<?xml",
    b"<NonRealTimeMeta",
    b"CaptureGammaEquation",
    b"<Sony",
)
_MAX_DEPTH: Final[int] = 12
_MAX_PAYLOAD: Final[int] = 64 * 1024 * 1024

_GAMMA_RE: Final[re.Pattern[str]] = re.compile(
    r"<Item\s+name=\"CaptureGammaEquation\"\s+value=\"([^\"\s]+)\"", re.IGNORECASE
)
_PRIMARIES_RE: Final[re.Pattern[str]] = re.compile(
    r"<Item\s+name=\"CaptureColorPrimaries\"\s+value=\"([^\"\s]+)\"", re.IGNORECASE
)
# Fallback: element-style XML used by some exporters.
_GAMMA_EL_RE: Final[re.Pattern[str]] = re.compile(
    r"<CaptureGammaEquation[^>]*>\s*([^<\s]+)\s*</CaptureGammaEquation>", re.IGNORECASE
)
_PRIMARIES_EL_RE: Final[re.Pattern[str]] = re.compile(
    r"<CaptureColorPrimaries[^>]*>\s*([^<\s]+)\s*</CaptureColorPrimaries>", re.IGNORECASE
)


@dataclass(frozen=True)
class NrtProfile:
    """Detected capture profile; ``None`` fields mean "not detected"."""

    gamma: str | None
    primaries: str | None
    source: str | None  # 'nrt' when read from the container, else None

    @property
    def detected(self) -> bool:
        return self.gamma is not None or self.primaries is not None


def _box_header(fh: BinaryIO, pos: int, end: int) -> tuple[bytes, int, int] | None:
    """Return (type, payload_start, box_end) for the box at ``pos``."""
    fh.seek(pos)
    header = fh.read(8)
    if len(header) < 8:
        return None
    size = int.from_bytes(header[:4], "big")
    btype = header[4:8]
    payload = pos + 8
    if size == 1:
        large = fh.read(8)
        if len(large) < 8:
            return None
        size = int.from_bytes(large, "big")
        payload = pos + 16
    elif size == 0:
        size = end - pos
    if size < 8 or pos + size > end:
        return None
    return btype, payload, pos + size


def _collect(fh: BinaryIO, start: int, end: int, depth: int, out: list[bytes]) -> None:
    if depth > _MAX_DEPTH or len(out) > 3:
        return
    pos = start
    while pos + 8 <= end and len(out) <= 3:
        box = _box_header(fh, pos, end)
        if box is None:
            return
        btype, payload, box_end = box
        if btype in _NRT_BOXES:
            size = box_end - payload
            if 0 < size <= _MAX_PAYLOAD:
                fh.seek(payload)
                out.append(fh.read(size))
        elif btype == b"meta":
            # Top-level Sony meta: 4-byte version/flags then either raw XML or
            # nested boxes.  Peek to decide.
            peek_at = payload + 4
            fh.seek(peek_at)
            peek = fh.read(min(512, max(0, box_end - peek_at)))
            if any(hint in peek for hint in _XML_HINTS):
                size = box_end - peek_at
                if 0 < size <= _MAX_PAYLOAD:
                    fh.seek(peek_at)
                    out.append(fh.read(size))
            else:
                _collect(fh, peek_at, box_end, depth + 1, out)
        elif btype in _CONTAINER_BOXES:
            _collect(fh, payload, box_end, depth + 1, out)
        else:
            # Leaf box: Sony hides the NRT XML behind vendor types (``xml ``,
            # ``nrtm`` inside meta, ...).  Accept any leaf whose payload starts
            # with an XML signature.
            fh.seek(payload)
            peek = fh.read(min(64, max(0, box_end - payload)))
            if any(hint in peek for hint in _XML_HINTS):
                size = box_end - payload
                if 0 < size <= _MAX_PAYLOAD:
                    fh.seek(payload)
                    out.append(fh.read(size))
        pos = box_end


def read_nrt_xml(path: str | Path) -> bytes | None:
    """Return the first NRT metadata payload of an MP4-like file, or ``None``."""
    p = Path(path)
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return None
            found: list[bytes] = []
            _collect(fh, 0, end, 0, found)
    except OSError:
        return None
    return found[0] if found else None


def detect_profile(path: str | Path) -> NrtProfile:
    """Detect capture gamma/primaries from the container's NRT XML."""
    xml = read_nrt_xml(path)
    if not xml:
        return NrtProfile(None, None, None)
    text = xml.decode("utf-8", errors="replace")

    def _first(item_re: re.Pattern[str], el_re: re.Pattern[str]) -> str | None:
        m = item_re.search(text) or el_re.search(text)
        return m.group(1).strip().lower() if m else None

    gamma = _first(_GAMMA_RE, _GAMMA_EL_RE)
    primaries = _first(_PRIMARIES_RE, _PRIMARIES_EL_RE)
    if gamma is None and primaries is None:
        return NrtProfile(None, None, None)
    return NrtProfile(gamma, primaries, "nrt")
