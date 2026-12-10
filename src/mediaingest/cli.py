"""CLI skeleton: ``scan`` prints the dry-run folder plan for a path.

M1 grows this into the full ingest surface (``copy --root``, ledger,
report).  ``scan`` never writes anything.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Final

from .headers import probe_file
from .naming import group_key, plan_folders

__all__ = ["main"]

_VIDEO_SUFFIXES: Final = frozenset({".mp4", ".mov", ".m4v", ".mxf", ".mts", ".m2ts", ".avi", ".mkv", ".webm"})
_AUDIO_SUFFIXES: Final = frozenset({".wav", ".bwf", ".mp3", ".flac", ".aif", ".aiff", ".m4a"})
_MEDIA_SUFFIXES: Final = _VIDEO_SUFFIXES | _AUDIO_SUFFIXES


def _scan(root: Path) -> int:
    files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in _MEDIA_SUFFIXES)
    profiles = [probe_file(p) for p in files]
    folders = plan_folders(profiles)
    for profile in profiles:
        print(f"{folders[group_key(profile)]}  <-  {profile.path.name}")
    print(f"{len(files)} file(s), {len(folders)} folder(s) (dry-run, headers=M1 stub)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mediaingest", description="Media card ingest by proven metadata")
    sub = parser.add_subparsers(dest="command", required=True)
    scan_parser = sub.add_parser("scan", help="print dry-run folder plan for a card/folder")
    scan_parser.add_argument("path", type=Path, help="card root or folder to scan")
    args = parser.parse_args(argv)
    if args.command == "scan":
        if not args.path.is_dir():
            parser.error(f"not a directory: {args.path}")
        return _scan(args.path)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
