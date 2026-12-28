## СЕССИЯ 2026-12-28 08:49 — SteadyCard 1.0.1 (b87) — сохранение и передача публикации

Ветка `main` · HEAD `0fa72a6` · рабочее дерево: чисто

**Статус:** 1.0.1 b87 принята владельцем, передана агенту Publisher Main на полный цикл публикации; рабочее дерево чистое

**Сделано:**
- Убран пункт «Создать папку» (справа только «Выбрать папку»); фильтр даты аудио перенесён из «Настроек» в левую панель
- DMG-установщик оформлен как у SteadyTakes (фон 900×652 ±2x, окно 900×680, иконки 160 pt, стрелка, тёмный двуязычный гайд How to install SteadyCard.html)
- Документация: CHANGELOG [1.0.1], ARCHITECTURE D56/D57, AGENTS, README, скриншоты и mockups
- KB: MASTER_CONTEXT, projects/publisher.md, projects/steadytakes_distribution.md + бэкап research/backup_steadycard_1_0_1_2026-12-28; skills publisher/release-app-audit
- Релиз: main 0fa72a6 + тег v1.0.1 запушены; staging Content/steadycard/github/2026-12-28 (DMG/zip/SHA256SUMS/RELEASE-NOTES-v1.0.1.md)
- Публикация передана агенту Publisher Main 38b62888-ff04-4dec-9517-44da19148f13 (полный цикл: GitHub Release, сайт tools RU/EN, TG, VK)

**Проверено:**
- pytest 224 passed; ruff/format/mypy чисто
- minos ≤ 12.0; codesign ad-hoc OK; CFBundleShortVersionString 1.0.1; CFBundleVersion 87; hdiutil verify VALID
- Finder: bounds 900×680, icon size 160, text size 15, позиции {230,260}/{670,260}/{450,500}, без скроллбара

**Тесты:** 224 passed

**Артефакты:**
- `tools/builds/v1.0.1+b87/SteadyCard-1.0.1+b87.dmg` — 38557522 B, sha256 `74451fae67b649e9d6c516d2660f447aebd7b7e5302c9b495f92a4178d14fb6b`
- `tools/builds/v1.0.1+b87/SteadyCard-1.0.1+b87.zip` — 38567902 B, sha256 `35c7d08d803040651c32f3b6bd21870e11afaa4bd34375fcdbcb6778c7d7f165`

**Следующие шаги:**
- Агент Publisher Main публикует 1.0.1 (GitHub Release v1.0.1, сайт tools RU/EN, TG, VK)

**Заметка:** tools/build_number.txt = 88 (следующий b88); staging ~/Development/Content/steadycard/github/2026-12-28/

---

## СЕССИЯ 2026-12-25 22:24 — SteadyCard 1.0.0 — сохранение и чистка (2026-12-25)

Ветка `main` · HEAD `0028d97` · рабочее дерево: чисто

**Статус:** stable 1.0.0 (b86), опубликован; рабочее дерево чистое

**Сделано:**
- 1.0.0 «Графит» опубликован: GitHub Latest, tools.html RU/EN, TG 74, VK 30
- Документация: AGENTS (окно «Графит»), PROMPT (steady-color), ARCHITECTURE D55
- KB: publisher.md, steadytakes_distribution.md; skill publisher — общие GUI-файлы
- Чистка: builds оставлены v1.0.0+b86 и v0.2.2+b85 (350 МБ); удалены старые сборки/кэши; Content — убраны v0.2.1 и дубли 0.2.0
- NAS: бандлы steadycard, publisher, opencode-config, opencode-knowledge, Content, builds

**Проверено:**
- pytest 224 passed; ruff/format/mypy чисто
- minos ≤ 12.0 по всем 104 Mach-O; codesign ad-hoc OK; DMG VALID

**Артефакты:**
- `tools/builds/v1.0.0+b86/SteadyCard-1.0.0+b86.dmg` — 43922004 B, sha256 `372f04d1a06fd76154ad6cbe8e4a1335d26e86ef9e8451c9a0679579fa1694a0`

**Следующие шаги:**
- ручная проверка 1.0.0 на реальной карте памяти
- YouTube RU/EN 0.2.0 видео (private zWToZXlXyNo / L7Ld2pOn_ag) — ждут OK владельца

---

# SESSION_HANDOFF — MediaIngest

> Обновляется после каждого майлстоуна (дисциплина соседнего проекта).
> Стартовая сессия читает этот файл третьим — после `ARCHITECTURE.md` и
> `PROMPT.md`.

## 2026-12-23 — 1.0.0 b86, ПРИНЯТА владельцем и ОПУБЛИКОВАНА

