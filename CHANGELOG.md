# Changelog / История изменений

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/); версии соответствуют
GitHub-релизам (тэги). Каждый релиз дополняет этот файл / Format follows Keep a Changelog;
versions match GitHub releases (tags). Every release updates this file.

## [Unreleased / В разработке]

## [1.0.1] — 2026-12-28

### Изменено / Changed

- **RU:** правая панель: убран пункт «Создать папку» — остался только
  «Выбрать папку» (стандартный диалог macOS умеет создавать папку).
- **EN:** right panel: the “Create folder” item is gone — only “Choose
  folder” remains (the standard macOS dialog can create folders).
- **RU:** фильтр даты аудио рекордера перенесён из «Настроек» в левую
  панель, к выбору источника.
- **EN:** the recorder audio date filter moved from Settings to the left
  panel next to the source controls.
- **RU:** DMG-установщик оформлен как у SteadyTakes: тёмный фирменный фон,
  окно 900×680, иконки 160 pt, стрелка и двуязычная инструкция.
- **EN:** the DMG installer matches SteadyTakes: dark branded background,
  900×680 window, 160 pt icons, arrow and bilingual guide.

## [1.0.0] — 2026-12-23

### Изменено / Changed

- **RU:** новое окно в стиле SteadyTakes 3.0: слева карта, в центре план с
  крупными числами, справа папка и копирование; шаги «Карта → План → Копия»,
  одна главная кнопка на экране. Язык, камеры, формат прокси и фильтр даты
  звука собраны в «Настройках». Новый значок.
- **EN:** new window in the SteadyTakes 3.0 look: card on the left, plan with
  big numbers in the middle, folder and copying on the right; “Card → Plan →
  Copy” steps and one main button at a time. Language, cameras, proxy layout
  and the audio date filter moved to Settings. New icon.
- **RU:** определение камер, имена папок, копирование и сверка не менялись.
- **EN:** camera detection, folder names, copying and verification are unchanged.
- **RU:** в инструкции внутри DMG исправлена минимальная система: macOS 12+.
- **EN:** the guide inside the DMG now states the right minimum: macOS 12+.

## [0.2.2] — 2026-12-14

Минимальная ОС снижена до macOS 12 (было 26) — только за счёт пина GUI-зависимости.
Minimum OS lowered to macOS 12 (was 26) — by pinning the GUI dependency only.

### Изменено / Changed

- **RU:** `PySide6` закреплён на `6.9.3`: колёса 6.12 собраны с `minos 26.0`
  (весь бандл требовал macOS 26), у 6.9.3 максимальный `minos` по всем
  Mach-O — `12.0`. Проверено `vtool` по всем 104 бинарям собранного бандла,
  полным набором тестов и offscreen-прогоном GUI; `LSMinimumSystemVersion`
  выставлен в `12.0`.
- **EN:** `PySide6` pinned to `6.9.3`: the 6.12 wheels are built with
  `minos 26.0` (the whole bundle required macOS 26), while 6.9.3 tops out at
  `minos 12.0` across every Mach-O. Verified with `vtool` over all 104
  binaries of the built bundle, the full test suite and an offscreen GUI run;
  `LSMinimumSystemVersion` is now `12.0`.
- **RU:** поведение приложения не менялось — тот же код, те же виджеты и
  тема; в GUI-скриншоте расхождений нет.
- **EN:** no application behaviour changed — same code, widgets and theme; the
  GUI screenshot matches.

## [0.2.1] — 2026-12-14

Синхронизация детекта с `../steady-color` (0.2.13, коммит `6ed09b6`).
Detection sync with `../steady-color` (0.2.13, commit `6ed09b6`).

### Добавлено / Added

- **RU:** Canon — новый детектор `uuid/CNOP` MakerNotes (CNLG/CNLC):
  Canon Log 2/3 теперь определяются из файла (живые EOS R5 Mark II и C80 в
  SteadyColor), семейство «Canon» включено по умолчанию; `.crm` (Cinema RAW
  Light) — Canon Log 2 по документации вендора и живому назначению Resolve.
- **EN:** Canon — new `uuid/CNOP` MakerNotes detector (CNLG/CNLC): Canon Log
  2/3 are now read from the file (live EOS R5 Mark II and C80 samples in
  SteadyColor), the Canon family is enabled by default; `.crm` (Cinema RAW
  Light) resolves to Canon Log 2 per vendor docs and live Resolve import.

### Исправлено / Fixed

- **RU:** DJI-дроны (`stream(2).unit(2).mode(3|4)`) больше не дают ложный
  D-Cinelike (Mavic 3 Pro / O4P); один битый файл или исключение детектора
  больше не прерывает скан.
