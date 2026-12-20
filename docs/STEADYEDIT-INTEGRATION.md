# Интеграция со SteadyEdit (новый продукт, план)

Дата: 2026-12-20. Источник: `/Volumes/UserData/deadman911/Development/steady-edit/docs/CONTRACTS.md`.
Статус: **планируется**; SteadyCard не изменяется.

## Роль SteadyCard

SteadyEdit (новое отдельное приложение, Pre-Sync → Sync-мост → Tech Map → Selects → Edit) читает результат
SteadyCard **только на чтение**:

- раскладку папок контракта v2: `camN <model> <gamma> <res>` (видео), `recN <model> <bit>` (рекордеры),
  `devN …` (неизвестный тип); regex `^(cam|rec|dev)(\d+)\s+(.*)$`;
- ledger `<root>/.mediaingest_ledger.json` v1 (`entries` по `relpath`: `relpath`, `source`, `target`, `size`,
  `verified`, опционально `source_mtime_ns`, `serial`, `identity`, `sha256`).

Правила SteadyEdit:
- роль (`cam` → видеодорожка, `rec` → аудиодорожка, `dev` → probe/skip) берётся из префикса папки;
- время создания — из метаданных контейнера, иначе из ФС/ledger (`time_source` в day plan);
- если ledger не даёт роль/время — SteadyEdit вычисляет сам (без нового релиза SteadyCard);
- прокси/скрытые файлы/не-медиа пропускаются с причиной; оригиналы не изменяются;
- съёмочный день — с cutoff 04:00 (настраиваемый), а не календарные сутки.

## Изменения SteadyCard

**Не требуются.** SteadyCard остаётся простым приложением macOS 12+ без зависимости от Resolve.

## Ссылки

- Контракты: `/Volumes/UserData/deadman911/Development/steady-edit/docs/CONTRACTS.md` (C1, C2, C3).
- План: `.../steady-edit/docs/ROADMAP.md` (фаза 1), спайк: `.../docs/SPIKE-PLAN.md`.
