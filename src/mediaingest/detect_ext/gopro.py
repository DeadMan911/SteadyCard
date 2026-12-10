"""GoPro detector per the official GPMF specification.

Source (official, Apache-2.0): https://github.com/gopro/gpmf-spec — every
GoPro video carries a GPMF metadata track (sample entry ``gpmd``); the
top-level ``DVNM`` entry of the first sample names the device
(e.g. "HERO13 Black").  Structure-only: vendor + model.  Gamma stays
unknown — GoPro container tags for GP-Log are not proven here (no live
sample yet, see docs/ARCHITECTURE.md §8 D20).

GPMF structure (spec): each element = Key[4] Type[1] StructSize[1]
Repeat[2 BE], data = StructSize × Repeat bytes, padded to 4 bytes.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO, Final

from ..detect import Detection, register
from ..detect import boxes as boxes_mod

__all__ = ["GoproDetector", "gopro_device_name", "gopro_identity"]

_MAX_SAMPLE: Final[int] = 256 * 1024


def _gpmd_track_boxes(fh: BinaryIO, start: int, end: int) -> bytes | None:
    """First ``gpmd`` sample bytes, or ``None`` when the file has no GPMF track."""
    for top in boxes_mod.open_boxes(fh, start, end):
        if top.btype != b"moov":
            continue
        for trak in boxes_mod.open_boxes(fh, top.payload, top.end):
            if trak.btype != b"trak":
                continue
            stbl: boxes_mod.Box | None = None
            for child in boxes_mod.open_boxes(fh, trak.payload, trak.end):
                if child.btype != b"mdia":
                    continue
                for media in boxes_mod.open_boxes(fh, child.payload, child.end):
                    if media.btype == b"minf":
                        for info in boxes_mod.open_boxes(fh, media.payload, media.end):
                            if info.btype == b"stbl":
                                stbl = info
            if stbl is None:
                continue
            children = {b.btype: b for b in boxes_mod.open_boxes(fh, stbl.payload, stbl.end)}
            stsd = children.get(b"stsd")
            if stsd is None:
                continue
            entries = boxes_mod.open_boxes(fh, stsd.payload + 8, stsd.end)
            first = next(entries, None)
            if first is None or first.btype != b"gpmd":
                continue
            stsz = children.get(b"stsz")
            stco = children.get(b"stco") or children.get(b"co64")
            if stsz is None or stco is None:
                continue
            stsz_raw = boxes_mod.read_payload(fh, stsz, limit=1024 * 1024)
            stco_raw = boxes_mod.read_payload(fh, stco, limit=1024 * 1024)
            width = 8 if stco.btype == b"co64" else 4
            if len(stsz_raw) < 16 or len(stco_raw) < 8 + width:
                continue
            sample_size = struct.unpack(">I", stsz_raw[12:16])[0]
            offset = int.from_bytes(stco_raw[8 : 8 + width], "big")
            if sample_size <= 0 or sample_size > _MAX_SAMPLE:
                continue
            fh.seek(offset)
            sample = fh.read(sample_size)
            if len(sample) == sample_size:
                return sample
    return None


def _gpmf_strings(sample: bytes, depth: int = 0) -> dict[bytes, str]:
    """``'c'``-typed GPMF entries (recursing into nested DEVC), spec structure."""
    found: dict[bytes, str] = {}
    pos = 0
    while pos + 8 <= len(sample) and depth < 4:
        key = sample[pos : pos + 4]
        etype = sample[pos + 4]
        struct_size = sample[pos + 5]
        repeat = struct.unpack(">H", sample[pos + 6 : pos + 8])[0]
        total = struct_size * repeat
        payload = sample[pos + 8 : pos + 8 + total]
        if etype == 0 and total > 0:  # nested container (DEVC)
            found.update(_gpmf_strings(payload, depth + 1))
        elif etype == 0x63 and total > 0 and key not in found:  # type 'c'
            text = payload.decode("ascii", "replace").strip().rstrip("\x00").strip()
            if text:
                found[key] = text
        if total <= 0 and etype != 0:
            break
        pos += 8 + total + ((4 - total % 4) % 4)
    return found


def gpmf_device_name(sample: bytes) -> str | None:
    """Top-level ``DVNM`` entry of a GPMF sample (official spec structure)."""
    return _gpmf_strings(sample).get(b"DVNM")


def gpmf_device_serial(sample: bytes) -> str | None:
    """``DVID`` entry of a GPMF sample — the GoPro body serial (D41, spec)."""
    return _gpmf_strings(sample).get(b"DVID")


def gopro_device_name(path: str | Path) -> str | None:
    """Device name (model) of a GoPro file, or ``None``."""
    p = Path(path)
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            found = _gpmd_track_boxes(fh, 0, end)
    except OSError:
        return None
    if found is None:
        return None
    return gpmf_device_name(found)


def gopro_identity(path: str | Path) -> str | None:
    """Model string of a GoPro file (``None`` when not GoPro)."""
    return gopro_device_name(path)


def gopro_body_identity(path: str | Path) -> tuple[str | None, str | None]:
    """(model, body serial) of a GoPro file — (None, None) when not GoPro."""
    p = Path(path)
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            found = _gpmd_track_boxes(fh, 0, end)
    except OSError:
        return None, None
    if found is None:
        return None, None
    strings = _gpmf_strings(found)
    return strings.get(b"DVNM"), strings.get(b"DVID")


class GoproDetector:
    vendor = "GoPro"
    family_id = "gopro"

    def detect(self, path: Path) -> Detection:
        if gopro_device_name(path) is None:
            return Detection(None, None, None, None)
        # Structure-only: gamma is not extracted (no proven container tag yet).
        return Detection("GoPro", None, None, "gpmf")


register(GoproDetector())
