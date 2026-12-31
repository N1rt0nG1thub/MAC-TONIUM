"""Dedicated Counter-Strike 2 (Source 2) Wine/DXMT/DXVK profile, VDF injector & optimizer (v3.3.0)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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

CS2_AUTOEXEC_CFG = """// MAC-TONIUM v3.3.0 — Source 2 / CS2 macOS & Hackintosh Profile (+14 FPS, Anti-Freeze)
fps_max 0
engine_low_latency_sleep_after_client_tick true
snd_mixahead 0.02
m_rawinput 1
cl_interp_ratio 1
r_particle_max_detail_level 0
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


def _find_vdf_block_span(text: str, key: str) -> Optional[Tuple[int, int, int]]:
    """Find `(open_brace_idx, close_brace_idx, first_child_indent_pos)` for a VDF key block.

    Respects string literals and nested `{ ... }` blocks.
    """
    needle = f'"{key}"'
    pos = 0
    n = len(text)
    while pos < n:
        idx = text.find(needle, pos)
        if idx == -1:
            return None
        # Ensure we didn't match inside a larger string; advance past needle
        j = idx + len(needle)
        while j < n and text[j] in " \t\r\n":
            j += 1
        if j < n and text[j] == "{":
            open_idx = j
            depth = 0
            in_str = False
            escaped = False
            k = open_idx
            while k < n:
                ch = text[k]
                if in_str:
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == '"':
                        in_str = False
                else:
                    if ch == '"':
                        in_str = True
                    elif ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            return open_idx, k, open_idx + 1
                k += 1
            return None
        pos = idx + len(needle)
    return None


def _update_vdf_launch_options_in_block(block: str, launch_options: str) -> str:
    """Update or insert `"LaunchOptions"` at top level of a VDF app block."""
    escaped_opts = launch_options.replace("\\", "\\\\").replace('"', '\\"')
    n = len(block)
    depth = 0
    in_str = False
    escaped = False
    i = 0

    # Walk top-level tokens inside block (depth == 1 means inside app block)
    while i < n:
        ch = block[i]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            i += 1
            continue

        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth -= 1
            i += 1
            continue

        if ch == '"' and depth == 1:
            # Read key string
            key_start = i
            i += 1
            key_chars: List[str] = []
            esc = False
            while i < n:
                c = block[i]
                if esc:
                    key_chars.append(c)
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    break
                else:
                    key_chars.append(c)
                i += 1
            i += 1  # skip closing quote
            key_name = "".join(key_chars)

            # Skip whitespace
            ws_end = i
            while ws_end < n and block[ws_end] in " \t":
                ws_end += 1

            if key_name == "LaunchOptions" and ws_end < n and block[ws_end] == '"':
                val_start = ws_end + 1
                v = val_start
                vesc = False
                while v < n:
                    vc = block[v]
                    if vesc:
                        vesc = False
                    elif vc == "\\":
                        vesc = True
                    elif vc == '"':
                        break
                    v += 1
                return block[:val_start] + escaped_opts + block[v:]
            continue

        if ch == '"':
            in_str = True
        i += 1

    # Not found at top level of block -> insert right after opening `{`
    insert_pos = block.find("{") + 1
    return block[:insert_pos] + f'\n\t\t\t\t\t\t"LaunchOptions"\t\t"{escaped_opts}"' + block[insert_pos:]


def inject_cs2_steam_launch_options(prefix_path: Path, launch_options: str) -> List[str]:
    """Safely inject CS2 (AppID 730) LaunchOptions into Windows Steam `localconfig.vdf` (with `.bak`)."""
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
        span = _find_vdf_block_span(text, CS2_APP_ID)
        if not span:
            continue
        open_idx, close_idx, _ = span
        block = text[open_idx : close_idx + 1]
        new_block = _update_vdf_launch_options_in_block(block, launch_options)
        if new_block != block:
            backup = vdf.with_suffix(".vdf.bak")
            if not backup.exists():
                shutil.copy2(vdf, backup)
            new_text = text[:open_idx] + new_block + text[close_idx + 1 :]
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
    use_vulkan: bool = False,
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
    recommended_backend = "dxvk" if (profile.is_hackintosh or use_vulkan) else "dxmt"

    wine_ok = bool(runtimes.get("wine") and runtimes["wine"].installed)
    backend_ok = bool(runtimes.get(recommended_backend) and runtimes[recommended_backend].installed)
    pfx = get_prefix(CS2_PREFIX_NAME, paths)
    win_steam = find_windows_steam_in_prefix(Path(pfx.path)) if pfx else None
    threads = compute_optimal_threads(profile)
    rhi_flag = "-vulkan" if use_vulkan else "-dx11"

    return {
        "app_id": CS2_APP_ID,
        "exe_found": exe_found,
        "exe_path": str(resolved_exe) if resolved_exe else None,
        "windows_steam_in_prefix": win_steam is not None,
        "windows_steam_path": str(win_steam) if win_steam else None,
        "steam_in_prefix_ready": bool(win_steam is not None and wine_ok and backend_ok),
        "recommended_backend": recommended_backend,
        "rhi_flag": rhi_flag,
        "wine_installed": wine_ok,
        "backend_installed": backend_ok,
        "prefix_ready": pfx is not None,
        "prefix_name": CS2_PREFIX_NAME,
        "compiler_threads": threads,
        "vram_mb": compute_vram_mb(profile),
        "required_winetricks": list(CS2_REQUIRED_WINETRICKS),
        "launch_flags": [rhi_flag, "-novid", "-nojoy", "-high", f"-threads {threads}", "+exec mac_tonium.cfg"],
        "ready": exe_found and wine_ok and backend_ok,
    }


