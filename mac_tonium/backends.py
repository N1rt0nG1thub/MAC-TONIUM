"""Translation backend selector & Proton-style environment builder."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .autofix import apply_common_autofixes
from .config import Config, Paths, bool_env
from .fps_boost import apply_fps_boost, apply_metalfx_env
from .hardware import SystemProfile
from .runtimes import RuntimeComponent
from .shaders import build_shader_cache_env
from .tuning import (
    apply_fps_cap_env,
    build_controller_env,
    build_hdr_vsync_env,
    build_hud_env,
    get_tuning_preset,
)


@dataclass
class BackendPlan:
    """Resolved backend selection and launch environment variables."""

    requested_backend: str
    selected_backend: str
    hackintosh_safe: bool
    env: Dict[str, str] = field(default_factory=dict)
    dll_overrides: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def parse_dll_overrides(spec: str | List[str] | None) -> Dict[str, str]:
    """Parse Wine override syntax like 'd3d11=n,b;vcruntime140=n'."""
    overrides: Dict[str, str] = {}
    if not spec:
        return overrides
    items = spec if isinstance(spec, list) else spec.split(";")
    for raw in items:
        part = raw.strip()
        if not part:
            continue
        if "=" in part:
            name, mode = part.split("=", 1)
            overrides[name.strip().lower()] = mode.strip()
        else:
            overrides[part.lower()] = "n,b"
    return overrides


def format_dll_overrides(overrides: Dict[str, str]) -> str:
    """Serialize DLL overrides into Wine's WINEDLLOVERRIDES format."""
    if not overrides:
        return ""
    return ";".join(f"{name}={mode}" for name, mode in sorted(overrides.items()))


def select_backend(
    requested: str,
    profile: SystemProfile,
    runtimes: Dict[str, RuntimeComponent],
    prefer_dx12: bool = False,
) -> Tuple[str, List[str], List[str]]:
    """Resolve `auto` or validate a requested backend against host hardware."""
    req = (requested or "auto").strip().lower()
    notes: List[str] = []
    warnings: List[str] = []

    def is_installed(comp_id: str) -> bool:
        comp = runtimes.get(comp_id)
        return bool(comp and comp.installed)

    if req == "d3dmetal":
        if not profile.is_apple_silicon or profile.os_major < 14:
            warnings.append(
                "D3DMetal (Apple GPTK) поддерживается только на Apple Silicon с macOS 14+. "
                "Переключение на DXMT/DXVK."
            )
            req = "auto"
        else:
            if not is_installed("d3dmetal"):
                warnings.append("D3DMetal выбран, но не найден в системе — установите GPTK.")
            return "d3dmetal", notes, warnings

    if req != "auto":
        if req in ("dxmt", "dxvk") and not is_installed(req):
            warnings.append(f"Бэкенд {req.upper()} выбран, но его runtime-пакет не найден.")
        return req, notes, warnings

    # Automatic selection (Proton-style heuristics tuned for macOS & Hackintosh)
    if prefer_dx12 and profile.is_apple_silicon and profile.os_major >= 14:
        if is_installed("d3dmetal"):
            notes.append("Автовыбор: D3DMetal (требуется DirectX 12 на Apple Silicon).")
            return "d3dmetal", notes, warnings
        warnings.append(
            "Для DX12 оптимален D3DMetal (GPTK), но он не установлен. Выбран DXMT."
        )

    if profile.is_apple_silicon:
        if is_installed("dxmt"):
            notes.append("Автовыбор: DXMT (лучший open-source D3D11→Metal на Apple Silicon).")
            return "dxmt", notes, warnings
        if is_installed("d3dmetal") and profile.os_major >= 14:
            notes.append("Автовыбор: D3DMetal (установлен GPTK на Apple Silicon).")
            return "d3dmetal", notes, warnings
        if is_installed("dxvk"):
            notes.append("Автовыбор: DXVK-macOS + MoltenVK.")
            return "dxvk", notes, warnings
        notes.append(f"Рекомендованный бэкенд для железа: {profile.recommended_backend.upper()}.")
        return profile.recommended_backend, notes, warnings

    # x86_64 Intel Mac or Hackintosh
    gpu = profile.primary_gpu
    if gpu and gpu.vendor == "nvidia":
        notes.append("Автовыбор: WineD3D (безопасный режим для Nvidia GPU на macOS).")
        return "wined3d", notes, warnings

    if gpu and gpu.vendor == "amd":
        if is_installed("dxmt") and gpu.metal_version == "metal3":
            notes.append("Автовыбор: DXMT (AMD Metal 3 GPU — отличная скорость DX11).")
            return "dxmt", notes, warnings
        if is_installed("dxvk"):
            notes.append("Автовыбор: DXVK-macOS (AMD GPU + MoltenVK).")
            return "dxvk", notes, warnings
        return profile.recommended_backend, notes, warnings

    if is_installed("dxvk"):
        notes.append("Автовыбор: DXVK-macOS.")
        return "dxvk", notes, warnings
    return profile.recommended_backend, notes, warnings


