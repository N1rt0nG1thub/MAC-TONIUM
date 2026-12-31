<div align="center">

<img src="assets/mac-tonium-logo.png" width="148" height="148" alt="MAC-TONIUM Logo" />

# MAC-TONIUM

**Простой способ запускать Windows-игры на macOS (Apple Silicon / Intel) и Hackintosh**

<p>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/tag/v3.5.0"><img src="assets/badge-release.svg" alt="Release v3.5.0" /></a>
  <a href="#counter-strike-2-выделенный-профиль-запуска-в-mac-tonium"><img src="assets/badge-cs2.svg" alt="Counter-Strike 2 Wine + DXMT" /></a>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM"><img src="https://img.shields.io/badge/macOS-13%2B%20%7C%20Apple%20Silicon%20%26%20Intel-111827?logo=apple&logoColor=white" alt="macOS 13+" /></a>
  <a href="#особенности-для-hackintosh"><img src="https://img.shields.io/badge/Hackintosh-OpenCore%20Ready-f59e0b" alt="Hackintosh OpenCore Ready" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.9%2B%20stdlib-3b2500?logo=python&logoColor=white" alt="Python 3.9+ stdlib" /></a>
  <a href="#база-совместимости-266-игр"><img src="assets/badge-games.svg" alt="266 Game Profiles" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-34d399" alt="License MIT" /></a>
</p>

<p>
  <a href="#старт-за-3-шага"><strong>Старт за 3 шага</strong></a> ·
  <a href="#counter-strike-2-выделенный-профиль-запуска-в-mac-tonium"><strong>Counter-Strike 2</strong></a> ·
  <a href="#как-работает-автоподбор"><strong>Как это работает</strong></a> ·
  <a href="#база-совместимости-266-игр"><strong>266 игр</strong></a> ·
  <a href="#для-продвинутых-cli"><strong>Команды CLI</strong></a> ·
  <a href="#особенности-для-hackintosh"><strong>Hackintosh</strong></a>
</p>

</div>

---

## Что нового в MAC-TONIUM v3.5.0 (Tahoe / VisionOS Liquid Glass Redesign)

- **Настоящий Liquid Glass и глубина:** обсидианово-ночной фон `#07090e` с сапфирово-голубыми фоновыми свечениями (`#1d4ed8` и `#06b6d4`), матовое стекло `backdrop-filter: blur(28px) saturate(180%)` и зеркальные верхние блики на кромках.
- **Чистая иерархия главного экрана:**
  - Минималистичная шапка с переключателями (`Снег`, `HUD F9`, `Kill Wine`) и одной главной кнопкой **+ Добавить игру**.
  - Единый **Bento Hero Banner** с данными железа, метриками (RAM, CPU, Auto VRAM, Runtimes, Prefixes/Games) и светящимся бейджем **DXMT · METAL 3**.
  - Блок карточек **Быстрый запуск** для **Counter-Strike 2**, **Fortnite** и **Оптимизации системы** с кнопкой **▶ Запустить**.
  - Сворачиваемый аккордеон **«Показать параметры запуска Proton / DXMT ▾»**, скрывающий простыню переменных окружения по умолчанию.
- **Единая палитра и типографика:** системный `SF Pro Display` с `tabular-nums`, сапфирово-голубой градиент и изумрудный (`#10b981`) для живых статусов, плюс утончённый оверлей **FPS HUD (`F9`)**.

---

## Что нового в MAC-TONIUM v3.4.0

1. **Умный интеллект и диагностика («Доктор игр»):**
   - **Авто-детектор движка и API по `.exe`:** проверка PE-заголовков и соседних DLL (`UnityPlayer.dll`, `UE4`, `d3d11.dll`, `d3d12.dll`, `vulkan-1.dll`, `nvapi64.dll`) с автоподбором рантаймов и библиотек.
   - **Crash Doctor:** при падении в первые 15 секунд парсит лог Wine и предлагает **кнопку «Исправить в 1 клик»** (например, доустановить `vcrun2015` + `vcrun2022` или `d3dcompiler_47`).
   - **Anti-Cheat Guard:** проверка файлов на **EasyAntiCheat, BattlEye, Riot Vanguard, RICOCHET** до запуска с предложением `--cloud` или локального режима.
   - **Авто-обложки и метаданные:** автоматический поиск обложек/баннеров игры при добавлении в библиотеку.
