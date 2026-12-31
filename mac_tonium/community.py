"""Community Hub & `.mactonium` shareable preset export/import (v3.4.0)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


COMMUNITY_RECIPES: List[Dict[str, Any]] = [
    {
        "id": "cs2-m1-pro-v34",
        "title": "Counter-Strike 2 — Low Latency (+14 FPS)",
        "game": "Counter-Strike 2",
        "author": "MAC-TONIUM Team",
        "backend": "dxmt",
        "preset": "competitive",
        "metalfx": "quality",
        "fps_limit": 0,
        "tags": ["Идёт 60+ FPS на M1", "Проверено в v3.4", "Шутер"],
        "env": {"DXMT_SHADER_CACHE": "1", "WINEMAC_CAPTURE_CURSOR": "1"},
        "winetricks": ["vcrun2022", "d3dcompiler_47"],
    },
    {
        "id": "cyberpunk-amd-intel",
        "title": "Cyberpunk 2077 — Intel Mac + AMD Radeon Pro",
        "game": "Cyberpunk 2077",
        "author": "Hackintosh Community",
        "backend": "dxmt",
        "preset": "performance",
        "metalfx": "balanced",
        "fps_limit": 60,
        "tags": ["Работает на Intel + AMD", "Проверено в v3.4"],
        "env": {"DXMT_METALFX_SPATIAL_SWAPCHAIN": "1", "MACTONIUM_INTEL_MAC_AMD_OPT": "1"},
        "winetricks": ["vcrun2022", "d3dcompiler_47"],
    },
    {
        "id": "witcher3-apple-silicon",
        "title": "The Witcher 3 Next-Gen — MetalFX Ultra Quality",
        "game": "The Witcher 3: Wild Hunt",
        "author": "AppleSiliconGaming",
        "backend": "dxmt",
        "preset": "balanced",
        "metalfx": "ultra_quality",
        "fps_limit": 72,
        "tags": ["Идёт 60+ FPS на M1", "Проверено в v3.4"],
        "env": {"DXMT_METAL_UNIFIED_MEMORY": "1"},
        "winetricks": ["vcrun2019", "d3dcompiler_47"],
    },
    {
        "id": "elden-ring-offline-smooth",
        "title": "Elden Ring — Frame Pacing 2.0 (60 FPS Lock)",
        "game": "Elden Ring",
        "author": "N1rt0nG1thub",
        "backend": "d3dmetal",
        "preset": "cinema",
        "metalfx": "quality",
        "fps_limit": 60,
        "tags": ["Идёт 60+ FPS на M1", "Работает на Intel + AMD", "Проверено в v3.4"],
        "env": {"DXVK_FRAME_RATE": "60"},
        "winetricks": ["vcrun2022"],
    },
]


def get_community_recipes(tag: str = "") -> List[Dict[str, Any]]:
    """Return curated community recipes, optionally filtered by tag."""
    if not tag or tag == "all":
        return list(COMMUNITY_RECIPES)
    low = tag.strip().lower()
    return [r for r in COMMUNITY_RECIPES if any(low in t.lower() for t in r.get("tags", []))]


def export_mactonium_preset(preset_data: Dict[str, Any]) -> str:
    """Serialize a game configuration into a `.mactonium` JSON string."""
    payload = {
        "format": "mactonium-preset-v1",
        "version": "3.4.0",
        "title": str(preset_data.get("title") or "Custom Game Preset"),
        "backend": str(preset_data.get("backend") or "auto"),
        "preset": str(preset_data.get("preset") or "balanced"),
        "metalfx": str(preset_data.get("metalfx") or "quality"),
        "fps_limit": int(preset_data.get("fps_limit") or 0),
        "env": dict(preset_data.get("env") or {}),
        "winetricks": list(preset_data.get("winetricks") or []),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def import_mactonium_preset(raw_text: str) -> Dict[str, Any]:
    """Parse and validate a `.mactonium` preset file."""
    data = json.loads(raw_text)
    if not isinstance(data, dict) or data.get("format") != "mactonium-preset-v1":
        raise ValueError("Неверный формат файла .mactonium")
    return data
