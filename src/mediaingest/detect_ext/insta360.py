"""Insta360 INSV ExtraInfo identity reader (structure-only).

Source (community format specification, MIT-licensed project):
https://github.com/OpenSpeleo/insta360-rs — ``docs/INSV_FORMAT.md`` defines
the version 3 ExtraInfo tail: a terminal 72-byte header (ExtraInfo size ``E``
at offset 32, version at offset 36, 32-byte ASCII signature at the end), an
indexed record directory, and record ``0x01`` (format 1) as a protobuf
metadata payload.  Live-verified on the owner's X4 clip
(``VID_20241004_093028_00_001.insv``, 2026-12-12): field 1 = serial
(``IBMEA24035SMUE``), field 2 = camera name (``Insta360 X4``), field 3 =
firmware (``v1.2.31_build1``).  The Go 3S ``.mp4`` uses the *sequential*
variant (same terminal header, records chained backwards, no directory) —
also verified live (``VID_20250927_173113_00_015.mp4``).

Gamma stays honestly unknown: the format document does not define a colour
profile field proven on a live sample.  Version 2 (JSON metadata) is not
decoded — the document explicitly leaves that schema outside its typed
profile.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO, Final

from ..detect import Detection, register
from ..detect.dji import _fields

__all__ = ["insta360_identity", "read_v3_identity"]

_SIGNATURE: Final = b"8db42d694ccc418790edff439fe026bf"  # final 32 bytes, V3
_TERMINAL: Final = 72
_MAX_DIRECTORY: Final = 64 * 1024
_MAX_RECORD: Final = 1024 * 1024


def read_v3_identity(path: str | Path) -> tuple[str | None, str | None, str | None] | None:
    """``(model, serial, firmware)`` from the V3 tail, or ``None`` if absent.

    Both V3 layouts are read: the *indexed* one (X4 ``.insv``: directory of
    records) and the *sequential* one (Go 3S ``.mp4``: records chained
    backwards with no directory).  A missing or damaged tail — or any other
    version — returns ``None``: identity stays unknown rather than guessed.
    """
    p = Path(path)
    try:
        size = p.stat().st_size
        if size < _TERMINAL:
            return None
        with p.open("rb") as fh:
            fh.seek(size - _TERMINAL)
            terminal = fh.read(_TERMINAL)
            if len(terminal) != _TERMINAL or terminal[-32:] != _SIGNATURE:
                return None
            version = struct.unpack("<I", terminal[36:40])[0]
            if version != 3:
                return None
            extra = struct.unpack("<I", terminal[32:36])[0]
            if not _TERMINAL <= extra <= size:
                return None
            payload_start = size - extra
            terminal_start = size - _TERMINAL
            if terminal_start - 6 < payload_start:
                return None
            fh.seek(terminal_start - 6)
            footer = fh.read(6)
            if len(footer) != 6:
                return None
            record_format, record_id = footer[0], footer[1]
            directory_size = struct.unpack("<I", footer[2:6])[0]
            if record_format != 0 or record_id != 0:
                # Sequential V3: records chain backwards from the terminal
                # header with no directory (live Go 3S .mp4, 2026-12-12).
                return _read_sequential(fh, payload_start, terminal_start)
            if directory_size % 10 or directory_size > _MAX_DIRECTORY:
                return None
            directory_start = terminal_start - 6 - directory_size
            if directory_start < payload_start:
                return None
            fh.seek(directory_start)
            directory = fh.read(directory_size)
            if len(directory) != directory_size:
                return None
            for offset in range(0, len(directory) - 9, 10):
                entry_id, entry_format, length, payload_offset = struct.unpack(
                    "<BBII", directory[offset : offset + 10]
                )
                if entry_id != 1 or entry_format != 1 or not 0 < length <= _MAX_RECORD:
                    continue
                start = payload_start + payload_offset
                if start < payload_start or start + length > directory_start:
                    continue
                fh.seek(start)
                record = fh.read(length)
                if len(record) != length:
                    continue
                return _decode_metadata(record)
    except OSError:
        return None
    return None


def _decode_metadata(record: bytes) -> tuple[str | None, str | None, str | None]:
    """Field 1/2/3 of the protected metadata record (all UTF-8 strings)."""
    fields: dict[int, str] = {}
    for field, wire, value in _fields(record):
        if wire != 2 or not isinstance(value, bytes) or field not in (1, 2, 3):
            continue
        text = value.decode("utf-8", "replace").strip().strip("\x00").strip()
        if text and all(ch.isprintable() for ch in text):
            fields.setdefault(field, text)
    return fields.get(2), fields.get(1), fields.get(3)


def _read_sequential(
    fh: BinaryIO, payload_start: int, terminal_start: int
) -> tuple[str | None, str | None, str | None] | None:
    """Walk the sequential V3 record chain backwards (no directory)."""
    cursor = terminal_start
    while cursor - 6 >= payload_start:
        fh.seek(cursor - 6)
        footer = fh.read(6)
        if len(footer) != 6:
            return None
        record_format, record_id = footer[0], footer[1]
        length = struct.unpack("<I", footer[2:6])[0]
        start = cursor - 6 - length
        if start < payload_start or length > _MAX_RECORD:
            return None
        if record_id == 1 and record_format == 1 and length:
            fh.seek(start)
            record = fh.read(length)
            if len(record) == length:
                return _decode_metadata(record)
        cursor = start
    return None


def insta360_identity(path: str | Path) -> tuple[str | None, str | None, str | None]:
    """``(model, serial, firmware)`` of an Insta360 file — ``(None, None, None)``
    when the file has no readable V3 ExtraInfo tail."""
    return read_v3_identity(path) or (None, None, None)


class Insta360Detector:
    """Structure-only: proves the manufacturer, never a gamma profile."""

    vendor = "Insta360"
    family_id = "insta360"

    def detect(self, path: Path) -> Detection:
        model, serial, _firmware = insta360_identity(path)
        if model is None and serial is None:
            return Detection(None, None, None, None)
        # Gamma is not extracted: no colour-profile field is defined by the
        # format document nor proven live.  The colr detector may still win.
        return Detection("Insta360", None, None, "insv")


register(Insta360Detector())
