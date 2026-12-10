# Changelog / История изменений

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/); версии соответствуют
GitHub-релизам (тэги). Каждый релиз дополняет этот файл / Format follows Keep a Changelog;
versions match GitHub releases (tags). Every release updates this file.

## [Unreleased / В разработке]

### Планируется / Planned

- **M1 (ядро):** header-проба файлов (модель/серийник, разрешение, аудиоканалы/битность, gamma через vendor-детект), план копирования, CLI `scan`/`copy`, ledger с resume.
- **M2 (GUI v0.1):** окно в стилистике Paseo, выбор корня (новый или готовый, фиксация на сессию), превью плана, копирование с прогрессом, отчёт.
- **M3 (вотчер карт):** обнаружение вставленных карт памяти (SD/CFexpress/…), исключение SSD, очередь диалогов по картам.
- **M4 (упаковка):** hash-верификация копий, DMG `.app` с подписью, полный цикл релиза после приёмки.

## [0.1.0-dev] — 2026-12-10

### RU

- **Каркас проекта:** структура по эталону `resolve-color-setup` (src-layout, `PROMPT.md`/`AGENTS.md`/`docs/`, гейты ruff/mypy/pytest), фирменная тёмная тема Paseo (vendor-копия), i18n-скелет с режимом «Как в системе» по умолчанию.
- **Контракт имён папок** (`src/mediaingest/naming.py`): `cam_<N>_<модель> - <gamma> - <разрешение> - <каналы>` для видео, `rec_<N>_<модель> - <битность> - <каналы>` для аудиорекордеров; классы разрешения 8K/4K/FullHD/HD/SD по длинной стороне кадра; неизвестное — честный `unknown`.

### EN

- **Project scaffold:** layout mirrors `resolve-color-setup` (src-layout, `PROMPT.md`/`AGENTS.md`/`docs/`, ruff/mypy/pytest gates), vendored Paseo dark theme, i18n skeleton with "System default" language by default.
- **Folder naming contract** (`src/mediaingest/naming.py`): `cam_<N>_<model> - <gamma> - <resolution> - <channels>` for video, `rec_<N>_<model> - <bit depth> - <channels>` for audio recorders; resolution classes 8K/4K/FullHD/HD/SD by the long edge; unknown values stay honestly `unknown`.
