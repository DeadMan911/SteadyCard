"""Display-layer language switch (RU canonical / EN overlay), system default.

Pattern mirror of resolve-color-setup 0.2.2+: three modes — ``system``
(follows the macOS UI language, the default), ``ru``, ``en``.  An unknown
system locale (C/POSIX/empty) falls back to English.  Canonical strings in
the codebase are Russian; ``t(text)`` translates at display time only and
passes unknown strings through, so a missed phrase never breaks the UI.

Selection lives in QSettings (``options/language``), persisted by
:class:`mediaingest.app.settings.GuiSettings`.
"""

from __future__ import annotations

LANGUAGES: tuple[tuple[str, str], ...] = (
    ("system", "Как в системе"),
    ("ru", "Русский"),
    ("en", "English"),
)

_en: dict[str, str] = {
    "MediaIngest — сортировка карт памяти": "MediaIngest — card sorting",
    "Как в системе": "System default",
    "Язык интерфейса": "Interface language",
    "Корень съёмки (куда складывать)": "Shoot root (destination)",
    "Сканировать": "Scan",
    "Копировать": "Copy",
    "Отчёт": "Report",
    "Папки по устройствам": "Folders by device",
}

_mode = "system"
_lang = "en"


def _system_language() -> str:
    """Resolve OS UI language: ru locale -> Russian, anything else -> English."""
    try:
        from PySide6.QtCore import QLocale

        locales = [str(x) for x in QLocale.system().uiLanguages()]
        name = str(QLocale.system().name() or "")
        for loc in locales + [name]:
            low = loc.lower().replace("_", "-").strip()
            if not low or low in {"c", "posix"}:
                continue
            if low.startswith("ru"):
                return "ru"
            return "en"
    except Exception:
        pass
    return "en"


def resolve_language(mode: str) -> str:
    """Map a mode (``system``/``ru``/``en``) to the effective language."""
    if mode == "en":
        return "en"
    if mode == "ru":
        return "ru"
    return _system_language()


def set_language(lang: str) -> None:
    """Set the active language mode (``system``/``ru``/``en``)."""
    global _mode, _lang
    _mode = lang if lang in {"system", "ru", "en"} else "system"
    _lang = resolve_language(_mode)


def language() -> str:
    """Active mode ('system'/'ru'/'en')."""
    return _mode


def effective_language() -> str:
    """Resolved language actually used for strings ('ru' or 'en')."""
    return _lang


def t(text: str) -> str:
    """Translate a canonical (Russian) display string for the active language."""
    if _lang == "ru":
        return text
    return _en.get(text, text)


def files_word(n: int) -> str:
    """Localised noun for summaries: RU plural forms / EN singular-plural."""
    if _lang == "en":
        return "file" if n == 1 else "files"
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return "файл"
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return "файла"
    return "файлов"


__all__ = [
    "LANGUAGES",
    "effective_language",
    "files_word",
    "language",
    "resolve_language",
    "set_language",
    "t",
]