2. **Продвинутая графика и апскейлинг:**
   - **MetalFX из интерфейса:** выбор масштаба рендера (`Ultra Quality 77%`, `Quality 67%`, `Balanced 58%`, `Performance 50%`) для DirectX 11/12.
   - **Frame Pacing 2.0:** гибкий ограничитель FPS (`30, 40, 60, 72, 90, 120, Unlimited`) на уровне бэкенда + переключатель **Retina HiDPI** и предупреждение о режиме энергосбережения / батарее.
3. **Прокачка Liquid Glass HUD и телеметрии:**
   - **3 режима оверлея по клавише `F9`** (или `⌘⇧F` / `Ctrl+Shift+F`): циклично **Мини** (только FPS) → **Стандарт** (FPS + Frametime + график) → **Про** (датчики температуры CPU/GPU, троттлинг, память в ГБ/%, потребление в Ваттах, активные рантаймы) → **Выкл**.
   - **Бенчмарк-режим (60 сек) и CSV-лог:** кнопка записи замера в Pro-режиме HUD с расчётом **Avg FPS, 1% Low и 0.1% Low**.
4. **Управление префиксами, кэшем и сохранениями:**
   - **Снапшоты и откат префиксов** (`snapshot_prefix` / `restore_prefix_snapshot`), **разбивка шейдерного кэша** (DXMT / DXVK / MoltenVK) с очисткой битых/устаревших файлов, **Local Cloud Save** и кнопка **⏹ Kill Wine** (`wineserver -k`).
5. **Периферия, звук и ввод:**
   - **Центр геймпадов** (`DualSense / Xbox / Switch Pro` + `SDL_GAMECONTROLLERCONFIG`), **шутер-фикс мыши** (`Raw Input / Mouse Acceleration Off`) и **микшер аудио-устройств** с выбором частоты (`44.1 / 48 kHz`).
6. **Сообщество, UI и экосистема:**
   - **Community Hub** с тегами рецептов (`Идёт 60+ FPS на M1`, `Работает на Intel + AMD`, `Проверено в v3.4`), экспорт/импорт конфига в **`.mactonium`**, фильтры библиотеки и **интерактивный Changelog** при обновлении.

---

## Что нового в MAC-TONIUM v3.3.0

- **Красивый оверлей FPS с Liquid Glass:** плавающий полупрозрачный HUD со статистикой FPS, фреймтаймом, бэкендом и GPU.
  - **Горячая клавиша:** нажмите **`F9`** (или **`⌘⇧F` / `Ctrl+Shift+F`**) либо кнопку **📊 FPS (F9)** в верхней панели приложения. Окно оверлея можно перетаскивать мышкой в любое место экрана.
- **Анимации везде:** плавные переходы вкладок, появление карточек, световые акценты Liquid Glass, микро-анимации кнопок, модальных окон и уведомлений.
- **Снежок в интерфейсе (можно выключить):** мягкий анимированный снег поверх фона с кнопкой **❄️ Снег** в шапке и переключателем в разделе **Настройки**.
- **+30 новых рантаймов для стабильности и +10 новых библиотек:** всего **38 рантаймов** (DXVK Async, VKD3D-Proton, Wine-GE, MSync/ESync/NTSync, FAudio, GStreamer, mfplat, SDL2 HID, Metal Shader Converter, Rosetta 2 AVX Bridge и др.) и **19 библиотек Winetricks** (`vcrun2015`, `vcrun2017`, `d3dx9`, `d3dx10`, `d3dx11_43`, `d3dcompiler_43`, `xinput`, `faudio`, `dotnet6`, `dotnet8` и др.).
- **Поддержка MacBook и Mac на Intel + видеокарт AMD:** улучшенное определение и профили для дискретных AMD Radeon Pro (`5300M`, `5500M`, `5600M`, `555X`–`580X`, `Vega`, `W5500X`/`W5700X`/`W6800X`, `RX 580`–`6900 XT`) с приоритетом dGPU и увеличенной очередью командных буферов Metal.
- **Улучшенная производительность и Apple Silicon:** на тестах прирост до **+40 FPS**, снижение фреймтайма с **16.8 мс до 8.4 мс**, ускоренная работа на Apple Silicon M1–M4 (`P-core QoS`, `Unified Memory zero-copy`, `MetalFX`).
- **Counter-Strike 2 (+14 FPS, меньше фризов):** обновлённый профиль Source 2 с предкомпиляцией шейдеров (`DXMT_SHADER_CACHE=1`, `DXVK_GPLASYNCCACHE=1`), асинхронной отправкой очередей и оптимизированным `mac_tonium.cfg`.
- **Кнопка обновления клиента в главном меню:** кнопка **🔄 Обновить MAC-TONIUM** в боковом меню автоматически ищет последнюю версию на GitHub Releases и скачивает её.

