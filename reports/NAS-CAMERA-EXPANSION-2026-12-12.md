# Расширение модельного ряда по NFS-архивам (D47, D48)

Дата: 2026-12-12. Статус: реализовано, гейты зелёные, ожидает приёмки владельца.
Доступ к архивам — только чтение (`/Volumes/Sources`, `/Volumes/Sources-1`).

## Коротко

1. Проверены два read-only архива: 52 475 медиафайлов; выборочно сняты метаданные
   ExifTool/ffprobe по 2 559 файлам и живые пробы `probe_file`.
2. Включены доказанные пути идентичности: Sony без sidecar (NRT XML в клипе),
   Apple iPhone (QuickTime `make/model`), DJI-дрон через `djmd` + `©too`,
   Insta360 (ExtraInfo v3, indexed и sequential), Panasonic `HD` → Rec.709.
3. Apple Log / Apple Log 2 читаются по `colr`-тегам (9-2-9 / 2-2-9) при наличии
   ключей Apple; Sony `ex-cine4` показывается как `Cine4` (решение владельца).
4. `insta360` переведён в READY (structure-only, gamma остаётся unknown);
   `.insv` с двумя квадратными треками считается 360-парой → 8K.
5. Тесты: 185 (было 169), `ruff check`, `ruff format --check`, `mypy src` — чисто.
6. Осталось: Canon/Nikon/Fujifilm/GoPro и кинокамеры — нет живых образцов;
   DJI Mic 1/2/3 и Tascam DR-40 — нет bext/iXML (identity остаётся unknown).

## Что именно проверено живьём

Все значения ниже прочитаны из реальных файлов архивов, ничего не выведено из имён.

| Камера | Файл | Было | Стало |
|---|---|---|---|
| Sony a6500 | `!2019/2019.09.09 Como/a6500/C0001.MP4` | model `Unknown`, gamma unknown | `Sony ILCE-6500`, gamma unknown |
| Sony a7 III | `!2019/2019.09.09 Como/a7 III/C0001.MP4` | model `Unknown`, gamma `ex-cine4` | `Sony ILCE-7M3`, `Cine4` |
| Sony a7S III | `!2023/2023.01.21/cam1 a7sm3 cine4 4K/A6912.MP4` | model `Unknown` | `Sony ILCE-7SM3`, `Cine4` |
| Sony FX3 | `!2025/2025.07.19 LoveStory/cam1 fx3 slog3 4K 4ch/F4255.MP4` | без изменений | `Sony ILME-FX3`, serial `4475319`, S-Log3.Cine |
| Apple iPhone (нативно) | `!2026/2026.06.17 Alania/iPhone/Camera/IMG_9958.MOV` | vendor/model `None/Unknown` | `Apple iPhone 17 Pro`, `Rec.2100 HLG`, 4K |
| Apple iPhone (Blackmagic Cam) | `…/iPhone/BlackMagicCam/I001_06171541_C020.mov` | `None/Unknown` | `Apple iPhone 17 Pro` (линза `100mm` снята) |
| DJI Mavic 3 | `!Aero for All/Роза Хутор/Зима Mavic 3/DJI_0901.MOV` | `None/Unknown` | `DJI DJIMavic3`, `Rec.709`, 5120×2700 |
| Insta360 X4 | `!2024/2024.10 Poberejie/insta360 x4/VID_20241004_093028_00_001.insv` | `None/Unknown`, 3840×3840, 4K | `Insta360 X4`, serial `IBMEA24035SMUE`, 7680×3840, 8K |
| Insta360 GO 3S | `!2025/2025.09.27/cam3 insta360 Go 3s/VID_20250927_173113_00_015.mp4` | `None/Unknown` | `Insta360 GO 3S`, serial `IATEE2410DEPSK`, 4K |
| Panasonic GH7 (rec709) | `!2026/2026.09.12/cam3 panas G7 4K rec709/P1000173.MP4` | `DC-GH7`, gamma `hd` | `DC-GH7`, `Rec.709` |
| Panasonic GH7 (V-Log) | `!2026/2026.11.21/cam4 GH7 4K/P1020254.MP4` | без изменений | `DC-GH7`, `V-Log` |

