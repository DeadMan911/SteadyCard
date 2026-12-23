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
    # window 1.0
    "Вставьте карту": "Insert a card",
    "Карта разложится по папкам сама": "Your card, sorted into folders",
    "SteadyCard заметит её и предложит разобрать.": "SteadyCard will notice it and offer to sort it.",
    "SteadyCard узнает камеру и дату по самим файлам\nи покажет план до копирования.": "SteadyCard reads the camera and date from the files\nand shows the plan before copying.",
    "План": "Plan",
    "Копия": "Copy",
    "Выбрать карту": "Choose card",
    "Файлы остаются на карте. SteadyCard их только читает.": "Files stay on the card. SteadyCard only reads them.",
    "к копированию": "to copy",
    "пропущено": "skipped",
    "объём": "size",
    "Замечать карту самому": "Notice cards automatically",
    "Создать папку": "Create folder",
    "Выбрать папку": "Choose folder",
    "Копировать прокси": "Copy proxies",
    "Быстрая, по размеру": "Quick, by size",
    "Полная, по содержимому": "Full, by content",
    "Берётся только звук за эту дату, видео копируется целиком.": "Only audio from this date is taken; video is copied in full.",
    "План готов. Можно копировать.": "The plan is ready. You can copy now.",
    "План готов. Выберите, куда копировать.": "The plan is ready. Choose where to copy.",
    "НАЗНАЧЕНИЕ": "DESTINATION",
    "ИСТОЧНИК": "SOURCE",
    "Авто-определение карты": "Auto-detect card",
    "Извлечь карту": "Eject card",
    "Ожидание карты памяти…": "Waiting for a memory card…",
    "Авто-определение карты выключено": "Card auto-detection is off",
    "SteadyCard — карта памяти": "SteadyCard — memory card",
    "Обнаружена карта памяти": "Memory card detected",
    "Карта «{name}» извлечена": "Card “{name}” was ejected",
    "Не удалось извлечь карту «{name}»: {detail}": "Could not eject card “{name}”: {detail}",
    "Каких вендоров искать в метаданных файлов; выключенное семейство даёт честный unknown": (
        "Which vendors to look for in file metadata; a disabled family yields an honest unknown"
    ),
    "Производители камер": "Camera manufacturers",
    "Настройки": "Settings",
    "Показать/скрыть настройки камер": "Show/hide camera settings",
    "Никогда не предлагать": "Never offer",
    "Пропустить": "Skip",
    "О приложении": "About",
    "О приложении: версия и ссылки": "About: version and links",
    "Версия": "Version",
    "сборка": "build",
    "Сортировка карт памяти в папки по метаданным файлов": "Sort memory cards into folders by file metadata",
    "Сайт: ": "Site: ",
    "Telegram: ": "Telegram: ",
    "Поддержка: ": "Support: ",
    "План для карты": "Plan for card",
    "План не построен": "No plan built yet",
    "К плану": "In plan",
    "На карте": "On card",
    "Вам нравится SteadyCard?": "Enjoying SteadyCard?",
    "Если он экономит вам время на каждой съёмке — вы можете поддержать разработку.\n"
    "Донаты помогают SteadyCard оставаться бесплатным и независимым.": (
        "If it saves you time on every shoot, you can support its development.\n"
        "Donations keep SteadyCard free and independent."
    ),
    "Отблагодарить 💛": "Donate 💛",
    "Я уже поддержал — больше не показывать": "I already supported — don't show again",
    "Закрыть": "Close",
    "SteadyCard — карта": "SteadyCard — card",
    "Идёт подсчёт файлов…": "Counting files…",
    " (нужен образец)": " (needs a sample)",
    "Детектор ждёт живой образец камеры — до него честный unknown": (
        "The detector awaits a live camera sample — until then, honest unknown"
    ),
    "Фильтр даты аудио": "Audio date filter",
    "Оставить в плане только аудио за эту дату записи (из BWF); видео копируется целиком; пусто = без фильтра": (
        "Keep only audio recorded on this date (from BWF) in the plan; video is copied in full; empty = no filter"
    ),
    "SteadyCard — сортировка карт памяти": "SteadyCard — card sorting",
    "Как в системе": "System default",
    "Язык интерфейса": "Interface language",
    "Назначение не выбрано": "Destination not chosen",
    "Создать…": "Create…",
    "Выбрать…": "Choose…",
    "Папка закреплена до перезапуска": "Fixed until the app restarts",
    "Прокси (камеры)": "Proxies (camera)",
    "Переносить Proxy": "Transfer proxies",
    "Проверять sha256 копий": "Verify copies with sha256",
    "Сверка копий": "Copy verification",
    "Проверять только размер": "Check size only",
    "Формат DaVinci Resolve": "DaVinci Resolve layout",
    "Прокси остаются на карте": "Proxies stay on the card",
    "Прокси: <папка оригинала>/Proxy/<имя оригинала> (расширение прокси)": (
        "Proxies: <master folder>/Proxy/<master name> (proxy's own extension)"
    ),
    "Прокси: соседняя папка «<папка> SUB», имена без изменений": (
        'Proxies: sibling folder "<folder> SUB", names unchanged'
    ),
    " · прокси": " · proxy",
    "Сканировать": "Scan",
    "Копировать": "Copy",
    "Отчёт": "Report",
    "Отмена": "Cancel",
    "Готово": "Done",
    "Карта": "Card",
    "Папка(и)": "folder(s)",
    "Файлы не найдены": "No files found",
    "Сканирование…": "Scanning…",
    "Копирование…": "Copying…",
    "Копирование остановлено": "Copy stopped",
    "Сначала выберите назначение": "Choose a destination first",
    "Сначала выберите карту": "Choose a card first",
    "Не хватает места: нужно {needed} ГБ, свободно {free} ГБ": (
        "Not enough space: need {needed} GB, free {free} GB"
    ),
    "Уже скопировано": "Already copied",
    "уже скопировано": "already copied",
    "пропущено по дате": "skipped by date",
    "копировать нечего": "nothing to copy",
    "Копировать нечего": "Nothing to copy",
    "Будет скопирован": "Will be copied",
    "Пауза": "Pause",
    "Продолжить": "Resume",
    "Имя новой папки назначения:": "New destination folder name:",
    "Создать назначение": "Create destination",
    "Не удалось создать папку назначения": "Could not create the destination folder",
    "Отчёт не найден — сначала скопируйте файлы": ("Report not found — copy files first"),
    "Выбор назначения заблокирован до перезапуска приложения": (
        "Destination choice is locked until the app is restarted"
    ),
    "Ошибок копирования": "Copy failures",
    "Отчёт: проверка размеров": "Report: size check",
    # vendored registry family labels (canonical RU)
    "Sony": "Sony",
    "Blackmagic": "Blackmagic",
    "DJI": "DJI",
    "Panasonic": "Panasonic",
    "Теги контейнера": "Container tags",
    # table headers
    "Файл": "File",
    "Устройство": "Device",
    "Дата": "Date",
    "Папка": "Folder",
    "Статус": "Status",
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


