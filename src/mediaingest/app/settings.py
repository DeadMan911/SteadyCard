"""Persisted GUI settings (QSettings): session root, language, options.

Safety (D23, committee): there is no persistent copy master switch — a
remembered «enabled» silently stops protecting. Copying is gated by the
plan itself (D38: pressing «Копировать» starts at once; the CLI keeps its
own ``y/N`` prompt). The language defaults to ``system``
(follow the macOS UI language; unknown locale → English).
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
    root_path: str = ""
    copy_proxy: bool = False  # owner decision 2026-12-10: proxies stay unless enabled
    proxy_resolve: bool = False  # Resolve Studio layout (needs copy_proxy)
    verify_hashes: bool = False  # M4: sha256-verify every copy (slower, byte-exact)
    # D49 (owner, 2026-12-13): automatic card detection on insert is OFF by
    # default; the operator opts in with the sidebar checkbox.  The old
    # ``options/watch_enabled`` key is ignored on purpose — an upgrade must
    # not silently turn detection on.
    card_autodetect: bool = False
    never_volumes: str = ""  # comma-separated volume names for «never»
    donate_thanked: bool = False  # D21: suppress the EN donation prompt

    # ---- persistence -----------------------------------------------------
    @classmethod
    def load(cls, store: QSettings | None = None) -> GuiSettings:
        store = store or make_settings()
        return cls(
            language=str(store.value("options/language", "system") or "system"),
            root_path=str(store.value("options/root_path", "") or ""),
            copy_proxy=bool(store.value("options/copy_proxy", False, type=bool)),
            proxy_resolve=bool(store.value("options/proxy_resolve", False, type=bool)),
            verify_hashes=bool(store.value("options/verify_hashes", False, type=bool)),
            card_autodetect=bool(store.value("options/card_autodetect", False, type=bool)),
            never_volumes=str(store.value("options/never_volumes", "") or ""),
            donate_thanked=bool(store.value("options/donate_thanked", False, type=bool)),
        )

    def save(self, store: QSettings | None = None) -> None:
        store = store or make_settings()
        store.setValue("options/language", self.language)
        store.setValue("options/language_user_set", True)
        store.setValue("options/root_path", self.root_path)
        store.setValue("options/copy_proxy", self.copy_proxy)
        store.setValue("options/proxy_resolve", self.proxy_resolve)
        store.setValue("options/verify_hashes", self.verify_hashes)
        store.setValue("options/card_autodetect", self.card_autodetect)
        store.setValue("options/never_volumes", self.never_volumes)
        store.setValue("options/donate_thanked", self.donate_thanked)
        store.sync()