Контрольные отрицательные результаты (identity остаётся `unknown`, это правильно):

- `!2021…/DJI_0482.MP4`, `Mavic Air 2/DJI_0057.MP4`, `Mini 3 Pro`, `Mavic 2 Pro` —
  ремуксы Lavf без DJI-метаданных; в файле нет ни mdta-ключей, ни `djmd`-трека.
- `insta360 x4 2.35/VID_20241102_113110_00_001.mp4` — экспорт без ExtraInfo-хвоста.
- DJI Mic 1/2/3 WAV и Tascam DR-40 WAV — нет `bext`/iXML с моделью.
- Sony/Panasonic/DJI-прокси `.mov` (Lavf) — метаданных камеры нет (существующее
  поведение: `camN unknown rec709 …`, прокси-политика не менялась).

## Источники (что подтверждено, а что гипотеза)

### Sony NRT XML в клипе — подтверждено живьём

Официальная схема Sony `urn:schemas-professionalDisc:nonRealTimeMeta:ver.2.00`
(та же, что в sidecar `M01.xml`). В архиве XML лежит в хвосте каждого клипа
(последние ~2 КБ), элемент
`<Device manufacturer="Sony" modelName="ILCE-7M3" serialNo="4294967295"/>`.
`serialNo=4294967295` — placeholder (0xFFFFFFFF), не серийник; реальный серийник
есть только в KLV-паре «модель 7 цифр» и подхватывается правилом D41.

Gamma: `CaptureGammaEquation` для a7 III/a7S III = `ex-cine4`. Решение
владельца (2026-12-12): показывать человекочитаемый профиль `Cine4`
(токен папки `cine4`), а не сырое вендорское значение. Маппинг —
`_GAMMA_LABELS["ex-cine4"] = "Cine4"`. У a6500 поля гаммы нет → honest unknown.

### Apple QuickTime keys — подтверждено живьём, ключи официальные

Apple Developer → QuickTime File Format → QuickTime metadata keys:
`com.apple.quicktime.make`, `.model`, `.software`, `.creationdate`.
Живые значения:

- нативно: `make=Apple`, `model=iPhone 17 Pro`, `software=27.0`;
- Blackmagic Cam: `model=Apple iPhone 17 Pro 100mm`,
  `com.blackmagic-design.camera.lensType=iPhone 17 Pro 100mm`,
  `software=Blackmagic Cam 3.3.100001`.

Модель нормализуется: снимается префикс `Apple ` и суффикс линзы ` 100mm`;
нативное и BMD-приложение одного телефона дают один `DeviceKey`.
Серийника в ключах нет → D2 (устройство на карту).

Gamma: нативный клип отдаёт `colr` → `Rec.2100 HLG`. Apple Log определяется по
набору `colr`-тегов (§«Apple Log» ниже), а не по имени файла или приложению.

### Apple Log / Apple Log 2 — официальные теги + живьём

Открытые источники (первичные):

- Apple CoreVideo `kCVImageBufferLogTransferFunctionKey`
  (`kCVImageBufferTransferFunction_AppleLog` /
  `_AppleLog2`): для Apple Log 2 первичные цвета и transfer-функция
  отсутствуют, Y'CbCr-матрица = ITU-R BT.2020 (цитата Apple в
  `docs.rs/objc2-core-video`).
- Apple `AVCaptureColorSpace.appleLog`: BT.2020 первичные цвета с
  Apple-определённой log-кривой; FCP показывает такие клипы как «9-2-9»
  (Apple Community, обсуждение «What is color profile 9-2-9?», 2023-11-27).

Итого правило: `colr`/`nclx` = (primaries, transfer, matrix) →
`transfer = 2` (unspecified) и `matrix = 9` (BT.2020), плюс
`primaries = 9` → **Apple Log**, `primaries = 2` (не заданы) → **Apple Log 2**.

