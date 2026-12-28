<div align="center">

<img src="assets/mac-tonium-logo.png" width="148" height="148" alt="MAC-TONIUM Logo" />

# MAC-TONIUM

**Proton-подобный слой совместимости и лаунчер для запуска Windows-игр на macOS (Apple Silicon / Intel) и Hackintosh**

<p>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM/actions/workflows/ci.yml"><img src="https://github.com/N1rt0nG1thub/MAC-TONIUM/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/tag/v2.5.0"><img src="assets/badge-release.svg" alt="Release v2.5.0" /></a>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM"><img src="https://img.shields.io/badge/macOS-13%2B%20%7C%20Apple%20Silicon%20%26%20Intel-111827?logo=apple&logoColor=white" alt="macOS 13+" /></a>
  <a href="#особенности-для-hackintosh"><img src="https://img.shields.io/badge/Hackintosh-OpenCore%20Ready-f59e0b" alt="Hackintosh OpenCore Ready" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.9%2B%20stdlib-3b2500?logo=python&logoColor=white" alt="Python 3.9+ stdlib" /></a>
  <a href="#база-совместимости-262-игры"><img src="assets/badge-games.svg" alt="262 Game Profiles" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-34d399" alt="License MIT" /></a>
</p>

<p>
  <a href="#возможности"><strong>Возможности</strong></a> ·
  <a href="#архитектура"><strong>Архитектура</strong></a> ·
  <a href="#как-пользоваться"><strong>Steam / Epic / .exe</strong></a> ·
  <a href="#быстрый-старт"><strong>Быстрый старт</strong></a> ·
  <a href="#база-совместимости-262-игры"><strong>262 игры</strong></a> ·
  <a href="#особенности-для-hackintosh"><strong>Hackintosh</strong></a> ·
  <a href="#переменные-окружения"><strong>Переменные</strong></a>
</p>

</div>

---

## Возможности

