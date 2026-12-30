"""Native Counter-Strike 2 (Source 2) support, auto-setup & launch optimizer (v2.8.0)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Config, Paths, get_paths, load_config
from .fps_boost import compute_optimal_threads, compute_vram_mb
from .gamedb import add_game, find_game
from .hardware import SystemProfile, detect_system
from .launcher import LaunchPlan, prepare_launch
from .prefixes import create_prefix, get_prefix, optimize_prefix
from .runtimes import discover_runtimes
from .shaders import prewarm_shader_cache


CS2_APP_ID = "730"
CS2_PREFIX_NAME = "cs2"

CS2_AUTOEXEC_CFG = """// MAC-TONIUM v2.8.0 — Source 2 / CS2 macOS & Hackintosh Optimizer
fps_max 0
engine_low_latency_sleep_after_client_tick true
snd_mixahead 0.02
r_fullscreen_gamma 2.2
"""


def find_cs2_install(paths: Optional[Paths] = None) -> Optional[Path]:
    """Locate cs2.exe across Steam libraries and MAC-TONIUM prefixes."""
    paths = paths or get_paths()
    rel = Path("steamapps") / "common" / "Counter-Strike Global Offensive" / "game" / "bin" / "win64" / "cs2.exe"

    candidates: List[Path] = [
        Path.home() / "Library" / "Application Support" / "Steam" / rel,
        Path.home() / ".local" / "share" / "Steam" / rel,
    ]
    if paths.prefixes_dir.exists():
        for pfx in paths.prefixes_dir.iterdir():
            if pfx.is_dir():
                candidates.append(pfx / "drive_c" / "Program Files (x86)" / "Steam" / rel)
                candidates.append(pfx / "drive_c" / "Program Files" / "Steam" / rel)

    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    return None


def apply_cs2_performance_config(cs2_exe: Path) -> Optional[Path]:
    """Write MAC-TONIUM Source 2 performance cfg next to cs2.exe (`game/csgo/cfg`)."""
    # cs2_exe is typically .../game/bin/win64/cs2.exe -> game_dir is parents[2]
    try:
        game_dir = cs2_exe.parents[2]
    except IndexError:
        return None
    cfg_dir = game_dir / "csgo" / "cfg"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = cfg_dir / "mac_tonium.cfg"
    cfg_file.write_text(CS2_AUTOEXEC_CFG, encoding="utf-8")
    return cfg_file


def check_cs2_readiness(
    cs2_path: Optional[str | Path] = None,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Inspect system readiness for running Counter-Strike 2 via MAC-TONIUM."""
    paths = (paths or get_paths()).ensure()
    config = load_config(paths)
    profile = detect_system(mock=mock)
    runtimes = discover_runtimes(paths, config)

    resolved_exe = Path(cs2_path).expanduser() if cs2_path else find_cs2_install(paths)
    exe_found = bool(resolved_exe and resolved_exe.exists())
    recommended_backend = "dxvk" if profile.is_hackintosh else "dxmt"

    wine_ok = bool(runtimes.get("wine") and runtimes["wine"].installed)
    backend_ok = bool(runtimes.get(recommended_backend) and runtimes[recommended_backend].installed)
    pfx = get_prefix(CS2_PREFIX_NAME, paths)

    return {
        "app_id": CS2_APP_ID,
        "exe_found": exe_found,
        "exe_path": str(resolved_exe) if resolved_exe else None,
        "recommended_backend": recommended_backend,
        "wine_installed": wine_ok,
        "backend_installed": backend_ok,
        "prefix_ready": pfx is not None,
        "prefix_name": CS2_PREFIX_NAME,
        "compiler_threads": compute_optimal_threads(profile),
        "vram_mb": compute_vram_mb(profile),
        "launch_flags": ["-dx11", "-novid", "-nojoy", "-high", f"-threads {compute_optimal_threads(profile)}", "+exec mac_tonium.cfg"],
        "ready": exe_found and wine_ok and backend_ok,
    }


def prepare_cs2_launch(
    cs2_path: Optional[str | Path] = None,
    offline: bool = False,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Create/optimize the `cs2` prefix, apply Source 2 cfg, prewarm shaders & build LaunchPlan."""
    paths = (paths or get_paths()).ensure()
    config = load_config(paths)
    profile = detect_system(mock=mock)

    resolved_exe = Path(cs2_path).expanduser() if cs2_path else find_cs2_install(paths)
    exe_str = str(resolved_exe) if resolved_exe else r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\cs2.exe"

    if get_prefix(CS2_PREFIX_NAME, paths) is None:
        create_prefix(
            name=CS2_PREFIX_NAME,
            win_version="win10",
            backend="dxvk" if profile.is_hackintosh else "dxmt",
            msync=not profile.is_hackintosh,
            esync=True,
            notes="Dedicated Counter-Strike 2 (Source 2) prefix",
            paths=paths,
        )

    vram_mb = compute_vram_mb(profile)
    opt = optimize_prefix(CS2_PREFIX_NAME, vram_mb=vram_mb, paths=paths)
    warm = prewarm_shader_cache(game_id="cs2", paths=paths)

    cfg_written: Optional[str] = None
    if resolved_exe and resolved_exe.exists():
        cfg_file = apply_cs2_performance_config(resolved_exe)
        if cfg_file:
            cfg_written = str(cfg_file)

    if find_game("Counter-Strike 2", paths) is None:
        add_game(
            title="Counter-Strike 2",
            exe_path=exe_str,
            prefix=CS2_PREFIX_NAME,
            backend="dxvk" if profile.is_hackintosh else "dxmt",
            paths=paths,
        )

    threads = compute_optimal_threads(profile)
    extra_args = [
        "-dx11",
        "-novid",
        "-nojoy",
        "-high",
        "-threads",
        str(threads),
        "+exec",
        "mac_tonium.cfg",
    ]
    if offline:
        extra_args.append("-insecure")

    plan: LaunchPlan = prepare_launch(
        target=exe_str,
        prefix_name=CS2_PREFIX_NAME,
        backend="dxvk" if profile.is_hackintosh else "dxmt",
        extra_args=extra_args,
        paths=paths,
        config=config,
        profile=profile,
        preset="competitive",
    )
    plan.env["MACTONIUM_CS2_NATIVE"] = "1"
    plan.env["SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS"] = "0"

    return {
        "readiness": check_cs2_readiness(cs2_path=resolved_exe, paths=paths, mock=mock),
        "optimized_prefix": opt,
        "prewarm": warm,
        "cfg_file": cfg_written,
        "plan": plan.to_dict(),
    }