# Classifier reasons are canonical RU data strings; the dialog translates
# the known phrases for display only (the plan/report keep the canonical RU).
_REASON_EN: list[tuple[str, str]] = [
    (
        "дата записи не читается — пропущен по фильтру даты",
        "record date unreadable — skipped by the date filter",
    ),
    ("перенос прокси выключен в опциях", "proxy transfer is off in options"),
    ("оригинал для прокси не найден на карте", "master clip for the proxy not found on the card"),
    ("уже скопирован (ledger)", "already copied (ledger)"),
    # D39 (gate M2): header/detect reason phrases seen in the Status column
    ("ключи модели/серийника в контейнере отсутствуют", "model/serial keys missing in container"),
    ("профиль не найден (семейства:", "profile not found (families:"),
    ("профиль не найден в файле", "profile not found in file"),
    ("тип контейнера не распознан", "container type not recognized"),
    (
        "дата записи в заголовке не читается (нет bext OriginationDate)",
        "record date unreadable in header (no bext OriginationDate)",
    ),
    ("дата записи", "record date"),
    ("карточные каталоги:", "card folders:"),
    ("файловая система", "file system"),
    ("съёмный внешний том", "removable external volume"),
    ("типовое имя карты", "typical card name"),
    (
        "внутренний том (встроенный слот тоже так помечен)",
        ("internal volume (the built-in slot is flagged that way too)"),
    ),
    ("APFS — картовые камеры так не пишут", "APFS — cameras do not write cards this way"),
    ("большой том без карточной структуры", "large volume without card structure"),
    ("в списке «никогда» (настройки)", "on the «never» list (settings)"),
    ("в списке «всегда спрашивать»", "on the «always ask» list"),
]


def t_reason(text: str) -> str:
    """Translate a classifier reason line for the active language."""
    if _lang == "ru":
        return text
    out = text
    for ru, en in _REASON_EN:
        out = out.replace(ru, en)
    return out


def format_size(n: int) -> str:
    """Human-readable size (84597518791 → 78.8 GB)."""
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


__all__ = [
    "LANGUAGES",
    "effective_language",
    "files_word",
    "language",
    "resolve_language",
    "set_language",
    "t",
]