- **EN:** DJI drones (`stream(2).unit(2).mode(3|4)`) no longer report a false
  D-Cinelike (Mavic 3 Pro / O4P); one broken file or detector exception no
  longer aborts the scan.

### Изменено / Changed

- **RU:** токены папок для Canon — generic-слаг доказанной метки
  (`canonlog2`, `canonlog3`), без выдуманных коротких алиасов; Log off
  `[0, 0]` и XF MXF честно остаются `unknown`.
- **EN:** Canon folder tokens are the generic slug of the proven label
  (`canonlog2`, `canonlog3`) — no invented aliases; Log off `[0, 0]` and XF
  MXF honestly stay `unknown`.

## [0.2.0] — 2026-12-13

Первый stable-релиз после 0.1.0: прокси камер всех поддержанных форматов
(Sony, Canon, Panasonic, Nikon, GoPro, Insta360, DJI, Blackmagic),
авто-определение карт по решению владельца, сквозная нумерация камер.
Артефакты: `SteadyCard-0.2.0+b83.dmg` / `.zip` + `SHA256SUMS.txt`.
First stable release after 0.1.0: camera proxies for every supported
format, owner-decided card auto-detection, destination-wide camera
numbering. Artifacts: `SteadyCard-0.2.0+b83.dmg` / `.zip` + `SHA256SUMS.txt`.

### Добавлено / Added

- **RU:** чекбоксы переименованы по решению владельца: «Формат DaVinci
  Resolve Studio» → «Формат DaVinci Resolve», «Авто-определение карты
  памяти» → «Авто-определение карты» (EN: «DaVinci Resolve layout»,
  «Auto-detect card»).
- **EN:** checkbox labels shortened per the owner: "DaVinci Resolve
  Studio layout" → "DaVinci Resolve layout", "Auto-detect memory cards" →
  "Auto-detect card".
- **RU:** Blackmagic: прокси Blackmagic Proxy Generator в формате `.mov`
  (ProRes Proxy/LT) и `.mp4` (H.264/H.265) теперь распознаются и
  привязываются к одноимённому `.braw`-мастеру (правило той же папки;
  `.m4v` URSA Cine остаётся). Заодно уточнено, что переименование
  `.lrv`/`.lrf` → `.mp4` — только расширение: байты копируются 1:1,
  контейнер приложение не меняет (remux/transcode не делает).
- **EN:** Blackmagic: Blackmagic Proxy Generator proxies in `.mov`
  (ProRes Proxy/LT) and `.mp4` (H.264/H.265) are now detected and paired
  with the same-stem `.braw` master (same-folder rule; URSA Cine `.m4v`
  stays). Also clarified that the `.lrv`/`.lrf` → `.mp4` rename touches
  only the extension: bytes are copied 1:1, the app never remuxes or
  transcodes the container.
- **RU:** в режиме «Формат DaVinci Resolve» превью-прокси `.lrv`/`.lrf`
  (GoPro, Insta360, DJI, Akaso) копируются с расширением `.mp4`: Resolve
  ищет прокси в подпапке `Proxy` рядом с мастером и сопоставляет по
  базовому имени, а H.264 в MP4-контейнере открывается под именем `.mp4`.
- **EN:** in the DaVinci Resolve layout, `.lrv`/`.lrf` preview proxies
  (GoPro, Insta360, DJI, Akaso) are copied as `.mp4`: Resolve looks for
  proxies in the `Proxy` subfolder next to the master and matches by base
  name, while the H.264-in-MP4 preview opens under a plain `.mp4` name.

- **RU (D51):** поддержка прокси-файлов камер по официальным источникам:
  Sony (`SUB`/`Sub` + `S03`/`S02`), Canon (`_Proxy`), Panasonic Lumix
  (`xxx_PRXY`), P2 (`CONTENTS/PROXY`), Nikon (`MP4` с именем `MOV`-мастера),
  GoPro/Insta360 (`.LRV`, включая маппинг `LRV_…` → `VID_…` и
  `PRO_LRV_…` → `PRO_VID_…`, chaptered `GL…` ↔ `GX…`/`GH…`), DJI (`.LRF`),
  Blackmagic (`.m4v` в `Proxy`). Мастер ищется в той же папке, затем по всей
  карте; прокси без мастера честно пропускается с причиной.
