#!/usr/bin/env python3
"""Build the release .app into a build-scoped folder.

Each build lands in ``tools/builds/v<version>+b<N>/SteadyCard.app`` — previous
builds are never overwritten (D34).  ``N`` is a strictly increasing build
number: it is taken from ``tools/build_number.txt`` (which stores the *next*
number to use) and never goes below ``max(existing build folders) + 1``, so a
lost counter writeback cannot resurrect an old number; the used number is
stamped into the bundle as ``CFBundleVersion`` (via the
``STEADYCARD_BUILD_NUMBER`` env var read by the spec) and the counter file is
advanced.  ``STEADYCARD_BUILD_NUMBER`` set explicitly overrides the counter
(reproducible/CI builds).  Alongside the bundle a ``SHA256SUMS.txt`` records
the hashes of the binary and the bundle manifest (``build_dmg.py`` rewrites
it for the zip + dmg artifacts).

Usage: .venv/bin/python tools/build_app.py
"""

from __future__ import annotations

import hashlib
import os
import re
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


def _counter_next() -> int:
    """Next build number stored in ``tools/build_number.txt`` (1 if absent)."""
    counter = ROOT / "tools" / "build_number.txt"
    try:
        for line in counter.read_text(encoding="utf-8").splitlines():
            token = line.split("#", 1)[0].strip()
            if token:
                return max(1, int(token))
    except (OSError, ValueError):
        pass
    return 1


def _max_existing_build(ver: str) -> int:
    """Highest ``b<N>`` among existing ``v<ver>+b<N>`` build folders (0 if none)."""
    builds = ROOT / "tools" / "builds"
    highest = 0
    if builds.is_dir():
        for entry in builds.glob(f"v{ver}+b*"):
            match = re.match(rf"v{re.escape(ver)}\+b(\d+)", entry.name)
            if match:
                highest = max(highest, int(match.group(1)))
    return highest


def next_build_number(ver: str) -> int:
    """Allocate the build number for this build and advance the counter.

    The chosen number is written back as ``number + 1`` *before* PyInstaller
    runs: a failed build burns its number, but two artifacts can never share
    one.  An explicit ``STEADYCARD_BUILD_NUMBER`` env var wins (and only
    raises the stored counter, never lowers it below the chosen number).
    """
    override = os.environ.get("STEADYCARD_BUILD_NUMBER", "").strip()
    if override:
        if not override.isdigit() or int(override) < 1:
            raise ValueError(f"STEADYCARD_BUILD_NUMBER must be a positive integer, got {override!r}")
        number = int(override)
    else:
        number = max(_counter_next(), _max_existing_build(ver) + 1)
    counter = ROOT / "tools" / "build_number.txt"
    counter.parent.mkdir(parents=True, exist_ok=True)
    counter.write_text(f"{max(number + 1, _counter_next())}\n", encoding="utf-8")
    return number


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    ver = version()
    build = next_build_number(ver)
    display = f"{ver}+b{build}"
    out_dir = ROOT / "tools" / "builds" / f"v{display}"
    app_path = out_dir / "SteadyCard.app"
    if app_path.exists():
        print(f"сборка {display} уже существует: {app_path}")
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "STEADYCARD_BUILD_NUMBER": str(build)}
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
        env=env,
    )
    (out_dir / "BUILD.txt").write_text(f"SteadyCard {display}\n", encoding="utf-8")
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
    print(f"готово: {app_path} (сборка b{build})")
    print(f"хэши: {out_dir / 'SHA256SUMS.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
