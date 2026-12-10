import os
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# Qt tests run without a display (PySide6 offscreen platform).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    """Shared offscreen QApplication for GUI smoke tests."""
    return QApplication.instance() or QApplication([])