- **EN (D51):** camera proxy support from official sources: Sony
  (`SUB`/`Sub` + `S03`/`S02`), Canon (`_Proxy`), Panasonic Lumix (`xxx_PRXY`),
  P2 (`CONTENTS/PROXY`), Nikon (`MP4` sharing the `MOV` master stem),
  GoPro/Insta360 (`.LRV`, with the `LRV_…` → `VID_…` and `PRO_LRV_…` →
  `PRO_VID_…` mappings, chaptered `GL…` ↔ `GX…`/`GH…`), DJI (`.LRF`),
  Blackmagic (`.m4v` inside `Proxy`). The master is looked up in the same
  folder first, then card-wide; an orphan proxy is skipped with a reason.
- **RU (D50):** сквозная нумерация камер в назначении: каждая новая камера
  получает следующий номер (cam1, cam2, …) независимо от модели, а та же
  камера на следующей карте сохраняет свой номер (identity в ledger —
  серийник, иначе вендор+модель); существующие папки и легаси-назначения
  не перенумеровываются.
- **EN (D50):** destination-wide camera numbering: every new camera takes the
  next number (cam1, cam2, …) regardless of model, while the same camera on a
  later card keeps its number (ledger identity — serial, else vendor+model);
  existing folders and legacy destinations are never renumbered.
- **RU (D49):** возвращено авто-определение карт памяти, но по решению владельца —
  чекбокс «Авто-определение карты» в блоке «Источник», по умолчанию выкл;
  при включении выбор источника недоступен, каждая вставленная карта даёт своё
  окно «только имя / Отмена» (несколько карт — очередь окон), а в правой панели
  появилась кнопка «Извлечь карту» с подтверждением «Карта «…» извлечена».
- **EN (D49):** card auto-detection is back as an owner-decided opt-in checkbox
  (off by default); while on, the source picker is disabled and each inserted
  card raises its own name/«Cancel» dialog (queued per card); the right panel
  gained an «Eject card» button with an honest «Card … was ejected» message.
- **RU (D48):** Apple Log / Apple Log 2 определяются по `colr`-тегам
  (9-2-9 / 2-2-9) при наличии ключей Apple — `Apple Log 2` у Blackmagic Cam на
  iPhone 17 Pro; Sony `ex-cine4` показывается как `Cine4`; рекордеры —
  identity только из `bext`/iXML.
- **RU (D47):** расширение модельного ряда по живым NFS-архивам: Sony без
  sidecar (NRT XML в клипе), Apple iPhone (QuickTime `make/model`), DJI-дрон
  (`djmd` + `©too`), Insta360 X4/GO 3S (ExtraInfo v3), Panasonic `HD` →
  Rec.709; `.insv` 360-пара → 8K. Отчёт: `reports/NAS-CAMERA-EXPANSION-2026-12-12.md`.
- **EN (D48):** Apple Log / Apple Log 2 are read from `colr` tags
  (9-2-9 / 2-2-9) when Apple identity keys are present — `Apple Log 2` on the
  iPhone 17 Pro Blackmagic Cam clips; Sony `ex-cine4` renders as `Cine4`;
  recorder identity comes only from `bext`/iXML.
- **EN (D47):** camera-line expansion from live NFS archives: Sony without a
  sidecar (in-file NRT XML), Apple iPhone (QuickTime `make/model`), DJI drones
  (`djmd` + `©too`), Insta360 X4/GO 3S (ExtraInfo v3), Panasonic `HD` →
  Rec.709; `.insv` lens pair → 8K.

### Планируется / Planned

- **M3 (вотчер карт):** обнаружение вставленных карт памяти (SD/CFexpress/…), исключение SSD, очередь диалогов по картам.

## [0.1.0] — 2026-12-11

Первый стабильный релиз: разбор карт памяти по папкам из метаданных
(D21–D46 ниже), GUI в теме SteadyTakes, копирование с ledger/отчётом;
последняя dev-сборка перед релизом — b72, релизная — b74 (ad-hoc подпись;
нотаризация требует Developer ID владельца).

### В работе / In progress

- **RU:** имя приложения — **SteadyCard** (D22: все пользовательские поверхности;
  внутренний пакет `mediaingest` и ledger-имена не тронуты); иконка приложения
  (карта → стрелка → папка, SVG-мастер, `.icns`); донат-диалог при закрытии (D21).
- **EN:** app display name is now **SteadyCard** (D22: all user-visible surfaces;
  internal package `mediaingest` and ledger filenames unchanged); app icon
  (card → arrow → folder, SVG master, `.icns`); donation prompt on close (D21).
- **RU:** мастер «Копировать» убран (D23, комитет): перед каждым копированием —
  разовое подтверждение с картой, корнем, числом файлов и объёмом; диалог карты —
  кнопка «Сканировать», сводка без устаревших чисел, таблица подписана своей картой.