Проверено живьём на архиве (iPhone 17 Pro):

| Файл | colr | Результат |
|---|---|---|
| Blackmagic Cam `I001_07201634_C100.mov` | (2, 2, 9) | `Apple Log 2` → `cam1 iphone17pro applelog2 4K` |
| Blackmagic Cam `I001_06171553_C033.mov` (Rec.709) | (1, 1, 1) | `Rec.709` |
| Нативно `IMG_9960.MOV` (HLG) | (9, 18, 9) | `Rec.2100 HLG` |

Гейт безопасности: голый набор 9-2-9 — это ещё и типовой экспортный тег
Resolve «Rec.2020, transfer undefined», поэтому Apple Log ставится только
если в файле есть собственные ключи Apple
(`com.apple.quicktime.model` или `com.apple.proapps.manufacturer = Apple Inc.`).
Файл без них остаётся с неизвестной гаммой (есть тест). Код:
`src/mediaingest/detect_ext/apple.py`.

Проверка на публичном образце (cinem8, ProRes 422, 4.96 ГБ): в `stsd`
найден `colr/nclc` (1, 1, 1) — то есть Apple ProRes-экспорт этого образца
тегирован как обычный Rec.709; тег гаммы в нём отсутствует, так что
источником правила он не стал. Правило подтверждено живыми файлами
Blackmagic Cam и документацией Apple.

### DJI `djmd` + `©too` — подтверждено живьём

У Mavic 3 нет `com.dji.camera.*`, но есть `djmd`-трек
(`dvtm_wm260.proto`, камера `Hasselblad L2D-20c`) — этого достаточно, чтобы
доказать DJI. Продукт лежит в классическом QuickTime-атоме
`moov/udta/meta/ilst/©too` = `DJIMavic3`. Правило безопасное: `©too`
используется только если `djmd` уже найден и значение начинается с `DJI`;
иначе `©too` — строка энкодера и моделью не становится (есть тест).

Ограничение: D-Log/D-Log M у дронов по `djmd` не подтверждён. У живого
Mavic 3 клип снят в обычном режиме, `colr` = Rec.709; строк `dlog`/`D-Log`
в `djmd` нет. Официальной публичной спеки DJI на `djmd` нет — не выдумываем.

### Insta360 INSV ExtraInfo v3 — community-спека + живьём

Источник: `OpenSpeleo/insta360-rs`, `docs/INSV_FORMAT.md` (MIT). Документ
описывает terminal 72-byte header (E @32, version @36, 32-byte signature),
indexed directory и sequential-вариант; запись `0x01` (format 1) — protobuf
metadata; минимальный пример «camera name X5 = `12 02 58 35`» (field 2).

Живьём:

- X4 `.insv`: signature/version 3, directory 250 байт, запись 1:
  field 1 `IBMEA24035SMUE`, field 2 `Insta360 X4`, field 3 `v1.2.31_build1`;
- Go 3S `.mp4`: signature/version 3, **sequential** (directory нет),
  запись 1 сразу перед terminal: `Insta360 GO 3S`, `IATEE2410DEPSK`,
  `v8.4.56_build1`.

Gamma: поля цвета, подтверждённого живьём, в документе нет → honest unknown.
Версия 2 (JSON) не декодируется: документ прямо выводит её схему за рамки
типизированного профиля.

Разрешение: X4 `.insv` — два квадратных видеотрека 3840×3840 (пара линз),
сшитый кадр 2:1 = 7680×3840 → 8K (то же правило, что D19 для `.OSV`).
Одиночный трек (split-half/ single-lens) не удваивается. Go 3S 16:9
(3840×2160) не квадратный — остаётся 4K.

Замечание: `PRO_VID_…` из папки `insta360 go 3s 16x9` имеет 4000×3000 и
ExtraInfo-хвоста не имеет (экспорт) → identity unknown, это честно.

