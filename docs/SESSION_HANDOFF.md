# SESSION_HANDOFF — MediaIngest

> Обновляется после каждого майлстоуна (дисциплина соседнего проекта).
> Стартовая сессия читает этот файл третьим — после `ARCHITECTURE.md` и
> `PROMPT.md`.

## 2026-12-12 — расширение модельного ряда (D47, D48)

- Прочитаны read-only NFS-архивы владельца (`/Volumes/Sources`,
  `/Volumes/Sources-1`): 52 475 медиафайлов; выборочно — ExifTool/ffprobe по
  2 559 и живые `probe_file`. Ничего не изменялось.
- Реализовано и проверено живьём: Sony без sidecar (NRT XML в клипе —
  a6500/a7 III/a7S III), Apple iPhone (QuickTime `make/model`, нативно и
  Blackmagic Cam), DJI Mavic 3 (`djmd` + `©too`), Insta360 X4/GO 3S
  (ExtraInfo v3, indexed + sequential), Panasonic `HD` → Rec.709.
- Apple Log / Apple Log 2 — по `colr`-тегам (9-2-9 / 2-2-9) с гейтом по
  ключам Apple (`detect_ext/apple.py`); живьём Blackmagic Cam на iPhone 17 Pro
  даёт `Apple Log 2`.
- Sony `ex-cine4` → `Cine4` (решение владельца); рекордеры — identity только из
  `bext`/iXML, иначе honest unknown.
- `.insv` с двумя квадратными видеотреками = 360-пара → 8K (как `.OSV`, D19).
  `insta360` переведён в READY (structure-only; gamma unknown).
- Гейты: 185 тестов, ruff/format/mypy чисто.
- Открыто: Canon/Nikon/Fujifilm/GoPro и кинокамеры — нет образцов;
  DJI Mic/Tascam DR-40 — нет bext/iXML.
- Отчёт: `reports/NAS-CAMERA-EXPANSION-2026-12-12.md`.
- **Политика контента (владелец, 2026-12-12):** медиа для распространения
  живёт вне репозитория —
  `/Volumes/UserData/deadman911/Development/Content/steadycard/<source>/<YYYY-MM-DD>/`
  (+ `assets/`, `_work/`). В репозитории остаются только ресурсы продукта
  (`src/mediaingest/resources/`) и скриншоты README (`screenshots/`).
  Существующий контент уже вынесен (youtube/2026-12-11, `_work`).

## Состояние на 2026-12-10 (M2 завершён, ожидает приёмки владельца)

### Решения владельца (2026-12-10, приёмка M1)

- M1 принят; Q6 решён (D9: формат папок под ручной стиль `cam1 a7s3 slog3 4K`,
  `rec1 f3 32bit`), Q7 подтверждён (D10: пост-обработка аудио вне MediaIngest),
  дефолт имени нового корня — `YYYY.MM.DD` (решение 4), реализовано в M2
  (`default_root_name()`).
- Contract v2 внедрён: naming.py + тесты переписаны, живой прогон
  (`cam2 pocket4p dlog 4K` и т.п.), доки обновлены (коммит a85a569).

### Что сделано в M2

- Окно одной страницей в теме Paseo (`app/window.py`):
  - карточка корня сессии: «Создать…» (дефолт имени `YYYY.MM.DD`,
    редактируемый) / «Выбрать…»; после выбора — заблокирован до перезапуска,
    зелёный чип пути;
  - мастер «Копировать» ВЫКЛ по умолчанию (персистится в QSettings);
  - семейства детекта (READY-семейства реестра) чекбоксами;
  - фильтр даты аудио (YYYY-MM-DD, пусто = без фильтра);
  - язык system/ru/en с мгновенной ретрансляцией и полным EN-оверлеем
    (тест полноты `test_i18n_overlay_is_complete` проверяет все строки);
  - таблица плана: Файл · Устройство · Папка · Действие/причина (включая
    unknown-причины, sidecar XML, skip-date);
  - кнопки «Сканировать» / «Копировать» / «Отчёт» + «Отмена» во время
    копирования; статус-бар со сводкой плана и прогрессом.
