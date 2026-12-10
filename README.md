# SteadyCard

[![version](https://img.shields.io/badge/version-0.1.0--dev-blue)]()
[![platform](https://img.shields.io/badge/platform-macOS%2015%2B%20Apple%20Silicon-black)]()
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

## Принципы

- Оригиналы на карте **никогда** не удаляются и не перемещаются — только копирование.
- Сначала план (dry-run) с превью папок и файлов, копирование — только после подтверждения.
- Перед каждым копированием — короткое подтверждение с картой и назначением (D23); назначение на сессию фиксируется один раз.
- Разные физические камеры с одинаковой моделью раскладываются по разным папкам (ключ — серийный номер, где он читается).
- Неподтверждённые метаданные не выдумываются: честный `unknown` + причина.
- Переключение RU/EN в один клик, по умолчанию — «Как в системе».
- Связанные проекты автора: [ColorSetup for Resolve](https://github.com/DeadMan911/resolve-color-setup) · [SteadyTakes](https://steadytakes.com)

## Быстрый старт (CLI, майлстоун M1)

```bash
PY=.venv/bin/python                        # uv venv, Python 3.12, PySide6 6.12 (см. docs/PLAN.md)
PYTHONPATH=src $PY -m mediaingest.cli scan /Volumes/MyCard   # сухой план без копирования
PYTHONPATH=src $PY -m mediaingest.cli copy /Volumes/MyCard --root ~/Shoots/2026-12-10   # копирование по плану
```

## Быстрый старт (GUI, майлстоун M2+)

```bash
PYTHONPATH=src $PY -m mediaingest.app        # окно; всплывающий вотчер карт отключён (D25)
```

## Разработка

```bash
$PY -m pytest -q
$PY -m ruff check src tests && $PY -m ruff format --check src tests
$PY -m mypy src
$PY tools/sync_core.py --check     # дрейф vendor-кода детекта относительно resolve-color-setup
```

Публикация — только после ручной приёмки владельца.

## Лицензия / License

**SteadyCard** — бесплатная beta. Исходники открыты для чтения (не open source).
Подробности — в файле [LICENSE](LICENSE).