### Panasonic P2 `HD` — подтверждено живьём

Живой GH7-клип (4K50p, 10-bit H.265 LongGOP) в P2 XML:
`<CaptureGamma>HD</CaptureGamma>` + `<CaptureGamut>BT.709</CaptureGamut>`.
Пара «HD + BT.709» — стандартная Rec.709-гамма; маппинг добавлен в
`_GAMMA_LABELS` (`hd` → `Rec.709`). Папка стала `cam1 gh7 rec709 4K`.

Отдельно: папка владельца называется `panas G7`, но P2 XML и кодек
(10-bit 4K50p H.265) — это `DC-GH7`; метаданные приоритетнее имени папки.

## Изменения в коде

- `src/mediaingest/headers.py`:
  - `_apple_model` + ветка Apple в `_probe_identity`;
  - `_read_sony_nrt_identity` (хвост 128 КБ, только видео-суффиксы);
  - `_read_djmd_identity` теперь различает «djmd есть, имени нет»;
  - `_read_udta_product_name` + `_find_too_box` (nested `meta` FullBox);
  - Insta360 identity в цепочке;
  - `_GAMMA_LABELS["hd"] = "Rec.709"`, `_GAMMA_LABELS["ex-cine4"] = "Cine4"`;
  - `.insv` 360-удвоение при двух видеотреках (`_video_track_count`);
  - `_probe_gamma`: после вендорского реестра — Apple Log fallback (D48).
- `src/mediaingest/detect_ext/apple.py` — новый ридер `colr`/`nclx`
  (primaries/transfer/matrix) + гейт по ключам Apple.
- `src/mediaingest/detect_ext/insta360.py` — новый ридер V3 (indexed +
  sequential) и structure-only детектор семейства.
- `src/mediaingest/detect_ext/__init__.py` — импорт расширений.
- `src/mediaingest/families.py` — `insta360` → READY/default_enabled.
- `src/mediaingest/naming.py` — алиасы `Insta360 …` → без префикса,
  `DJI<Буква>` → без префикса (`DJIMavic3` → `mavic3`).
- `tests/conftest.py` — синтетические фабрики NRT-хвоста (с гаммой), Apple-ключей
  (с `colr`), `©too`, indexed/sequential INSV; `make_djmd_bytes(device_name=None)`.
- `tests/test_probe.py` — 16 новых тестов; `tests/test_families.py` —
  Insta360 READY.

Гейты: `pytest -q` → 185 passed; `ruff check` и `ruff format --check` — чисто;
`mypy src` — Success.

## Рекордеры — общее правило (решение владельца)

Идентичность аудиорекордера берётся только из `bext` (EBU Tech 3285) и/или
`iXML`; если их нет — `Unknown` + причина, эвристика по имени файла запрещена.
Живые DJI Mic 1/2/3 и Tascam DR-40 в архиве не содержат `bext`/iXML, поэтому
остаются `Unknown` осознанно (закреплено тестом).

## Что осталось / нужно от владельца

1. **Живые образцы**: Canon, Nikon, Fujifilm, GoPro (спека GPMF уже
   реализована, но живого файла не было), ARRI, RED, ZCAM, Sigma, Leica,
   Xiaomi, Samsung, Pixel. В архивах их нет.
2. **DJI-дроны**: Air 2s / Mavic 2 Pro / Mini 3 Pro в архиве — ремуксы без
   метаданных. Для D-Log и точной модели нужны оригинальные файлы с карты.
3. **DJI Mic 1/2/3, Tascam DR-40**: WAV без `bext`/iXML. Если владельцу нужна
   идентичность — нужен файл с карты рекордера (не ремукс); эвристика по имени
   запрещена решением владельца.
4. **Прокси** Sony/Panasonic/DJI (`.mov` от Lavf) остаются `unknown`:
   метаданных в них нет. Если нужно наследовать устройство от оригинала —
   это отдельное решение (по стему/папке, не по имени как источнику профиля).
