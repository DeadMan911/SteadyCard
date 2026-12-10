"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/boxes.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Final

__all__ = [
    "Box",
    "CONTAINER_TYPES",
    "open_boxes",
    "read_payload",
    "walk",
]

# Structural containers whose children must be visited.
CONTAINER_TYPES: Final[frozenset[bytes]] = frozenset(
    {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"udta", b"ilst", b"edts", b"dinf", b"mvex", b"tref"}
)
_MAX_DEPTH: Final[int] = 12


@dataclass(frozen=True)
class Box:
    """One box: ``payload``/``end`` are absolute file offsets."""

    btype: bytes
    payload: int
    end: int

    @property
    def size(self) -> int:
        return self.end - self.payload


def open_boxes(fh: BinaryIO, start: int, end: int) -> Iterator[Box]:
    """Yield boxes of one level; stops at the first malformed header."""
    pos = start
    while pos + 8 <= end:
        fh.seek(pos)
        head = fh.read(8)
        if len(head) < 8:
            return
        size = int.from_bytes(head[:4], "big")
        btype = head[4:8]
        payload = pos + 8
        if size == 1:
            extra = fh.read(8)
            if len(extra) < 8:
                return
            size = int.from_bytes(extra, "big")
            payload = pos + 16
        elif size == 0:
            size = end - pos
        if size < payload - pos or pos + size > end:
            return
        yield Box(btype, payload, pos + size)
        pos += size


def walk(fh: BinaryIO, start: int, end: int, *, depth: int = 0) -> Iterator[Box]:
    """Yield every box recursively (bounded depth)."""
    if depth > _MAX_DEPTH:
        return
    for box in open_boxes(fh, start, end):
        yield box
        if box.btype in CONTAINER_TYPES:
            yield from walk(fh, box.payload, box.end, depth=depth + 1)
        elif box.btype == b"meta":
            # Top-level meta is a FullBox; nested QuickTime meta is not.
            child = box.payload + (4 if depth == 0 else 0)
            yield from walk(fh, child, box.end, depth=depth + 1)


def read_payload(fh: BinaryIO, box: Box, *, limit: int = 4 * 1024 * 1024) -> bytes:
    """Read a box payload, refusing oversized payloads (returns ``b""``)."""
    if box.size <= 0 or box.size > limit:
        return b""
    fh.seek(box.payload)
    return fh.read(box.size)


def find_tail_box(path: str | Path, btype: bytes, *, window: int = 8 * 1024 * 1024) -> int | None:
    """Absolute start offset of a tail-placed box (BRAW ``moov``), or ``None``.

    The size field is validated against the file size, so a coincidental
    ``moov`` byte sequence inside media data is not accepted.
    """
    p = Path(path)
    try:
        size = p.stat().st_size
        with p.open("rb") as fh:
            read_from = max(0, size - window)
            fh.seek(read_from)
            tail = fh.read()
    except OSError:
        return None
    needle = btype
    search_from = len(tail)
    while True:
        pos = tail.rfind(needle, 0, search_from)
        if pos < 4:
            return None
        start = read_from + pos - 4
        box_size = int.from_bytes(tail[pos - 4 : pos], "big")
        if box_size >= 8 and start + box_size <= size + 8:
            return start
        search_from = pos
