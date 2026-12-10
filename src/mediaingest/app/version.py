"""Single source of the application version (mirrored in pyproject.toml).

The marketing version (``__version__``) stays stable across rebuilds of the
same release line; the *build number* (``__build__``) is stamped at packaging
time by ``tools/build_app.py`` via the ``STEADYCARD_BUILD_NUMBER`` environment
variable and incremented on every build (D34), so successive builds are
always distinguishable — in ``CFBundleVersion``, in the About window, in the
sidebar footer and in the DMG file name.  In a frozen bundle the authoritative
build is the one in ``Info.plist`` (see ``about_dialog.bundle_info``).
"""

from __future__ import annotations

import os

__version__ = "0.1.0-dev"
__build__ = os.environ.get("STEADYCARD_BUILD_NUMBER", "").strip()


def display_version() -> str:
    """``0.1.0-dev+b59`` when a build number is stamped, else ``0.1.0-dev``."""
    return f"{__version__}+b{__build__}" if __build__ else __version__


__all__ = ["__build__", "__version__", "display_version"]
