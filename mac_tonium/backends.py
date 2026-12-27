"""Translation backend selector & Proton-style environment builder."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import Config, Paths, VALID_BACKENDS, bool_env
from .hardware import SystemProfile
from .runtimes import RuntimeComponent
from .shaders import build_shader_cache_env
from .tuning import apply_fps_cap_env, build_controller_env, get_tuning_preset


@dataclass
class BackendPlan:
    """Resolved backend selection and launch environment variables."""

    requested_backend: str
    selected_backend: str
    hackintosh_safe: bool
    recommended_backend: str = "auto"
    alternatives: List[str] = field(default_factory=list)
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


def backend_order(
    profile: SystemProfile, api: Optional[str], preferred: Optional[str], architecture: str,
) -> List[str]:
    """Rank plausible renderers independently of what the machine has installed."""
    if api in ("vulkan", "opengl"):
        return ["wine"]
    if api in ("dx8", "ddraw"):
        return ["wined3d"]
    if api == "dx12":
        # A fallback to DXMT or DXVK cannot turn a DX12 game into a DX11 game.
        # Keep the Wine engine's own defaults if there is no supported translator.
        if (profile.is_apple_silicon and not profile.is_hackintosh and profile.os_major >= 14
                and architecture != "x86"):
            return ["d3dmetal", "wine"]
        return ["wine"]
    gpu = profile.primary_gpu
    if gpu and (gpu.vendor == "nvidia" or gpu.metal_version == "none"):
        return ["wined3d"]
    if api == "dx9":
        return ["dxvk", "wined3d"]
    choices = []
    if profile.is_apple_silicon or (gpu and gpu.vendor == "amd" and gpu.metal_version == "metal3"):
        choices.append("dxmt")
    if (profile.is_apple_silicon and not profile.is_hackintosh and profile.os_major >= 14
            and architecture != "x86" and api not in ("dx10", "dx9")):
        choices.append("d3dmetal")
    choices.extend(["dxvk", "wined3d"])
    if preferred in choices:
        choices.insert(0, choices.pop(choices.index(preferred)))
    return choices


def _available(name: str, runtimes: Dict[str, RuntimeComponent], api: Optional[str], arch: str) -> bool:
    if name in ("wine", "wined3d"):
        return True  # shipped with Wine, whose presence is checked separately
    component = runtimes.get(name)
    if not component or not component.installed:
        return False
    if not component.libraries:
        return True  # integrated engine, e.g. GPTK
    dlls = component.libraries.get(arch, [])
    if arch not in ("x86", "x64"):
        dlls = component.libraries.get("x64") or component.libraries.get("x86", [])
    required = {"dx9": "d3d9", "dx10": "d3d10core", "dx11": "d3d11"}.get(api or "")
    if name == "d3dmetal" and api == "dx12":
        required = "d3d12"
    return bool(dlls) and (not required or required in dlls)


def select_backend(
    requested: str,
    profile: SystemProfile,
    runtimes: Dict[str, RuntimeComponent],
    prefer_dx12: bool = False,
    *,
    api: Optional[str] = None,
    architecture: str = "unknown",
    preferred: Optional[str] = None,
) -> Tuple[str, List[str], List[str]]:
    """Separate an explicit override from a database preference and auto fallback."""
    req = (requested or "auto").strip().lower()
    if req not in VALID_BACKENDS:
        raise ValueError(f"Неизвестный графический бэкенд: {req}")
    api = api or ("dx12" if prefer_dx12 else None)
    choices = backend_order(profile, api, preferred, architecture)
    notes: List[str] = []
    warnings: List[str] = []

    if req == "d3dmetal" and (not profile.is_apple_silicon or profile.is_hackintosh
                              or profile.os_major < 14 or architecture == "x86"):
        warnings.append("D3DMetal требует Apple Silicon, macOS 14+ и 64-битную игру. Включён автовыбор.")
        req = "auto"
    if req != "auto":
        selected = req
        if not _available(req, runtimes, api, architecture):
            warnings.append(f"Для {req.upper()} не найден подходящий пакет. Проверьте DLL внутри префикса.")
    else:
        selected = next(b for b in choices if _available(b, runtimes, api, architecture))
        if selected != choices[0]:
            warnings.append(f"Нет подходящих библиотек {choices[0].upper()} для этой игры. Выбран {selected.upper()}.")
        notes.append(f"Автовыбор графики: {selected.upper()}.")
    if api == "dx12" and (selected != "d3dmetal" or not _available(selected, runtimes, api, architecture)):
        warnings.append(
            "Не найден подходящий транслятор DirectX 12. Для DX12 нужен совместимый Wine с D3DMetal "
            "на Apple Silicon. Используйте режим DX11, только если его предлагает сама игра."
        )
    if selected == "dxvk" or api == "vulkan":
        mvk = runtimes.get("moltenvk")
        if not mvk or not mvk.installed:
            warnings.append("MoltenVK не найден отдельно. Проверьте поддержку Vulkan в вашей сборке Wine.")
    return selected, notes, warnings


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
    api: Optional[str] = None,
    architecture: str = "unknown",
    preferred: Optional[str] = None,
) -> BackendPlan:
    """Build complete Proton-like environment dict for Wine on macOS/Hackintosh."""
    source_env = dict(base_env if base_env is not None else os.environ)
    preset_id = preset_override or source_env.get("MACTONIUM_PRESET") or config.tuning_preset
    preset = get_tuning_preset(preset_id)

    req_backend = requested_backend or source_env.get("MACTONIUM_BACKEND") or config.default_backend
    api = api or ("dx12" if prefer_dx12 else None)
    order = backend_order(profile, api, preferred, architecture)
    selected, notes, warnings = select_backend(
        req_backend, profile, runtimes, api=api, architecture=architecture, preferred=preferred,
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
    shader_enabled = bool_env("MACTONIUM_SHADER_CACHE", config.shader_cache_enabled, source_env)
    env.update(build_shader_cache_env(
        game_id=game_id, backend=selected, paths=paths, enabled=shader_enabled, create=False,
    ))

    esync = bool_env("MACTONIUM_ESYNC", config.esync and preset.esync, source_env)
    msync = bool_env("MACTONIUM_MSYNC", config.msync and preset.msync, source_env)
    if msync:
        env["WINEMSYNC"] = "1"
    if esync:
        env["WINEESYNC"] = "1"

    # Metal HUD (equivalent to MangoHud / DXVK_HUD)
    metal_hud = bool_env("MACTONIUM_METAL_HUD", config.metal_hud or preset.metal_hud, source_env)
    if metal_hud:
        env["MTL_HUD_ENABLED"] = "1"
        env["DXVK_HUD"] = "fps,devinfo,memory"

    # AVX advertising for Rosetta 2 on Apple Silicon (macOS 15+)
    avx = bool_env("MACTONIUM_AVX_EMULATE", config.avx_emulate, source_env)
    if profile.is_apple_silicon and profile.os_major >= 15 and avx:
        env["ROSETTA_ADVERTISE_AVX"] = "1"

    # FSR upscaling hint
    fsr = bool_env("MACTONIUM_FSR", config.fsr_enabled or preset.fsr_enabled, source_env)
    if fsr:
        env["WINE_FULLSCREEN_FSR"] = "1"
        env.setdefault("WINE_FULLSCREEN_FSR_STRENGTH", "2")

    fps_cap = config.fps_limit or preset.fps_limit
    apply_fps_cap_env(env, selected, fps_cap)

    # Retina HiDPI hint
    retina = bool_env("MACTONIUM_RETINA", config.retina_mode, source_env)
    env["MACTONIUM_RETINA_MODE"] = "1" if retina else "0"

    # DLL override merging: global -> backend -> game
    dll_overrides: Dict[str, str] = parse_dll_overrides(config.dll_overrides_global)

    component = runtimes.get(selected) if selected in ("dxmt", "dxvk", "d3dmetal") else None
    if component and component.installed and component.path:
        root = component.path
        if selected in ("dxmt", "dxvk"):
            env[selected.upper() + "_PATH"] = root
        if component.libraries:
            arch = architecture if architecture in ("x64", "x86") else "x64"
            libraries = component.libraries.get(arch, [])
            if component.native_dirs:
                notes.append("Для нативных DLL нужен подготовленный префикс.")
                dll_overrides.update({dll: "n,b" for dll in libraries})
            else:
                # Builtin macOS packages contain *-windows and *-unix siblings.
                # Patched Wine puts PREPEND ahead of its own builtins.
                for key in ("WINEDLLPATH_PREPEND", "WINEDLLPATH"):
                    existing = source_env.get(key)
                    env[key] = f"{root}:{existing}" if existing else root
                if selected == "dxmt":
                    env["WINEDLLPATH_DXMT"] = root
                dll_overrides.update({dll: "b" for dll in libraries})
                notes.append("Для смены встроенных DLL нужен Wine с поддержкой WINEDLLPATH_PREPEND.")
        elif selected == "d3dmetal":
            existing = source_env.get("DYLD_FALLBACK_LIBRARY_PATH")
            env["DYLD_FALLBACK_LIBRARY_PATH"] = f"{root}:{existing}" if existing else root

    if selected == "dxmt":
        env["DXMT_ENABLE_NVEXT"] = "0"
        env["DXMT_METALFX_SPATIAL_SWAPCHAIN"] = "1" if fsr else "0"
        env.setdefault("DXMT_CONFIG", "d3d11.preferredMaxFrameRate=0;")
        if not component or not component.libraries:
            dll_overrides.update({dll: "n,b" for dll in ("d3d11", "dxgi", "d3d10core")})
    elif selected == "d3dmetal":
        env["D3DMETAL_ENABLED"] = "1"
    elif selected == "dxvk":
        env["MVK_CONFIG_USE_METAL_ARGUMENT_BUFFERS"] = "1"
        env.setdefault("MVK_CONFIG_FAST_MATH_ENABLED", "1")
        env["MVK_CONFIG_RESUME_LOST_DEVICE"] = "1"
        env.setdefault("MVK_CONFIG_SYNCHRONOUS_QUEUE_SUBMITS", "0")
        if not component or not component.libraries:
            dll_overrides.update({dll: "n,b" for dll in ("d3d9", "d3d10core", "d3d11", "dxgi")})
    elif selected == "wined3d":
        env["WINE_D3D_CONFIG"] = "renderer=gl;csmt=1"
        env["WINED3D_RENDERER"] = "gl"

    if selected == "dxvk" or api == "vulkan":
        molten = runtimes.get("moltenvk")
        if molten and molten.path and molten.path.endswith(".json") and not source_env.get("VK_ICD_FILENAMES"):
            env["VK_ICD_FILENAMES"] = molten.path

    # Apply game-specific overrides & env
    if game_overrides:
        dll_overrides.update(parse_dll_overrides(list(f"{k}={v}" for k, v in game_overrides.items())))

    # Merge user global extra env and game env
    for key, val in config.extra_env.items():
        env[str(key)] = str(val)
    if game_env:
        for key, val in game_env.items():
            env[str(key)] = str(val)

    # A profile must never redirect Wine away from the selected bottle.
    env["WINEPREFIX"] = str(prefix_path)
    if hackintosh_safe:
        env.update(D3DMETAL_ENABLED="0", ROSETTA_ADVERTISE_AVX="0", MVK_CONFIG_DEBUG="0",
                   STAGING_SHARED_MEMORY="0", STAGING_AUDIO_DURATION="10000")
        notes.append("Hackintosh Safe Mode: отключены флаги Apple Silicon, настроен аудиобуфер.")

    if env.get("WINEDLLOVERRIDES"):
        dll_overrides.update(parse_dll_overrides(env["WINEDLLOVERRIDES"]))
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
        recommended_backend=order[0],
        alternatives=[b for b in order if b not in (selected, "wine") and _available(b, runtimes, api, architecture)],
        hackintosh_safe=hackintosh_safe,
        env=env,
        dll_overrides=dll_overrides,
        notes=notes,
        warnings=warnings,
    )
