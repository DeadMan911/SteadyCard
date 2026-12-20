# Интеграция со SteadyFlow (новый продукт, план)

Дата: 2026-12-20. Источник: `/Volumes/UserData/deadman911/Development/steady-flow/docs/CONTRACTS.md`.
Статус: **планируется**; SteadyCard не изменяется.

## Роль SteadyCard

SteadyFlow (новое отдельное приложение, Pre-Sync → Sync-мост → Tech Map → Selects → Edit) читает результат
SteadyCard **только на чтение**:

- раскладку папок контракта v2: `camN <model> <gamma> <res>` (видео), `recN <model> <bit>` (рекордеры),
  `devN …` (неизвестный тип); regex `^(cam|rec|dev)(\d+)\s+(.*)$`;
- ledger `<root>/.mediaingest_ledger.json` v1 (`entries` по `relpath`: `relpath`, `source`, `target`, `size`,
  `verified`, опционально `source_mtime_ns`, `serial`, `identity`, `sha256`).

Правила SteadyFlow:
- роль (`cam` → видеодорожка, `rec` → аудиодорожка, `dev` → probe/skip) берётся из префикса папки;
- время создания — из метаданных контейнера, иначе из ФС/ledger (`time_source` в day plan);
- если ledger не даёт роль/время — SteadyFlow вычисляет сам (без нового релиза SteadyCard);
- прокси/скрытые файлы/не-медиа пропускаются с причиной; оригиналы не изменяются;
- съёмочный день — с cutoff 04:00 (настраиваемый), а не календарные сутки.

## Изменения SteadyCard

**Не требуются.** SteadyCard остаётся простым приложением macOS 12+ без зависимости от Resolve.

## Ссылки

- Контракты: `/Volumes/UserData/deadman911/Development/steady-flow/docs/CONTRACTS.md` (C1, C2, C3).
- План: `.../steady-flow/docs/ROADMAP.md` (фаза 1), спайк: `.../docs/SPIKE-PLAN.md`.