- Фоновый `WorkerThread` (QThread): проба/план и копирование вне GUI-потока,
  прогресс по файлам, отмена между файлами (`should_stop` в `execute_copy`,
  ledger остаётся честным).
- GUI↔CLI на одном ядре `copyplan` (`build_plan`/`execute_copy`) — без
  дублирования логики.
- Offscreen self-test: 10 GUI-тестов (открытие, блокировка корня, план в
  таблице, гейт мастера, полный цикл копирования, дата-фильтр, скриншот
  `reports/gui/m2_window.png` в тёмной теме).
- Гейты зелёные: 80 тестов, ruff/format/mypy чисто.

### Коммиты M2

- a85a569 naming v2 (D9/D10), 63e45b5 gui M2.

### Запросы живых образцов (read-only, ждём пути от владельца)

1. MP4/MOV с Sony a7s3/FX3 + его `M01.xml` (Q8: мета из sidecar).
2. WAV/BWF от Zoom F3 и DJI Mic (Q9: модель/дата из bext).
По приходу путей: read-only probe, таблица «читается/нет», правки по факту.

### Живые прогоны карт (2026-12-10, read-only)

**Sony XAVC-S `/Volumes/Untitled`:**
- Read-only probe без копирования, 3 файла (352 на карте не тронуты):
  - `Air9265.MP4`: gamma S-Log3.Cine (NRT), 4K, 2ch/16bit/48k, модель
    `ILCE-7SM3` — из sidecar `M01.xml` (Q8 закрыт); план: `cam1 a7s3 slog3cine 4K`;
  - SUB-прокси `Air9471S03.MP4`: Rec.709/FullHD, модель не читается (sidecar
    нет) → `cam2 unknown rec709 FullHD` (честно).
- Коммиты: probe-sidecar + алиасы модели.

**Zoom F3 `/Volumes/F3_SD`:**
- bext Originator = «ZOOM F3» → модель F3, план `rec1 f3 32bit`
  (Q9 закрыт для F3).
- Даты bext за два дня (2026-11-20/21); `--date 2026-11-21` отбирает
  6 из 10 файлов верно.

**DJI Mic 3 `/Volumes/NO NAME`:**
- bext Originator = «MIC 3» → модель mic3, план `rec1 mic3 32bit`
  (Q9 закрыт; vendor в Originator нет → честно None).
- Карта содержит пары `_edit.wav`/`_orig.wav` одного тейка — D14 (владелец):
  переносить обе.

**Panasonic GH7 `/Volumes/LUMIX`:**
- P2 XML в контейнере: vendor Panasonic, модель DC-GH7, gamma V-Log,
  4K/2ch/16bit → `cam1 gh7 vlog 4K` (алиас `DC-` добавлен). Sidecar-XML
  на карте нет — детект только из контейнера, работает.

**Osmo Pocket 4 (`/Volumes/SD_Card`, read-only, 2026-12-10):**
- Примечание (уточнение владельца от того же дня): `SD_Card` — это карта,
  вставленная в камеру Pocket 4P, а не отдельный ридер.

- Ключи DJI читаются живьём: `CameraModel=PP-041`,
  `CameraSerialNumber=ANHXP7B002CM9X` (настоящий серийник — не placeholder),
  `ColorGammaSxS=D-Log` → gamma dlog. Проба: 4K, 2ch/16bit/48k.
  План: `cam1 pp041 dlog 4K`.
- Q13 (владельцу): алиас токена для `PP-041` — `pocket4` / `osmopocket4` /
  оставить `pp041`? (без живого решения остаётся код модели).

**Osmo Nano / Osmo 360 (архив владельца, read-only, 2026-12-10):**

- Osmo Nano MP4: gamma D-Log M через djmd (канон), модели в метаданных
  нет → `cam1 unknown dlogm 4K` (честно). Расширение детекта djmd до
  модели = правка канона (только через sync_core/upstream, T2).
