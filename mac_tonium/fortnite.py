"""Native Fortnite (Unreal Engine 5) setup, optimizer & launch planner (v3.0.0)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .anticheat import check_game_anticheat
from .config import Paths, get_paths, load_config
from .fps_boost import compute_optimal_threads, compute_vram_mb
from .gamedb import add_game, find_game
from .hardware import detect_system
from .launcher import LaunchPlan, prepare_launch
from .prefixes import create_prefix, get_prefix, optimize_prefix
from .runtimes import discover_runtimes
from .shaders import prewarm_shader_cache
from .wine_manager import install_dependencies


FORTNITE_PREFIX_NAME = "fortnite"
FORTNITE_REQUIRED_WINETRICKS = ("vcrun2022", "d3dcompiler_47", "corefonts", "dotnet48")
FORTNITE_CLOUD_URLS = {
    "xbox": "https://www.xbox.com/play/games/fortnite/BT5P2X999VH2",
    "gfn": "https://play.geforcenow.com/games?game-id=46bfab06-d864-465d-9e56-2d9e45cdee0a",
}
FORTNITE_RISK_WARNING = (
    "ВНИМАНИЕ: Fortnite использует ядерный античит EasyAntiCheat (EOS) / BattlEye. "
    "Запуск онлайн-матчей через Wine/слои совместимости не поддерживается Epic Games "
    "и может привести к кику с сервера, ошибке античита или блокировке аккаунта (используйте на свой риск). "
    "Для стабильного онлайна используйте встроенный режим `mac-tonium fortnite --cloud`."
)

FORTNITE_USER_SETTINGS_INI = """[/Script/FortniteGame.FortGameUserSettings]
bUseVSync=False
bShowFPS=True
FrameRateLimit=0.000000
PreferredRHI={rhi}

[ScalabilityGroups]
sg.ResolutionQuality=100.000000
sg.ViewDistanceQuality=2
sg.AntiAliasingQuality=2
sg.ShadowQuality=1
sg.GlobalIlluminationQuality=1
sg.ReflectionQuality=1
sg.PostProcessQuality=1
sg.TextureQuality=2
sg.EffectsQuality=1
sg.FoliageQuality=1
"""


def find_fortnite_install(paths: Optional[Paths] = None) -> Optional[Path]:
    """Locate FortniteClient-Win64-Shipping.exe across Epic/Heroic libraries & prefixes."""
    paths = paths or get_paths()
    rel_shipping = Path("Fortnite") / "FortniteGame" / "Binaries" / "Win64" / "FortniteClient-Win64-Shipping.exe"

    candidates: List[Path] = [
        Path.home() / "Games" / "Heroic" / rel_shipping,
        Path.home() / "Games" / rel_shipping,
        Path("/Users/Shared/Epic Games") / rel_shipping,
    ]
    if paths.prefixes_dir.exists():
        for pfx in paths.prefixes_dir.iterdir():
            if pfx.is_dir():
                candidates.append(pfx / "drive_c" / "Program Files" / "Epic Games" / rel_shipping)
                candidates.append(pfx / "drive_c" / "Program Files (x86)" / "Epic Games" / rel_shipping)

    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    return None


def apply_fortnite_config(prefix_path: Path, prefer_dx12: bool = True) -> Path:
    """Write optimized Unreal Engine 5 `GameUserSettings.ini` inside the prefix."""
    cfg_dir = (
        prefix_path
        / "drive_c"
        / "users"
        / "steamuser"
        / "AppData"
        / "Local"
        / "FortniteGame"
        / "Saved"
        / "Config"
        / "WindowsClient"
    )
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = cfg_dir / "GameUserSettings.ini"
    rhi = "DX12" if prefer_dx12 else "DX11"
    cfg_file.write_text(FORTNITE_USER_SETTINGS_INI.format(rhi=rhi), encoding="utf-8")
    return cfg_file


def install_fortnite_deps(paths: Optional[Paths] = None, dry_run: bool = False) -> Dict[str, Any]:
    """Install required Fortnite Windows dependencies (`vcrun2022`, `d3dcompiler_47`, `corefonts`, `dotnet48`)."""
    return install_dependencies(
        prefix_name=FORTNITE_PREFIX_NAME,
        deps=list(FORTNITE_REQUIRED_WINETRICKS),
        paths=paths,
        dry_run=dry_run,
    )


def inspect_fortnite_eac(exe_path: Optional[Path]) -> Dict[str, Any]:
    """Check presence of EasyAntiCheat_EOS / BattlEye files in the Fortnite folder."""
    if not exe_path or not exe_path.exists():
        return {"eac_eos_present": False, "battleye_present": False, "eos_dir": None}
    win64 = exe_path.parent
    eos_dir = win64 / "EasyAntiCheat"
    be_dir = win64 / "BattlEye"
    return {
        "eac_eos_present": eos_dir.exists(),
        "battleye_present": be_dir.exists(),
        "eos_dir": str(eos_dir) if eos_dir.exists() else None,
    }


def launch_fortnite_cloud(provider: str = "xbox", force_browser: bool = False) -> Dict[str, Any]:
    """Open official Fortnite Cloud Gaming inside MAC-TONIUM Liquid Glass window."""
    from .gui.native_app import launch_native_window

    key = (provider or "xbox").strip().lower()
    url = FORTNITE_CLOUD_URLS.get(key, FORTNITE_CLOUD_URLS["xbox"])
    backend = launch_native_window(url, title="MAC-TONIUM · Fortnite Cloud", force_browser=force_browser)
    return {"provider": key, "url": url, "window_backend": backend}


def check_fortnite_readiness(
    fortnite_path: Optional[str | Path] = None,
    dx11: bool = False,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Inspect system readiness, backend selection and EAC status for Fortnite."""
    paths = (paths or get_paths()).ensure()
    config = load_config(paths)
    profile = detect_system(mock=mock)
    runtimes = discover_runtimes(paths, config)

    resolved_exe = Path(fortnite_path).expanduser() if fortnite_path else find_fortnite_install(paths)
    exe_found = bool(resolved_exe and resolved_exe.exists())

    use_d3dmetal = (not dx11) and profile.is_apple_silicon and profile.os_major >= 14
    recommended_backend = "d3dmetal" if use_d3dmetal else ("dxvk" if profile.is_hackintosh else "dxmt")

    wine_ok = bool(runtimes.get("wine") and runtimes["wine"].installed)
    backend_ok = bool(runtimes.get(recommended_backend) and runtimes[recommended_backend].installed)
    eac_rt = runtimes.get("eac_runtime")
    eac_rt_ok = bool(eac_rt and eac_rt.installed)
    pfx = get_prefix(FORTNITE_PREFIX_NAME, paths)
    ac = check_game_anticheat(str(resolved_exe or "FortniteClient-Win64-Shipping.exe"), fix_id="fortnite")

    return {
        "exe_found": exe_found,
        "exe_path": str(resolved_exe) if resolved_exe else None,
        "recommended_backend": recommended_backend,
        "rhi": "dx11" if not use_d3dmetal else "dx12",
        "wine_installed": wine_ok,
        "backend_installed": backend_ok,
        "eac_runtime_installed": eac_rt_ok,
        "eac_files": inspect_fortnite_eac(resolved_exe),
        "prefix_ready": pfx is not None,
        "prefix_name": FORTNITE_PREFIX_NAME,
        "compiler_threads": compute_optimal_threads(profile),
        "vram_mb": compute_vram_mb(profile),
        "required_winetricks": list(FORTNITE_REQUIRED_WINETRICKS),
        "cloud_urls": FORTNITE_CLOUD_URLS,
        "risk_warning": FORTNITE_RISK_WARNING,
        "anticheat": ac.to_dict(),
        "ready": exe_found and wine_ok and backend_ok,
    }


