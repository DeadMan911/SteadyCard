"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/capture_meta.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from .boxes import open_boxes, read_payload
from .qtmeta import read_metadata_keys

__all__ = ["capture_metadata"]

_KELVIN: Final = re.compile(r"com\.dji\.camera\.WhiteBalanceKelvin$")
_TINT_CC: Final = re.compile(r"com\.dji\.camera\.WhiteBalanceTintCc$")
_LENS_KEYS: Final = re.compile(r"com\.dji\.camera\.LensType$|^lens_type$")
_DATE_KEYS: Final = re.compile(r"^date_recorded$")
_ISO: Final = re.compile(r"<ISOSensitivity>\s*(\d+)\s*</ISOSensitivity>", re.IGNORECASE)
_P2_DATE: Final = re.compile(r"<CreationDate>\s*([^<\s]+)", re.IGNORECASE)


def capture_metadata(path: str | Path) -> dict[str, str]:
    """Human-readable capture settings for the inspector, ``{label: value}``."""
    p = Path(path)
    result: dict[str, str] = {}
    try:
        keys = read_metadata_keys(p)
    except OSError:
        keys = {}
    kelvin = next((v for k, v in keys.items() if _KELVIN.search(k)), None)
    tint = next((v for k, v in keys.items() if _TINT_CC.search(k)), None)
    if kelvin:
        wb = f"{kelvin} K"
        if tint:
            wb += f" ({tint} CC)"
        result["WB"] = wb
    lens = next((v for k, v in keys.items() if _LENS_KEYS.search(k)), None)
    if lens:
        result["Объектив"] = lens
    recorded = next((v for k, v in keys.items() if _DATE_KEYS.search(k)), None)
    if recorded:
        result["Дата съёмки"] = recorded.replace(":", "-", 2) if recorded.count(":") >= 2 else recorded
    ratio = keys.get("braw_compression_ratio")
    if ratio:
        result["Сжатие"] = ratio
    result.update(_p2_xml(p))
    return result


def _p2_xml(p: Path) -> dict[str, str]:
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            for box in open_boxes(fh, 0, end):
                if box.btype != b"meta":
                    continue
                for inner in open_boxes(fh, box.payload + 4, box.end):
                    if inner.btype != b"xml " or inner.size > 1024 * 1024:
                        continue
                    text = read_payload(fh, inner).decode("utf-8", "replace")
                    if "P2:CameraMetadata" not in text and "Panasonic" not in text:
                        continue
                    out: dict[str, str] = {}
                    iso = _ISO.search(text)
                    if iso:
                        out["ISO"] = iso.group(1)
                    date = _P2_DATE.search(text)
                    if date:
                        out["Дата съёмки"] = date.group(1).split("T")[0]
                    return out
    except OSError:
        pass
    return {}


_CHROMA: Final[dict[int, str]] = {0: "моно", 1: "4:2:0", 2: "4:2:2", 3: "4:4:4"}
_BRANDS: Final[tuple[tuple[str, str], ...]] = (
    ("qt  ", "QuickTime (.mov)"),
    ("isom", "MP4"),
    ("mp41", "MP4"),
    ("mp42", "MP4"),
)


def codec_details(path: str | Path) -> dict[str, str]:
    """Bit depth and chroma subsampling from the video track's ``hvcC`` box.

    ISO/IEC 14496-15 configuration record; verified live on DJI/Sony/GH7
    H.265 samples (2026-12-08: 10-bit 4:2:0).  H.264 (``avcC``) needs SPS
    parsing and is left out — nothing is invented.
    """
    p = Path(path)
    try:
        with p.open("rb") as fh:
            payload = _video_stsd_payload(fh)
    except OSError:
        return {}
    if not payload:
        return {}
    pos = payload.find(b"hvcC")
    if pos < 4:
        return {}
    size = int.from_bytes(payload[pos - 4 : pos], "big")
    if size < 23 or pos - 4 + size > len(payload):
        return {}
    body = payload[pos + 4 : pos - 4 + size]
    chroma = _CHROMA.get(body[16] & 0x03)
    depth = (body[17] & 0x07) + 8
    return {"Битность": f"{depth} бит", "Субдискретизация": chroma or "—"}


def container_brand(path: str | Path) -> str:
    """Container name from the ``ftyp`` major brand ('' when absent)."""
    try:
        with Path(path).open("rb") as fh:
            head = fh.read(12)
    except OSError:
        return ""
    if len(head) < 12 or head[4:8] != b"ftyp":
        return ""
    brand = head[8:12].decode("latin-1")
    for needle, name in _BRANDS:
        if brand.startswith(needle.strip()) or brand == needle:
            return name
    return ""


def _video_stsd_payload(fh) -> bytes | None:  # noqa: ANN001 - BinaryIO
    fh.seek(0, 2)
    end = fh.tell()

    def walk(start: int, stop: int, depth: int) -> bytes | None:
        if depth > 8:
            return None
        for box in open_boxes(fh, start, stop):
            if box.btype == b"moov":
                found = walk(box.payload, box.end, depth + 1)
                if found:
                    return found
            elif box.btype == b"trak":
                found = _video_trak(fh, box)
                if found:
                    return found
        return None

    return walk(0, end, 0)


def _video_trak(fh, trak) -> bytes | None:  # noqa: ANN001 - BinaryIO
    handler = None
    stbl = None
    for child in open_boxes(fh, trak.payload, trak.end):
        if child.btype == b"mdia":
            for media in open_boxes(fh, child.payload, child.end):
                if media.btype == b"hdlr":
                    head = read_payload(fh, media, limit=64)
                    handler = head[8:12] if len(head) >= 12 else None
                elif media.btype == b"minf":
                    for info in open_boxes(fh, media.payload, media.end):
                        if info.btype == b"stbl":
                            stbl = info
    if handler != b"vide" or stbl is None:
        return None
    for child in open_boxes(fh, stbl.payload, stbl.end):
        if child.btype == b"stsd":
            return read_payload(fh, child, limit=4 * 1024 * 1024)
    return None