- Osmo 360 8K: `.OSV`/`.LRF` — ISO-BMFF (`ftyp isom`, живьём) → добавлены
  в видео-суффиксы. OSV: D-Log M, 3840×3840 → 4K; LRF: D-Log M, 2048×1024
  → FullHD (low-res прокси OSV, парный по стему). WAV: 2ch/16bit.
- Q14 (владельцу): класс разрешения OSV по контейнеру = 4K (3840×3840),
  хотя съёмка 8K 360 — оставить честно по контейнеру?
- Q15 (владельцу): считать ли `.lrf` прокси парного `.osv` (в Resolve-
  режиме → `Proxy/<имя>.LRF`)? Сейчас LRF копируется как отдельное видео
  в свою папку.
- Q16: Nano/360 модель из метаданных не читают → папки с `unknown`;
  ок или разбирать djmd глубже (правка канона)?

**Q16 ЗАКРЫТ (D17, владелец):** djmd разобран глубже — identity читается
доказуемо; «unknown» для Nano/360 больше не появляется. Q13 закрыт (D16
`osmopocket4`). Q14/Q15 закрыты (D19: OSV → 8K по сшитой геометрии;
LRF = прокси, по умолчанию не копируется).

**Blackmagic live (архив, BRAW):**
- Живые .braw прочитаны (BMPCC 4K, BMD Film Gen 5, 4K, 2ch/16bit);
  серийника нет (D2). Прокси Blackmagic Proxy Generator (`Proxy/<имя
  оригинала>.mov`) совпадают с Resolve-режимом MediaIngest — D13
  подтверждена официальным генератором. Q12: короткие алиасы BMD-токенов
  — решит владелец.
- Раскладка Resolve-прокси сверена с живым архивом владельца
  (`cam…/Proxy/Air9265.mov`) — совпадает 1-в-1 (D13).

**Решения владельца внедрены:** D11 (S-Log3.Cine → `slog3cine`, без
слияния), D12 (прокси: два чекбокса; режимы «оставить» / соседняя
`<папка> SUB` / Resolve Studio `Proxy/<имя оригинала>`; оphans пропускаются
с причиной). Коммиты: 4a84b21 (прокси), 3f30b00 (bext-модель).

**DJI Osmo Pocket 4P (камера по кабелю, `/Volumes/Pocket4P`, read-only, 2026-12-10):**
- Уточнение владельца: при подключении по кабелю камера открывает ДВА
  тома — `SD_Card` (вставленная карта) и `Pocket4P` (внутренняя память).
  Оба = обычные ExFAT USB-тома; MediaIngest работает с любым без
  различий, идентичность (модель/серийник из ключей/djmd) вшита в сами
  файлы и от места хранения не зависит. Ledger (relpath+размер) не даст
  задвоить тейки, скопированные и с карты, и с внутренней памяти.
- Ключи DJI живьём: `CameraModel=PP-041` (= Pocket 4P: MISC/PP-041.db),
  серийник `ANHXP7B002CM9X`, gamma D-Log. План: `cam1 osmopocket4p dlog 4K`
  (2 MP4) + 2 LRF в skip-proxy (D19). Кабельное подключение камеры = обычный USB-том.
- D16 финально (владелец): PP-041 → `osmopocket4p`.

**Osmo Nano (карта в камере, кабель, `/Volumes/OsmoNano`, read-only, 2026-12-10):**
- Монтирование по кабелю работает (ExFAT, USB). Карта пустая: клипы во
  внутренней памяти Nano (DJI пишет на карту только после переноса) —
  сухой план: 0 файлов, exit 0, ничего не падает. `docker_log`/`MISC/*.db`
  не являются медиа и в план не попадают.

### Следующий шаг

M3 (вотчер карт) — после приёмки M2 владельцем. Публикаций нет.

---

## Состояние на 2026-12-10 (M1, архив)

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

