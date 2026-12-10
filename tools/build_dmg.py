#!/usr/bin/env python3
"""Package the built .app into a DMG with a bilingual (RU/EN) install guide.

Staging happens in a temp folder (the repo volume may not support hdiutil);
the finished ``SteadyCard-<version>+b<N>.dmg`` lands next to the .app in its
build folder ``tools/builds/v<version>+b<N>/`` (D34: every build is uniquely
named, so artifacts of different builds never overwrite each other), together
with the zip and ``SHA256SUMS.txt`` (rewritten for zip + dmg).  The build
number is read back from the bundle's ``CFBundleVersion`` so the DMG name
always matches what the app itself reports.

Prerequisite: ``tools/build_app.py`` has produced ``SteadyCard.app``.
Usage: .venv/bin/python tools/build_dmg.py [path-to-build-folder]
"""

from __future__ import annotations

import hashlib
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "tools" / "dmg_install_guide.html"


def version() -> str:
    text = (ROOT / "src" / "mediaingest" / "app" / "version.py").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("__version__"):
            return line.split("=")[1].strip().strip('"').strip("'")
    raise RuntimeError("version not found")


def display_version(ver: str, build: str) -> str:
    """``0.1.0-dev+b59`` when a distinct build number is known, else plain."""
    return f"{ver}+b{build}" if build and build != ver else ver


def bundle_build(app: Path) -> str:
    """``CFBundleVersion`` from the app bundle ("" when unreadable)."""
    try:
        data = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    except (OSError, plistlib.InvalidFileException):
        return ""
    return str(data.get("CFBundleVersion") or "").strip()


def folder_build(builds: Path) -> str:
    """Trailing ``b<N>`` of a ``v<version>+b<N>`` folder name ("" if none)."""
    match = re.search(r"\+b(\d+)$", builds.name)
    return match.group(1) if match else ""


def find_build(ver: str, requested: str | None) -> Path | None:
    """Build folder to package: explicit path, else the newest ``+b<N>``
    folder for this version, else the legacy plain ``v<version>`` folder."""
    if requested:
        path = Path(requested)
        if not path.is_absolute():
            rooted = ROOT / path
            path = rooted if rooted.exists() else path
        return path if (path / "SteadyCard.app").is_dir() else None
    builds_root = ROOT / "tools" / "builds"
    candidates: list[tuple[int, Path]] = []
    if builds_root.is_dir():
        for entry in builds_root.glob(f"v{ver}+b*"):
            match = re.match(rf"v{re.escape(ver)}\+b(\d+)", entry.name)
            if match and (entry / "SteadyCard.app").is_dir():
                candidates.append((int(match.group(1)), entry))
    if candidates:
        return max(candidates)[1]
    legacy = builds_root / f"v{ver}"
    return legacy if (legacy / "SteadyCard.app").is_dir() else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    ver = version()
    builds = find_build(ver, args[0] if args else None)
    if builds is None:
        print(
            f"нет сборки для версии {ver}: сначала tools/build_app.py (или укажите папку сборки аргументом)",
            file=sys.stderr,
        )
        return 1
    app = builds / "SteadyCard.app"
    display = display_version(ver, bundle_build(app) or folder_build(builds))
    dmg_out = builds / f"SteadyCard-{display}.dmg"
    zip_out = builds / f"SteadyCard-{display}.zip"

    stage = Path(tempfile.mkdtemp(prefix=f"steadycard-dmg-{display}-"))
    try:
        shutil.copytree(app, stage / "SteadyCard.app", symlinks=True)
        (stage / "Applications").symlink_to("/Applications")
        html = GUIDE.read_text(encoding="utf-8").replace("{version}", display)
        (stage / "УСТАНОВКА-INSTALL.html").write_text(html, encoding="utf-8")
        dmg_tmp = Path(tempfile.mkdtemp(prefix="steadycard-dmg-out-")) / "out.dmg"
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                f"SteadyCard {display}",
                "-srcfolder",
                str(stage),
                "-ov",
                "-format",
                "UDZO",
                "-quiet",
                str(dmg_tmp),
            ],
            check=True,
        )
        shutil.move(dmg_tmp, dmg_out)
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    # refresh the zip and the checksums so all artifacts match the same app
    for stale in (builds / "SteadyCard.app.dmg", builds / "SteadyCard.app.zip"):
        stale.unlink(missing_ok=True)
    if zip_out.exists():
        zip_out.unlink()
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app), str(zip_out)], check=True)
    lines = [f"{sha256(zip_out)}  {zip_out.name}", f"{sha256(dmg_out)}  {dmg_out.name}"]
    # D35: keep bundle-internal hashes too (build_app's list used to be lost)
    for rel in ("Contents/MacOS/SteadyCard", "Contents/Info.plist"):
        target = app / rel
        if target.is_file():
            lines.append(f"{sha256(target)}  SteadyCard.app/{rel}")
    (builds / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"готово: {dmg_out}")
    print(f"хэши: {builds / 'SHA256SUMS.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
