# -*- mode: python -*-
# PyInstaller spec for SteadyCard (macOS .app, onedir).
#
# Build (from repo root):
#   .venv/bin/python -m PyInstaller tools/steadycard.spec --clean --noconfirm
# Output:
#   dist/SteadyCard.app
#
# The bundle is ad-hoc signed (codesign_identity=None). upx stays off: UPX on
# Apple Silicon can corrupt arm64 binaries, and size is not a concern here.

from __future__ import annotations

import os
import re

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(SPEC)))
_SRC = os.path.join(_ROOT, "src")
_VERSION = re.search(
    r"__version__\s*=\s*[\"'](.+?)[\"']", open(f"{_ROOT}/src/mediaingest/app/version.py").read()
).group(1)
# D34: per-build number stamped by tools/build_app.py (env var); a direct
# PyInstaller run without it falls back to the plain version.
_BUILD = os.environ.get("STEADYCARD_BUILD_NUMBER", "").strip() or _VERSION

a = Analysis(
    ["steadycard_app.py"],
    pathex=[_SRC],
    binaries=[],
    datas=[
        (os.path.join(_SRC, "mediaingest", "resources", "AppIcon.icns"), "resources"),
        (os.path.join(_SRC, "mediaingest", "resources", "ui"), "mediaingest/resources/ui"),
    ],
    hiddenimports=[
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "mediaingest",
        "mediaingest.app",
        "mediaingest.app.main",
        "mediaingest.app.window",
        "mediaingest.app.theme",
        "mediaingest.app.icons",
        "mediaingest.app.steady_ui",
        "mediaingest.app.settings",
        "mediaingest.app.i18n",
        "mediaingest.app.version",
        "mediaingest.app.donate",
        "mediaingest.app.watcher_gui",
        "mediaingest.cli",
        "mediaingest.copyplan",
        "mediaingest.headers",
        "mediaingest.naming",
        "mediaingest.families",
        "mediaingest.watcher",
        "mediaingest.detect",
        "mediaingest.detect.bmd",
        "mediaingest.detect.boxes",
        "mediaingest.detect.capture_meta",
        "mediaingest.detect.colr",
        "mediaingest.detect.dji",
        "mediaingest.detect.panasonic",
        "mediaingest.detect.qtmeta",
        "mediaingest.detect.registry",
        "mediaingest.detect.sony",
        "mediaingest.detect.sony_scan",
        "mediaingest.detect_ext",
        "mediaingest.detect_ext.gopro",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pytest",
        "ruff",
        "mypy",
    ],
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SteadyCard",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="SteadyCard",
)

app = BUNDLE(
    coll,
    name="SteadyCard.app",
    icon=os.path.join(_SRC, "mediaingest", "resources", "AppIcon.icns"),
    bundle_identifier="com.steadytakes.steadycard",
    info_plist={
        "CFBundleName": "SteadyCard",
        "CFBundleDisplayName": "SteadyCard",
        "CFBundleVersion": _BUILD,
        "CFBundleShortVersionString": _VERSION,
        # 12.0: verified by vtool over every Mach-O in the PySide6 6.9.3
        # bundle — the highest minos is 12.0 (D54), so a lower value would lie.
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
    },
)