**MAC-TONIUM v2.5.0** — это лёгкий аналог Valve **Proton** и оркестратор уровня CrossOver / Whisky, созданный специально для **macOS и Hackintosh** с **нулём внешних Python-зависимостей**.

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🍷 Движок Wine и авто-рантаймы</h3>
      Мульти-менеджер сборок (<code>mac-tonium wine list/install/use</code>) с привязкой к игре, утилитами (<code>cfg</code>, <code>regedit</code>, <code>taskmgr</code>, <code>kill</code>), авто-установкой зависимостей (<code>deps</code>) и автозагрузкой DXMT, DXVK-macOS, MoltenVK и Wine из GitHub Releases (<code>runtime update</code>) с проверкой SHA-256.
    </td>
    <td width="50%" valign="top">
      <h3>🧬 PE-анализатор и автофиксы</h3>
      Парсер PE/COFF и таблицы импортов (<code>pe_analyzer.py</code>) с SHA-256/mtime кэшем за миллисекунду определяет разрядность, движок (Unity, UE, Source) и DirectX API, подставляет <code>vcrun2019</code> / <code>d3dcompiler_47</code> и включает автофиксы (WASD на русской раскладке, <code>DisableFullscreenOptimizations</code>, <code>mfplat/quartz</code>, MetalFX/FSR, CoreAudio, <code>--coop-net</code>).
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Графика, Metal, HUD и шейдеры</h3>
      6 пресетов (<code>balanced</code>, <code>performance</code>, <code>competitive</code>, <code>cinema</code>, <code>battery</code>, <code>hackintosh-stable</code>), гибкий оверлей <code>--hud minimal|full|off</code>, <code>--hdr</code>, <code>--vsync</code>, а также экспорт и импорт кэша шейдеров (<code>shaders export/import</code>).
    </td>
    <td width="50%" valign="top">
      <h3>💾 APFS, сохранения и чистка</h3>
      Мгновенное APFS Copy-on-Write клонирование префиксов (<code>prefix clone</code>), перенос на внешний SSD (<code>prefix move</code>), автобэкап сохранений в локальный архив или iCloud Drive (<code>saves backup/restore</code>) и очистка (<code>clean</code>).
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🎮 Нативный Steam и инсталляторы</h3>
      <code>mac-tonium steam-inject</code> привязывает Windows-игры к нативному macOS-клиенту Steam без второго Windows Steam. <code>mac-tonium install &lt;setup.exe&gt;</code> безопасно запускает Inno Setup, NSIS и GOG-установщики.
    </td>
    <td width="50%" valign="top">
      <h3>📦 Внешние рецепты и GUI + Drag &amp; Drop</h3>
      База из <b>262 игр</b> в <code>recipes/*.json</code> с синхронизацией через <code>mac-tonium db sync</code>, сборщик <code>MAC-TONIUM.app</code> с поддержкой Drag &amp; Drop <code>.exe</code>, глубокая диагностика <code>doctor</code> и сборщик логов <code>logs</code>.
    </td>
  </tr>
</table>

---

## Сравнение графических бэкендов

| Бэкенд | API | Apple Silicon (M1–M4) | AMD Hackintosh (RX 5000/6000/Vega) | Intel Mac / iGPU | Когда выбирать |
|---|---|:---:|:---:|:---:|---|
| **DXMT** | D3D10/11 → Metal | ✅ Лучший выбор | ✅ Отлично (Metal 3) | ⚠️ Частично | По умолчанию для DX11-игр |
| **D3DMetal** (GPTK) | D3D11/12 → Metal | ✅ macOS 14+ | ❌ Отключён | ❌ Отключён | Современные DX12-хиты на M-серии |
| **DXVK-macOS + MoltenVK** | D3D9/10/11 → Vulkan → Metal | ✅ Хорошо | ✅ Хорошо | ✅ Лучший выбор | DX9-классика, Source-игры, Intel iGPU |
| **WineD3D** | OpenGL | ⚠️ Fallback | ⚠️ Fallback | ✅ Fallback | Старые 2D/DX7–8 игры и Nvidia GPU |

---

## Архитектура

```mermaid
flowchart TD
    A["Windows .exe / Steam / Heroic / Epic / setup.exe"] --> B["MAC-TONIUM v2.5.0 (CLI / GUI / Drag & Drop)"]
    B --> C["hardware.py & runtimes.py & wine_manager.py<br/>macOS • OpenCore • GitHub Releases SHA-256 • Multi-Wine"]
    B --> D["pe_analyzer.py & gamedb.py & scanners.py<br/>PE Import Cache • 262 JSON-рецепта • Steam / Heroic"]
    B --> E["anticheat.py & diagnostics.py & setup_wizard.py<br/>EAC/BattlEye • Deep Doctor • Crash Logs • Self-Update"]
    B --> F["prefixes.py • shaders.py • saves.py • tuning.py<br/>APFS Clone/Move • Shaders Export • iCloud Saves • HUD/HDR"]
    C & D & E & F --> G["autofix.py & backends.py & launcher.py<br/>WASD • FullscreenOpt • mfplat • CoreAudio • ulimit 524288"]
    G --> H["Wine Engine → DXMT | D3DMetal | DXVK-macOS | WineD3D → Metal / OpenGL"]
```

> [!NOTE]
> **MAC-TONIUM** не распространяет проприетарные бинарники Apple (GPTK / D3DMetal) — он выступает оркестратором, автоматически загружая open-source рантаймы из GitHub Releases с проверкой **SHA-256** или используя локальные архивы.

---

## Быстрый старт

### Вариант 1: Установка в 1 строку (без `git` и ручной правки `PATH`)

```bash
curl -fsSL https://raw.githubusercontent.com/N1rt0nG1thub/MAC-TONIUM/main/scripts/install.sh | bash
mac-tonium setup
```

Или скачайте **`Install-MAC-TONIUM.command`** со страницы [Releases](https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/latest) и откройте его двойным кликом в Finder.

### Вариант 2: Из исходников

```bash
git clone https://github.com/N1rt0nG1thub/MAC-TONIUM.git
cd MAC-TONIUM

bash scripts/install.sh
mac-tonium setup       # Проверка Rosetta 2, скачивание DXMT/DXVK/MoltenVK/Wine, xattr, Steam
mac-tonium doctor      # Глубокая диагностика системы
mac-tonium gui --open  # Запуск графического лаунчера
```

---

## Как пользоваться

### 1. Нативный Steam на macOS (`steam-inject`)
Подвяжите запуск Windows-игр прямо из обычного нативного macOS-клиента Steam без второго Windows Steam:

```bash
mac-tonium steam-inject --restart-steam
```

### 2. Любой `.exe`, репаки (`setup.exe`) и Drag & Drop

```bash
# Умный запуск сторонних установщиков (Inno Setup / NSIS / GOG)
mac-tonium install ~/Downloads/setup_game_gog.exe -p mygame

# Запуск любого .exe (PE-анализатор сам выберет бэкенд и vcrun2019/d3dcompiler_47)
mac-tonium run ~/Games/UnknownGame/game.exe --preset performance --hud minimal

# Сборка MAC-TONIUM.app с поддержкой перетаскивания .exe (Drag & Drop)
mac-tonium bundle-app --launcher --output /Applications/MAC-TONIUM.app
```

### 3. Управление Wine, префиксами, шейдерами и сохранениями

```bash
# Рантаймы и база рецептов
mac-tonium runtime update                          # Обновить DXMT, DXVK, MoltenVK, Wine
mac-tonium db sync                                 # Синхронизировать recipes/*.json с GitHub

# Несколько сборок Wine и утилиты префикса
mac-tonium wine list
mac-tonium wine use wine-cx --target cyberpunk-2077
mac-tonium wine cfg -p default                     # Также: regedit, taskmgr, kill
mac-tonium wine deps corefonts tahoma -p default

# APFS клонирование, перенос на внешний SSD, сохранения и очистка
mac-tonium prefix clone default game-copy          # Мгновенный Copy-on-Write на APFS
mac-tonium prefix move game-copy /Volumes/FastSSD  # Перенос с симлинком
mac-tonium saves backup -p default --icloud        # Бэкап сохранений в iCloud Drive
mac-tonium saves restore saves-default.tar.gz -p default
mac-tonium shaders export wukong-shaders.tar.gz --game black-myth-wukong
mac-tonium clean                                   # Очистка старых архивов и кэша
mac-tonium logs --out crash-bundle.log             # Сбор всех логов в один файл
mac-tonium self-update                             # Обновление MAC-TONIUM с GitHub
```

---

## База совместимости (262 игры)

> [!IMPORTANT]
> Игры с ядерными античитами (**EasyAntiCheat**, **BattlEye**, **Riot Vanguard** — например, *Fortnite*, *Apex Legends*, официальные серверы *Rust*) технически блокируют онлайн-матчи под Wine/macOS. **MAC-TONIUM** заранее предупреждает об ограничениях через `mac-tonium check-game` и подсказывает рабочие альтернативы.

Все профили хранятся в открытых JSON-файлах в папке [`recipes/`](recipes) (`143 Platinum · 93 Gold · 20 Silver · 6 Bronze`), включая свежие хиты 2025–2026 годов (*Monster Hunter Wilds*, *Civilization VII*, *DOOM: The Dark Ages*, *Avowed*, *Clair Obscur: Expedition 33*, *Kingdom Come: Deliverance II*, *Black Myth: Wukong*, *Ghost of Tsushima*, *God of War Ragnarök* и др.). Чтобы предложить фикс для новой игры, достаточно отправить Pull Request с JSON-файлом в `recipes/`.

```bash
mac-tonium db list wukong    # Поиск по всем 262 рецептам
```

---

## Переменные окружения

| Переменная | Значения | Описание |
|---|---|---|
| `MACTONIUM_BACKEND` | `auto`, `dxmt`, `d3dmetal`, `dxvk`, `wined3d` | Принудительный выбор графического бэкенда |
| `MACTONIUM_PRESET` | `balanced`, `performance`, `competitive`, `cinema`, `battery`, `hackintosh-stable` | Пресет оптимизации |
| `MACTONIUM_HUD` | `off`, `minimal`, `full` | Оверлей телеметрии (`MTL_HUD_ENABLED` / `DXVK_HUD`) |
| `MACTONIUM_HDR` | `1` / `0` | Включает HDR для Liquid Retina XDR / Studio Display |
| `MACTONIUM_VSYNC` | `auto`, `on`, `off` | Управление VSync |
| `MACTONIUM_CONTROLLER` | `auto`, `dualsense`, `xbox`, `switch`, `disabled` | Профиль геймпада (SDL / HID + вибрация) |
| `MACTONIUM_SHADER_CACHE` | `1` / `0` | Персональный шейдерный кэш DXVK / DXMT |
| `MACTONIUM_MSYNC` / `ESYNC` | `1` / `0` | Mach-семафоры macOS (с автоподнятием `ulimit -n 524288`) |
| `MACTONIUM_AVX_EMULATE` | `1` / `0` | Включает `ROSETTA_ADVERTISE_AVX=1` (Apple Silicon, macOS 15+) |
| `MACTONIUM_FSR` | `1` / `0` | Включает FSR / MetalFX upscaling |
| `MACTONIUM_RETINA` | `1` / `0` | HiDPI Retina-режим (DPI 192) |
| `MACTONIUM_HACKINTOSH_SAFE` | `auto`, `on`, `off` | Отключает Apple Silicon-флаги, правит тайминги аудио |
| `GITHUB_TOKEN` | токен GitHub | Обход лимита 60 req/hr при `runtime update` и `db sync` |
| `MACTONIUM_GITHUB_MIRROR` | URL зеркала | Зеркало для загрузки релизов GitHub |

---

## Особенности для Hackintosh

> [!TIP]
> При обнаружении **OpenCore / Clover** или кекстов `Lilu`, `WhateverGreen`, `VirtualSMC`, `AppleALC`, `NootRX`, `NootedRed` автоматически включается **`Hackintosh Safe Mode`**:
> - принудительно отключается `D3DMetal` (Apple GPTK работает только на Apple Silicon) и `ROSETTA_ADVERTISE_AVX`;
> - задаётся безопасный `STAGING_AUDIO_DURATION=10000` для стабильного звука через AppleALC / CoreAudio;
> - отключается `STAGING_SHARED_MEMORY` для предотвращения редких зависаний.

---

## Preview Mode (без сервера)

Откройте `mac_tonium/gui/static/index.html` в любом браузере. Без запущенного Python-сервера UI автоматически переходит в **PREVIEW MODE**, где можно переключать профили железа, тестировать анализатор краш-логов и генератор команд.

---

## Тестирование и вклад в проект

```bash
python3 -m unittest discover -s tests -v
```

- Нашли рабочие настройки для игры? Отправьте PR с JSON-рецептом в [`recipes/`](recipes) или создайте [Game Compatibility Report](https://github.com/N1rt0nG1thub/MAC-TONIUM/issues/new?template=game_report.yml).
- Нашли баг? Отправьте [Bug Report](https://github.com/N1rt0nG1thub/MAC-TONIUM/issues/new?template=bug_report.yml).
- Правила для контрибьюторов: [CONTRIBUTING.md](CONTRIBUTING.md).

---

<div align="center">

<sub>MIT © 2026 <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM">MAC-TONIUM Contributors</a> · Сделано для macOS &amp; Hackintosh</sub>

</div>
