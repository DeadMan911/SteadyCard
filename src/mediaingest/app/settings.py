"""Persisted GUI settings (QSettings): session root, language, copy master.

Safety defaults mirror resolve-color-setup: the copy master switch is OFF
by default (the tool must never copy unless the operator explicitly
enables it), and the language defaults to ``system`` (follow the macOS UI
language; unknown locale → English).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSettings

__all__ = ["GuiSettings", "make_settings"]

ORGANIZATION = "MediaIngest"
APPLICATION = "MediaIngest"


def make_settings() -> QSettings:
    return QSettings(ORGANIZATION, APPLICATION)


@dataclass
class GuiSettings:
    language: str = "system"
    copy_enabled: bool = False  # master switch for real copies (plan-only by default)
    root_path: str = ""

    # ---- persistence -----------------------------------------------------
    @classmethod
    def load(cls, store: QSettings | None = None) -> GuiSettings:
        store = store or make_settings()
        return cls(
            language=str(store.value("options/language", "system") or "system"),
            copy_enabled=bool(store.value("options/copy_enabled", False, type=bool)),
            root_path=str(store.value("options/root_path", "") or ""),
        )

    def save(self, store: QSettings | None = None) -> None:
        store = store or make_settings()
        store.setValue("options/language", self.language)
        store.setValue("options/language_user_set", True)
        store.setValue("options/copy_enabled", self.copy_enabled)
        store.setValue("options/root_path", self.root_path)
        store.sync()