- **EN:** copy master switch removed (D23, committee): every copy run now starts
  with a one-time confirmation (card, root, file count, volume); card dialog —
  “Scan” button, no stale summary numbers, plan table captioned with its card.
- **RU:** видимый прогресс копирования — полоса и «байты/всего» по ходу, отмена
  срабатывает внутри длинного файла (D24); подтверждение уточнено («подпапки по
  устройствам внутри»); левая панель разгружена — описания убраны в подсказки,
  «Вотчер карт» → «Предлагать при вставке карты»; починен краш при остановке
  вотчера во время закрытия.
- **EN:** visible copy progress — progress bar and “bytes/total” live, cancel
  works mid-file (D24); confirmation clarified (“device subfolders inside”);
  left panel decluttered — explanations moved to tooltips, “Card watcher” →
  “Offer on card insert”; fixed a crash when stopping the watcher on close.
- **RU:** подтверждение копирования — просто короткий вопрос «Скопировать
  материалы с карты?»; всплывающий диалог при вставке карты отключён (пункт
  «Предлагать при вставке карты» убран); раскладка: выбор карты — сверху
  слева, корень и «Отчёт» — сверху справа, «Сканировать»/«Копировать» над
  таблицей, полоса прогресса видна всегда (неактивна без процесса); кнопка
  «О приложении» и такое же окно, как в SteadyTakes (D25).
- **EN:** copy confirmation is just a short “Copy media from card?” question;
  the card-insert popup dialog is disabled (the offer toggle removed);
  layout: card choice top-left, root + Report top-right, Scan/Copy above
  the table, progress bar always visible (inactive when idle); “About”
  button and the same About window as in SteadyTakes (D25).
- **RU:** исправление раскладки (D26): возвращена правая панель — теперь три
  панели: слева выбор карты, в середине «Сканировать»/«Копировать» с полосой
  прогресса над таблицей, справа вверху назначение (корень), затем «Отчёт».
- **EN:** layout correction (D26): the right panel is restored — three
  panels now: card choice left, Scan/Copy with progress bar above the
  table in the middle, destination (root) then Report in the right panel.
- **RU:** подписи панелей как просил владелец (D27): слева вверху «Источник»
  (поле пути на всю ширину), справа вверху «Назначение».
- **EN:** panel headings as the owner worded them (D27): top-left “Source”
  (full-width path field), top-right “Destination”.
- **RU:** прежний термин папки назначения исключён из приложения полностью
  (GUI и CLI) — везде только «Источник»/«Назначение» (D28).
- **EN:** the old destination-folder term is excluded from the app entirely
  (GUI and CLI) — only “Source”/“Destination” remain (D28).
- **RU:** элементы GUI в стилистике SteadyTakes (D29): шрифты/размеры
  заголовков, круглые поля ввода и комбобокс, планка прогресса, крупные
  строки чекбоксов, кнопки действий 38px, плоская кнопка «О приложении».
- **EN:** GUI elements restyled after SteadyTakes (D29): heading typography
  sizes, pill inputs and combo box, progress bar, taller checkbox rows,
  38px action buttons, flat “About” nav button.
- **RU:** боковые панели как сайдбары SteadyTakes (D30): плоские тёмные
  246px впритык к краям, заголовки «ИСТОЧНИК»/«НАЗНАЧЕНИЕ» капсом, подвал
  слева с брендом и «О приложении» с версией; карточки «Опции» больше нет.
- **EN:** side panels as SteadyTakes sidebars (D30): flat dark 246px panels
  flush to the window edges, “SOURCE”/“DESTINATION” caps block headers,
  left footer with brand and About + version; no more “Options” card.
- **RU:** воздух и никаких лишних обводок (D31): чекбоксы лежат на панели
  без залитых полос, между блоками добавлены отступы, чекбоксы камер
  переехали в «Настройки» (плоская кнопка-тоггл в сайдбаре, страница в
  центре), боковые кнопки — плоские строки как в SteadyTakes.
- **EN:** breathing room, no stray boxes (D31): checkboxes sit on the panel
  with no filled strips, spacing added between blocks, camera-family
  checkboxes moved to a “Settings” page (flat sidebar toggle + centre
  page), sidebar buttons are flat nav rows like SteadyTakes.
- **RU:** язык интерфейса — внизу правой панели; сверка копий там же,
  секцией «Сверка копий» с взаимоисключающими пунктами sha256 / только
  размер; над «Источник»/«Назначение» больше воздуха сверху (D32).
- **EN:** interface language moved to the bottom of the right panel; copy
  verification there too, as a “Copy verification” section with mutually
  exclusive sha256 / size-only options; more air above Source/Destination
  headings (D32).
