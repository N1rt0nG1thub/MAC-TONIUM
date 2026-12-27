<div align="center">

<img src="assets/mac-tonium-logo.png" width="152" height="152" alt="MAC-TONIUM Logo" />

# MAC-TONIUM

**Proton-подобный слой совместимости и лаунчер для запуска Windows-игр на macOS (Apple Silicon / Intel) и Hackintosh**

[![CI](https://github.com/N1rt0nG1thub/MAC-TONIUM/actions/workflows/ci.yml/badge.svg)](https://github.com/N1rt0nG1thub/MAC-TONIUM/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-v2.1.0-22d3ee)](https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/tag/v2.1.0)
[![macOS](https://img.shields.io/badge/macOS-13%2B%20%7C%20Apple%20Silicon%20%26%20Intel-111827?logo=apple&logoColor=white)](https://github.com/N1rt0nG1thub/MAC-TONIUM)
[![Hackintosh](https://img.shields.io/badge/Hackintosh-OpenCore%20Ready-f59e0b)](https://github.com/N1rt0nG1thub/MAC-TONIUM#-особенности-для-hackintosh)
[![Python](https://img.shields.io/badge/Python-3.9%2B%20stdlib-3b82f6?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-34d399)](LICENSE)

[Возможности](#-возможности) · [Как пользоваться (Steam / Epic)](#-как-пользоваться-со-steam-epic-games-и-exe) · [Быстрый старт](#-быстрый-старт) · [Hackintosh](#-особенности-для-hackintosh) · [Переменные окружения](#-переменные-окружения-аналоги-proton_)

</div>

---

## Что это?

**MAC-TONIUM** — это аналог Valve **Proton** (и оркестратор уровня CrossOver / Whisky), спроектированный специально для **macOS и Hackintosh**, с нулём внешних Python-зависимостей:

- **Автодиагностика железа (`mac-tonium doctor`)**: определяет Apple Silicon (M1–M4, Rosetta 2, AVX), реальный Intel Mac или **Hackintosh** (OpenCore / Clover, кексты `Lilu`, `WhateverGreen`, `VirtualSMC`, `AppleALC`, `NootRX`, `NootedRed`), GPU и версию **Metal 2 / Metal 3**.
- **Умный выбор графического бэкенда (`auto`)**:
  - **DXMT** (`D3D10/11 → Metal`) — быстрый open-source бэкенд для Apple Silicon и AMD Hackintosh (RX 5000 / 6000 / Vega).
  - **D3DMetal** (Apple Game Porting Toolkit) — для DX11/DX12 на Apple Silicon + macOS 14+ (автоматически отключается на Hackintosh).
  - **DXVK-macOS + MoltenVK** (`D3D9/10/11 → Vulkan → Metal`) — оптимален для Intel Mac, более старых AMD и Intel iGPU.
  - **WineD3D** (`OpenGL`) — безопасный fallback для старых GPU и Nvidia.
- **Шейдерный кэш (`shaders.py`)**: автоуправление кэшем **DXVK / DXMT** по каждой игре (`DXVK_STATE_CACHE_PATH`, `DXMT_SHADER_CACHE_PATH`), просмотр размера и очистка.
- **Пресеты оптимизации и геймпады (`tuning.py`)**: `balanced`, `performance` (FSR + async shaders), `competitive` (low latency + HUD), `cinema` (60 FPS + макс. качество без FSR), `battery` (лимит 60 FPS), `hackintosh-stable` + профили `dualsense` (PS5), `xbox`, `switch`.
- **Автосканер библиотек (`scanners.py`)**: парсит **Steam** (`libraryfolders.vdf`, `appmanifest_*.acf`), **Heroic** (`installed.json`) и локальные папки с автоподбором фиксов.
- **Анализатор логов крашей (`diagnostics.py`)**: распознаёт отсутствие `vcruntime140` / `d3dcompiler_47`, ошибки `XAudio2`, `MoltenVK`, `DX12`, `AVX`, `VRAM` и античиты `EAC / BattlEye`, выдавая готовое решение + экспорт отчёта в `.md` / `.json`.
- **Встроенная база фиксов (22 популярные игры)**: автоподстановка `WINEDLLOVERRIDES`, `winetricks`-подсказок, аргументов запуска и рекомендуемого бэкенда отдельно для macOS и Hackintosh.
- **Локальный графический лаунчер (`mac-tonium gui`)**: тёмный интерфейс в стиле macOS (RU/EN) с режимом **Preview Mode** (работает даже при прямом открытии `index.html`).
- **Генератор `.app`-бандлов (`mac-tonium bundle-app`)**: упаковывает сам лаунчер или любую Windows-игру `.exe` в кликабельный `*.app` для `/Applications` и Dock.

---

## Архитектура

```text
Windows .exe / Windows Steam / Heroic / Epic
                     │
                     ▼
   MAC-TONIUM v2.1.0 (CLI / GUI / mac-tonium-run)
     ├── hardware.py     → macOS / Rosetta 2 / OpenCore / Kexts / GPU / Metal
     ├── gamedb.py       → База фиксов (Platinum/Gold/Silver/Bronze) + библиотека
     ├── scanners.py     → Автосканер Steam VDF / Heroic JSON / локальных папок
     ├── prefixes.py     → Изолированные бутылки drive_c + патчи реестра
     ├── shaders.py      → Шейдерный кэш DXVK / DXMT / Metal по каждой игре
     ├── tuning.py       → Пресеты FPS / Latency / Battery + SDL-геймпады
     ├── diagnostics.py  → Анализатор логов крашей + экспорт отчётов (.md/.json)
     ├── runtimes.py     → Поиск Wine, DXMT, D3DMetal, DXVK, MoltenVK, Winetricks
     ├── backends.py     → Выбор бэкенда + MSync/ESync + Hackintosh Safe Mode
     └── launcher.py     → Сборка окружения, логирование и запуск Wine
                     │
                     ▼
   Wine Engine ──► [ DXMT | D3DMetal | DXVK-macOS + MoltenVK | WineD3D ] ──► Metal / OpenGL
```

> **Примечание:** MAC-TONIUM не распространяет проприетарные бинарники Apple (GPTK / D3DMetal) или сборки Wine — он выступает оркестратором, обнаруживая установленные компоненты или распаковывая ваши архивы с проверкой SHA-256.

---

## 🎮 Как пользоваться со Steam, Epic Games и `.exe`

В официальном **Steam для macOS** нет вкладки *Steam Play / Proton* (экспорт `compatibilitytools.d` из `mac-tonium steam-compat` работает в Linux Steam / совместимых обёртках). На macOS и Hackintosh используются **3 рабочих сценария**:

### 1. Steam (Windows-игры)
Один раз устанавливается обычный Windows-установщик **`SteamSetup.exe`** в отдельный префикс:

```bash
mac-tonium prefix create steam --win-version win10 --backend dxmt
mac-tonium run ~/Downloads/SteamSetup.exe --prefix steam

# Удобный ярлык в Launchpad / Applications
mac-tonium bundle-app --name "Windows Steam" \
  --exe "$HOME/Library/Application Support/MAC-TONIUM/prefixes/steam/drive_c/Program Files (x86)/Steam/steam.exe" \
  --prefix steam --backend dxmt -o "/Applications/Windows Steam.app"
```

### 2. Epic Games и GOG
- **Через Heroic Games Launcher** (рекомендуется): качаете игры через Heroic, затем запускаете `mac-tonium scan --source heroic --import` (или кнопку **«Сканировать Steam и Heroic»** в GUI).
- **Либо официальный Epic Games Launcher**: аналогично Steam, в отдельный префикс `epic` через `mac-tonium run`.

### 3. Любой `.exe` / GOG-офлайн
Добавляется через GUI (`mac-tonium gui --open` → **«+ Добавить игру»**) или CLI, и при желании упаковывается в отдельный кликабельный `.app`:

```bash
mac-tonium games add "The Witcher 3" "/Users/me/Games/Witcher3/bin/x64/witcher3.exe"
mac-tonium run "The Witcher 3" --preset performance
mac-tonium bundle-app --name "The Witcher 3" --exe "/Users/me/Games/Witcher3/bin/x64/witcher3.exe" --backend dxmt -o "~/Applications/The Witcher 3.app"
```

---

## 🚀 Быстрый старт

```bash
git clone https://github.com/N1rt0nG1thub/MAC-TONIUM.git
cd MAC-TONIUM

# 1. Установка команд mac-tonium и mac-tonium-run в ~/.local/bin
bash scripts/install.sh

# 2. Диагностика системы, Hackintosh-кекстов, GPU и runtime-компонентов
mac-tonium doctor

# 3. Запуск графического лаунчера (откроется в браузере)
mac-tonium gui --open

# 4. (Опционально) Сборка кликабельного MAC-TONIUM.app в /Applications
mac-tonium bundle-app --launcher --output /Applications/MAC-TONIUM.app
```

### Установка Wine и компонентов через Homebrew

```bash
# Wine (CrossOver / GCenx)
brew install --cask --no-quarantine gcenx/wine/wine-crossover

# MoltenVK и Winetricks
brew install molten-vk winetricks

# Установка архива DXMT или DXVK-macOS с проверкой SHA-256
mac-tonium runtime install dxmt ~/Downloads/dxmt.tar.gz --sha256 <SHA256>
mac-tonium runtime install dxvk ~/Downloads/dxvk-macos.tar.gz --sha256 <SHA256>
```

### Полезные команды v2.1.0

```bash
mac-tonium doctor --mock apple-silicon          # Симуляция Apple M3 Max
mac-tonium doctor --mock hackintosh-amd         # Симуляция OpenCore + RX 6800 XT
mac-tonium doctor --export report.md            # Экспорт отчёта диагностики
mac-tonium presets                              # Пресеты оптимизации
mac-tonium run "Witcher 3" --preset performance # Запуск с пресетом
mac-tonium scan --source all --import           # Автоимпорт из Steam / Heroic
mac-tonium shaders list                         # Размер шейдерного кэша
mac-tonium shaders clear --game witcher-3       # Очистка кэша игры
mac-tonium analyze ~/Library/Logs/MAC-TONIUM/game.log
mac-tonium games fixes skyrim                   # Поиск по базе фиксов
mac-tonium check-game cs2                       # Проверка античита, бэкенда и winetricks
mac-tonium steam-compat                         # Экспорт в compatibilitytools.d
```

---

## 🔧 Переменные окружения (аналоги `PROTON_*`)

| Переменная | Значения | Описание |
|---|---|---|
| `MACTONIUM_BACKEND` | `auto`, `dxmt`, `d3dmetal`, `dxvk`, `wined3d` | Принудительный выбор графического бэкенда |
| `MACTONIUM_PRESET` | `balanced`, `performance`, `competitive`, `cinema`, `battery`, `hackintosh-stable` | Пресет оптимизации |
| `MACTONIUM_CONTROLLER` | `auto`, `dualsense`, `xbox`, `switch`, `disabled` | Профиль геймпада (SDL / HID) |
| `MACTONIUM_SHADER_CACHE` | `1` / `0` | Персональный шейдерный кэш DXVK / DXMT |
| `MACTONIUM_PREFIX` | имя префикса | Какую бутылку использовать |
| `MACTONIUM_COMPAT_DATA_PATH` | путь | Совместимость со схемой `STEAM_COMPAT_DATA_PATH` |
| `MACTONIUM_MSYNC` | `1` / `0` | Mach-семафоры macOS (быстрее ESync) |
| `MACTONIUM_ESYNC` | `1` / `0` | Синхронизация ESync |
| `MACTONIUM_METAL_HUD` | `1` / `0` | Включает `MTL_HUD_ENABLED=1` и `DXVK_HUD` |
| `MACTONIUM_AVX_EMULATE` | `1` / `0` | Включает `ROSETTA_ADVERTISE_AVX=1` (Apple Silicon, macOS 15+) |
| `MACTONIUM_FSR` | `1` / `0` | Подсказки FSR / MetalFX upscaling |
| `MACTONIUM_RETINA` | `1` / `0` | HiDPI Retina-режим (DPI 192) |
| `MACTONIUM_HACKINTOSH_SAFE` | `auto`, `on`, `off` | Отключает Apple Silicon-флаги, правит тайминги аудио |

---

## 🧩 Особенности для Hackintosh

При обнаружении **OpenCore / Clover** или кекстов `Lilu`, `WhateverGreen`, `VirtualSMC`, `AppleALC`, `NootRX`, `NootedRed`:
1. Автоматически активируется **`Hackintosh Safe Mode`**:
   - Принудительно отключается `D3DMetal` (Apple GPTK работает только на Apple Silicon).
   - Отключается `ROSETTA_ADVERTISE_AVX`.
   - Задаётся безопасный `STAGING_AUDIO_DURATION=10000` для стабильного звука через AppleALC / CoreAudio.
   - Отключается `STAGING_SHARED_MEMORY` для предотвращения редких зависаний.
2. На дискретных **AMD GPU (RX 5000 / RX 6000 / Vega)** с Metal 3 выбирается **DXMT** (или **DXVK-macOS** для более старых карт).
3. Для встроенной графики **Intel UHD / Iris** рекомендуется **DXVK-macOS** с fallback на **WineD3D**.

---

## 👀 Просмотр интерфейса без сервера (Preview Mode)

Откройте `mac_tonium/gui/static/index.html` в любом браузере. Без запущенного Python-сервера UI автоматически переходит в **PREVIEW MODE**, где можно переключать профили железа (**Apple M3 Max**, **Hackintosh RX 6800 XT**, **Hackintosh Intel UHD 630**, **Intel MacBook Pro 16"**), тестить анализатор краш-логов и генератор команд.

---

## Тестирование и вклад в проект

```bash
python3 -m unittest discover -s tests -v
```

- Нашли рабочие настройки для игры? Отправьте отчёт через [шаблон Game Compatibility Report](https://github.com/N1rt0nG1thub/MAC-TONIUM/issues/new?template=game_report.yml).
- Подробности для контрибьюторов: [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Лицензия

MIT © 2026 [MAC-TONIUM Contributors](https://github.com/N1rt0nG1thub/MAC-TONIUM)