- Публикация: GitHub Release `v1.0.0` (Latest), https://steadytakes.com/tools.html (RU/EN), Telegram `t.me/steadytakes/74`, VK `wall-244135362_30`.
- Код в `main`; рабочая копия `*-graphite` и ветка `feature/graphite-ui` удалены.

- Ветка `feature/graphite-ui`: новое окно в стиле SteadyTakes 3.0 (`app/steady_ui.py`, `theme.py`,
  `icons.py`; одинаковые файлы в SteadyColor и SteadyCard, источник темы — SteadyTakes 3.0.0 `15d77b1`).
- Вид и значок утверждены владельцем 2026-12-23; тема «Аврора» не нужна (решение владельца).
- Копирование, имена папок, сверка и детект не менялись. Язык, камеры, формат прокси и дата звука — в «Настройках».
- Сборка `tools/builds/v1.0.0+b86/`, DMG sha256 `372f04d1…a1694a0`; 224 теста, minos ≤ 12.0, подпись ad-hoc.
- Не проверено: настоящая карта памяти. Снимки окна: `tools/capture_gui.py` → `docs/mockups/`.

## 2026-12-14 — минимальная ОС опущена до macOS 12 (D54)

- Причина прежнего «macOS 26+»: колёса PySide6 6.12 собраны с `minos 26.0`;
  Python (`macosx-11.0`), наш бинарь (`11.0`) и Qt-фреймворки (`14.4`) — нет.
- Пин `PySide6==6.9.3`: максимум `minos` по всем 104 Mach-O = `12.0`;
  `LSMinimumSystemVersion` = `12.0`; README/бейдж/сайт-копия — «macOS 12+».
- Поведение не менялось: 223 теста, offscreen-скриншот и тестовая сборка
  идентичны; версия 0.2.2, сборка b85.
- Опубликовано 2026-12-14 (OK владельца «отзови 0.2.1 и опубликуй 0.2.2»):
  0.2.1 отозван (GitHub-релиз и тег удалены, TG-сообщение 54 удалено;
  VK-пост 13 удалить нельзя — community-токен без `wall.delete`);
  0.2.2 — GitHub Release `v0.2.2` (Latest, dmg sha256 `944d4609…1afaccc`),
  сайт RU/EN «macOS 12+», TG `t.me/steadytakes/55`, VK `wall-244135362_14`.

## 2026-12-14 — синхронизация детекта с SteadyColor (D53)

- `tools/sync_core.py` переведён на источник `../steady-color` (проект
  переименован), в список добавлен `canon.py`, provenance — `Vendored from
  steady-color commit …`; `--check` чистый (коммит `6ed09b6`, SteadyColor
  0.2.13).
- Что изменилось для SteadyCard: Canon (`uuid/CNOP` CNLG/CNLC) — Canon Log
  2/3 доказаны живьём, семейство READY и включено по умолчанию; `.crm` —
  Canon Log 2; DJI-дроны больше не дают ложный D-Cinelike; `detect()` не
  падает на исключении одного детектора.
- Токены папок Canon — `canonlog2`/`canonlog3` (generic-слаг, без
  выдуманных алиасов). Тестов: 223. Версия 0.2.1, сборка b84.
- Опубликовано 2026-12-14 (OK владельца «ок»): GitHub Release `v0.2.1`
  (Latest, `SteadyCard.app.dmg` sha256 `df7f87fa…f8bc38`), сайт RU/EN
  (tools + CTA на главной), TG `t.me/steadytakes/54`, VK
  `vk.com/wall-244135362_13` — текстовые посты, без нового видео.

## 2026-12-13 — релиз 0.2.0 (stable, сборка b83)

- Версия `0.2.0` в `version.py` (единый источник), `pyproject.toml` и
  бейдже README; `test_version` теперь сверяет оба файла и требует
  чистый `x.y.z` без `-dev`.
- Артефакты `tools/builds/v0.2.0+b83/`:
  `SteadyCard-0.2.0+b83.dmg` (42 МБ, sha256 `5c5919c7…46465f4f`),
  `SteadyCard-0.2.0+b83.zip` (37 МБ, sha256 `1d6651b2…b9829d5`),
  `SHA256SUMS.txt` (zip + dmg + бинарь + Info.plist).
- Проверки: 221 тест, ruff/format/mypy чисто; `codesign --verify --deep
  --strict` OK; `CFBundleShortVersionString` 0.2.0, `CFBundleVersion` 83;
  `hdiutil verify` VALID; `unzip -t` OK; запуск из смонтированного DMG
  (offscreen) OK; SHA256SUMS сошлись.
- spctl на машине сборки отвечает `accepted` только из-за выключенного
  Gatekeeper; подпись ad-hoc без нотаризации — на чистой машине первый
  запуск через правый клик → «Открыть» (как в 0.1.0).
