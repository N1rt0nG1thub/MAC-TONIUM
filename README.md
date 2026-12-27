<div align="center">

<img src="assets/mac-tonium-logo.png" width="148" height="148" alt="MAC-TONIUM Logo" />

# MAC-TONIUM

**Proton-подобный слой совместимости и лаунчер для запуска Windows-игр на macOS (Apple Silicon / Intel) и Hackintosh**

<p>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM/actions/workflows/ci.yml"><img src="https://github.com/N1rt0nG1thub/MAC-TONIUM/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/tag/v2.2.0"><img src="assets/badge-release.svg" alt="Release v2.2.0" /></a>
  <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM"><img src="https://img.shields.io/badge/macOS-13%2B%20%7C%20Apple%20Silicon%20%26%20Intel-111827?logo=apple&logoColor=white" alt="macOS 13+" /></a>
  <a href="#особенности-для-hackintosh"><img src="https://img.shields.io/badge/Hackintosh-OpenCore%20Ready-f59e0b" alt="Hackintosh OpenCore Ready" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.9%2B%20stdlib-3b82f6?logo=python&logoColor=white" alt="Python 3.9+ stdlib" /></a>
  <a href="#база-совместимости-73-игры"><img src="assets/badge-games.svg" alt="73 Game Profiles" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-34d399" alt="License MIT" /></a>
</p>

<p>
  <a href="#запуск-игры-вне-базы"><strong>Игра вне базы</strong></a> ·
  <a href="#возможности"><strong>Возможности</strong></a> ·
  <a href="#архитектура"><strong>Архитектура</strong></a> ·
  <a href="#как-пользоваться"><strong>Steam / Epic / .exe</strong></a> ·
  <a href="#быстрый-старт"><strong>Быстрый старт</strong></a> ·
  <a href="#база-совместимости-73-игры"><strong>73 игры</strong></a> ·
  <a href="#особенности-для-hackintosh"><strong>Hackintosh</strong></a> ·
  <a href="#переменные-окружения"><strong>Переменные</strong></a>
</p>

</div>

---

## Запуск игры вне базы