def build_launch_env(
    prefix_path: Path,
    profile: SystemProfile,
    config: Config,
    runtimes: Dict[str, RuntimeComponent],
    requested_backend: Optional[str] = None,
    game_overrides: Optional[Dict[str, str]] = None,
    game_env: Optional[Dict[str, str]] = None,
    prefer_dx12: bool = False,
    log_file: Optional[Path] = None,
    base_env: Optional[Dict[str, str]] = None,
    game_id: str = "global",
    paths: Optional[Paths] = None,
    preset_override: Optional[str] = None,
) -> BackendPlan:
    """Build complete Proton-like environment dict for Wine on macOS/Hackintosh."""
    source_env = dict(base_env if base_env is not None else os.environ)
    preset_id = preset_override or source_env.get("MACTONIUM_PRESET") or config.tuning_preset
    preset = get_tuning_preset(preset_id)

    req_backend = (
        source_env.get("MACTONIUM_BACKEND")
        or requested_backend
        or config.default_backend
        or "auto"
    )
    selected, notes, warnings = select_backend(
        req_backend, profile, runtimes, prefer_dx12=prefer_dx12
    )
    notes.append(f"Пресет оптимизации: {preset.title} ({preset.id}).")

    # Hackintosh safe mode resolution
    safe_cfg = source_env.get("MACTONIUM_HACKINTOSH_SAFE") or config.hackintosh_safe_mode
    if safe_cfg in ("1", "true", "yes", "on"):
        hackintosh_safe = True
    elif safe_cfg in ("0", "false", "no", "off"):
        hackintosh_safe = False
    elif preset.hackintosh_safe_override is not None:
        hackintosh_safe = preset.hackintosh_safe_override
    else:
        hackintosh_safe = profile.is_hackintosh

    env: Dict[str, str] = {
        "WINEPREFIX": str(prefix_path),
        "WINEARCH": "win64",
        "WINEDEBUG": source_env.get("WINEDEBUG", config.wine_debug),
        "MACTONIUM_ACTIVE": "1",
        "MACTONIUM_BACKEND_RESOLVED": selected,
        "MACTONIUM_PRESET": preset.id,
        "MACTONIUM_PLATFORM": profile.platform_kind,
        "MACTONIUM_HACKINTOSH": "1" if profile.is_hackintosh else "0",
    }

    # Apply preset base env, controller profile, and shader cache env
    env.update(preset.env)
    ctrl_mode = source_env.get("MACTONIUM_CONTROLLER") or config.controller_mode
    env.update(build_controller_env(ctrl_mode))
    shader_enabled = (
        bool_env("MACTONIUM_SHADER_CACHE", config.shader_cache_enabled)
        if base_env is None
        else config.shader_cache_enabled
    )
    env.update(build_shader_cache_env(game_id=game_id, backend=selected, paths=paths, enabled=shader_enabled))

    # Sync primitives (Mach semaphores msync > esync on macOS)
    esync = bool_env("MACTONIUM_ESYNC", config.esync and preset.esync) if base_env is None else (config.esync and preset.esync)
    msync = bool_env("MACTONIUM_MSYNC", config.msync and preset.msync) if base_env is None else (config.msync and preset.msync)
    if msync:
        env["WINEMSYNC"] = "1"
        env["WINEESYNC"] = "1"
        notes.append("Включён MSync/ESync (низкая задержка Mach-семафоров macOS).")
    elif esync:
        env["WINEESYNC"] = "1"

    # Metal HUD / Telemetry overlay (--hud minimal | full | off)
    hud_mode = source_env.get("MACTONIUM_HUD") or config.hud_mode
    metal_hud = bool_env("MACTONIUM_METAL_HUD", config.metal_hud or preset.metal_hud) if base_env is None else (config.metal_hud or preset.metal_hud)
    if hud_mode != "off":
        env.update(build_hud_env(hud_mode))
    elif metal_hud:
        env.update(build_hud_env("full"))

    # HDR & vSync profiles
    hdr_enabled = bool_env("MACTONIUM_HDR", config.hdr_enabled) if base_env is None else config.hdr_enabled
    vsync_mode = source_env.get("MACTONIUM_VSYNC") or config.vsync_mode
    env.update(build_hdr_vsync_env(hdr_enabled=hdr_enabled, vsync_mode=vsync_mode))

    # Esync / Msync + ulimit target hint
    env["MACTONIUM_ULIMIT_NOFILE"] = "524288"

    # Official Proton EAC / BattlEye runtime bridges (when installed)
    eac_rt = runtimes.get("eac_runtime")
    if eac_rt and eac_rt.installed and eac_rt.path:
        env.setdefault("PROTON_EAC_RUNTIME", eac_rt.path)
        notes.append("Обнаружен официальный Proton EasyAntiCheat Runtime.")
    be_rt = runtimes.get("battleye_runtime")
    if be_rt and be_rt.installed and be_rt.path:
        env.setdefault("PROTON_BATTLEYE_RUNTIME", be_rt.path)
        notes.append("Обнаружен официальный Proton BattlEye Runtime.")

    # AVX advertising for Rosetta 2 on Apple Silicon (macOS 15+)
    avx = bool_env("MACTONIUM_AVX_EMULATE", config.avx_emulate) if base_env is None else config.avx_emulate
    if profile.is_apple_silicon and avx:
        env["ROSETTA_ADVERTISE_AVX"] = "1"

    # FSR upscaling hint
    fsr = bool_env("MACTONIUM_FSR", config.fsr_enabled or preset.fsr_enabled) if base_env is None else (config.fsr_enabled or preset.fsr_enabled)
    if fsr:
        env["WINE_FULLSCREEN_FSR"] = "1"
        env.setdefault("WINE_FULLSCREEN_FSR_STRENGTH", "2")

    fps_cap = config.fps_limit or preset.fps_limit
    apply_fps_cap_env(env, selected, fps_cap)

    # Retina HiDPI & MetalFX upscaling (v3.4.0)
    retina = bool_env("MACTONIUM_RETINA", config.retina_mode) if base_env is None else config.retina_mode
    env["MACTONIUM_RETINA_MODE"] = "1" if retina else "0"
    env["WINEMAC_RETINA_MODE"] = "1" if retina else "0"
    apply_metalfx_env(env, getattr(config, "metalfx_quality", "quality"))

    # Mouse raw input / accel off & audio device/sample rate (v3.4.0)
    if getattr(config, "mouse_accel_off", True):
        env.setdefault("WINEMAC_CAPTURE_CURSOR", "1")
        env.setdefault("MACTONIUM_MOUSE_RAW_INPUT", "1")
        env.setdefault("MACTONIUM_DISABLE_MOUSE_ACCEL", "1")
    if getattr(config, "audio_device", "auto") != "auto":
        env["MACTONIUM_AUDIO_DEVICE"] = str(config.audio_device)
    env["WINE_COREAUDIO_SAMPLERATE"] = str(getattr(config, "audio_sample_rate", 48000))

    # DLL override merging: global -> backend -> game
    dll_overrides: Dict[str, str] = parse_dll_overrides(config.dll_overrides_global)

    if selected == "dxmt":
        env["DXMT_ENABLE_NVEXT"] = "0"
        env["DXMT_METALFX_SPATIAL_SWAPCHAIN"] = "1" if fsr else "0"
        env.setdefault("DXMT_CONFIG", "d3d11.preferredMaxFrameRate=0;")
        for dll in ("d3d11", "dxgi", "d3d10core"):
            dll_overrides[dll] = "n,b"
        if runtimes.get("dxmt") and runtimes["dxmt"].path:
            env["DXMT_PATH"] = runtimes["dxmt"].path
    elif selected == "d3dmetal":
        env["D3DMETAL_ENABLED"] = "1"
        if runtimes.get("d3dmetal") and runtimes["d3dmetal"].path:
            gptk_path = runtimes["d3dmetal"].path
            existing_dyld = source_env.get("DYLD_FALLBACK_LIBRARY_PATH", "")
            env["DYLD_FALLBACK_LIBRARY_PATH"] = (
                f"{gptk_path}:{existing_dyld}" if existing_dyld else gptk_path
            )
    elif selected == "dxvk":
        env["DXVK_ASYNC"] = "1"
        env["MVK_CONFIG_USE_METAL_ARGUMENT_BUFFERS"] = "1"
        env["MVK_CONFIG_FAST_MATH_ENABLED"] = "1"
        env["MVK_CONFIG_RESUME_LOST_DEVICE"] = "1"
        env.setdefault("MVK_CONFIG_SYNCHRONOUS_QUEUE_SUBMITS", "0")
        for dll in ("d3d9", "d3d10core", "d3d11", "dxgi"):
            dll_overrides[dll] = "n,b"
        if runtimes.get("dxvk") and runtimes["dxvk"].path:
            env["DXVK_PATH"] = runtimes["dxvk"].path
        if runtimes.get("moltenvk") and runtimes["moltenvk"].path:
            mvk_path = Path(runtimes["moltenvk"].path)
            if mvk_path.suffix == ".json":
                env["VK_ICD_FILENAMES"] = str(mvk_path)
    else:  # wined3d
        env["WINE_D3D_CONFIG"] = "renderer=gl;csmt=1"
        env["WINED3D_RENDERER"] = "gl"

    # Hackintosh compatibility safeguards
    if hackintosh_safe:
        env["D3DMETAL_ENABLED"] = "0"
        env["ROSETTA_ADVERTISE_AVX"] = "0"
        env["MVK_CONFIG_DEBUG"] = "0"
        env["STAGING_SHARED_MEMORY"] = "0"
        env["STAGING_AUDIO_DURATION"] = "10000"
        notes.append(
            "Hackintosh Safe Mode: отключены Apple Silicon-флаги, снижены тайминги аудио-буфера."
        )

    # Apply automatic macOS compatibility fixes (WASD layout, FullscreenOpt, mfplat/quartz, MetalFX/FSR)
    apply_common_autofixes(
        env=env,
        dll_overrides=dll_overrides,
        selected_backend=selected,
        profile=profile,
        config=config,
        notes=notes,
    )

    # Apply FPS Boost v2.6 optimizations
    fps_boost_on = bool_env("MACTONIUM_FPS_BOOST", config.fps_boost) if base_env is None else config.fps_boost
    apply_fps_boost(
        env=env,
        selected_backend=selected,
        profile=profile,
        notes=notes,
        enabled=fps_boost_on,
    )

    # Apply game-specific overrides & env
    if game_overrides:
        dll_overrides.update(parse_dll_overrides(list(f"{k}={v}" for k, v in game_overrides.items())))

    # Merge user global extra env and game env
    for key, val in config.extra_env.items():
        env[str(key)] = str(val)
    if game_env:
        for key, val in game_env.items():
            env[str(key)] = str(val)

    # Explicit WINEDLLOVERRIDES from environment gets highest priority
    if source_env.get("WINEDLLOVERRIDES"):
        dll_overrides.update(parse_dll_overrides(source_env["WINEDLLOVERRIDES"]))

    if dll_overrides:
        env["WINEDLLOVERRIDES"] = format_dll_overrides(dll_overrides)

    if log_file:
        env["MACTONIUM_LOG_FILE"] = str(log_file)

    return BackendPlan(
        requested_backend=req_backend,
        selected_backend=selected,
        hackintosh_safe=hackintosh_safe,
        env=env,
        dll_overrides=dll_overrides,
        notes=notes,
        warnings=warnings,
    )