- **RU:** прогресс починен (D33): полоса закрашивается по доле
  скопированного из всего (раньше суммы >2 GiB переполнялись и полоса
  бегала), таблица плана не пропадает при копировании и строка каждого
  файла заливается по мере копирования, счётчики байтов из статуса убраны;
  окно «поддержать разработку» теперь гарантированно появляется при
  закрытии, в том числе по Cmd+Q.
- **EN:** progress fixed (D33): the bar now fills by the copied/total byte
  ratio (totals over 2 GiB used to overflow and the bar ran in busy mode),
  the plan table no longer vanishes during copying and each file's row
  fills as it copies, byte counters removed from the status line; the
  support dialog is now guaranteed to appear on close, including Cmd+Q.
- **RU:** номер сборки теперь растёт при каждой сборке (D34): счётчик из
  `tools/build_number.txt`, номер в бандле (`CFBundleVersion`), подвале
  окна, окне «О приложении» и имени DMG (`0.1.0-dev+b59`); папки сборок
  уникальны и не перезаписываются.
- **EN:** the build number now increments on every build (D34): counter in
  `tools/build_number.txt`, stamped into the bundle (`CFBundleVersion`),
  the sidebar footer, the About window and the DMG file name
  (`0.1.0-dev+b59`); build folders are unique and never overwritten.
- **RU:** глубокий гейт перед релизом нашёл и починили (D35): файл,
  появившийся в назначении после плана, больше не перезаписывается и не
  удаляется при отмене; ложные «уже скопировано» отсекаются по пути и
  времени источника и фактическому размеру копии (битая копия после
  обрыва питания будет перекопирована, а не пропущена); данные и журнал
  теперь сбрасываются на диск (fsync) до коммита; убраны остатки
  старого термина назначения из отчёта и CLI; обновлена документация.
- **EN:** deep pre-release gate findings fixed (D35): a file that appears
  in the destination after planning is never overwritten or deleted on
  cancel; false “already copied” matches are rejected by source path,
  source mtime and the copy's actual on-disk size (a copy truncated by a
  power loss is re-copied, not skipped forever); data and ledger are
  fsynced before commit; leftover old destination wording removed from
  the report and CLI; documentation updated.
- **RU:** последовательность скана/копирования и заливка строк (D36, по
  замечаниям владельца): выбор назначения (и выбор карты) сразу
  перестраивает план по журналу назначения — файлы, уже лежащие там,
  видны как «Уже скопировано» до нажатия «Копировать»; само «Сканировать»
  теперь тоже сверяется с назначением; если копировать нечего,
  подтверждение не появляется — статус честно говорит «копировать
  нечего»; действия в таблице на русском/английском; заливка текущего
  файла идёт непрерывно по всей строке и обновляется без ресайза окна.
- **EN:** scan/copy sequence and row fill (D36, owner feedback): choosing
  a destination (or a card) now re-plans against the destination ledger
  immediately — files already there show as “Already copied” before
  pressing Copy; Scan itself is destination-aware too; when there is
  nothing to copy, no confirmation dialog appears — the status plainly
  says so; table actions are localized; the current file's row fills
  continuously across the whole row and updates without resizing.
- **RU:** служебные файлы в папке назначения скрыты (D37, по вопросу
  владельца): журнал и отчёт теперь dotfiles (`.mediaingest_…`) и не
  видны в Finder; старые видимые имена читаются для совместимости и при
  следующем копировании переименовываются сами, уже скопированные файлы
  не трогаются.
- **EN:** service files in the destination are hidden (D37, owner): the
  ledger and report are now dotfiles (`.mediaingest_…`), invisible in
  Finder; legacy visible names are still read for compatibility and are
  renamed automatically on the next copy run — copied media untouched.
- **RU:** новая последовательность действий (D38, владелец): при открытии
  активны только источник и настройки; карта/опции сами перестраивают план
  (кнопка «Сканировать» убрана), после источника подсвечивается назначение,
  после назначения — «Сверка копий»; сверка с назначением идёт по фактическим
  файлам и размерам, а не только по журналу (уже лежащие файлы больше не
  копируются повторно как `_dup1`); колонка переименована в «Статус»
  («Готово к копированию» / «Уже скопировано»); «Копировать» стартует сразу,
  без окна подтверждения, во время копирования превращается в «Пауза» /
  «Продолжить», рядом «Отмена».
- **EN:** new action sequence (D38, owner): on open only source and settings
  are active; card/options re-plan automatically (Scan button removed), the
  destination highlights after a source is picked and “Verify copies”
  unlocks after a destination; destination matching uses the actual files
  and sizes, not just the ledger (files already there are no longer
  re-copied as `_dup1`); the column is now “Status” (“Ready to copy” /
  “Already copied”); Copy starts immediately with no confirmation dialog,
  turns into Pause/Resume while running, with Cancel beside it.