База из 73 профилей помогает применить известные настройки. Для остальных игр MAC-TONIUM читает заголовок Windows PE, обычные и отложенные импорты EXE и, при наличии, `UnityPlayer.dll`. Для анализа не нужно запускать файл. Используйте [быстрый старт](#быстрый-старт), чтобы установить команды и Wine.

```bash
GAME="$HOME/Games/Example/Game.exe"
mac-tonium check-game "$GAME" --prefix example
mac-tonium run "$GAME" --prefix example --dry-run
mac-tonium run "$GAME" --prefix example
```

- При первом запуске MAC-TONIUM инициализирует новый префикс через `wineboot` и импортирует его настройки через `regedit`. Префикс хранит настройки Windows, установленные компоненты и сохранения. Для игр с разными версиями Wine используйте отдельные префиксы.
- Вместо EXE можно указать папку игры, файл `.msi`, название или ID из библиотеки. Проверьте выбранный EXE в плане, особенно если в папке несколько игр или лаунчеров. Для Windows-пути используйте одинарные кавычки, например `'C:\Games\Example\Game.exe'`.
- `check-game`, `run --dry-run` и `setup --dry-run` работают без записи на диск. Профили `--mock` предназначены для симуляции. Диагностика различает рекомендацию для игры, фактический выбор по найденным компонентам и предупреждения. Параметр `--json` сам по себе не отменяет запуск.
- В локальном GUI на macOS выберите игру, нажмите **План**, проверьте путь и предупреждения, затем нажмите **Запустить**. Изменение параметров сбрасывает план. Сообщение о старте Wine означает, что запущен процесс. При сбое посмотрите указанный журнал.

### Если игра не запускается

| Что видно в диагностике | Что проверить |
|---|---|
| Нет Wine | Установите [Wine](#установка-wine-и-компонентов-через-homebrew) или укажите свой движок через `--wine`. Для x86-64 Wine на Apple Silicon нужна Rosetta. |
| Игра x86 | Нужна сборка с WoW64 или wine32on64 и 32-битные DLL выбранного бэкенда. |
| API не определён или найдено несколько | Игра может выбрать графику после старта. Если разработчик поддерживает режим DX11, попробуйте `mac-tonium run "$GAME" --prefix example -- -dx11`. Аргументы после `--` передаются игре как есть. |
| Только DirectX 12 | Для D3DMetal нужен совместимый движок на Apple Silicon и macOS 14+. При отсутствии переводчика MAC-TONIUM оставляет настройки Wine без подмены Direct3D и выдаёт предупреждение. DXMT и DXVK для DX11 не реализуют DX12. |
| Не хватает DLL | Проверьте подсказки `mac-tonium setup "$GAME" --prefix example --winetricks --dry-run`. Уберите `--dry-run`, если хотите установить предложенные компоненты. Winetricks может скачивать установщики и открывать их окна. |
| Игра завершается после старта | Выполните `mac-tonium analyze "/путь/к/игре.log"`. Сначала проверьте причину, затем попробуйте другой доступный бэкенд через `--backend`. |

Анализ импорта даёт подсказки. Упакованные игры и загрузчики могут скрывать реальные требования. Работа сетевых режимов зависит от античита, DRM, серверов издателя, драйверов и поддержки Wine. MAC-TONIUM не обходит эти ограничения и не гарантирует запуск каждой игры.

## Возможности

**MAC-TONIUM** — это лёгкий аналог Valve **Proton** и оркестратор уровня CrossOver / Whisky, созданный специально для **macOS и Hackintosh** с **нулём внешних Python-зависимостей**.

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🧠 Автодиагностика железа</h3>
      Определяет Apple Silicon (M1–M4, Rosetta 2, AVX), реальный Intel Mac или <b>Hackintosh</b> (OpenCore / Clover, кексты <code>Lilu</code>, <code>WhateverGreen</code>, <code>VirtualSMC</code>, <code>AppleALC</code>, <code>NootRX</code>, <code>NootedRed</code>), GPU и версию <b>Metal 2 / 3</b>.
    </td>
    <td width="50%" valign="top">
      <h3>🎮 Умный выбор бэкенда</h3>
      Автоматически подбирает <b>DXMT</b>, <b>D3DMetal</b> (GPTK), <b>DXVK-macOS + MoltenVK</b> или <b>WineD3D</b> под конкретную игру, GPU и ОС — с защитой от несовместимых флагов на Hackintosh.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Пресеты и шейдерный кэш</h3>
      6 профилей тюнинга: <code>balanced</code>, <code>performance</code>, <code>competitive</code>, <code>cinema</code>, <code>battery</code>, <code>hackintosh-stable</code> + профили геймпадов <code>dualsense</code>, <code>xbox</code>, <code>switch</code> и персональный кэш шейдеров DXVK / DXMT.
    </td>
    <td width="50%" valign="top">
      <h3>🛡️ База фиксов и античит-чекер</h3>
      Встроенная база из <b>73 игр</b> с автоподстановкой <code>WINEDLLOVERRIDES</code>, <code>winetricks</code> и аргументов запуска. Новый <code>check-game</code> предупреждает о ядерных античитах (EAC / BattlEye / Vanguard) до старта.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🔍 Сканер библиотек и краш-анализатор</h3>
      Парсит <b>Steam</b> (<code>libraryfolders.vdf</code>, <code>appmanifest_*.acf</code>), <b>Heroic</b> (<code>installed.json</code>) и локальные папки. Разбирает логи крашей (<code>vcruntime140</code>, <code>XAudio2</code>, <code>MoltenVK</code>, <code>DX12</code>, <code>AVX</code>, <code>VRAM</code>) + экспорт в <code>.md</code> / <code>.json</code>.
    </td>
    <td width="50%" valign="top">
      <h3>🖥️ GUI-лаунчер и <code>.app</code> бандлы</h3>
      Тёмный интерфейс в стиле macOS (RU/EN) с режимом <b>Preview Mode</b> без сервера и генератором кликабельных <code>*.app</code> для <code>/Applications</code> и Dock.
    </td>
  </tr>
</table>

---

## Сравнение графических бэкендов

| Бэкенд | API | Apple Silicon (M1–M4) | AMD Hackintosh (RX 5000/6000/Vega) | Intel Mac / iGPU | Когда выбирать |
|---|---|:---:|:---:|:---:|---|
| **DXMT** | D3D10/11 → Metal | ✅ Лучший выбор | ✅ Отлично (Metal 3) | ⚠️ Частично | По умолчанию для DX11-игр |
| **D3DMetal** (GPTK) | D3D11/12 → Metal | ✅ macOS 14+ | ❌ Отключён | ❌ Отключён | Современные DX12-хиты на M-серии |
| **DXVK-macOS + MoltenVK** | D3D10/11, D3D9 зависит от сборки | При наличии Vulkan | При наличии Vulkan | При наличии Vulkan | Проверьте состав DLL. [Пакет Gcenx](https://github.com/Gcenx/DXVK-macOS/releases/tag/v1.10.3-20230507-repack) не включает `d3d9.dll` и `dxgi.dll`. |
| **Wine без подмены D3D** | Vulkan / OpenGL | Зависит от Wine | Зависит от Wine | Зависит от Wine | Игры с собственным рендерером Vulkan или OpenGL |
| **WineD3D** | OpenGL | ⚠️ Fallback | ⚠️ Fallback | ✅ Fallback | Старые 2D/DX7–8 игры и Nvidia GPU |

---

## Архитектура

```mermaid
flowchart TD
    A["Windows .exe / Steam / Heroic / Epic"] --> B["MAC-TONIUM v2.2.0 (CLI / GUI / mac-tonium-run)"]
    B --> C["hardware.py & runtimes.py<br/>macOS • OpenCore • Kexts • GPU • Metal"]
    B --> D["gamedb.py & scanners.py<br/>73 профиля • Steam VDF • Heroic JSON"]
    B --> E["anticheat.py & diagnostics.py<br/>EAC/BattlEye/VAC • Лог-анализатор"]
    B --> F["prefixes.py • shaders.py • tuning.py<br/>Бутылки drive_c • Кэш • Пресеты • SDL"]
    C & D & E & F --> G["backends.py & launcher.py<br/>Окружение • MSync/ESync • Safe Mode"]
    G --> H["Wine Engine → DXMT | D3DMetal | DXVK-macOS | WineD3D → Metal / OpenGL"]
```

> [!NOTE]
> **MAC-TONIUM** не распространяет проприетарные бинарники Apple (GPTK / D3DMetal) или сборки Wine — он выступает оркестратором, обнаруживая установленные компоненты или распаковывая ваши архивы с проверкой **SHA-256**.

---

## Как пользоваться

В официальном **Steam для macOS** нет вкладки *Steam Play / Proton* (экспорт `compatibilitytools.d` через `mac-tonium steam-compat` предназначен для совместимых обёрток). На macOS и Hackintosh используются **3 рабочих сценария**:

### 1. Steam (Windows-игры)
Один раз установите обычный Windows-установщик **`SteamSetup.exe`** в отдельный префикс:

```bash
mac-tonium prefix create steam --win-version win10
mac-tonium run ~/Downloads/SteamSetup.exe --prefix steam

# Удобный ярлык в Launchpad / Applications
mac-tonium bundle-app --name "Windows Steam" \
  --exe "$HOME/Library/Application Support/MAC-TONIUM/prefixes/steam/drive_c/Program Files (x86)/Steam/steam.exe" \
  --prefix steam -o "/Applications/Windows Steam.app"
```

После установки игры в Windows Steam закройте клиент и выполните `mac-tonium scan --source steam --import`. Для игр из Windows Steam внутри именованного префикса сканер сохраняет путь к клиенту и AppID. Запуск по названию проходит через `steam.exe -applaunch` в том же префиксе. Если Steam уже запущен, полностью закройте его перед сменой бэкенда. Для Heroic поддерживаются списки игр и словари Legendary в `installed.json`.

### 2. Epic Games и GOG
- **Через Heroic Games Launcher** *(рекомендуется)*: загрузите игры в Heroic, затем выполните `mac-tonium scan --source heroic --import` (или нажмите **«Сканировать Steam и Heroic»** в GUI).
- **Либо официальный Epic Games Launcher**: аналогично Steam, в отдельный префикс `epic` через `mac-tonium run`.

### 3. Любой `.exe` / GOG-офлайн

```bash
mac-tonium games add "The Witcher 3" "/Users/me/Games/Witcher3/bin/x64/witcher3.exe"
mac-tonium check-game "The Witcher 3"
mac-tonium run "The Witcher 3" --preset performance
mac-tonium bundle-app --name "The Witcher 3" \
  --exe "/Users/me/Games/Witcher3/bin/x64/witcher3.exe" \
  --backend dxmt -o "~/Applications/The Witcher 3.app"
```

---

## Быстрый старт

```bash
git clone https://github.com/N1rt0nG1thub/MAC-TONIUM.git
cd MAC-TONIUM

# 1. Установка команд mac-tonium и mac-tonium-run в ~/.local/bin
bash scripts/install.sh
export PATH="$HOME/.local/bin:$PATH"

# 2. Диагностика системы, Hackintosh-кекстов, GPU и runtime-компонентов
mac-tonium doctor

# 3. Запуск графического лаунчера (откроется в браузере)
mac-tonium gui --open

# 4. (Опционально) Сборка кликабельного MAC-TONIUM.app в /Applications
mac-tonium bundle-app --launcher --output /Applications/MAC-TONIUM.app
```

### Установка Wine и компонентов через Homebrew

```bash
# Wine, если нет подходящей установленной сборки
brew install --cask gcenx/wine/wine-stable

# MoltenVK и Winetricks
brew install molten-vk winetricks
```

### Выбор Wine и установка графики

Приоритет выбора Wine убывает от `--wine` к `MACTONIUM_WINE`, профилю игры, `custom_runtime_paths.wine` и автоматическому поиску. Можно указать исполняемый файл, каталог движка или приложение Wine с каталогом `Contents/Resources/wine/bin`. Если явно указанный файл отсутствует, запуск прекращается.

```bash
mac-tonium games add "Example" "$GAME" --prefix example --wine "/Applications/Wine Stable.app"
mac-tonium check-game "Example" --json
mac-tonium run "Example" --preset performance
```

Используйте доверенные сборки для macOS. Сверьте контрольную сумму с опубликованной автором пакета. Пути ниже приведены для примера.

```bash
mac-tonium runtime install dxmt "$HOME/Downloads/dxmt.tar.gz" --sha256 "$DXMT_SHA256"
mac-tonium runtime install dxvk "$HOME/Downloads/dxvk-macos.tar.gz" --sha256 "$DXVK_SHA256"
mac-tonium runtime list --json
```

- **Встроенные DLL Wine.** Для пакетов с `x86_64-windows` и/или `i386-windows` лаунчер передаёт путь к корню через `WINEDLLPATH_PREPEND` и `WINEDLLPATH`. Для [DXMT](https://github.com/3Shain/dxmt/releases) также нужен совместимый `winemetal`. Поддержка приоритета DLL зависит от сборки Wine. Обычный Wine может предпочесть собственные DLL. Проверяйте фактически загруженный бэкенд по журналу или HUD.
- **Нативные DLL.** Пакеты с `x64` / `x32` или `system32` / `syswow64` подключаются отдельно для каждого префикса. Закройте игры и Steam в этом префиксе. Изучите список файлов перед установкой. Не смешивайте пакеты в одном префиксе. Чтобы сменить пакет, сначала восстановите исходные DLL.
- **D3DMetal.** Установите GPTK по инструкции Apple. Нужны совместимый Wine и библиотеки Apple. MAC-TONIUM не распространяет их. Для Vulkan нужен Wine с поддержкой Vulkan и подходящая реализация MoltenVK.

```bash
mac-tonium setup "Example" --backend dxvk --graphics --dry-run
mac-tonium setup "Example" --backend dxvk --graphics
mac-tonium run "Example" --backend dxvk

# Вернуть исходные файлы префикса после закрытия игры
mac-tonium prefix restore-graphics example
```

Восстановление сверяет содержимое с резервной копией и останавливается, если установленные DLL позже изменили вручную.

### Полезные команды

```bash
mac-tonium doctor --mock apple-silicon          # Симуляция Apple M3 Max
mac-tonium doctor --mock hackintosh-amd         # Симуляция OpenCore + RX 6800 XT
mac-tonium doctor --export report.md            # Экспорт отчёта диагностики
mac-tonium check-game cs2                       # Проверка античита, бэкенда и winetricks
mac-tonium presets                              # Список пресетов (включая cinema)
mac-tonium run "The Witcher 3" --preset performance # Запуск с пресетом
mac-tonium scan --source all --import           # Автоимпорт из Steam / Heroic
mac-tonium shaders list                         # Размер шейдерного кэша
mac-tonium shaders clear --game witcher-3       # Очистка кэша игры
mac-tonium analyze ~/Library/Logs/MAC-TONIUM/game.log
mac-tonium games fixes skyrim                   # Поиск по базе из 73 игр
mac-tonium steam-compat                         # Экспорт в compatibilitytools.d
```

---

## База совместимости (73 игры)

> [!IMPORTANT]
> Игры с ядерными античитами (**EasyAntiCheat**, **BattlEye**, **Riot Vanguard** — например, *Fortnite*, *Apex Legends*, официальные серверы *Rust*) технически блокируют онлайн-матчи под Wine/macOS. **MAC-TONIUM** не обходит античиты, а заранее предупреждает об ограничениях через `mac-tonium check-game` и подсказывает рабочие альтернативы (офлайн / no-EAC серверы / облачный гейминг).

<details>
<summary><strong>Показать все 73 игры в базе (37 Platinum · 23 Gold · 7 Silver · 6 Bronze)</strong></summary>

<br />

- **Platinum (37):** The Witcher 3: Wild Hunt, The Elder Scrolls V: Skyrim SE, Baldur's Gate 3, Dark Souls III, Hollow Knight, Hades, Stardew Valley, Factorio, Terraria, Subnautica, Sekiro: Shadows Die Twice, Hello Neighbor, Ultimate Custom Night, Hello Neighbor Alpha 2, Hello Neighbor Alpha 1, Hello Neighbor Pre-Alpha, Pony Island, Graveyard Keeper, House Flipper, The Amazing American Circus, Counter-Strike: Source, 16bit Trader, Garry's Mod, Idle Champions of the Forgotten Realms, Bongo Cat, Clicker Heroes, Team Fortress 2, Mountain, Mad Max, The Witcher: Enhanced Edition, Base Defense, World of Guns: Gun Disassembly, Brütal Legend, Painkiller: Black Edition, Serious Sam HD: The Second Encounter, RealRTCW, POSTAL 2.
- **Gold (23):** Cyberpunk 2077, Elden Ring, Fallout 4, Diablo IV, Hogwarts Legacy, Teardown, Counter-Strike: Global Offensive, Grapples Galore, Hello Neighbor 2 Alpha 1.5, World of Tanks, Thief Gold, Tomb Raider: Chronicles (2000), The Red Solstice, Mortal Kombat Komplete Edition, Binary Domain, S.T.A.L.K.E.R.: Clear Sky, Double Action: Boogaloo, ORION: Prelude, Red Faction: Guerrilla Steam Edition, Assassin's Creed Brotherhood, LEGO Worlds, F.E.A.R. 3, Overlord II.
- **Silver (7):** Grand Theft Auto V, Red Dead Redemption 2, Starfield, PEAK, Where Winds Meet, Once Human, 007 Legends.
- **Bronze (6):** Counter-Strike 2, Fortnite, Rust, AION 2, Apex Legends, Dead Island: Epidemic.

</details>

---

## Переменные окружения

Аналоги `PROTON_*` для тонкой настройки запуска:

| Переменная | Значения | Описание |
|---|---|---|
| `MACTONIUM_BACKEND` | `auto`, `dxmt`, `d3dmetal`, `dxvk`, `wined3d`, `wine` | Принудительный выбор графического бэкенда |
| `MACTONIUM_PRESET` | `balanced`, `performance`, `competitive`, `cinema`, `battery`, `hackintosh-stable` | Пресет оптимизации |
| `MACTONIUM_CONTROLLER` | `auto`, `dualsense`, `xbox`, `switch`, `disabled` | Профиль геймпада (SDL / HID) |
| `MACTONIUM_SHADER_CACHE` | `1` / `0` | Персональный шейдерный кэш DXVK / DXMT |
| `MACTONIUM_WINE` | путь к Wine | Выбор исполняемого файла или приложения движка |
| `MACTONIUM_PREFIX` | имя префикса | Какую бутылку использовать |
| `MACTONIUM_COMPAT_DATA_PATH` | путь | Использует подкаталог `pfx`, как `STEAM_COMPAT_DATA_PATH`. Явный `--prefix` выбирает именованный префикс |
| `MACTONIUM_MSYNC` | `1` / `0` | Mach-семафоры macOS (быстрее ESync) |
| `MACTONIUM_ESYNC` | `1` / `0` | Синхронизация ESync |
| `MACTONIUM_METAL_HUD` | `1` / `0` | Включает `MTL_HUD_ENABLED=1` и `DXVK_HUD` |
| `MACTONIUM_AVX_EMULATE` | `1` / `0` | Включает `ROSETTA_ADVERTISE_AVX=1` (Apple Silicon, macOS 15+) |
| `MACTONIUM_FSR` | `1` / `0` | Подсказки FSR / MetalFX upscaling |
| `MACTONIUM_RETINA` | `1` / `0` | HiDPI Retina-режим (DPI 192) |
| `MACTONIUM_HACKINTOSH_SAFE` | `auto`, `on`, `off` | Отключает Apple Silicon-флаги, правит тайминги аудио |

---

## Особенности для Hackintosh

> [!TIP]
> При обнаружении **OpenCore / Clover** или кекстов `Lilu`, `WhateverGreen`, `VirtualSMC`, `AppleALC`, `NootRX`, `NootedRed` автоматически включается **`Hackintosh Safe Mode`**:
> - принудительно отключается `D3DMetal` (Apple GPTK работает только на Apple Silicon) и `ROSETTA_ADVERTISE_AVX`;
> - задаётся безопасный `STAGING_AUDIO_DURATION=10000` для стабильного звука через AppleALC / CoreAudio;
> - отключается `STAGING_SHARED_MEMORY` для предотвращения редких зависаний.

- **AMD GPU (RX 5000 / RX 6000 / Vega)** с Metal 3 → по умолчанию **DXMT** (или **DXVK-macOS** для более старых карт).
- **Intel UHD / Iris** → рекомендуется **DXVK-macOS** с fallback на **WineD3D**.

---

## Preview Mode (без сервера)

Откройте `mac_tonium/gui/static/index.html` в любом браузере. Без запущенного Python-сервера UI автоматически переходит в **PREVIEW MODE**, где можно переключать профили железа (**Apple M3 Max**, **Hackintosh RX 6800 XT**, **Hackintosh Intel UHD 630**, **Intel MacBook Pro 16"**), тестировать анализатор краш-логов и генератор команд.

---

## Тестирование и вклад в проект

```bash
python3 -m unittest discover -s tests -v
```

- Нашли рабочие настройки для игры? Создайте [Game Compatibility Report](https://github.com/N1rt0nG1thub/MAC-TONIUM/issues/new?template=game_report.yml).
- Нашли баг? Отправьте [Bug Report](https://github.com/N1rt0nG1thub/MAC-TONIUM/issues/new?template=bug_report.yml).
- Правила для контрибьюторов: [CONTRIBUTING.md](CONTRIBUTING.md).

---

<div align="center">

<sub>MIT © 2026 <a href="https://github.com/N1rt0nG1thub/MAC-TONIUM">MAC-TONIUM Contributors</a> · Сделано для macOS &amp; Hackintosh</sub>

</div>
