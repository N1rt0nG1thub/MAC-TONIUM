"""Native Counter-Strike 2 (Source 2) support with full VAC / Steam-in-prefix & FPS optimizer (v2.8.0)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Paths, get_paths, load_config
from .fps_boost import compute_optimal_threads, compute_vram_mb
from .gamedb import add_game, find_game
from .hardware import detect_system
from .launcher import LaunchPlan, prepare_launch
from .prefixes import create_prefix, get_prefix, optimize_prefix
from .runtimes import discover_runtimes
from .shaders import prewarm_shader_cache
from .wine_manager import install_dependencies


CS2_APP_ID = "730"
CS2_PREFIX_NAME = "cs2"
CS2_REQUIRED_WINETRICKS = ("vcrun2022", "d3dcompiler_47", "corefonts")

CS2_AUTOEXEC_CFG = """// MAC-TONIUM v2.8.0 — Source 2 / CS2 macOS & Hackintosh Optimizer
fps_max 0
engine_low_latency_sleep_after_client_tick true
snd_mixahead 0.02
r_fullscreen_gamma 2.2
m_rawinput 1
"""


def find_windows_steam_in_prefix(prefix_path: Path) -> Optional[Path]:
    """Locate Windows `steam.exe` inside a Wine prefix."""
    candidates = [
        prefix_path / "drive_c" / "Program Files (x86)" / "Steam" / "steam.exe",
        prefix_path / "drive_c" / "Program Files" / "Steam" / "steam.exe",
    ]
    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    return None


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
    try:
        game_dir = cs2_exe.parents[2]
    except IndexError:
        return None
    cfg_dir = game_dir / "csgo" / "cfg"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = cfg_dir / "mac_tonium.cfg"
    cfg_file.write_text(CS2_AUTOEXEC_CFG, encoding="utf-8")
    return cfg_file


def inject_cs2_steam_launch_options(prefix_path: Path, launch_options: str) -> List[str]:
    """Inject optimal CS2 (AppID 730) LaunchOptions into Windows Steam `localconfig.vdf`."""
    steam_dir = prefix_path / "drive_c" / "Program Files (x86)" / "Steam"
    userdata = steam_dir / "userdata"
    updated: List[str] = []
    if not userdata.exists():
        return updated

    for user_dir in userdata.iterdir():
        vdf = user_dir / "config" / "localconfig.vdf"
        if not vdf.exists():
            continue
        text = vdf.read_text(encoding="utf-8", errors="ignore")
        escaped_opts = launch_options.replace('"', '\\"')
        pattern = re.compile(r'("730"\s*\{[^}]*?"LaunchOptions"\s*")[^"]*(")', re.DOTALL)
        if pattern.search(text):
            new_text = pattern.sub(rf"\g<1>{escaped_opts}\g<2>", text, count=1)
        else:
            app_pat = re.compile(r'("730"\s*\{)', re.DOTALL)
            if app_pat.search(text):
                new_text = app_pat.sub(rf'\1\n\t\t\t\t\t\t"LaunchOptions"\t\t"{escaped_opts}"', text, count=1)
            else:
                continue
        vdf.write_text(new_text, encoding="utf-8")
        updated.append(str(vdf))
    return updated


def install_cs2_deps(paths: Optional[Paths] = None, dry_run: bool = False) -> Dict[str, Any]:
    """Install required CS2 Windows dependencies (`vcrun2022`, `d3dcompiler_47`, `corefonts`)."""
    return install_dependencies(
        prefix_name=CS2_PREFIX_NAME,
        deps=list(CS2_REQUIRED_WINETRICKS),
        paths=paths,
        dry_run=dry_run,
    )


def check_cs2_readiness(
    cs2_path: Optional[str | Path] = None,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Inspect system readiness for running Counter-Strike 2 on all servers via MAC-TONIUM."""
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
    win_steam = find_windows_steam_in_prefix(Path(pfx.path)) if pfx else None
    threads = compute_optimal_threads(profile)

    return {
        "app_id": CS2_APP_ID,
        "exe_found": exe_found,
        "exe_path": str(resolved_exe) if resolved_exe else None,
        "windows_steam_in_prefix": win_steam is not None,
        "windows_steam_path": str(win_steam) if win_steam else None,
        "vac_all_servers_ready": bool(win_steam is not None and wine_ok and backend_ok),
        "recommended_backend": recommended_backend,
        "wine_installed": wine_ok,
        "backend_installed": backend_ok,
        "prefix_ready": pfx is not None,
        "prefix_name": CS2_PREFIX_NAME,
        "compiler_threads": threads,
        "vram_mb": compute_vram_mb(profile),
        "required_winetricks": list(CS2_REQUIRED_WINETRICKS),
        "launch_flags": ["-dx11", "-novid", "-nojoy", "-high", f"-threads {threads}", "+exec mac_tonium.cfg"],
        "ready": exe_found and wine_ok and backend_ok,
    }


