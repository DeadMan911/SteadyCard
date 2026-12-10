# SESSION_HANDOFF — MediaIngest

> Обновляется после каждого майлстоуна (дисциплина соседнего проекта).
> Стартовая сессия читает этот файл третьим — после `ARCHITECTURE.md` и
> `PROMPT.md`.

## Состояние на 2026-12-10 (M1 завершён, ожидает приёмки владельца)

### Что сделано в M1

- Свой `.venv` (uv, Python 3.12.16, PySide6 6.12.1, pytest/ruff/mypy).
- Vendor-синк детекта: 11 модулей `src/mediaingest/detect/` из
  resolve-color-setup@3fe0d94 с provenance-заголовками; `--check` чист.
  Исправлен regex provenance в `tools/sync_core.py` (заголовок начинается
  с `"""`).
- Настоящая проба `headers.probe_file`: gamma/primaries — реестр детектора
  (гейтинг семейств), модель/серийник — proven-ключи (DJI
  `com.dji.camera.*`, BRAW `camera_type`, Panasonic P2 `<ModelName>`),
  разрешение — `stsd`/`tkhd` видеотрека, звук — `stsd` аудиотрека; для
  WAV/BWF — `fmt `-chunk + `bext OriginationDate`. Неизвестное — честный
  `unknown` с причиной ( ProbeResult.unknown_reasons).
- План/копирование (`copyplan.py`): группировка по контракту имён,
  проверка места, коллизии `_dup<N>` без перезаписи, ledger
  `_mediaingest_ledger.json` (атомарная запись tmp+replace, матч по
  relpath+размер), отчёт `_mediaingest_report.txt`, пост-сверка размеров
  каждой копии (D7), sidecar-XML (D6), фильтр даты аудио `--date` (D5).
- CLI: `scan [--date]` (сухой план, ничего не пишет), `copy --root [--yes]
  [--date]` (план + подтверждение + копирование; без `--root` — только план).
- Тесты: 53, все зелёные; синтетические фабрики контейнеров в
  `tests/conftest.py` (DJI-клипы с ключами/серийниками, видеотреки с
  разрешением, аудиотреки, WAV/BWF с датой).
- Критерий M1 выполнен: живой прогон на демо-карте — план по контракту
  (`cam_02_Pocket 4P - D-Log - 4K - 2ch`, две камеры одной модели с разными
  серийниками в разных папках), копирование, повтор — все `already-copied`,
  оригиналы не тронуты (mtime/размер).
- Коммиты: 3d7f417 (vendor), 08ee78d (probe), 3d7f417→(copyplan) — гейты
  перед каждым.

### Решения M1

- D5–D8 — см. `docs/ARCHITECTURE.md` §8 (дата аудио только из BWF bext;
  sidecar-XML правила; пост-сверка размеров; ledger-матч по relpath).

### Открытые вопросы владельцу

- Q6: формат папок — контракт `cam_01_…` или ручной стиль `cam1 a7s3 slog3 4K`
  из `/Volumes/Sources/!2026` (без разделителей, нижний регистр)?
- Q7: пост-обработка аудио (Mic/Sum, RX, UVR, Processed) вне зоны
  MediaIngest — подтвердить.
- Q8: Sony sidecar `M01.xml` как источник NRT-меты — нужен живой образец
  a7s3/FX3 MP4 + его M01.xml.
- Q9: модель/серийник Zoom F3 / DJI Mic из `bext Originator` — нужны живые
  WAV от рекордеров.
- Q1–Q5 — см. ARCHITECTURE §8.

### Запросы живых образцов (для сверки пробы с реальностью, read-only)

1. MP4/MOV с карт Sony a7s3/FX3 (один клип + его `M01.xml`).
2. WAV/BWF от Zoom F3 и DJI Mic (по 1–2 файла).
3. Клип с камеры, пишущей серийник в ключи (DJI Pocket 3/4P уже доказан).

### Следующий шаг

M2 (GUI v0.1) — после приёмки M1 владельцем. Публикаций до приёмки нет.

