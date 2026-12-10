"""PyInstaller entry point for the SteadyCard .app bundle.

PyInstaller executes the entry script as a top-level module, so
``mediaingest.app.main`` (which uses relative imports) cannot be the analysis
target directly — this thin launcher imports it as a package member.
"""

from __future__ import annotations

from mediaingest.app.main import main

if __name__ == "__main__":
    raise SystemExit(main())
