"""Pre-launch anti-cheat detection & compatibility advisor for MAC-TONIUM.

MAC-TONIUM never bypasses or modifies anti-cheat software. This module inspects
game metadata and local install directories to warn users before launch when
kernel-level anti-cheat prevents online play under Wine/macOS, and suggests
legitimate alternatives (offline/no-EAC servers or cloud gaming).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


# Signature substrings checked against filenames / subdirectories in a game root.
ANTICHEAT_SIGNATURES: Dict[str, tuple[str, str]] = {
    "easyanticheat": ("EasyAntiCheat", "blocked"),
    "eaclauncher.exe": ("EasyAntiCheat", "blocked"),
    "easyanticheat_eos.exe": ("EasyAntiCheat (EOS)", "blocked"),
    "battleye": ("BattlEye", "blocked"),
    "beservice.exe": ("BattlEye", "blocked"),
    "beclient_x64.dll": ("BattlEye", "blocked"),
    "vgk.sys": ("Riot Vanguard", "blocked"),
    "vgc.exe": ("Riot Vanguard", "blocked"),
    "ricochet": ("RICOCHET Anti-Cheat", "blocked"),
    "randgrid.sys": ("RICOCHET Anti-Cheat", "blocked"),
    "xigncode": ("XIGNCODE3", "blocked"),
    "nprotect": ("nProtect GameGuard", "blocked"),
}

# Known game compatibility profiles for online / anti-cheat status under Wine/macOS.
KNOWN_ANTICHEAT_PROFILES: Dict[str, Dict[str, object]] = {
    "fortnite": {
        "name": "EasyAntiCheat / BattlEye",
        "status": "blocked",
        "offline_supported": False,
        "summary": "Ядерные античиты Epic блокируют онлайн-матчи Fortnite под Wine/macOS.",
        "recommendations": [
            "Для полноценной игры на macOS используйте облачный гейминг (например, GeForce NOW).",
            "Либо запускайте Fortnite нативно на Windows / поддерживаемой платформе.",
        ],
    },
    "rust": {
        "name": "EasyAntiCheat",
        "status": "partial",
        "offline_supported": True,
        "summary": "Официальные серверы Rust с EasyAntiCheat недоступны под Wine/macOS.",
        "recommendations": [
            "Под Wine/DXMT можно подключаться только к серверам без EAC (no-EAC / локальные серверы).",
            "Для официальных серверов используйте Windows или облачный гейминг (GeForce NOW).",
        ],
    },
    "cs2": {
        "name": "VAC (Valve Anti-Cheat)",
        "status": "partial",
        "offline_supported": True,
        "summary": "CS2 запускается как Windows-сборка через Wine/DXMT/DXVK в режиме Steam-in-Prefix (`mac-tonium cs2 --prepare --run`). Серверы сообщества и локальные/бот-матчи работают стабильно, но на части жёстких официальных VAC-серверов возможны ошибки верификации сессии.",
        "recommendations": [
            "Используйте `mac-tonium cs2 --prepare --install-deps --run` (Windows Steam внутри префикса `cs2` + DXMT на Apple Silicon или DXVK на Hackintosh).",
            "Для игры с ботами и локальных/community-серверов без VAC используйте `--offline` (`-insecure`).",
        ],
    },
    "elden-ring": {
        "name": "EasyAntiCheat",
        "status": "partial",
        "offline_supported": True,
        "summary": "EasyAntiCheat ограничивает онлайн-режим Elden Ring под Wine/macOS.",
        "recommendations": [
            "Сюжетный/офлайн режим работает стабильно через D3DMetal (Apple Silicon) или DXVK (Hackintosh).",
        ],
    },
    "gta-v": {
        "name": "BattlEye",
        "status": "partial",
        "offline_supported": True,
        "summary": "BattlEye ограничивает GTA Online под Wine/macOS.",
        "recommendations": [
            "Одиночная кампания работает стабильно через DXMT / DXVK.",
        ],
    },
    "apex-legends": {
        "name": "EasyAntiCheat",
        "status": "blocked",
        "offline_supported": False,
        "summary": "EasyAntiCheat блокирует запуск онлайн-матчей Apex Legends под Wine/macOS.",
        "recommendations": [
            "Для игры на macOS используйте облачный гейминг (например, GeForce NOW) либо Windows.",
        ],
    },
    "gta-v-enhanced": {
        "name": "BattlEye",
        "status": "partial",
        "offline_supported": True,
        "summary": "BattlEye ограничивает GTA Online в GTA V Enhanced под Wine/macOS.",
        "recommendations": [
            "Сюжетный режим работает с D3DMetal (Apple Silicon) или DXVK (Hackintosh).",
        ],
    },
    "fall-guys": {
        "name": "EasyAntiCheat",
        "status": "blocked",
        "offline_supported": False,
        "summary": "EasyAntiCheat блокирует онлайн-матчи Fall Guys под Wine/macOS.",
        "recommendations": [
            "Используйте облачный гейминг (GeForce NOW) или Windows.",
        ],
    },
    "dead-by-daylight": {
        "name": "EasyAntiCheat",
        "status": "blocked",
        "offline_supported": False,
        "summary": "EasyAntiCheat блокирует онлайн-матчи Dead by Daylight под Wine/macOS.",
        "recommendations": [
            "Используйте облачный гейминг (GeForce NOW) или Windows.",
        ],
    },
    "genshin-impact": {
        "name": "HoYoProtect (kernel AC)",
        "status": "blocked",
        "offline_supported": False,
        "summary": "Ядерный античит HoYoProtect ограничивает запуск Windows-клиента Genshin Impact под Wine.",
        "recommendations": [
            "На Apple Silicon/macOS используйте официальную iOS/облачную версию или GeForce NOW.",
        ],
    },
}


@dataclass
class AntiCheatReport:
    """Result of scanning a game path / known ID for anti-cheat constraints."""

    status: str = "clear"  # "clear" | "partial" | "blocked"
    anti_cheat: Optional[str] = None
    offline_supported: bool = True
    detected_files: List[str] = field(default_factory=list)
    summary: str = "Признаки несовместимого античита не обнаружены."
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def scan_game_dir_for_anticheat(game_path: str | Path, max_depth: int = 3) -> List[tuple[str, str, str]]:
    """Scan a local game directory (bounded depth) for anti-cheat artifacts.

    Returns list of `(relative_path, anti_cheat_name, severity)`.
    """
    p = Path(game_path).expanduser()
    if p.is_file():
        root = p.parent
    elif p.is_dir():
        root = p
    else:
        return []

    hits: List[tuple[str, str, str]] = []
    seen = set()
    root_parts = len(root.parts)

    try:
        for current_root, dirs, files in __import__("os").walk(root):
            cur = Path(current_root)
            depth = len(cur.parts) - root_parts
            if depth >= max_depth:
                dirs[:] = []

            for name in list(dirs) + list(files):
                low = name.lower()
                for sig, (ac_name, severity) in ANTICHEAT_SIGNATURES.items():
                    if sig in low:
                        rel = str((cur / name).relative_to(root))
                        key = (ac_name, rel.lower())
                        if key not in seen:
                            seen.add(key)
                            hits.append((rel, ac_name, severity))
                        break
    except OSError:
        return hits

    return hits


def check_game_anticheat(
    exe_path_or_target: str,
    fix_id: Optional[str] = None,
) -> AntiCheatReport:
    """Return an honest pre-launch anti-cheat report for a game target or folder."""
    known_key = (fix_id or "").strip().lower()
    if known_key in KNOWN_ANTICHEAT_PROFILES:
        meta = KNOWN_ANTICHEAT_PROFILES[known_key]
        hits = scan_game_dir_for_anticheat(exe_path_or_target)
        return AntiCheatReport(
            status=str(meta["status"]),
            anti_cheat=str(meta["name"]),
            offline_supported=bool(meta["offline_supported"]),
            detected_files=[h[0] for h in hits],
            summary=str(meta["summary"]),
            recommendations=list(meta["recommendations"]),  # type: ignore[arg-type]
        )

    hits = scan_game_dir_for_anticheat(exe_path_or_target)
    if hits:
        ac_names = sorted({h[1] for h in hits})
        return AntiCheatReport(
            status="blocked",
            anti_cheat=", ".join(ac_names),
            offline_supported=False,
            detected_files=[h[0] for h in hits],
            summary=f"В папке игры обнаружен античит: {', '.join(ac_names)}. Онлайн-режим может быть заблокирован под Wine/macOS.",
            recommendations=[
                "Проверьте, есть ли у игры официальный офлайн-режим или серверы без античита.",
                "Для онлайн-матчей с ядерным античитом используйте Windows или облачный гейминг (например, GeForce NOW).",
            ],
        )

    return AntiCheatReport()
