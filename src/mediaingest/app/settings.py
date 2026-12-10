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

ORGANIZATION = "SteadyCard"
APPLICATION = "SteadyCard"


def make_settings() -> QSettings:
    return QSettings(ORGANIZATION, APPLICATION)


@dataclass
class GuiSettings:
    language: str = "system"
    copy_enabled: bool = False  # master switch for real copies (plan-only by default)
    root_path: str = ""
    copy_proxy: bool = False  # owner decision 2026-12-10: proxies stay unless enabled
    proxy_resolve: bool = False  # Resolve Studio layout (needs copy_proxy)
    verify_hashes: bool = False  # M4: sha256-verify every copy (slower, byte-exact)
    watch_enabled: bool = True  # M3: offer inserted cards via the dialog queue
    never_volumes: str = ""  # comma-separated volume names for «never»
    donate_thanked: bool = False  # D21: suppress the EN donation prompt

    # ---- persistence -----------------------------------------------------
    @classmethod
    def load(cls, store: QSettings | None = None) -> GuiSettings:
        store = store or make_settings()
        return cls(
            language=str(store.value("options/language", "system") or "system"),
            copy_enabled=bool(store.value("options/copy_enabled", False, type=bool)),
            root_path=str(store.value("options/root_path", "") or ""),
            copy_proxy=bool(store.value("options/copy_proxy", False, type=bool)),
            proxy_resolve=bool(store.value("options/proxy_resolve", False, type=bool)),
            verify_hashes=bool(store.value("options/verify_hashes", False, type=bool)),
            watch_enabled=bool(store.value("options/watch_enabled", True, type=bool)),
            never_volumes=str(store.value("options/never_volumes", "") or ""),
            donate_thanked=bool(store.value("options/donate_thanked", False, type=bool)),
        )

    def save(self, store: QSettings | None = None) -> None:
        store = store or make_settings()
        store.setValue("options/language", self.language)
        store.setValue("options/language_user_set", True)
        store.setValue("options/copy_enabled", self.copy_enabled)
        store.setValue("options/root_path", self.root_path)
        store.setValue("options/copy_proxy", self.copy_proxy)
        store.setValue("options/proxy_resolve", self.proxy_resolve)
        store.setValue("options/verify_hashes", self.verify_hashes)
        store.setValue("options/watch_enabled", self.watch_enabled)
        store.setValue("options/never_volumes", self.never_volumes)
        store.setValue("options/donate_thanked", self.donate_thanked)
        store.sync()