- **RU:** правки по гейту qwen4-max (D39): при отмене копирования уже
  скопированные файлы сразу видны как «Уже скопировано» (раньше таблица
  отставала до следующего перестроения плана); проверка sha256 теперь
  реагирует на «Отмена»/«Пауза»; английские переводы причин unknown;
  тест суточной даты больше не ломается на следующий день.
- **EN:** fixes from the qwen4-max gate (D39): cancelling a copy now marks
  the files copied before the stop as “Already copied” immediately (the
  table used to lag until the next re-plan); sha256 verification now
  honours Cancel/Pause; English translations for unknown reasons; the
  daily-date test no longer breaks tomorrow.
- **RU:** подсветка этапов и статус по ходу копирования (D40, владелец):
  при открытии подсвечены поле источника и его «Выбрать…», кнопки
  «Создать…»/«Выбрать…» назначения подсвечены заметнее; завершённый файл
  сразу меняет статус на «Уже скопировано» прямо во время копирования.
- **EN:** stage highlighting and mid-copy status (D40, owner): on open the
  source field and its Browse button glow, the destination Create/Browse
  buttons glow more visibly; a finished file flips to “Already copied”
  immediately, mid-run.
- **RU:** две камеры одной модели теперь разделяются по папкам (D41,
  владелец): серийник тела читается из самих файлов (Sony — KLV-метаданные
  MP4, Panasonic — UMID-отпечаток, GoPro — DVID, DJI — как раньше), а
  нумерация папок сквозная между запусками в одно назначение: первое тело —
  `cam1 …`, второе тело той же модели — `cam2 …`, при повторных запусках
  каждое тело остаётся в своей папке.
- **EN:** two bodies of one model now separate into different folders
  (D41, owner): the body serial is read from the files themselves (Sony —
  MP4 KLV metadata, Panasonic — UMID fingerprint, GoPro — DVID, DJI as
  before), and folder numbering persists across runs into one destination:
  first body `cam1 …`, second body of the model `cam2 …`, each body keeping
  its folder on later runs.
- **RU:** полоса прогресса теперь работает и при считывании (D42, владелец):
  после выбора источника она показывает, сколько файлов карты уже считано
  для плана, а после выбора назначения — сколько файлов перепроверено по
  уже имеющимся данным; раньше в эти моменты было непонятно, чем занято
  приложение. Во время самого копирования полоса по-прежнему идёт по байтам.
- **EN:** the progress bar now also works while reading (D42, owner): after
  picking a source it shows how many card files have been read for the
  plan, and after picking a destination how many files have been checked
  against what is already there; before, it was unclear what the app was
  doing during those steps. While copying, the bar still follows bytes.
- **RU:** нехватка места теперь предупреждается явно (D43, владелец):
  если план не влезает в назначение, статус сразу показывает «Не хватает
  места: нужно X ГБ, свободно Y ГБ» (на языке интерфейса), а кнопка
  «Копировать» остаётся выключенной — раньше после чтения полоса доходила
  до конца и отказ выглядел как пустое копирование.
- **EN:** lack of space is now warned explicitly (D43, owner): when the
  plan does not fit the destination, the status immediately shows
  “Not enough space: need X GB, free Y GB” (in the UI language) and the
  Copy button stays disabled — before, after reading the bar reached the
  end and the refusal looked like an empty copy.
- **RU:** два рекордера одной модели теперь разделяются по имени сцены
  (D44, владелец): Zoom не пишет серийник корпуса в WAV, а сцена пишется в
  каждый файл целиком — включая префикс имени (`ZOOM_F3_MIC` / `ZOOM_F3_SUM`);
  эти имена владелец сам прописал в настройках своих рекордеров, поэтому
  две сегодняшние карты расходятся по `rec1` / `rec2`; видео-алгоритм не
  тронут. Разделяет только точная сцена в метаданных — имя файла не
  читается.
- **EN:** two same-model recorders now separate by exact scene name
  (D44, owner): Zoom writes no body serial into WAV, but the full scene
  string is stored in every file — including the file-name prefix
  (`ZOOM_F3_MIC` / `ZOOM_F3_SUM`); those names are the owner's own
  recorder settings, so his two cards split into `rec1` / `rec2`; the
  video path is untouched. Only the exact metadata scene separates —
  file names are never read.