def prepare_fortnite_launch(
    fortnite_path: Optional[str | Path] = None,
    dx11: bool = False,
    install_deps: bool = False,
    dry_run_deps: bool = True,
    paths: Optional[Paths] = None,
    mock: Optional[str] = None,
) -> Dict[str, Any]:
    """Create/optimize `fortnite` prefix, write UE5 GameUserSettings.ini & build LaunchPlan."""
    paths = (paths or get_paths()).ensure()
    config = load_config(paths)
    profile = detect_system(mock=mock)

    resolved_exe = Path(fortnite_path).expanduser() if fortnite_path else find_fortnite_install(paths)
    exe_str = str(resolved_exe) if resolved_exe else r"C:\Program Files\Epic Games\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe"

    use_d3dmetal = (not dx11) and profile.is_apple_silicon and profile.os_major >= 14
    backend = "d3dmetal" if use_d3dmetal else ("dxvk" if profile.is_hackintosh else "dxmt")

    pfx = get_prefix(FORTNITE_PREFIX_NAME, paths)
    if pfx is None:
        pfx = create_prefix(
            name=FORTNITE_PREFIX_NAME,
            win_version="win10",
            backend=backend,
            msync=not profile.is_hackintosh,
            esync=True,
            notes="Dedicated Fortnite (UE5) prefix",
            paths=paths,
        )

    vram_mb = compute_vram_mb(profile)
    opt = optimize_prefix(FORTNITE_PREFIX_NAME, vram_mb=vram_mb, paths=paths)
    warm = prewarm_shader_cache(game_id="fortnite", paths=paths)
    cfg_file = apply_fortnite_config(Path(pfx.path), prefer_dx12=use_d3dmetal)

    deps_result: Optional[Dict[str, Any]] = None
    if install_deps:
        deps_result = install_fortnite_deps(paths=paths, dry_run=dry_run_deps)

    if find_game("Fortnite", paths) is None:
        add_game(
            title="Fortnite",
            exe_path=exe_str,
            prefix=FORTNITE_PREFIX_NAME,
            backend=backend,
            paths=paths,
        )

    extra_args = ["-d3d12" if use_d3dmetal else "-dx11", "-USEALLAVAILABLECORES", "-malloc=system"]
    plan: LaunchPlan = prepare_launch(
        target=exe_str,
        prefix_name=FORTNITE_PREFIX_NAME,
        backend=backend,
        extra_args=extra_args,
        paths=paths,
        config=config,
        profile=profile,
        preset="performance",
    )
    plan.env["MACTONIUM_FORTNITE_NATIVE"] = "1"
    plan.env["SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS"] = "0"
    plan.env["WINEMAC_CAPTURE_CURSOR"] = "1"

    return {
        "readiness": check_fortnite_readiness(fortnite_path=resolved_exe, dx11=dx11, paths=paths, mock=mock),
        "optimized_prefix": opt,
        "prewarm": warm,
        "cfg_file": str(cfg_file),
        "deps": deps_result,
        "plan": plan.to_dict(),
    }
