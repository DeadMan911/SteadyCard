# Правила агентов — media-ingest (MediaIngest)

Дополняют `PROMPT.md` (миссия, границы, жёсткие правила). Загружаются автоматически
для сессий в этой папке.

## Предмет проекта

Разбор карт памяти в папки по метаданным файла (`docs/ARCHITECTURE.md`).
Оригиналы на картах — read-only: только чтение и копирование, никогда удаление,
перемещение или перезапись. Неизвестные метаданные остаются `unknown` с
причиной; угадывание по именам файлов запрещено.

## Медиаконтент для распространения (решение владельца 2026-12-12)

Видео, соц-карточки, озвучка, обложки, субтитры, тексты анонсов **не хранятся в
репозитории**. Всё складывается в общий Content-корень вне проектов:

```
/Volumes/UserData/deadman911/Development/Content/steadycard/
  <source>/<YYYY-MM-DD>/   # youtube · telegram · instagram · vk · site · cards
  assets/                  # общие ассеты (голос, музыка, лого, оформление)
  _work/                   # черновики (кадры, TTS, слайды) — можно чистить
```

Правило общее для всех проектов (см. `Content/README.md`). Исключение —
ресурсы продукта и документация: иконки (`src/mediaingest/resources/`) и
скриншоты для README (`screenshots/`) остаются в репозитории.

## Соседние проекты

- `../steady-color` — эталон структуры/стиля и канон vendor-детекта
  (`detect/*`). Только чтение; синхронизация — через `tools/sync_core.py`.
- `../gimbal-stability` — не трогать.

## Окно 1.0.0 («Графит», owner 2026-12-23)

- Общие файлы окна `app/steady_ui.py`, `theme.py`, `icons.py` **одинаковы** в
  SteadyCard и SteadyColor (источник темы — SteadyTakes 3.0.0 `15d77b1`);
  правки вида вносить синхронно в оба проекта.
- Снимки окна: `tools/capture_gui.py` → `docs/mockups/`; скриншоты для
  README — `screenshots/`.
- Копирование, имена папок, сверка и детект от вида не зависят — при
  переделке вида их не менять; гейты: 224 теста, `minos` ≤ 12.0 по всем
  Mach-O бандла (D54), ad-hoc подпись.
- DMG-установщик — в стиле SteadyTakes (D57): `tools/build_dmg.py` (фон
  `tools/dmg_background*.png`, генератор `tools/make_dmg_background.py`,
  окно 900×680, иконки 160 pt, гайд `How to install SteadyCard.html`).

## Маршрутизация моделей и делегирования (решение владельца 2026-12-08; обновлено 2026-12-22)

1. Приоритетный провайдер — **opencode-go** (Go Plus) — **только топ-5**: `opencode-go/glm-5.3-flash`,
   `opencode-go/glm-5.3`, `opencode-go/qwen3.7-plus`, `opencode-go/deepseek-v4.1-flash` (DeepSeek 1214).
2. Планирование / архитектура / комитет / аудит: `opencode-go/glm-5.3` (Go Plus);
   контрастный второй член комитета: `opencode-go/qwen3.7-plus` (Go Plus).
3. Реализация / многошаговые правки: `opencode-go/deepseek-v4.1-flash` (1214, Go Plus; резерв — OpenRouter 1214).
   Инвентаризация / массовые задачи / fast-fix: `opencode-go/glm-5.3-flash` (Go Plus).
4. **OpenRouter — второй paid-провайдер** (не только fallback): `openrouter/deepseek/deepseek-v4.1-flash-1214`
   (1214 в обоих), `openrouter/qwen/qwen3.7-flash` (быстрые аудиты/fast), `openrouter/inclusionai/ling-3.1-flash`
   (второй аудит), `openrouter/z-ai/glm-5.4` (planning), `openrouter/qwen/qwen4-max`, `openrouter/qwen/qwen3.8-flash`,
   `openrouter/anthropic/claude-opus-5.6` / `claude-sonnet-5.6` (вручную, не трогать).
   **GLM-5.4, Qwen4-Max, Qwen3.8-Flash — не использовать на Go Plus (только OpenRouter).**
   **ChatGPT Plus (провайдер `openai`):** `gpt-6.3-astra` — сложные задачи/аудит/архитектура; `gpt-6.2-sol` — средние; `gpt-6.1-terra` — лёгкие/частые; `gpt-6-luna` — массовые/fallback ($20/мес, лимиты 5ч/неделя).
   Бесплатные модели — как есть; новые провайдеры не подключаем.
5. **oMLX (локальные модели) — только крайний резерв** при недоступности
   opencode-go/OpenRouter/free. Не использовать для комитетов, аудитов,
   архитектуры и синтеза. Если делегат развернул вложенных агентов с oMLX —
   прервать и направить работать напрямую.
6. Дорогие модели (Opus/Sonnet 5.5/5.6 и т.п.) — только вручную по явному запросу владельца.
7. Член комитета анализирует доказательную базу **сам**: вложенные
   комитеты/сабагенты запрещены; вердикт — один прямой ответ.
7. **Отозванные модели (решение владельца 2026-12-08):** `omlx/Qwen3.6-35B-A3B`
   больше не использовать — в комитете по ICS/IG её вердикт опровергнут
   (ложные «критические дефекты» Lua-скрипта). Профиль
   `implementation (Qwen3.6-35B)` удалён из Paseo глобально, модель убрана из
   списков провайдеров `opencode` / `opencode-free` / `opencode-free-orch`.
   Другие oMLX-модели остаются доступны (резерв, vision, fast-fix).

## Публикация — только через центр `Publisher` (владелец, 2026-12-12)

- Публикация во всех источниках распространения (YouTube / Telegram / Instagram / VK / сайт /
  GitHub-релизы / донаты / отзывы) — **только через центр `~/Development/Publisher/`** (skill `publisher`).
- Слова владельца **«пуш», «публикуй», «опубликуй», «выложи», «залей»** = команда публикации через центр:
  проект передаёт материал центру по `~/Development/Publisher/templates/PUBLISH-HANDOFF.md`, центр
  публикует по `~/Development/Publisher/CONTENT_CALENDAR.md` и явному OK владельца.
- Каналы/доступы: `Publisher/CHANNELS.md`; реестр проектов: `Publisher/PROJECTS.md`;
  устройство центра: `Publisher/docs/PUBLISHING-ARCHITECTURE.md`.
- Секреты — вне репозитория (пути в `Publisher/CHANNELS.md`), значения никогда не в git и не в отчётах.
- Медиа — вне репозиториев: `~/Development/Content/<project>/<source>/<YYYY-MM-DD>/`.