- **RU:** отдельное правило только для рекордеров (D45, владелец): если
  сцена на обоих рекордерах одинаковая дефолтная и тело из метаданных не
  доказуемо, папки раздаёт накапливающийся счётчик по источнику — каждый
  новый источник в назначении получает следующий `recN`, а уже
  скопированный и узнанный источник остаётся в своей папке; видео не
  тронуто.
- **EN:** a recorder-only rule (D45, owner): when both recorders carry the
  identical default scene and the body cannot be proven from metadata, an
  accumulating per-source counter assigns the folders — each new source
  in the destination takes the next `recN`, while an already-copied,
  recognised source stays in its folder; video is untouched.
- **RU:** в таблице плана появился столбец «Дата» (D46, владелец) между
  устройством и папкой: доказанная дата из контейнера (BWF bext у аудио,
  теперь также `mvhd` creation_time у видео), а если её нет — дата
  файла на карте; только для отображения, на фильтрацию и папки не
  влияет.
- **EN:** the plan table gained a «Date» column (D46, owner) between
  Device and Folder: the proven container date (BWF bext for audio, now
  also ISO `mvhd` creation_time for video), falling back to the file's
  date on the card; display-only, filtering and folders unaffected.

### M2 — GUI v0.1 (2026-12-10)

#### RU

- **Окно одной страницей в теме Paseo:** карточка корня сессии («Создать…» с
  дефолтом имени `YYYY.MM.DD` — решение владельца — / «Выбрать…», после
  выбора корень заблокирован до перезапуска), мастер «Копировать» ВЫКЛ по
  умолчанию, семейства детекта чекбоксами, фильтр даты аудио, язык
  system/ru/en, таблица плана (файл · устройство · папка · действие/причина),
  статус-бар, кнопки «Сканировать»/«Копировать»/«Отчёт».
- **Фоновый QThread-воркер:** проба/план и копирование вне GUI-потока,
  прогресс по файлам, отмена между файлами (ledger остаётся честным).
- **GUI↔CLI на одном ядре** `copyplan` — без дублирования логики.
- **Полный EN-оверлей** с тестом полноты (все канонические строки GUI).
- **Offscreen self-test:** 10 GUI-тестов, скриншот в тёмной теме
  `reports/gui/m2_window.png`.
- **Формат папок D9** (решение владельца после приёмки M1): `cam1 a7s3 slog3 4K`,
  `rec1 f3 32bit`; пост-обработка аудио вне MediaIngest (D10).
- **D20 (поддержка будущих камер):** реестр производителей поверх канона
  детекта; GoPro по официальной GPMF-спеке (vendor+модель, gamma честно
  unknown), Nikon/Insta360/Canon/Fujifilm — «нужен образец» (чекбоксы
  видны, отключены); `.insv`/`.insp` распознаются структурно; левая панель
  GUI = производители, карточка опций с прокруткой.

#### EN

- **One-page window in the Paseo theme:** session root card ("Create…" with
  the `YYYY.MM.DD` default name — owner decision — / "Choose…"; the root
  locks until restart), copy master switch off by default, detect-family
  checkboxes, audio date filter, system/ru/en language, plan table
  (file · device · folder · action/reason), status bar, Scan/Copy/Report
  buttons.
- **Background QThread worker:** probe/plan and copying off the GUI thread,
  per-file progress, cancellation between files (ledger stays honest).
- **GUI↔CLI on one core** (`copyplan`) — no duplicated logic.
- **Full EN overlay** with a completeness test (every canonical GUI string).
- **Offscreen self-test:** 10 GUI tests, dark-theme screenshot
  `reports/gui/m2_window.png`.
- **Folder format D9** (owner decision after M1 acceptance): `cam1 a7s3 slog3 4K`,
  `rec1 f3 32bit`; audio post-processing out of scope (D10).

## [0.1.0-dev] — 2026-12-10

### M1 — ядро без вотчера карт

#### RU

- **Формат папок D9 (решение владельца):** под его ручной стиль из живого
  архива — `cam1 a7s3 slog3 4K`, `rec1 f3 32bit`; сегменты через пробел,
  номер без паддинга, gamma-коротко слагами (S-Log3 → slog3), модель слагом,
  каналы/битность не в имени (они в плане/ledger/отчёте); пост-обработка
  аудио (Mic/Sum/RX/Processed) вне зоны MediaIngest (D10).

#### EN

- **Folder format D9 (owner decision):** matches the owner's hand-written
  style from the live archive — `cam1 a7s3 slog3 4K`, `rec1 f3 32bit`;
  space-separated segments, unpadded numbers, lowercase gamma slugs
  (S-Log3 → slog3), model slugs, no channels/bit-depth in the name (they
  live in plan/ledger/report); audio post-processing (Mic/Sum/RX/Processed)
  is out of MediaIngest scope (D10).