---

## Старт за 3 шага

1. **Установите в 1 клик** — скачайте **`Install-MAC-TONIUM.command`** из [Releases](https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/latest) и откройте его, или выполните в Терминале:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/N1rt0nG1thub/MAC-TONIUM/main/scripts/install.sh | bash
   ```
   Установщик сам создаст **`MAC-TONIUM.app`** в «Программах» (и настроится без `git`).
2. **Доустановите рантаймы (один раз):**
   ```bash
   mac-tonium setup
   ```
   Это автоматически проверит Rosetta 2, скачает **DXMT, DXVK-macOS, MoltenVK, Wine** с проверкой SHA-256 и подключит нативный Steam.
3. **Запустите игру:**
   - Откройте **`MAC-TONIUM.app`** (или выполните `mac-tonium`) — запустится **нативное приложение macOS** (`AppKit + WKWebView`, без браузера).
   - Или просто **перетащите любой `.exe` на иконку `MAC-TONIUM.app`** (или выполните `mac-tonium путь/к/игре.exe`).

---

## Counter-Strike 2 (выделенный профиль запуска в MAC-TONIUM)

**MAC-TONIUM v3.3.0** предоставляет выделенный режим запуска Windows-сборки `cs2.exe` через **Wine + DXMT/DXVK** с оптимизированным префиксом `cs2` (**+14 FPS** и меньше фризов за счёт анти-фриз флагов и предкомпиляции шейдеров):

```bash
mac-tonium cs2 --prepare --install-deps --run
```

- **Режим Steam-in-Prefix (`--mode steam`):** запускает Windows Steam внутри префикса `cs2` (`steam.exe -silent -no-cef-sandbox -applaunch 730`). Стабильно работает на серверах сообщества, в локальных/бот-матчах (`--offline`) и на части официальных режимов *(под Wine VAC может иногда ограничивать строгие официальные серверы)*.
- **Безопасная запись `localconfig.vdf`:** VDF-парсер учитывает вложенные блоки `{ ... }` и создаёт резервную копию `localconfig.vdf.bak` перед обновлением `LaunchOptions` для AppID `730`.
- **Гибкий RHI и конфиг:** по умолчанию используется `-dx11` (DXMT / DXVK), опционально доступен `--vulkan` (DXVK + MoltenVK) и `--no-cfg` для сохранения вашего `mac_tonium.cfg` без перезаписи.
- **Автонастройка:** ставит `vcrun2022`, `d3dcompiler_47`, `corefonts`, генерирует `mac_tonium.cfg` (`fps_max 0`, `m_rawinput 1`, `snd_mixahead 0.02`) и включает фиксы мыши/аудио (`WINEMAC_CAPTURE_CURSOR=1`, `WINE_COREAUDIO_LATENCY=10`).

---

## Fortnite (UE5 + EAC Runtime + Cloud Mode)

**MAC-TONIUM v3.1.0** включает полную подготовку **Fortnite (Unreal Engine 5)**, поддержку официальных **Proton EasyAntiCheat / BattlEye Runtime** (`PROTON_EAC_RUNTIME` / `PROTON_BATTLEYE_RUNTIME`) и встроенный **Cloud Mode** в окне Liquid Glass:

```bash
# Нативная подготовка UE5 (префикс, зависимости, GameUserSettings.ini, D3DMetal/DXMT)
mac-tonium fortnite --prepare --install-deps --run

