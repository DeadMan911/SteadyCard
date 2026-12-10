"""Sync vendored detector files from the canonical resolve-color-setup repo.

Usage:
    python tools/sync_core.py [--src /path/to/resolve-color-setup] [--check]

Copies the ``detect/`` modules (proven on live files in ColorSetup) into
this project with a provenance header (source commit), or with ``--check``
only reports whether the bodies drifted (exit 1 on drift/missing).  The
canonical detector code stays in resolve-color-setup; divergences must be
recorded in docs/ARCHITECTURE.md §8 by the agent running the sync (M1).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# source (resolve-color-setup) -> destination (this project), posix relpaths
DETECT_FILES = [
    "__init__.py",
    "bmd.py",
    "boxes.py",
    "capture_meta.py",
    "colr.py",
    "dji.py",
    "panasonic.py",
    "qtmeta.py",
    "registry.py",
    "sony.py",
    "sony_scan.py",
]
_PROV_RE = re.compile(r'^"+Vendored from resolve-color-setup commit ([0-9a-f]+)', re.MULTILINE)


def _head_commit(src: Path) -> str:
    out = subprocess.run(
        ["git", "-C", str(src), "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def _body(text: str) -> str:
    """Strip module docstring so headers do not count as drift."""
    if not text.startswith('"""'):
        return text
    end = text.find('"""', 3)
    return text[end + 3 :] if end != -1 else text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=ROOT.parent / "resolve-color-setup")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    src_root: Path = args.src
    src_dir = src_root / "src" / "steadycolor" / "detect"
    if not src_dir.is_dir():
        print(f"источник не найден: {src_dir}", file=sys.stderr)
        return 2
    commit = _head_commit(src_root)
    drift = 0
    for name in DETECT_FILES:
        rel_src = f"src/steadycolor/detect/{name}"
        src_text = (src_dir / name).read_text(encoding="utf-8")
        dst_path = ROOT / "src" / "mediaingest" / "detect" / name
        if args.check:
            if not dst_path.exists():
                print(f"MISSING src/mediaingest/detect/{name}")
                drift += 1
                continue
            dst_text = dst_path.read_text(encoding="utf-8")
            same = _body(src_text).strip() == _body(dst_text).strip()
            prov = _PROV_RE.search(dst_text)
            status = "OK" if same and prov and prov.group(1) == commit else "DRIFT"
            vendored = prov.group(1) if prov else "?"
            print(f"{status} src/mediaingest/detect/{name} (src@{commit}, vendored@{vendored})")
            if status == "DRIFT":
                drift += 1
            continue
        header = (
            f'"""Vendored from resolve-color-setup commit {commit}\n'
            f"(`{rel_src}`, synced by tools/sync_core.py).\n"
            '"""\n\n'
        )
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        dst_path.write_text(header + _body(src_text).lstrip("\n"), encoding="utf-8")
        print(f"SYNCED src/mediaingest/detect/{name} <- {rel_src}@{commit}")
    return 1 if drift else 0


if __name__ == "__main__":
    raise SystemExit(main())
