"""Local detector extensions (registered on top of the vendored canon).

The vendored ``detect`` package is synced from resolve-color-setup and must
stay byte-identical (``tools/sync_core.py --check``); anything new lives
here.  Importing this package registers the extension detectors in the
canon registry.
"""

from __future__ import annotations

from . import apple as _apple  # noqa: F401  (gamma fallback; no detector)
from . import gopro as _gopro  # noqa: F401  (import registers the detector)
from . import insta360 as _insta360  # noqa: F401  (identity reader; no gamma detector)

__all__ = ["apple", "gopro", "insta360"]