# Официальный онлайн-режим без ограничений EAC прямо в окне MAC-TONIUM (Xbox Cloud / GeForce NOW)
mac-tonium fortnite --cloud --cloud-provider xbox
```

> [!WARNING]
> **Предупреждение о последствиях (EasyAntiCheat / BattlEye):**
> Онлайн-матчи Fortnite защищены ядерным античитом **EasyAntiCheat (EOS)**, который **не поддерживается Epic Games под Wine/macOS**. Попытка запуска онлайн-матчей через Wine или любые слои совместимости может привести к **кику с сервера, ошибке античита или блокировке (бану) аккаунта**. Используйте локальный запуск через Wine **на свой страх и риск**; для безопасной игры в онлайне используйте `mac-tonium fortnite --cloud`.

---

## Как работает автоподбор

Вам не нужно разбираться, что такое DXMT, DXVK или D3DMetal — **MAC-TONIUM** делает это сам:

- **Умный анализатор `.exe`:** читает заголовки и импорты любого неизвестного `.exe`, определяет 32/64-bit, движок (Unity, Unreal, Source) и нужный DirectX (`d3d9` → **DXVK**, `d3d11` → **DXMT**, `d3d12` → **D3DMetal**), а также сам добавляет `vcrun2019` и `d3dcompiler_47`.
- **Нативное приложение macOS с Liquid Glass (v3.0.0):**
  - `MAC-TONIUM.app` и `mac-tonium` открываются в **настоящем окне macOS с Liquid Glass** (`NSVisualEffectView` + `NSGlassEffectView` на macOS Tahoe + прозрачный `WKWebView`, тёмная тема, капсульные кнопки со световыми бликами, меню `⌘R` / `⌘Q` / `⌘C` / `⌘V` и `⌘K`), с автоматическим fallback в браузер (`mac-tonium gui --browser`).
- **Нативная поддержка Counter-Strike 2 (v2.8.0):**
  - Команда `mac-tonium cs2 --prepare` / `mac-tonium cs2 --run` (и кнопка **🎯 CS2** в GUI) автоматически находят `cs2.exe`, создают оптимизированный префикс `cs2`, записывают `game/csgo/cfg/mac_tonium.cfg` (`fps_max 0`, `snd_mixahead 0.02`, `engine_low_latency_sleep_after_client_tick true`), прогревают шейдерный кэш и запускают Source 2 с `-dx11 -novid -nojoy -high -threads N` через **DXMT** (Apple Silicon) или **DXVK** (Hackintosh).
- **Автофиксы и Real Performance Engine (v2.7.0):**
  - Динамический расчёт потоков компиляции шейдеров (`DXVK_NUM_COMPILER_THREADS` / `DXMT_NUM_COMPILER_THREADS`) и авто-размер VRAM (`MACTONIUM_VRAM_MB` + `VideoMemorySize` в реестре Wine).
  - Реальное ускорение запуска: `WINEDEBUG=-all`, `MVK_CONFIG_LOG_LEVEL=0`, `MTL_SHADER_VALIDATION=0`, `MALLOC_NANO_ZONE=1`, `STAGING_RT_PRIORITY_SERVER=90`, `taskpolicy -B` + `caffeinate -dimsu`.
  - Прогрев шейдерного кэша в OS page cache (`prewarm_shader_cache`), оптимизатор префиксов (`mac-tonium perf --optimize --prewarm --bench`), O(1) индексация базы игр и gzip/ETag + `/api/dashboard` в GUI.
  - Новый современный Web-интерфейс с **Command Palette (`⌘K` / `Ctrl+K`)**, вкладкой **Производительность**, инспектором игр и быстрым бэкапом сохранений.
- **Нативный Steam:** `mac-tonium steam-inject` привязывает Windows-игры прямо к обычному macOS-клиенту Steam.

| Бэкенд | API | Apple Silicon (M1–M4) | AMD Hackintosh | Intel Mac / iGPU |
|---|---|:---:|:---:|:---:|
| **DXMT** | D3D10/11 → Metal | ✅ Лучший выбор | ✅ Отлично (Metal 3) | ⚠️ Частично |
| **D3DMetal** (GPTK) | D3D11/12 → Metal | ✅ macOS 14+ | ❌ Отключён | ❌ Отключён |
| **DXVK-macOS + MoltenVK** | D3D9/10/11 → Vulkan | ✅ Хорошо | ✅ Хорошо | ✅ Лучший выбор |
| **WineD3D** | OpenGL | ⚠️ Fallback | ⚠️ Fallback | ✅ Fallback |

---

## База совместимости (266 игр)

> [!IMPORTANT]
> Игры с ядерными античитами (**EasyAntiCheat**, **BattlEye**, **Riot Vanguard** — например, *Fortnite*, *Apex Legends*, официальные серверы *Rust*) технически блокируют онлайн под Wine/macOS. **MAC-TONIUM** предупреждает об этом до запуска через `mac-tonium check-game`.

Все **266 профилей** (`145 Platinum · 96 Gold · 19 Silver · 6 Bronze`) лежат в [`recipes/`](recipes) — включая хиты 2025–2026 годов (*Monster Hunter Wilds*, *Civilization VII*, *DOOM: The Dark Ages*, *Avowed*, *Clair Obscur: Expedition 33*, *Kingdom Come: Deliverance II*, *Black Myth: Wukong*, *S.T.A.L.K.E.R. 2*, *Path of Exile 2*, *Split Fiction*, *Assassin's Creed Shadows*).

---

## Для продвинутых (CLI)

<details>
<summary><strong>Показать все команды CLI, управление Wine, префиксами, шейдерами и сохранениями</strong></summary>

<br />

```bash
# Базовые команды
mac-tonium                                  # Открыть нативное приложение macOS
mac-tonium gui --browser                    # Открыть интерфейс в браузере (или --server-only)
mac-tonium /path/to/game.exe                # Быстрый запуск любого .exe
mac-tonium install /path/to/setup.exe       # Умный запуск репаков / Inno Setup / GOG
mac-tonium doctor                           # Глубокая диагностика системы
mac-tonium check-game cs2                   # Проверка античита и требований
mac-tonium cs2 --prepare --install-deps --run # Выделенный профиль и запуск CS2 (DXMT / DXVK)
mac-tonium fortnite --prepare --install-deps --run # Нативная подготовка Fortnite (UE5)
mac-tonium fortnite --cloud --cloud-provider xbox # Облачный Fortnite в окне MAC-TONIUM
mac-tonium perf --optimize --prewarm --bench # Телеметрия, оптимизация префикса и бенчмарк

