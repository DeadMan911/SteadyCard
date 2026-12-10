"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/qtmeta.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO, Final

from .boxes import CONTAINER_TYPES, Box, open_boxes, read_payload

__all__ = ["read_metadata_keys"]

_MAX_VALUE: Final[int] = 64 * 1024
_DATA_TYPE_UTF8: Final[int] = 1


def _read_keys(fh: BinaryIO, box: Box) -> list[str]:
    payload = read_payload(fh, box)
    if len(payload) < 8:
        return []
    count = int.from_bytes(payload[4:8], "big")
    names: list[str] = []
    offset = 8
    for _ in range(min(count, 512)):
        if offset + 8 > len(payload):
            break
        size = int.from_bytes(payload[offset : offset + 4], "big")
        if size < 8 or offset + size > len(payload):
            break
        raw = payload[offset + 8 : offset + size].split(b"\x00")[0]
        names.append(raw.decode("utf-8", "replace"))
        offset += size
    return names


def _read_item(fh: BinaryIO, box: Box) -> str:
    payload = read_payload(fh, box, limit=_MAX_VALUE * 4)
    offset = 0
    while offset + 8 <= len(payload):
        size = int.from_bytes(payload[offset : offset + 4], "big")
        child = payload[offset + 4 : offset + 8]
        if size < 8 or offset + size > len(payload):
            return ""
        if child == b"data":
            body = payload[offset + 8 : offset + size]
            if len(body) < 8:
                return ""
            indicator = int.from_bytes(body[:4], "big")
            value = body[8:]
            if indicator == _DATA_TYPE_UTF8:
                return value.decode("utf-8", "replace").strip()
            # Vendor numeric types (BRAW generation, crop size, ...): keep the
            # raw bytes as latin-1 so callers can interpret them; skip blobs.
            if len(value) <= 64:
                return value.decode("latin-1").strip()
            return ""
        offset += size
    return ""


def _meta_children_start(fh: BinaryIO, box: Box) -> int:
    """Start of a ``meta`` box's children: QuickTime (plain) or ISO (FullBox).

    The two flavours differ by a 4-byte version/flags field.  Whichever offset
    holds a plausible first box header wins; a FullBox's zeroed version bytes
    never look like a printable box type.
    """

    def plausible(offset: int) -> bool:
        if offset + 8 > box.end:
            return False
        fh.seek(offset)
        head = fh.read(8)
        if len(head) < 8:
            return False
        size = int.from_bytes(head[:4], "big")
        btype = head[4:8]
        if not 8 <= size <= box.end - offset:
            return False
        return all(0x20 <= byte < 0x7F for byte in btype)

    if plausible(box.payload) and not plausible(box.payload + 4):
        return box.payload
    return box.payload + 4


def _scan_meta(fh: BinaryIO, start: int, end: int, *, depth: int, out: dict[str, str]) -> None:
    if depth > 12:
        return
    for box in open_boxes(fh, start, end):
        if box.btype == b"meta":
            child_start = _meta_children_start(fh, box)
            names: list[str] = []
            values: dict[int, str] = {}
            for inner in open_boxes(fh, child_start, box.end):
                if inner.btype == b"keys":
                    names = names or _read_keys(fh, inner)
                elif inner.btype == b"ilst":
                    for item in open_boxes(fh, inner.payload, inner.end):
                        index = int.from_bytes(item.btype, "big")
                        if index <= 0 or index > len(names):
                            continue
                        value = _read_item(fh, item)
                        if value:
                            values.setdefault(index, value)
            for index, value in values.items():
                out.setdefault(names[index - 1], value)
        elif box.btype in CONTAINER_TYPES:
            _scan_meta(fh, box.payload, box.end, depth=depth + 1, out=out)


def read_metadata_keys(path: str | Path, *, start: int = 0, end: int | None = None) -> dict[str, str]:
    """Return ``{key name: string value}`` from QuickTime ``meta`` boxes."""
    result: dict[str, str] = {}
    try:
        with Path(path).open("rb") as fh:
            fh.seek(0, 2)
            file_end = fh.tell()
            if file_end <= 0:
                return result
            limit = file_end if end is None else min(end, file_end)
            _scan_meta(fh, start, limit, depth=0, out=result)
    except OSError:
        return result
    return result