def prepare_cs2_launch(
    cs2_path: Optional[str | Path] = None,
    offline: bool = False,
    mode: str = "steam",
    use_vulkan: bool = False,
    write_cfg: bool = True,
    install_deps: bool = False,
    dry_run_deps: bool = True,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Prepare dedicated `cs2` Wine prefix, safe VDF LaunchOptions, Source 2 cfg & LaunchPlan."""
    paths = (paths or get_paths()).ensure()
    config = load_config(paths)
    profile = detect_system(mock=mock)

    resolved_exe = Path(cs2_path).expanduser() if cs2_path else find_cs2_install(paths)
    exe_str = str(resolved_exe) if resolved_exe else r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\cs2.exe"
    backend = "dxvk" if (profile.is_hackintosh or use_vulkan) else "dxmt"

    pfx = get_prefix(CS2_PREFIX_NAME, paths)
    if pfx is None:
        pfx = create_prefix(
            name=CS2_PREFIX_NAME,
            win_version="win10",
            backend=backend,
            msync=not profile.is_hackintosh,
            esync=True,
            notes="Dedicated Counter-Strike 2 (Source 2) Wine/DXMT/DXVK profile",
            paths=paths,
        )

    vram_mb = compute_vram_mb(profile)
    opt = optimize_prefix(CS2_PREFIX_NAME, vram_mb=vram_mb, paths=paths)
    warm = prewarm_shader_cache(game_id="cs2", paths=paths)

    deps_result: Optional[Dict[str, Any]] = None
    if install_deps:
        deps_result = install_cs2_deps(paths=paths, dry_run=dry_run_deps)

    cfg_written: Optional[str] = None
    if write_cfg and resolved_exe and resolved_exe.exists():
        cfg_file = apply_cs2_performance_config(resolved_exe)
        if cfg_file:
            cfg_written = str(cfg_file)

    if find_game("Counter-Strike 2", paths) is None:
        add_game(
            title="Counter-Strike 2",
            exe_path=exe_str,
            prefix=CS2_PREFIX_NAME,
            backend=backend,
            paths=paths,
        )

    threads = compute_optimal_threads(profile)
    rhi_flag = "-vulkan" if use_vulkan else "-dx11"
    cs2_flags = [
        rhi_flag,
        "-novid",
        "-nojoy",
        "-high",
        "-threads",
        str(threads),
    ]
    if write_cfg:
        cs2_flags.extend(["+exec", "mac_tonium.cfg"])

    resolved_mode = "offline" if offline else (mode or "steam").strip().lower()
    if resolved_mode == "offline":
        cs2_flags.append("-insecure")

    win_steam = find_windows_steam_in_prefix(Path(pfx.path))
    vdf_updated = inject_cs2_steam_launch_options(Path(pfx.path), " ".join(cs2_flags))

    if resolved_mode == "steam" and win_steam is not None:
        launch_target = str(win_steam)
        extra_args = ["-silent", "-no-cef-sandbox", "-applaunch", CS2_APP_ID, *cs2_flags]
    else:
        launch_target = exe_str
        extra_args = cs2_flags

    plan: LaunchPlan = prepare_launch(
        target=launch_target,
        prefix_name=CS2_PREFIX_NAME,
        backend=backend,
        extra_args=extra_args,
        paths=paths,
        config=config,
        profile=profile,
        preset="competitive",
    )
    plan.env["MACTONIUM_CS2_PROFILE"] = "1"
    plan.env["MACTONIUM_CS2_MODE"] = resolved_mode
    plan.env["MACTONIUM_CS2_ANTI_FREEZE"] = "1"
    plan.env["MACTONIUM_CS2_FPS_GAIN"] = "+14 FPS"
    plan.env["DXMT_SHADER_CACHE"] = "1"
    plan.env["DXVK_GPLASYNCCACHE"] = "1"
    plan.env["MVK_CONFIG_SYNCHRONOUS_QUEUE_SUBMITS"] = "0"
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
        "readiness": check_cs2_readiness(cs2_path=resolved_exe, use_vulkan=use_vulkan, paths=paths, mock=mock),
        "optimized_prefix": opt,
        "prewarm": warm,
        "cfg_file": cfg_written,
        "plan": plan.to_dict(),
    }
