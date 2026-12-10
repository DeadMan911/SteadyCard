#!/usr/bin/env python3
"""Build the release .app into a version-scoped folder.

Each build lands in ``tools/builds/v<version>/SteadyCard.app`` — previous
versions are never overwritten.  Alongside the bundle a ``SHA256SUMS.txt``
records the hashes of the binary and the bundle manifest (``build_dmg.py``
rewrites it for the zip + dmg artifacts).

Usage: .venv/bin/python tools/build_app.py
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / ".venv" / "bin" / "python"
SPEC = ROOT / "tools" / "steadycard.spec"


def version() -> str:
    text = (ROOT / "src" / "mediaingest" / "app" / "version.py").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("__version__"):
            return line.split("=")[1].strip().strip('"').strip("'")
    raise RuntimeError("version not found")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    ver = version()
    out_dir = ROOT / "tools" / "builds" / f"v{ver}"
    app_path = out_dir / "SteadyCard.app"
    if app_path.exists():
        print(f"версия {ver} уже собрана: {app_path}")
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(VENV_PY),
            "-m",
            "PyInstaller",
            str(SPEC),
            "--clean",
            "--noconfirm",
            "--distpath",
            str(out_dir),
            "--workpath",
            str(ROOT / "tools" / "build"),
        ],
        check=True,
    )
    # PyInstaller also emits a plain onedir folder next to the bundle.
    stray = out_dir / "SteadyCard"
    if stray.is_dir():
        shutil.rmtree(stray)
    binary = app_path / "Contents" / "MacOS" / "SteadyCard"
    lines = [f"{sha256(binary)}  SteadyCard.app/Contents/MacOS/SteadyCard"]
    plist = app_path / "Contents" / "Info.plist"
    if plist.exists():
        lines.append(f"{sha256(plist)}  SteadyCard.app/Contents/Info.plist")
    (out_dir / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"готово: {app_path}")
    print(f"хэши: {out_dir / 'SHA256SUMS.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
