"""Vendored from steady-color commit 6ed09b6
(`src/steadycolor/detect/dji.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

import struct
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO, Final

from . import Detection, register
from .boxes import Box, open_boxes, read_payload
from .qtmeta import read_metadata_keys

__all__ = ["DjiDetector", "detect_profile"]

_GAMMA_KEYS: Final[tuple[str, ...]] = (
    "com.dji.camera.ColorGammaSxS",
    "com.dji.camera.ColorGamma",
)

_KEY_PROFILES: Final[dict[str, tuple[str, str]]] = {
    "d-log": ("d-log", "d-gamut"),
    "dlog": ("d-log", "d-gamut"),
    "d-log m": ("d-log-m", "d-gamut"),
    "dlogm": ("d-log-m", "d-gamut"),
    "d-log-m": ("d-log-m", "d-gamut"),
    "d-cinelike": ("d-cinelike", "d-gamut"),
    "dcinelike": ("d-cinelike", "d-gamut"),
    "hlg": ("hlg", "bt2020"),
    "normal": ("rec709", "rec709"),
    "rec.709": ("rec709", "rec709"),
}

# DJI dvtm library ``ColorMode.ColorModeType`` values we can interpret.
_ENUM_PROFILES: Final[dict[int, tuple[str, str]]] = {
    0: ("rec709", "rec709"),
    1: ("d-cinelike", "d-gamut"),
    2: ("d-log", "d-gamut"),
    9: ("hlg", "bt2020"),
    15: ("srgb", "srgb"),
    19: ("d-log-m", "d-gamut"),
    22: ("d-log2", "d-gamut2"),
}

_MAX_SAMPLE: Final[int] = 64 * 1024
_MAX_SAMPLES: Final[int] = 8


def _varint(buf: bytes, pos: int) -> tuple[int, int]:
    shift = 0
    value = 0
    while True:
        if pos >= len(buf):
            raise ValueError("truncated varint")
        byte = buf[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")


def _fields(buf: bytes) -> Iterator[tuple[int, int, int | bytes]]:
    """Yield ``(field, wire_type, value)``; stops at the first malformed byte."""
    pos = 0
    while pos < len(buf):
        try:
            key, pos = _varint(buf, pos)
        except ValueError:
            return
        field, wire = key >> 3, key & 7
        if field == 0:
            return
        if wire == 0:
            try:
                value, pos = _varint(buf, pos)
            except ValueError:
                return
            yield field, wire, value
        elif wire == 2:
            try:
                length, pos = _varint(buf, pos)
            except ValueError:
                return
            if pos + length > len(buf):
                return
            yield field, wire, buf[pos : pos + length]
            pos += length
        elif wire == 5:
            pos += 4
        elif wire == 1:
            pos += 8
        else:
            return


def _varint1(buf: bytes) -> int | None:
    """Field-1 varint of a nested message, or ``None``."""
    for field, wire, value in _fields(buf):
        if field == 1 and wire == 0 and isinstance(value, int):
            return value
    return None


def _unit_mode(unit: bytes) -> int | None:
    """Colour-mode enum inside a drone camera-unit descriptor.

    The descriptor always carries camera strings (model / unit version,
    verified on live Mavic 3 Pro and O4P samples) and exactly one tiny
    ``field 1 varint`` message holding the enum; requiring the string
    keeps unrelated 2-byte fields of other schemas out.
    """
    has_text = False
    mode: int | None = None
    for _field, wire, value in _fields(unit):
        if wire != 2 or not isinstance(value, bytes):
            continue
        if any(0x20 <= b < 0x7F for b in value[:64]) and len(value) > 3:
            has_text = True
        elif len(value) == 2 and mode is None:
            mode = _varint1(value)
    if has_text and mode is not None:
        return mode
    return None


def _color_mode(sample: bytes) -> int | None:
    """Colour-mode enum from the ``djmd`` sample, drone layouts first.

    Osmo schema: ``ProductMeta.stream_meta(2).color_mode(4).color_mode(1)``.
    Drone schemas: ``stream(2).unit(2).mode(3|4).color_mode(1)`` — the unit
    descriptor is absent from Osmo files, so the layouts never collide.
    """
    for field, wire, value in _fields(sample):
        if field != 2 or wire != 2 or not isinstance(value, bytes):
            continue
        for stream_field, stream_wire, stream_value in _fields(value):
            if stream_field == 2 and stream_wire == 2 and isinstance(stream_value, bytes):
                mode = _unit_mode(stream_value)
                if mode is not None:
                    return mode
        for stream_field, stream_wire, stream_value in _fields(value):
            if stream_field != 4 or stream_wire != 2 or not isinstance(stream_value, bytes):
                continue
            for mode_field, mode_wire, mode_value in _fields(stream_value):
                if mode_field == 1 and mode_wire == 0 and isinstance(mode_value, int):
                    return mode_value
    return None


def _video_track_boxes(fh: BinaryIO, start: int, end: int) -> tuple[Box, dict[bytes, Box]] | None:
    """First ``trak`` whose sample description is ``djmd`` plus its ``stbl`` children."""
    for top in open_boxes(fh, start, end):
        if top.btype not in (b"moov", b"trak"):
            continue
        tracks = open_boxes(fh, top.payload, top.end) if top.btype == b"moov" else iter((top,))
        for box in tracks:
            if box.btype != b"trak":
                continue
            stbl: Box | None = None
            for child in open_boxes(fh, box.payload, box.end):
                if child.btype != b"mdia":
                    continue
                for media in open_boxes(fh, child.payload, child.end):
                    if media.btype != b"minf":
                        continue
                    for info in open_boxes(fh, media.payload, media.end):
                        if info.btype == b"stbl":
                            stbl = info
            if stbl is None:
                continue
            children = {inner.btype: inner for inner in open_boxes(fh, stbl.payload, stbl.end)}
            stsd = children.get(b"stsd")
            if stsd is None:
                continue
            entries = open_boxes(fh, stsd.payload + 8, stsd.end)
            first = next(entries, None)
            if first is not None and first.btype == b"djmd":
                return first, children
    return None


def _djmd_sample(path: Path) -> bytes:
    """Concatenated leading samples of the ``djmd`` track (bounded)."""
    try:
        with path.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            found = _video_track_boxes(fh, 0, end)
            if found is None:
                return b""
            _stsd, children = found
            stsz = children.get(b"stsz")
            if stsz is None:
                return b""
            sizes_raw = read_payload(fh, stsz, limit=1024 * 1024)
            if len(sizes_raw) < 12:
                return b""
            default_size, count = struct.unpack(">II", sizes_raw[4:12])
            if count == 0:
                return b""
            if default_size:
                sizes = [default_size] * count
            else:
                body = sizes_raw[12:]
                full = min(len(body) // 4, count)
                sizes = [struct.unpack(">I", body[i * 4 : i * 4 + 4])[0] for i in range(full)]
            offsets: list[int] = []
            for tag, width in ((b"co64", 8), (b"stco", 4)):
                chunk_offsets = children.get(tag)
                if chunk_offsets is None:
                    continue
                raw = read_payload(fh, chunk_offsets, limit=4 * 1024 * 1024)
                if len(raw) < 8:
                    continue
                total = struct.unpack(">I", raw[4:8])[0]
                for i in range(min(total, 1)):
                    start = 8 + i * width
                    offsets.append(int.from_bytes(raw[start : start + width], "big"))
                break
            if not offsets:
                return b""
            chunks = []
            pos = offsets[0]
            for size in sizes[:_MAX_SAMPLES]:
                if size <= 0 or size > _MAX_SAMPLE:
                    break
                fh.seek(pos)
                chunks.append(fh.read(size))
                pos += size
            return b"".join(chunks)
    except OSError:
        return b""


def _canon(value: str) -> str:
    return value.strip().lower().replace("_", "-")


def detect_profile(path: str | Path) -> tuple[str | None, str | None, str | None] | None:
    """Return ``(gamma, gamut, source)`` for a DJI clip, or ``None``."""
    keys = read_metadata_keys(path)
    for key in _GAMMA_KEYS:
        raw = keys.get(key)
        if not raw:
            continue
        profile = _KEY_PROFILES.get(_canon(raw))
        if profile is not None:
            return profile[0], profile[1], "dji-meta"
        return _canon(raw), None, "dji-meta"

    mode = _color_mode(_djmd_sample(Path(path)))
    if mode is None:
        return None
    profile = _ENUM_PROFILES.get(mode)
    if profile is None:
        return None
    return profile[0], profile[1], "dji-djmd"


class DjiDetector:
    vendor = "DJI"
    family_id = "dji"

    def detect(self, path: Path) -> Detection:
        profile = detect_profile(path)
        if profile is None:
            return Detection(None, None, None, None)
        gamma, gamut, source = profile
        return Detection("DJI", gamma, gamut, source)


register(DjiDetector())