- Тег `v0.2.0`. Публикация выполнена 2026-12-14 через центр `Publisher`
  (OK владельца «делай пуш»): GitHub Release `v0.2.0` (Latest; `SteadyCard.app.dmg`
  / `.zip` / `SHA256SUMS.txt`), сайт RU/EN (`tools.html` + блок на главной),
  Telegram (пост с RU-видео), VK (текст); YouTube RU/EN залиты приватно —
  публикация по отдельному OK. Старые сборки (`v0.1.0-dev*`, b73, b75–b82)
  удалены после NAS-бэкапа; остались `v0.1.0+b74` и `v0.2.0+b83`.

## 2026-12-13 — переименования UI и путь Resolve-прокси

- Чекбоксы: «Формат DaVinci Resolve Studio» → «Формат DaVinci Resolve»,
  «Авто-определение карты памяти» → «Авто-определение карты» (RU/EN).
- Режим `resolve`: превью `.lrv`/`.lrf` копируются как `.mp4` (H.264 в
  MP4-контейнере); Resolve ищет прокси в `<папка мастера>/Proxy/` и
  сопоставляет по базовому имени без расширения. Тестов: 218.
- Blackmagic: Proxy Generator пишет `.mov` (ProRes) и `.mp4` (H.264/H.265) —
  оба распознаются как прокси одноимённого `.braw`-мастера (`.m4v` URSA
  Cine тоже). Тестов: 221.

## 2026-12-13 — конвенции прокси по официальным источникам (D51)

- Детект прокси расширен: Sony (`SUB`/`Sub` + `S<NN>`, живой образец), Canon
  (`_Proxy`), Panasonic Lumix (`xxx_PRXY` / CINE-папка), Panasonic P2
  (`CONTENTS/PROXY`), Nikon (`MP4` рядом с `MOV`), GoPro (`LRV`, включая
  chaptered `GL…` ↔ `GX…`/`GH…`), Insta360 (`LRV_…` → `VID_…` и
  `PRO_LRV_…` → `PRO_VID_…`), DJI (`LRF`), Blackmagic (`.m4v` в `Proxy`).
- Мастер ищется по списку кандидатов стема (`proxy_master_stems`), сначала в
  той же папке, затем по всей карте; без мастера — честный `skip-proxy`.
  `.lrv` добавлен в видео-суффиксы.
- Второй эшелон открытых источников: `externalproxies.rc` Kdenlive (GoPro
  `GL`→`GX`/`GH`, Insta360 `PRO_LRV`, Akaso); Fujifilm — только форум
  («имена + `P`», папка не подтверждена) → автодетект не включён
  (NEEDS_SAMPLE), чтобы не потерять мастер.
- Nikon-предел: `.NEV` не разбирается, поэтому `MP4` без `MOV`-мастера
  остаётся мастером (без потери данных). P2: точное имя прокси не
  подтверждено — NEEDS_SAMPLE.
- Гейты: 215 тестов, ruff/format/mypy чисто.

## 2026-12-13 — сквозная нумерация камер (D50)

- Одна последовательность в назначении: новая камера → следующий свободный
  номер (`cam1`, `cam2`, …) независимо от модели; та же камера на другой
  карте сохраняет номер.
- Identity камеры в ledger: `vendor|model|serial`, без серийника —
  `vendor|model`; `plan_folders` получает `identity_numbers` и не
  переиспользует занятые/зарезервированные номера.
- Легаси-назначение без записанных identity/серийников сохраняет прежнюю
  нумерацию по первому появлению (существующие папки не перенумеровываются).
- Ограничение: две беcсерийные камеры одной модели неразличимы и делят
  папку — угадывание запрещено.
- Гейты: 198 тестов, ruff/format/mypy чисто.

## 2026-12-13 — возврат авто-определения карт (D49)

- Чекбокс «Авто-определение карты» в блоке «ИСТОЧНИК», по умолчанию
  **выключен** (`options/card_autodetect`; старый `watch_enabled` игнорируется).
- Включён: поле источника и «Выбрать…» заблокированы, `WatcherThread` опрашивает
  `/Volumes`; на каждую вставленную карту — компактное окно «Обнаружена карта
  памяти» с кнопкой-именем карты и «Отмена»; несколько карт — очередь окон.
- Выбор имени = источник + автоматический план.
- Кнопка «Извлечь карту» в правой панели (`diskutil eject`, только `/Volumes/…`),
  статус «Карта «…» извлечена»; физическое извлечение закрывает окно с тем же
  сообщением.
- Гейты: 192 теста, ruff/format/mypy чисто; offscreen-проверка окна и диалога.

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