def prepare_cs2_launch(
    cs2_path: Optional[str | Path] = None,
    offline: bool = False,
    mode: str = "steam",
    install_deps: bool = False,
    dry_run_deps: bool = True,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Prepare `cs2` prefix for all servers (VAC via Windows Steam-in-prefix, direct, or offline)."""
    paths = (paths or get_paths()).ensure()
    config = load_config(paths)
    profile = detect_system(mock=mock)

    resolved_exe = Path(cs2_path).expanduser() if cs2_path else find_cs2_install(paths)
    exe_str = str(resolved_exe) if resolved_exe else r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\cs2.exe"

    pfx = get_prefix(CS2_PREFIX_NAME, paths)
    if pfx is None:
        pfx = create_prefix(
            name=CS2_PREFIX_NAME,
            win_version="win10",
            backend="dxvk" if profile.is_hackintosh else "dxmt",
            msync=not profile.is_hackintosh,
            esync=True,
            notes="Dedicated Counter-Strike 2 (Source 2) prefix for all VAC & community servers",
            paths=paths,
        )

    vram_mb = compute_vram_mb(profile)
    opt = optimize_prefix(CS2_PREFIX_NAME, vram_mb=vram_mb, paths=paths)
    warm = prewarm_shader_cache(game_id="cs2", paths=paths)

    deps_result: Optional[Dict[str, Any]] = None
    if install_deps:
        deps_result = install_cs2_deps(paths=paths, dry_run=dry_run_deps)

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
    cs2_flags = [
        "-dx11",
        "-novid",
        "-nojoy",
        "-high",
        "-threads",
        str(threads),
        "+exec",
        "mac_tonium.cfg",
    ]
    resolved_mode = "offline" if offline else (mode or "steam").strip().lower()
    if resolved_mode == "offline":
        cs2_flags.append("-insecure")

    win_steam = find_windows_steam_in_prefix(Path(pfx.path))
    vdf_updated = inject_cs2_steam_launch_options(Path(pfx.path), " ".join(cs2_flags))

    # For official VAC servers: launch through Windows steam.exe inside the same prefix when present!
    if resolved_mode == "steam" and win_steam is not None:
        launch_target = str(win_steam)
        extra_args = ["-silent", "-no-cef-sandbox", "-applaunch", CS2_APP_ID, *cs2_flags]
    else:
        launch_target = exe_str
        extra_args = cs2_flags

    plan: LaunchPlan = prepare_launch(
        target=launch_target,
        prefix_name=CS2_PREFIX_NAME,
        backend="dxvk" if profile.is_hackintosh else "dxmt",
        extra_args=extra_args,
        paths=paths,
        config=config,
        profile=profile,
        preset="competitive",
    )
    plan.env["MACTONIUM_CS2_NATIVE"] = "1"
    plan.env["MACTONIUM_CS2_MODE"] = resolved_mode
    plan.env["SteamAppId"] = CS2_APP_ID
    plan.env["SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS"] = "0"
    plan.env["WINEMAC_CAPTURE_CURSOR"] = "1"
    plan.env["MACTONIUM_MOUSE_WARP"] = "1"
    plan.env["WINE_COREAUDIO_LATENCY"] = "10"

    return {
        "mode": resolved_mode,
        "steam_in_prefix_launch": bool(resolved_mode == "steam" and win_steam is not None),
        "vdf_updated": vdf_updated,
        "deps": deps_result,
        "readiness": check_cs2_readiness(cs2_path=resolved_exe, paths=paths, mock=mock),
        "optimized_prefix": opt,
        "prewarm": warm,
        "cfg_file": cfg_written,
        "plan": plan.to_dict(),
    }