#### RU (ядро)

- **Vendor-детект метаданных:** 11 модулей `detect/*` синхронизированы из
  `resolve-color-setup` (provenance-заголовки, `tools/sync_core.py --check` чист).
- **Проба файлов по-настоящему** (`headers.probe_file`): gamma/primaries —
  через реестр детектора (гейтинг семейств); модель/серийник — proven-ключи
  контейнера (DJI, BRAW slate, Panasonic P2 XML); разрешение — заголовки
  видеотрека (`stsd`/`tkhd`); аудиоканалы/битность/sample rate — заголовок
  аудиотрека; для WAV/BWF — `fmt `-chunk и `bext OriginationDate`.
  Неизвестное — честный `unknown` с причиной в плане/отчёте.
- **План и копирование** (`copyplan.py` + CLI): сухой план `scan`,
  `copy --root` с явным подтверждением; ledger `_mediaingest_ledger.json`
  с атомарной записью и идемпотентностью (повтор — `already-copied`);
  коллизии `_dup<N>` без перезаписи; проверка свободного места; отчёт
  `_mediaingest_report.txt`.
- **Верификация копий:** сверка размера каждой копии с исходником;
  несовпадение — копия удаляется и перескапируется при следующем запуске
  (sha256 — в M4).
- **Служебные XML** едут следом за своим видео (тот же стем; Sony `M01`
  и DJI-нумерные хвосты — проверено на живом архиве).
- **Фильтр даты аудио** (`--date YYYY-MM-DD`): видео копируется целиком,
  аудио — только за указанную дату записи из BWF `bext` ( proven-источник,
  без угадывания).
- Тесты: 53 (синтетические контейнеры — DJI-клипы, WAV/BWF, видеотреки);
  гейты `ruff`/`ruff format`/`mypy`/`pytest` зелёные.

#### EN

- **Vendored metadata detect:** 11 `detect/*` modules synced from
  `resolve-color-setup` (provenance headers, `--check` clean).
- **Real file probing** (`headers.probe_file`): gamma/primaries via the
  detector registry with family gating; model/serial from proven container
  keys (DJI, BRAW slate, Panasonic P2 XML); resolution from video-track
  headers (`stsd`/`tkhd`); audio channels/depth/rate from the audio-track
  header; WAV/BWF via the `fmt ` chunk and `bext OriginationDate`.
  Unknown stays `unknown` with the reason in plan/report.
- **Plan & copy** (`copyplan.py` + CLI): dry-run `scan`, `copy --root` with
  explicit confirmation; atomic `_mediaingest_ledger.json` ledger with
  idempotent reruns (`already-copied`); `_dup<N>` collisions never
  overwrite; free-space check; `_mediaingest_report.txt` report.
- **Copy verification:** every copied file is size-checked against its
  source; a mismatch deletes the copy (recopied on the next run); sha256
  stays in M4.
- **Service XML** travels with its video (same stem; Sony `M01` and DJI
  numeric tails verified against the owner's live archive).
- **Audio date filter** (`--date YYYY-MM-DD`): video is copied in full,
  audio only for the proven BWF record date.
- Tests: 53 (synthetic containers — DJI clips, WAV/BWF, video tracks);
  ruff/ruff-format/mypy/pytest gates green.

### M0 — каркас проекта

#### RU

- **Каркас проекта:** структура по эталону `resolve-color-setup` (src-layout, `PROMPT.md`/`AGENTS.md`/`docs/`, гейты ruff/mypy/pytest), фирменная тёмная тема Paseo (vendor-копия), i18n-скелет с режимом «Как в системе» по умолчанию.
- **Контракт имён папок** (`src/mediaingest/naming.py`): `cam_<N>_<модель> - <gamma> - <разрешение> - <каналы>` для видео, `rec_<N>_<модель> - <битность> - <каналы>` для аудиорекордеров; классы разрешения 8K/4K/FullHD/HD/SD по длинной стороне кадра; неизвестное — честный `unknown`.

#### EN

- **Project scaffold:** layout mirrors `resolve-color-setup` (src-layout, `PROMPT.md`/`AGENTS.md`/`docs/`, ruff/mypy/pytest gates), vendored Paseo dark theme, i18n skeleton with "System default" language by default.
- **Folder naming contract** (`src/mediaingest/naming.py`): `cam_<N>_<model> - <gamma> - <resolution> - <channels>` for video, `rec_<N>_<model> - <bit depth> - <channels>` for audio recorders; resolution classes 8K/4K/FullHD/HD/SD by the long edge; unknown values stay honestly `unknown`.
