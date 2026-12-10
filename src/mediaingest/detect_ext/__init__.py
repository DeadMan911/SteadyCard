"""Local detector extensions (registered on top of the vendored canon).

The vendored ``detect`` package is synced from resolve-color-setup and must
stay byte-identical (``tools/sync_core.py --check``); anything new lives
here.  Importing this package registers the extension detectors in the
canon registry.
"""

from __future__ import annotations

from . import gopro as _gopro  # noqa: F401  (import registers the detector)

__all__ = ["gopro"]
