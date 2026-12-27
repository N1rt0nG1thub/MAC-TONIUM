"""Built-in ProtonDB-style game fixes database & user game library."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Paths, get_paths


@dataclass
class GameFix:
    """Curated compatibility profile for a Windows game on macOS & Hackintosh."""

    id: str
    title: str
    exe_patterns: List[str]
    rating: str  # "platinum" | "gold" | "silver" | "bronze"
    recommended_backend: str  # "d3dmetal" | "dxmt" | "dxvk" | "wined3d"
    hackintosh_backend: str = "dxmt"
    prefer_dx12: bool = False
    dll_overrides: Dict[str, str] = field(default_factory=dict)
    winetricks: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    launch_args: List[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LibraryGame:
    """User-added Windows game entry in MAC-TONIUM."""

    id: str
    title: str
    exe_path: str
    prefix: str = "default"
    backend: str = "auto"
    launch_args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    dll_overrides: Dict[str, str] = field(default_factory=dict)
    rating: str = "unknown"
    fix_id: Optional[str] = None
    notes: str = ""
    steam_app_id: Optional[str] = None
    steam_exe: Optional[str] = None
    wine_path: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LibraryGame":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)


BUILTIN_FIXES: List[GameFix] = [
    GameFix(
        id="cyberpunk-2077",
        title="Cyberpunk 2077",
        exe_patterns=["cyberpunk2077.exe"],
        rating="gold",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        launch_args=["--launcher-skip"],
        notes="Для DirectX 12 требуется совместимая сборка Wine с D3DMetal на Apple Silicon. DXMT для DX11 здесь не подходит.",
    ),
    GameFix(
        id="elden-ring",
        title="Elden Ring",
        exe_patterns=["eldenring.exe"],
        rating="gold",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="Античит EasyAntiCheat требует оффлайн-режима. Для DirectX 12 на Apple Silicon нужен D3DMetal.",
    ),
    GameFix(
        id="witcher-3",
        title="The Witcher 3: Wild Hunt",
        exe_patterns=["witcher3.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019", "d3dcompiler_47"],
        launch_args=["--launcher-skip"],
        notes="Классическая DX11-версия показывает отличный FPS на DXMT (как на M-серии, так и на RX 6000).",
    ),
    GameFix(
        id="gta-v",
        title="Grand Theft Auto V",
        exe_patterns=["gta5.exe", "playgtav.exe"],
        rating="silver",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2019", "d3dcompiler_47"],
        notes="Сюжетный режим стабилен. Онлайн может быть ограничен античитом BattlEye.",
    ),
    GameFix(
        id="skyrim-se",
        title="The Elder Scrolls V: Skyrim SE",
        exe_patterns=["skyrimse.exe", "skse64_loader.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        dll_overrides={"xaudio2_7": "n,b"},
        winetricks=["vcrun2022", "xact"],
        notes="Используйте xaudio2_7=n,b для чистого звука без треска на CoreAudio.",
    ),
    GameFix(
        id="bg3",
        title="Baldur's Gate 3",
        exe_patterns=["bg3.exe", "bg3_dx11.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        launch_args=["--skip-launcher"],
        notes="Для Windows-сборки выбирайте DX11-исполняемый файл (bg3_dx11.exe) с DXMT.",
    ),
    GameFix(
        id="cs2",
        title="Counter-Strike 2",
        exe_patterns=["cs2.exe"],
        rating="bronze",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2022"],
        launch_args=["-novid", "-nojoy", "-dx11"],
        notes="На Apple Silicon используйте DXMT с режимом -dx11 (на Hackintosh — DXVK). Возможны ограничения VAC и просадки FPS.",
    ),
    GameFix(
        id="fallout-4",
        title="Fallout 4",
        exe_patterns=["fallout4.exe", "f4se_loader.exe"],
        rating="gold",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        dll_overrides={"xaudio2_7": "n,b"},
        winetricks=["vcrun2019", "xact"],
        notes="Фикс звука xaudio2_7=n,b устраняет пропадание диалогов.",
    ),
    GameFix(
        id="rdr2",
        title="Red Dead Redemption 2",
        exe_patterns=["rdr2.exe"],
        rating="silver",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="На Apple Silicon — D3DMetal (DX12). Требуется macOS 14+ и минимум 16 ГБ RAM.",
    ),
    GameFix(
        id="dark-souls-3",
        title="Dark Souls III",
        exe_patterns=["darksoulsiii.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019", "d3dcompiler_47"],
        notes="Стабильные 60 FPS через DXMT и на Apple Silicon, и на AMD Hackintosh.",
    ),
    GameFix(
        id="hollow-knight",
        title="Hollow Knight",
        exe_patterns=["hollow knight.exe", "hollowknight.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Лёгкая Unity-игра: работает идеально на любом железе, включая Intel iGPU.",
    ),
    GameFix(
        id="hades",
        title="Hades",
        exe_patterns=["hades.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Отлично работает через DXMT и DXVK-macOS с MSync.",
    ),
    GameFix(
        id="stardew-valley",
        title="Stardew Valley",
        exe_patterns=["stardew valley.exe", "stardewvalley.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Хорошо запускается даже через встроенный WineD3D OpenGL.",
    ),
    GameFix(
        id="factorio",
        title="Factorio",
        exe_patterns=["factorio.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Минимальная нагрузка на GPU, стабилен на macOS и Hackintosh.",
    ),
    GameFix(
        id="terraria",
        title="Terraria",
        exe_patterns=["terraria.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        winetricks=["dotnet48"],
        notes="Может потребоваться .NET/XNA в префиксе для старых сборок.",
    ),
    GameFix(
        id="diablo-iv",
        title="Diablo IV",
        exe_patterns=["diablo iv.exe"],
        rating="gold",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="На Apple Silicon используйте D3DMetal (DX12). Рекомендуется 16+ ГБ RAM и пресет balanced.",
    ),
    GameFix(
        id="starfield",
        title="Starfield",
        exe_patterns=["starfield.exe"],
        rating="silver",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="Требуется macOS 14+ и D3DMetal на Apple Silicon. На Hackintosh возможны ограничения DX12.",
    ),
    GameFix(
        id="hogwarts-legacy",
        title="Hogwarts Legacy",
        exe_patterns=["hogwartslegacy.exe"],
        rating="gold",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="Стабильно работает с D3DMetal (M-серия) и пресетом performance для сглаживания статтеров.",
    ),
    GameFix(
        id="subnautica",
        title="Subnautica",
        exe_patterns=["subnautica.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        notes="Лёгкая Unity-игра с отличным FPS на DXMT и на macOS, и на AMD Hackintosh.",
    ),
    GameFix(
        id="sekiro",
        title="Sekiro: Shadows Die Twice",
        exe_patterns=["sekiro.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019", "d3dcompiler_47"],
        notes="Отлично держит 60 FPS через DXMT с MSync и поддержкой DualSense / Xbox геймпадов.",
    ),
    GameFix(
        id="fortnite",
        title="Fortnite",
        exe_patterns=["fortniteclient-win64-shipping.exe", "fortnite.exe"],
        rating="bronze",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        launch_args=["-nohmd", "-nosplash"],
        notes="Ядерные античиты EasyAntiCheat / BattlEye блокируют онлайн-матчи под Wine/macOS. Запуск возможен только в целях проверки клиента или через облачный гейминг.",
    ),
    GameFix(
        id="rust",
        title="Rust",
        exe_patterns=["rustclient.exe", "rust.exe"],
        rating="bronze",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2022"],
        launch_args=["-force-d3d11"],
        notes="Официальные серверы с EasyAntiCheat недоступны под Wine. Возможна игра только на серверах без EAC либо нативная сборка.",
    ),
    GameFix(
        id="teardown",
        title="Teardown",
        exe_patterns=["teardown.exe"],
        rating="gold",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2022"],
        notes="Использует OpenGL/DX11; рекомендуется DXMT (Apple Silicon) или DXVK (Hackintosh).",
    ),
    GameFix(
        id="peak",
        title="PEAK",
        exe_patterns=["peak.exe"],
        rating="silver",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2022"],
        notes="Попробуйте DXMT на Apple Silicon или DXVK-macOS на Hackintosh.",
    ),
    GameFix(
        id="hello-neighbor",
        title="Hello Neighbor",
        exe_patterns=["helloneighbor-win64-shipping.exe", "helloneighbor.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019"],
        notes="Unreal Engine 4 (DX11) отлично работает через DXMT.",
    ),
    GameFix(
        id="csgo",
        title="Counter-Strike: Global Offensive",
        exe_patterns=["csgo.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        launch_args=["-novid", "-nojoy"],
        notes="Legacy-клиент CS:GO (DX9/DX11) хорошо запускается через DXVK-macOS.",
    ),
    GameFix(
        id="grapples-galore",
        title="Grapples Galore",
        exe_patterns=["grapplesgalore.exe"],
        rating="gold",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Лёгкая Unity-игра, хорошо работает на DXMT и DXVK.",
    ),
    GameFix(
        id="where-winds-meet",
        title="Where Winds Meet",
        exe_patterns=["wherewindsmeet.exe"],
        rating="silver",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="На Apple Silicon рекомендуется D3DMetal (DX12); проверьте ограничения античита.",
    ),
    GameFix(
        id="ultimate-custom-night",
        title="Ultimate Custom Night",
        exe_patterns=["ultimate custom night.exe", "ucn.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="2D-игра на Clickteam Fusion — стабильно работает даже через WineD3D.",
    ),
    GameFix(
        id="hello-neighbor-alpha-2",
        title="Hello Neighbor Alpha 2",
        exe_patterns=["hn_alpha2.exe", "alpha2.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019"],
        notes="Ранний билд UE4, плавно работает через DXMT.",
    ),
    GameFix(
        id="hello-neighbor-2-alpha-1-5",
        title="Hello Neighbor 2 Alpha 1.5",
        exe_patterns=["helloneighbor2-win64-shipping.exe", "helloneighbor2.exe"],
        rating="gold",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2022"],
        notes="UE4 DX11 — оптимален бэкенд DXMT с MSync.",
    ),
    GameFix(
        id="hello-neighbor-alpha-1",
        title="Hello Neighbor Alpha 1",
        exe_patterns=["hn_alpha1.exe", "alpha1.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019"],
        notes="Ранний билд UE4, плавно работает через DXMT.",
    ),
    GameFix(
        id="aion-2",
        title="AION 2",
        exe_patterns=["aion2.exe"],
        rating="bronze",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="MMORPG на UE5: возможны ограничения античита и требования к D3DMetal (macOS 14+).",
    ),
    GameFix(
        id="apex-legends",
        title="Apex Legends",
        exe_patterns=["r5apex.exe", "r5apex_dx12.exe"],
        rating="bronze",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2022"],
        notes="Ядерный античит EasyAntiCheat блокирует онлайн-матчи под Wine/macOS. Используйте GeForce NOW или Windows.",
    ),
    GameFix(
        id="hello-neighbor-pre-alpha",
        title="Hello Neighbor Pre-Alpha",
        exe_patterns=["hn_prealpha.exe", "prealpha.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2019"],
        notes="Ранний билд UE4, плавно работает через DXMT.",
    ),
    GameFix(
        id="once-human",
        title="Once Human",
        exe_patterns=["once_human.exe", "oncehuman.exe"],
        rating="silver",
        recommended_backend="d3dmetal",
        hackintosh_backend="wine",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="На Apple Silicon используйте D3DMetal; возможны ограничения античита в онлайне.",
    ),
    GameFix(
        id="world-of-tanks",
        title="World of Tanks",
        exe_patterns=["worldoftanks.exe"],
        rating="gold",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2022", "d3dcompiler_47"],
        notes="Стабильно работает на DX11 через DXMT (Apple Silicon) или DXVK (Hackintosh).",
    ),
    GameFix(
        id="pony-island",
        title="Pony Island",
        exe_patterns=["ponyisland.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Лёгкая Unity 2D-игра, отлично работает на любом железе.",
    ),
    GameFix(
        id="graveyard-keeper",
        title="Graveyard Keeper",
        exe_patterns=["graveyard keeper.exe", "graveyardkeeper.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Стабильные 60 FPS через DXMT и DXVK.",
    ),
    GameFix(
        id="house-flipper",
        title="House Flipper",
        exe_patterns=["houseflipper.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2019"],
        notes="Unity DX11 — хорошо идёт через DXMT.",
    ),
    GameFix(
        id="thief-gold",
        title="Thief Gold",
        exe_patterns=["thief.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Классическая игра: для старого Direct3D используйте DXVK-macOS или WineD3D.",
    ),
    GameFix(
        id="amazing-american-circus",
        title="The Amazing American Circus",
        exe_patterns=["the amazing american circus.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Карточная игра с минимальной нагрузкой на GPU.",
    ),
    GameFix(
        id="counter-strike-source",
        title="Counter-Strike: Source",
        exe_patterns=["cstrike_win64.exe", "css.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        launch_args=["-novid", "-nojoy"],
        notes="Отлично работает через DXVK-macOS (Source Engine DX9).",
    ),
    GameFix(
        id="16bit-trader",
        title="16bit Trader",
        exe_patterns=["16bit trader.exe", "16bittrader.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Лёгкая 2D-стратегия, запускается без доп. фиксов.",
    ),
    GameFix(
        id="tomb-raider-chronicles",
        title="Tomb Raider: Chronicles (2000)",
        exe_patterns=["pctomb5.exe"],
        rating="gold",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Классическая DX7/8-игра: стабильнее всего через WineD3D.",
    ),
    GameFix(
        id="garrys-mod",
        title="Garry's Mod",
        exe_patterns=["gmod.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        launch_args=["-novid", "-nojoy"],
        notes="Отличный FPS на 64-битной ветке через DXVK-macOS + MSync.",
    ),
    GameFix(
        id="idle-champions",
        title="Idle Champions of the Forgotten Realms",
        exe_patterns=["idledragons.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Unity-игра, низкое потребление GPU.",
    ),
    GameFix(
        id="bongo-cat",
        title="Bongo Cat",
        exe_patterns=["bongo cat.exe", "bongocat.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Минимальные системные требования.",
    ),
    GameFix(
        id="the-red-solstice",
        title="The Red Solstice",
        exe_patterns=["theredsolstice.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015"],
        notes="Рекомендуется DXVK-macOS и пресет balanced.",
    ),
    GameFix(
        id="mortal-kombat-komplete",
        title="Mortal Kombat Komplete Edition",
        exe_patterns=["mkke.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015", "d3dcompiler_47"],
        notes="DX9-файтинг: стабильные 60 FPS через DXVK-macOS.",
    ),
    GameFix(
        id="clicker-heroes",
        title="Clicker Heroes",
        exe_patterns=["clicker heroes.exe", "clickerheroes.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Работает на любом железе через WineD3D.",
    ),
    GameFix(
        id="team-fortress-2",
        title="Team Fortress 2",
        exe_patterns=["tf_win64.exe", "tf2.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        launch_args=["-novid", "-nojoy"],
        notes="64-битный клиент TF2 стабилен на DXVK-macOS с MSync.",
    ),
    GameFix(
        id="binary-domain",
        title="Binary Domain",
        exe_patterns=["binarydomain.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015"],
        notes="Шутер на DX9 — используйте DXVK-macOS.",
    ),
    GameFix(
        id="mountain",
        title="Mountain",
        exe_patterns=["mountain.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Минимальная нагрузка, отлично работает на встроенном WineD3D.",
    ),
    GameFix(
        id="mad-max",
        title="Mad Max",
        exe_patterns=["madmax.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxmt",
        winetricks=["vcrun2015", "d3dcompiler_47"],
        notes="Отлично оптимизированная DX11-игра — плавный FPS на DXMT.",
    ),
    GameFix(
        id="stalker-clear-sky",
        title="S.T.A.L.K.E.R.: Clear Sky",
        exe_patterns=["xrengine.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["d3dcompiler_47", "vcrun2015"],
        notes="Используйте статическое или DX10-освещение через DXVK-macOS.",
    ),
    GameFix(
        id="witcher-1-ee",
        title="The Witcher: Enhanced Edition",
        exe_patterns=["witcher.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["d3dx9"],
        notes="DX9-классика, стабильно работает через DXVK-macOS.",
    ),
    GameFix(
        id="007-legends",
        title="007 Legends",
        exe_patterns=["007legends.exe"],
        rating="silver",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015", "d3dx9"],
        notes="Рекомендуется DXVK-macOS (DX9).",
    ),
    GameFix(
        id="base-defense",
        title="Base Defense",
        exe_patterns=["basedefense.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="Лёгкая инди-игра, работает без доп. настроек.",
    ),
    GameFix(
        id="double-action-boogaloo",
        title="Double Action: Boogaloo",
        exe_patterns=["doubleaction.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        launch_args=["-novid"],
        notes="Source Engine игра — используйте DXVK-macOS.",
    ),
    GameFix(
        id="world-of-guns",
        title="World of Guns: Gun Disassembly",
        exe_patterns=["disassembly.exe", "worldofguns.exe"],
        rating="platinum",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes="Unity-проект с хорошей совместимостью на DXMT и DXVK.",
    ),
    GameFix(
        id="orion-prelude",
        title="ORION: Prelude",
        exe_patterns=["oriongame.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015"],
        notes="Unreal Engine 3 (DX9) — оптимален DXVK-macOS.",
    ),
    GameFix(
        id="red-faction-guerrilla",
        title="Red Faction: Guerrilla Steam Edition",
        exe_patterns=["rfg.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015", "d3dcompiler_47"],
        notes="Стабильно работает через DXVK-macOS.",
    ),
    GameFix(
        id="brutal-legend",
        title="Brütal Legend",
        exe_patterns=["brutallegend.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Плавно идёт через DXVK-macOS с MSync.",
    ),
    GameFix(
        id="painkiller-black",
        title="Painkiller: Black Edition",
        exe_patterns=["painkiller.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Классический DX9-шутер — отлично работает через DXVK-macOS.",
    ),
    GameFix(
        id="assassins-creed-brotherhood",
        title="Assassin's Creed Brotherhood",
        exe_patterns=["acbsp.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015", "d3dx9"],
        notes="Рекомендуется DXVK-macOS (DX9) и MSync.",
    ),
    GameFix(
        id="serious-sam-hd-tse",
        title="Serious Sam HD: The Second Encounter",
        exe_patterns=["samhd_tse.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Отлично работает через DXVK-macOS.",
    ),
    GameFix(
        id="lego-worlds",
        title="LEGO Worlds",
        exe_patterns=["lego_worlds_dx11.exe", "lego_worlds.exe"],
        rating="gold",
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015", "d3dcompiler_47"],
        notes="Используйте DX11-бинарник (`lego_worlds_dx11.exe`) с DXMT.",
    ),
    GameFix(
        id="dead-island-epidemic",
        title="Dead Island: Epidemic",
        exe_patterns=["deadislandepidemic.exe"],
        rating="bronze",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Официальные серверы игры закрыты; профиль оставлен для архивной совместимости.",
    ),
    GameFix(
        id="realrtcw",
        title="RealRTCW",
        exe_patterns=["realrtcw.x64.exe", "realrtcw.exe"],
        rating="platinum",
        recommended_backend="wined3d",
        hackintosh_backend="wined3d",
        notes="OpenGL-мод Return to Castle Wolfenstein — отлично работает через WineD3D.",
    ),
    GameFix(
        id="postal-2",
        title="POSTAL 2",
        exe_patterns=["postal2.exe"],
        rating="platinum",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        notes="Классическая игра на UE2 — высокий FPS на DXVK-macOS.",
    ),
    GameFix(
        id="fear-3",
        title="F.E.A.R. 3",
        exe_patterns=["f.e.a.r. 3.exe", "fear3.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["vcrun2015", "d3dcompiler_47"],
        notes="Хорошо работает на DX9/DX11 через DXVK-macOS.",
    ),
    GameFix(
        id="overlord-2",
        title="Overlord II",
        exe_patterns=["overlord2.exe"],
        rating="gold",
        recommended_backend="dxvk",
        hackintosh_backend="dxvk",
        winetricks=["d3dx9"],
        notes="Классическая DX9-игра — стабильна через DXVK-macOS.",
    ),
]


def match_game_fix(exe_path_or_name: str, title: Optional[str] = None) -> Optional[GameFix]:
    """An exact filename beats a title. Never apply a fix to an arbitrary substring."""
    target = Path(exe_path_or_name.replace("\\", "/")).name.casefold()
    if target in _BY_EXE:
        return _BY_EXE[target]
    for name in (title, target):
        key = (name or "").strip().casefold()
        if key in _BY_TITLE:
            return _BY_TITLE[key]
        if key in _ALIASES:
            return _BY_TITLE[_ALIASES[key]]
    return None


# Only unambiguous aliases. In particular, the stem of steam.exe must not
# match a game's "Steam Edition" subtitle.
_ALIASES = {
    "skyrim": "skyrim-se", "skyrim se": "skyrim-se", "the witcher 3": "witcher-3",
    "witcher 3": "witcher-3", "cs 2": "cs2", "gta v": "gta-v", "gta 5": "gta-v",
}
_BY_EXE = {exe.casefold(): f for f in BUILTIN_FIXES for exe in f.exe_patterns}
_BY_TITLE = {key.casefold(): f for f in BUILTIN_FIXES for key in (f.id, f.title)}


def is_windows_path(value: str) -> bool:
    return bool(re.match(r"^[a-zA-Z]:[\\/]", value)) and not Path(value).is_absolute()


def normalize_target(value: str) -> str:
    """Keep Wine drive names intact and resolve host paths before changing cwd."""
    if is_windows_path(value) or value.startswith("\\\\"):
        return value
    return str(Path(value).expanduser().absolute())


def search_fixes(query: str = "") -> List[GameFix]:
    q = (query or "").strip().lower()
    if not q:
        return list(BUILTIN_FIXES)
    return [
        fix
        for fix in BUILTIN_FIXES
        if q in fix.title.lower()
        or q in fix.id.lower()
        or any(q in p.lower() for p in fix.exe_patterns)
        or q in fix.rating.lower()
    ]


def load_library(paths: Optional[Paths] = None) -> List[LibraryGame]:
    paths = paths or get_paths()
    if not paths.games_file.exists():
        return []
    try:
        raw = json.loads(paths.games_file.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [LibraryGame.from_dict(item) for item in raw if isinstance(item, dict)]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def save_library(games: List[LibraryGame], paths: Optional[Paths] = None) -> Path:
    paths = (paths or get_paths()).ensure()
    paths.games_file.write_text(
        json.dumps([g.to_dict() for g in games], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return paths.games_file


def add_game(
    title: str,
    exe_path: str,
    prefix: str = "default",
    backend: str = "auto",
    launch_args: Optional[List[str]] = None,
    notes: str = "",
    paths: Optional[Paths] = None,
    steam_app_id: Optional[str] = None,
    steam_exe: Optional[str] = None,
    wine_path: Optional[str] = None,
) -> LibraryGame:
    """Register a Windows game in the local MAC-TONIUM library and auto-apply DB fix."""
    games = load_library(paths)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "game"
    game_id = f"{slug}-{uuid.uuid4().hex[:6]}"
    fix = match_game_fix(exe_path, title=title)

    entry = LibraryGame(
        id=game_id,
        title=title.strip(),
        exe_path=normalize_target(exe_path.strip()),
        prefix=prefix,
        backend=backend,
        launch_args=list(launch_args or (fix.launch_args if fix else [])),
        env=dict(fix.env) if fix else {},
        dll_overrides=dict(fix.dll_overrides) if fix else {},
        rating=fix.rating if fix else "unknown",
        fix_id=fix.id if fix else None,
        notes=notes or (fix.notes if fix else ""),
        steam_app_id=steam_app_id,
        steam_exe=steam_exe,
        wine_path=str(Path(wine_path).expanduser().absolute()) if wine_path else None,
    )
    games.append(entry)
    save_library(games, paths)
    return entry


def remove_game(game_id: str, paths: Optional[Paths] = None) -> bool:
    games = load_library(paths)
    remaining = [g for g in games if g.id != game_id]
    if len(remaining) == len(games):
        return False
    save_library(remaining, paths)
    return True


def find_game(game_id_or_title: str, paths: Optional[Paths] = None) -> Optional[LibraryGame]:
    q = game_id_or_title.strip().lower()
    for game in load_library(paths):
        if game.id.lower() == q or game.title.lower() == q:
            return game
    return None