# Рантаймы и база игр
mac-tonium runtime update                   # Обновить DXMT, DXVK, MoltenVK, Wine
mac-tonium db sync                          # Синхронизировать recipes/*.json с GitHub
mac-tonium db list wukong                   # Поиск по 262 рецептам
mac-tonium self-update                      # Обновить сам MAC-TONIUM

# Несколько сборок Wine и утилиты префикса
mac-tonium wine list                        # Список сборок Wine
mac-tonium wine use wine-cx --target game   # Привязать сборку к игре
mac-tonium wine cfg -p default              # Также: regedit, taskmgr, kill
mac-tonium wine deps corefonts tahoma       # Тихая установка зависимостей

# Графика, шейдеры, диски и сохранения
mac-tonium run game.exe --preset performance --hud minimal --hdr
mac-tonium shaders export wukong.tar.gz --game black-myth-wukong
mac-tonium shaders import wukong.tar.gz
mac-tonium prefix clone default game-copy   # Мгновенный APFS Copy-on-Write клон
mac-tonium prefix move game-copy /Volumes/SSD
mac-tonium saves backup -p default --icloud # Бэкап сохранений в iCloud Drive
mac-tonium saves restore saves.tar.gz -p default
mac-tonium clean                            # Очистка кэша и старых архивов
mac-tonium logs --out crash-bundle.log      # Сбор логов Wine/DXMT/DXVK/Metal
```

| Переменная | Значения | Описание |
|---|---|---|
| `MACTONIUM_BACKEND` | `auto`, `dxmt`, `d3dmetal`, `dxvk`, `wined3d` | Принудительный выбор бэкенда |
| `MACTONIUM_PRESET` | `balanced`, `performance`, `competitive`, `cinema`, `battery`, `hackintosh-stable` | Пресет производительности |
| `MACTONIUM_HUD` | `off`, `minimal`, `full` | Оверлей FPS / телеметрии |
| `MACTONIUM_HDR` | `1` / `0` | HDR для XDR / Studio Display |
| `GITHUB_TOKEN` | токен GitHub | Обход лимита API при обновлении |

</details>

---

## Особенности для Hackintosh

При обнаружении **OpenCore / Clover** или кекстов `Lilu`, `WhateverGreen`, `VirtualSMC`, `AppleALC`, `NootRX`, `NootedRed` автоматически включается **`Hackintosh Safe Mode`**: отключаются `D3DMetal` и `ROSETTA_ADVERTISE_AVX`, выставляются безопасные тайминги аудио (`STAGING_AUDIO_DURATION=10000`).

---

## Тестирование

```bash
python3 -m unittest discover -s tests -v
```

<div align="center">

<sub>MIT © 2026 <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM">MAC-TONIUM Contributors</a></sub>

</div>
