# SteadyCard

[![version](https://img.shields.io/badge/version-1.0.1-blue)](CHANGELOG.md)
[![platform](https://img.shields.io/badge/platform-macOS%2012%2B%20Apple%20Silicon-black)]()
[![python](https://img.shields.io/badge/python-3.12-blue)]()
[![changelog](https://img.shields.io/badge/changelog-CHANGELOG.md-7eaaeb)](CHANGELOG.md)

**EN:** SteadyCard unloads memory cards (SD, CFexpress, …) into a folder tree
built from each file's *own container metadata* — camera model, input gamma,
resolution class and audio layout — and copies the files there. No guessing:
unknown stays `unknown`, with the reason in the report. PySide6 GUI + CLI,
dry-run plan first, copy ledger with resume.

**RU:** SteadyCard выгружает карты памяти (SD, CFexpress и т.п.) в дерево
папок по *собственным метаданным контейнера* каждого файла — модель камеры,
input gamma, класс разрешения и раскладка звука — и копирует файлы туда. Без
угадывания: неизвестное остаётся `unknown` с причиной в отчёте. GUI на PySide6
+ CLI, сначала сухой план, журнал копирований с продолжением.

Пример готовой структуры (корень выбирает пользователь, на сессию один):

```
<корень съёмки>/
  cam1 fx3 slog3 4K/
  cam2 pocket4p dlog 4K/
  rec1 f3 32bit/
```

Формат под ручной стиль владельца (решение D9); каналы/битность — в плане,
ledger и отчёте, не в имени папки.

Подробно: контракт имён, идентичность устройств и сценарий вотчера карт —
`docs/ARCHITECTURE.md`; этапы — `docs/PLAN.md`.

## Скриншоты

Главное окно: план виден до копирования — файл, устройство, дата, папка
и статус («Будет скопирован» / «Уже скопировано»); слева карта и фильтр
даты аудио рекордера.

![Главное окно SteadyCard](screenshots/main-window.png)

Страница настроек: язык, камеры и формат прокси.

![Страница настроек](screenshots/settings.png)

## Принципы

- Оригиналы на карте **никогда** не удаляются и не перемещаются — только копирование.
- Сначала план с превью папок, файлов, дат и статусов; кнопка «Копировать» активна, только когда есть что копировать, и стартует сразу (без лишних подтверждений), с паузой и отменой по ходу.
- Назначение на сессию фиксируется один раз; места на диске хватает или нет — приложение скажет явно до начала копирования.
- Разные физические камеры с одинаковой моделью раскладываются по разным папкам (ключ — серийный номер, где он читается).
- Неподтверждённые метаданные не выдумываются: честный `unknown` + причина.
- Переключение RU/EN в один клик, по умолчанию — «Как в системе».
- Связанные проекты автора: [SteadyColor for Resolve](https://github.com/DeadMan911/steady-color) · [SteadyTakes](https://steadytakes.com)

## Скачать (готовое приложение)

- [Releases](https://github.com/DeadMan911/SteadyCard/releases/latest):
  DMG с `SteadyCard.app` + пошаговая инструкция внутри образа.
- Требования: **macOS 12+ (Monterey или новее)**, Apple Silicon (arm64). Python и Homebrew не нужны.
- Портативно: `.app` — самодостаточен (PyInstaller, Python и PySide6 внутри), запускается из любой папки без установки; настройки хранятся в стандартном месте macOS (QSettings), пользовательские данные приложение не трогает.
- Подпись ad-hoc, без нотаризации: при первом запуске правый клик по
  приложению → «Открыть» → «Открыть» (или
  `xattr -dr com.apple.quarantine /Applications/SteadyCard.app`).

## Запуск из исходников (venv, Python 3.12)

Приложение собирается и запускается из venv с **Python 3.12** и
**PySide6 6.9.3** (пин ради минимальной ОС — D54) — тем же окружением,
которым делается релизная сборка:

```bash
uv venv --python 3.12 .venv          # или: python3.12 -m venv .venv
.venv/bin/pip install -e ".[gui]"    # PySide6 6.9.3
.venv/bin/python --version           # Python 3.12.x
```

GUI:

```bash
PYTHONPATH=src .venv/bin/python -m mediaingest.app
```

CLI:

```bash
PY=.venv/bin/python
PYTHONPATH=src $PY -m mediaingest.cli scan /Volumes/MyCard   # сухой план без копирования
PYTHONPATH=src $PY -m mediaingest.cli copy /Volumes/MyCard --root ~/Shoots/2026-12-10
```

## Разработка

```bash
.venv/bin/pip install -e ".[dev]"    # pytest, ruff, mypy, PyInstaller
$PY -m pytest -q
$PY -m ruff check src tests && $PY -m ruff format --check src tests
$PY -m mypy src
$PY tools/sync_core.py --check     # дрейф vendor-кода детекта относительно resolve-color-setup
```

Релизная сборка: `$PY tools/build_app.py` + `$PY tools/build_dmg.py`
(номер сборки растёт на каждой сборке, папки `v<версия>+b<NN>` не
перезаписываются). Версия `1.0.1` — выбор папки без лишнего пункта
«Создать папку», фильтр даты аудио на левой панели; `1.0.0` — новое окно
в стиле SteadyTakes 3.0. В линии 0.2.2 минимальная ОС
опущена до macOS 12 (PySide6 6.9.3 вместо 6.12), плюс синхронизированный
детект гаммы (Canon Log 2/3, дроны DJI), прокси камер всех поддержанных
форматов, авто-определение карт и сквозная нумерация камер. Версия `0.1.0`
принята владельцем после ручной проверки сборок b66–b72.

## Лицензия / License

**SteadyCard** — бесплатная beta. Исходники открыты для чтения (не open source).
Подробности — в файле [LICENSE](LICENSE).
