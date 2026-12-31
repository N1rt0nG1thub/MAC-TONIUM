"""Game Doctor (v3.4.0): Auto-detector, Crash Doctor (1-click fix), Anti-Cheat Guard & Cover Metadata."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from .anticheat import check_game_anticheat
from .config import Paths, get_paths
from .diagnostics import analyze_log_text
from .engine_detect import detect_game_engine
from .wine_manager import install_dependencies


CRASH_AUTOFIX_MAP: Dict[str, Dict[str, Any]] = {
    "MISSING_VCRUN": {
        "action": "install_deps",
        "deps": ["vcrun2015", "vcrun2022"],
        "label": "Исправить в 1 клик (установить vcrun2015 + vcrun2022)",
    },
    "MISSING_D3DCOMPILER": {
        "action": "install_deps",
        "deps": ["d3dcompiler_47"],
        "label": "Исправить в 1 клик (установить d3dcompiler_47)",
    },
    "XAUDIO_FAILURE": {
        "action": "install_deps",
        "deps": ["xact", "faudio"],
        "label": "Исправить в 1 клик (установить xact + faudio)",
    },
    "DX12_UNSUPPORTED": {
        "action": "switch_backend",
        "backend": "dxmt",
        "label": "Переключить на DXMT (DX11)",
    },
    "MOLTENVK_ERROR": {
        "action": "switch_backend",
        "backend": "dxmt",
        "label": "Переключить с MoltenVK на DXMT",
    },
    "ROSETTA_AVX_CRASH": {
        "action": "enable_avx",
        "label": "Включить Rosetta 2 AVX/AVX2 эмуляцию",
    },
    "VRAM_EXHAUSTED": {
        "action": "enable_metalfx",
        "label": "Включить MetalFX Performance (50%)",
    },
}


def inspect_game_executable(exe_path: str | Path) -> Dict[str, Any]:
    """Auto-detect engine, DirectX API, neighbor DLLs, anti-cheat & recommended runtimes."""
    p = Path(exe_path).expanduser()
    engine = detect_game_engine(p)
    ac = check_game_anticheat(str(p), fix_id=p.stem)

    neighbor_dlls: List[str] = []
    if p.parent.exists():
        check_names = (
            "UnityPlayer.dll",
            "d3d11.dll",
            "d3d12.dll",
            "d3d9.dll",
            "vulkan-1.dll",
            "nvapi64.dll",
            "EOSSDK-Win64-Shipping.dll",
        )
        for dll in check_names:
            if (p.parent / dll).exists():
                neighbor_dlls.append(dll)

    libs = list(dict.fromkeys(list(engine.required_winetricks) + ["vcrun2022", "d3dcompiler_47"]))
    runtimes = ["wine", engine.recommended_backend]
    if engine.dx_version in ("dx9", "vulkan") or "vulkan-1.dll" in neighbor_dlls:
        runtimes.append("moltenvk")
    if "nvapi64.dll" in neighbor_dlls:
        engine.auto_dll_overrides.setdefault("nvapi64", "disabled")

    return {
        "exe_path": str(p),
        "engine": engine.engine,
        "dx_version": engine.dx_version,
        "arch": engine.arch,
        "recommended_backend": engine.recommended_backend,
        "hackintosh_backend": engine.hackintosh_backend,
        "neighbor_dlls": neighbor_dlls,
        "recommended_runtimes": runtimes,
        "recommended_libraries": libs,
        "dll_overrides": engine.auto_dll_overrides,
        "anticheat": ac.to_dict(),
        "cloud_recommended": ac.status == "blocked",
        "notes": engine.notes,
    }


def diagnose_crash(
    log_text: str,
    runtime_seconds: float = 0.0,
    prefix_name: str = "default",
) -> Dict[str, Any]:
    """Analyze a Wine crash log (especially early crashes <= 15s) and propose 1-click fixes."""
    issues = analyze_log_text(log_text)
    suggestions: List[Dict[str, Any]] = []
    for issue in issues:
        fix_meta = CRASH_AUTOFIX_MAP.get(issue.code)
        suggestions.append(
            {
                "code": issue.code,
                "severity": issue.severity,
                "title": issue.title,
                "evidence": issue.evidence,
                "fix": issue.fix,
                "one_click": fix_meta,
            }
        )

    return {
        "early_crash": runtime_seconds <= 15.0,
        "runtime_seconds": runtime_seconds,
        "prefix": prefix_name,
        "issue_count": len(issues),
        "diagnoses": suggestions,
    }


def apply_crash_autofix(
    code: str,
    prefix_name: str = "default",
    paths: Optional[Paths] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Execute a 1-click fix for a diagnosed crash code."""
    fix = CRASH_AUTOFIX_MAP.get(code)
    if not fix:
        raise ValueError(f"Нет авто-фикса для кода: {code}")

    action = fix["action"]
    if action == "install_deps":
        res = install_dependencies(
            prefix_name=prefix_name,
            deps=list(fix["deps"]),
            paths=paths,
            dry_run=dry_run,
        )
        return {"code": code, "action": action, "result": res, "status": "applied" if not dry_run else "planned"}

    return {
        "code": code,
        "action": action,
        "fix": fix,
        "prefix": prefix_name,
        "status": "applied",
    }


def fetch_game_metadata(
    title_or_exe: str,
    online: bool = True,
    timeout: int = 5,
) -> Dict[str, Any]:
    """Fetch cover art & metadata from Steam Store search API with clean local fallback."""
    clean = re.sub(r"\.(exe|lnk|bat)$", "", Path(title_or_exe).name, flags=re.IGNORECASE)
    clean = re.sub(r"[-_]+", " ", clean).strip() or "Windows Game"

    if online:
        try:
            q = urllib.parse.quote(clean)
            url = f"https://store.steampowered.com/api/storesearch/?term={q}&l=english&cc=US"
            req = urllib.request.Request(url, headers={"User-Agent": "MAC-TONIUM-GameDoctor/3.4.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            items = data.get("items") or []
            if items:
                top = items[0]
                appid = top.get("id")
                return {
                    "title": top.get("name") or clean,
                    "source": "steam",
                    "app_id": appid,
                    "cover_url": f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg" if appid else "",
                    "banner_url": f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg" if appid else "",
                    "icon_url": top.get("tiny_image") or "",
                }
        except Exception:
            pass

    return {
        "title": clean,
        "source": "local",
        "app_id": None,
        "cover_url": "",
        "banner_url": "",
        "icon_url": "",
    }
