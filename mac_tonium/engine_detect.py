"""Automatic game engine & DirectX heuristic detector for ANY Windows game.

Enables MAC-TONIUM to select optimal translation backends (D3DMetal / DXMT /
DXVK-macOS / WineD3D) for Steam, Epic Games Launcher, and Rockstar Games
Launcher titles even when no curated entry exists in `gamedb.py`.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List

from .pe_analyzer import PEAnalysis, analyze_pe


@dataclass
class EngineDetection:
    """Detected engine/API profile for an arbitrary Windows game directory."""

    engine: str = "unknown"
    dx_version: str = "dx11"  # "dx12" | "dx11" | "dx9" | "opengl"
    prefer_dx12: bool = False
    recommended_backend: str = "dxmt"
    hackintosh_backend: str = "dxvk"
    arch: str = "unknown"
    pe_imports: List[str] = field(default_factory=list)
    required_winetricks: List[str] = field(default_factory=list)
    auto_dll_overrides: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def detect_game_engine(game_path: str | Path, max_depth: int = 3) -> EngineDetection:
    """Inspect a local executable or install folder to infer engine and DirectX API."""
    p = Path(game_path).expanduser()
    pe: PEAnalysis = analyze_pe(p) if p.is_file() else PEAnalysis()

    if p.is_file():
        root = p.parent
        exe_low = p.name.lower()
    elif p.is_dir():
        root = p
        exe_low = ""
    else:
        return _infer_from_exe_name(p.name.lower())

    names: set[str] = set()
    if exe_low:
        names.add(exe_low)
    root_parts = len(root.parts)
    try:
        for current_root, dirs, files in os.walk(root):
            cur = Path(current_root)
            if len(cur.parts) - root_parts >= max_depth:
                dirs[:] = []
            for entry in list(dirs) + list(files):
                names.add(entry.lower())
    except OSError:
        pass

    has_dx12 = any(n in names for n in ("d3d12.dll", "d3d12core.dll", "dxil.dll")) or "dx12" in exe_low
    has_dx9 = any(n.startswith("d3dx9") or n == "d3d9.dll" for n in names)
    has_unity = "unityplayer.dll" in names or any(n.endswith("_data") for n in names)
    has_ue = "-win64-shipping.exe" in exe_low or any(n.endswith("-win64-shipping.exe") for n in names) or "ue4prereqsetup_x64.exe" in names
    has_source = any(n in names for n in ("engine2.dll", "vphysics.dll", "tier0.dll", "sourceengine.dll"))
    has_rage = any(k in exe_low for k in ("gta5", "gtav", "gtaiv", "rdr2", "rdr.exe", "maxpayne3", "lanoire"))
    has_godot = any(n.endswith(".pck") for n in names)
    has_xna = any(n in names for n in ("monobleedingedge", "xnafx40_redist.msi"))

    if pe.is_valid_pe and pe.imports:
        engine_name = pe.detected_engine or (
            "Unreal Engine" if has_ue else
            "Unity" if has_unity else
            ("Source 2" if "engine2.dll" in names else "Source") if has_source else
            "RAGE (Rockstar)" if has_rage else
            "Godot" if has_godot else
            f"DirectX {pe.dx_version.upper()}" if pe.dx_version in ("dx12", "dx11", "dx9") else
            "Generic Windows"
        )
        return EngineDetection(
            engine=engine_name,
            dx_version=pe.dx_version if pe.dx_version != "unknown" else ("dx12" if has_dx12 else "dx11"),
            prefer_dx12=(pe.dx_version == "dx12") or has_dx12,
            recommended_backend=pe.recommended_backend,
            hackintosh_backend=pe.hackintosh_backend,
            arch=pe.arch,
            pe_imports=pe.imports,
            required_winetricks=pe.required_winetricks,
            auto_dll_overrides=pe.auto_dll_overrides,
            notes=list(pe.notes),
        )

    if has_rage:
        dx = "dx12" if has_dx12 else "dx11"
        return EngineDetection(
            engine="RAGE (Rockstar)",
            dx_version=dx,
            prefer_dx12=has_dx12,
            recommended_backend="d3dmetal" if has_dx12 else "dxmt",
            hackintosh_backend="dxvk",
            notes=["Обнаружен движок Rockstar RAGE. Проверьте ограничения BattlEye/Social Club для онлайна."],
        )

    if has_ue:
        dx = "dx12" if has_dx12 else "dx11"
        return EngineDetection(
            engine="Unreal Engine",
            dx_version=dx,
            prefer_dx12=has_dx12,
            recommended_backend="d3dmetal" if has_dx12 else "dxmt",
            hackintosh_backend="dxmt" if not has_dx12 else "dxvk",
            notes=[f"Обнаружен Unreal Engine ({dx.upper()})."],
        )

    if has_unity:
        return EngineDetection(
            engine="Unity",
            dx_version="dx11",
            prefer_dx12=False,
            recommended_backend="dxmt",
            hackintosh_backend="dxvk",
            notes=["Обнаружен Unity (DX11). Отличная совместимость с DXMT и DXVK."],
        )

    if has_source:
        dx = "dx11" if "engine2.dll" in names else "dx9"
        return EngineDetection(
            engine="Source 2" if "engine2.dll" in names else "Source",
            dx_version=dx,
            prefer_dx12=False,
            recommended_backend="dxmt" if dx == "dx11" else "dxvk",
            hackintosh_backend="dxvk",
            notes=[f"Обнаружен движок Valve {'Source 2' if dx == 'dx11' else 'Source'}."],
        )

    if has_godot:
        return EngineDetection(
            engine="Godot",
            dx_version="dx11",
            prefer_dx12=False,
            recommended_backend="dxvk",
            hackintosh_backend="dxvk",
            notes=["Обнаружен движок Godot."],
        )

    if has_dx12:
        return EngineDetection(
            engine="DirectX 12",
            dx_version="dx12",
            prefer_dx12=True,
            recommended_backend="d3dmetal",
            hackintosh_backend="dxvk",
            notes=["Обнаружены библиотеки DirectX 12 — на Apple Silicon предпочтителен D3DMetal."],
        )

    if has_dx9 and not has_xna:
        return EngineDetection(
            engine="DirectX 9",
            dx_version="dx9",
            prefer_dx12=False,
            recommended_backend="dxvk",
            hackintosh_backend="dxvk",
            notes=["Обнаружен DirectX 9 — оптимален DXVK-macOS."],
        )

    return _infer_from_exe_name(exe_low)


def _infer_from_exe_name(exe_low: str) -> EngineDetection:
    if any(k in exe_low for k in ("dx12", "win64-shipping")):
        return EngineDetection(
            engine="DX12 / Unreal",
            dx_version="dx12",
            prefer_dx12=True,
            recommended_backend="d3dmetal",
            hackintosh_backend="dxvk",
            notes=["Эвристика по имени .exe: вероятно DX12/UE."],
        )
    if any(k in exe_low for k in ("gta5", "gtav", "rdr2", "maxpayne3", "lanoire")):
        return EngineDetection(
            engine="RAGE (Rockstar)",
            dx_version="dx11",
            prefer_dx12=False,
            recommended_backend="dxmt",
            hackintosh_backend="dxvk",
            notes=["Эвристика по имени .exe: игра Rockstar Games."],
        )
    return EngineDetection(
        engine="Generic Windows",
        dx_version="dx11",
        prefer_dx12=False,
        recommended_backend="dxmt",
        hackintosh_backend="dxvk",
        notes=["Универсальный профиль DX11 (DXMT на Apple Silicon, DXVK на Hackintosh)."],
    )
