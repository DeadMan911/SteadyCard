"""Apple Log / Apple Log 2 gamma from the QuickTime colour tags (structure-only).

Apple's colour attachments are serialised into the video sample entry as a
``colr``/``nclx`` box.  Apple documents the Apple Log 2 set explicitly
(CoreVideo ``kCVImageBufferLogTransferFunctionKey``): colour primaries absent,
transfer function absent, Y'CbCr matrix = ITU-R BT.2020.  Apple Log itself
keeps BT.2020 primaries with the same unspecified transfer function; Final Cut
reports such clips as the "9-2-9" profile (Apple Community, 2023-11-27), and
Apple's ``AVCaptureColorSpace.appleLog`` page names BT.2020 primaries with an
Apple-defined log curve.

Live-verified on the owner's archive (2026-12-12): Blackmagic Cam clips from
the iPhone 17 Pro are tagged ``nclc`` (2, 2, 9) — the exact Apple Log 2
attachment set — while the same app recording Rec.709 writes (1, 1, 1); the
native Camera HLG clips write (9, 18, 9).

Deliberately gated on Apple device identity: bare 9-2-9 is also a generic
Resolve "Rec.2020 with undefined transfer" export tag (Apple Community), so a
file without Apple's own identity keys is never labelled as Log.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO, Final

from ..detect import boxes
from ..detect.qtmeta import read_metadata_keys

__all__ = ["apple_log_gamma"]

_MAX_DEPTH: Final = 8
_UNSPECIFIED: Final = 2  # "no transfer function"
_BT2020: Final = 9


def apple_log_gamma(path: str | Path) -> tuple[str, str | None] | None:
    """``(label, primaries_token)`` for an Apple Log clip, else ``None``."""
    p = Path(path)
    codes = _first_video_colr(p)
    if codes is None:
        return None
    primaries, transfer, matrix = codes
    if transfer != _UNSPECIFIED or matrix != _BT2020:
        return None
    if primaries == _BT2020:
        label, primaries_token = "Apple Log", "bt2020"
    elif primaries == _UNSPECIFIED:
        label, primaries_token = "Apple Log 2", None
    else:
        return None
    if not _is_apple_device(read_metadata_keys(p)):
        return None
    return label, primaries_token


def _is_apple_device(keys: dict[str, str]) -> bool:
    """Apple's own identity keys: iPhone model or Pro Apps manufacturer."""
    model = keys.get("com.apple.quicktime.model", "").strip().lower()
    if model.startswith(("apple ", "iphone", "ipad")):
        return True
    return keys.get("com.apple.proapps.manufacturer", "").strip() == "Apple Inc."


def _first_video_colr(p: Path) -> tuple[int, int, int] | None:
    """``(primaries, transfer, matrix)`` of the first video trak's colr box."""
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return None
            return _walk_colr(fh, 0, end)
    except OSError:
        return None


def _walk_colr(fh: BinaryIO, start: int, end: int, depth: int = 0) -> tuple[int, int, int] | None:
    if depth > _MAX_DEPTH:
        return None
    for box in boxes.open_boxes(fh, start, end):
        if box.btype in (b"moov", b"trak", b"mdia", b"minf"):
            found = _walk_colr(fh, box.payload, box.end, depth + 1)
            if found is not None:
                return found
        elif box.btype == b"stbl":
            for child in boxes.open_boxes(fh, box.payload, box.end):
                if child.btype != b"stsd":
                    continue
                payload = boxes.read_payload(fh, child, limit=16 * 1024 * 1024)
                if payload is None:
                    continue
                codes = _scan_colr(payload)
                if codes is not None:
                    return codes
    return None


def _scan_colr(payload: bytes) -> tuple[int, int, int] | None:
    """Find a well-formed ``colr``/``nclx`` box inside the raw stsd payload.

    Sample entries carry reserved zero bytes before their child boxes, which
    defeats plain box-header parsing — the literal type is located instead and
    the preceding size field validated (same approach as ``detect/colr.py``).
    """
    pos = payload.find(b"colr")
    while pos >= 0:
        if pos >= 4:
            size = int.from_bytes(payload[pos - 4 : pos], "big")
            if size >= 10 and pos - 4 + size <= len(payload):
                body = payload[pos + 4 : pos - 4 + size]
                if body[:4] in (b"nclc", b"nclx") and len(body) >= 10:
                    primaries, transfer, matrix = struct.unpack(">HHH", body[4:10])
                    return primaries, transfer, matrix
        pos = payload.find(b"colr", pos + 1)
    return None
