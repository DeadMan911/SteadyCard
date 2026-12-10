"""Lightweight header probing of media files (M1 implements real parsers).

``probe_file`` is the single entry point that turns a file on a card into a
:class:`~mediaingest.naming.FileProfile`.  The M0 scaffold only classifies
the *container kind* by suffix (mp4/mov family = video container,
wav/bwf family = audio container) — that is container structure, not
profile guessing.  Every profile facet (model, serial, gamma, resolution,
audio layout) stays honestly unknown until M1 wires the real readers:

* gamma/primaries — vendored vendor detectors (``detect/``, synced from
  resolve-color-setup): Sony NRT XML, Panasonic P2 XML, DJI keys/djmd,
  BRAW slate, colr/CICP;
* model/serial — ``qtmeta`` keys where provably present;
* resolution — video-track header via the vendored box parser;
* audio channels/bit depth — audio-track header; WAV/BWF ``fmt `` chunk.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from .naming import DeviceKey, FileProfile, MediaKind

__all__ = ["probe_file"]

_VIDEO_SUFFIXES: Final = frozenset({".mp4", ".mov", ".m4v", ".mxf", ".mts", ".m2ts", ".avi", ".mkv", ".webm"})
_AUDIO_SUFFIXES: Final = frozenset({".wav", ".bwf", ".mp3", ".flac", ".aif", ".aiff", ".m4a"})


def probe_file(path: str | Path) -> FileProfile:
    """Probe one file into a profile (M0: kind by suffix, facets unknown)."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in _VIDEO_SUFFIXES:
        kind, role = MediaKind.VIDEO, "cam"
    elif suffix in _AUDIO_SUFFIXES:
        kind, role = MediaKind.AUDIO, "rec"
    else:
        kind, role = MediaKind.UNKNOWN, "dev"
    return FileProfile(
        path=p,
        device=DeviceKey(role=role, vendor=None, model="Unknown"),
        kind=kind,
    )
