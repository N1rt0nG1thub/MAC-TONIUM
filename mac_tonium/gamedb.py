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
        hackintosh_backend="dxmt",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        launch_args=["--launcher-skip"],
        notes="На Apple Silicon используйте D3DMetal (DX12). На AMD Hackintosh — DXMT с Metal 3.",
    ),
    GameFix(
        id="elden-ring",
        title="Elden Ring",
        exe_patterns=["eldenring.exe"],
        rating="gold",
        recommended_backend="d3dmetal",
        hackintosh_backend="dxvk",
        prefer_dx12=True,
        winetricks=["vcrun2022"],
        notes="Античит EasyAntiCheat требует оффлайн-режима. На Apple Silicon работает плавно через D3DMetal.",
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
        hackintosh_backend="dxvk",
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
        hackintosh_backend="dxvk",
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
        hackintosh_backend="dxvk",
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
        hackintosh_backend="dxmt",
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
        hackintosh_backend="dxvk",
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
]


def match_game_fix(exe_path_or_name: str, title: Optional[str] = None) -> Optional[GameFix]:
    """Match an executable filename or title against the built-in fixes database."""
    target = Path(exe_path_or_name.replace("\\", "/")).name.lower()
    title_low = (title or "").strip().lower()
    for fix in BUILTIN_FIXES:
        for pat in fix.exe_patterns:
            if target == pat.lower() or pat.lower() in target:
                return fix
        if title_low and (fix.id == title_low or fix.title.lower() in title_low or title_low in fix.title.lower()):
            return fix
    return None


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
) -> LibraryGame:
    """Register a Windows game in the local MAC-TONIUM library and auto-apply DB fix."""
    games = load_library(paths)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "game"
    game_id = f"{slug}-{uuid.uuid4().hex[:6]}"
    fix = match_game_fix(exe_path, title=title)

    entry = LibraryGame(
        id=game_id,
        title=title.strip(),
        exe_path=exe_path.strip(),
        prefix=prefix,
        backend=backend,
        launch_args=list(launch_args or (fix.launch_args if fix else [])),
        env=dict(fix.env) if fix else {},
        dll_overrides=dict(fix.dll_overrides) if fix else {},
        rating=fix.rating if fix else "unknown",
        fix_id=fix.id if fix else None,
        notes=notes or (fix.notes if fix else ""),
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
