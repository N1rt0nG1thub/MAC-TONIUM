"""Automatic macOS/Wine compatibility fixes for common Windows game issues.

Handles:
1. Keyboard layout / Cyrillic WASD scan-code mapping
2. Disabling Windows Fullscreen Optimizations
3. Cutscene black-screen fixes (mfplat / quartz / wmvcore)
4. Automatic MetalFX / FSR upscaling configuration
"""

from __future__ import annotations

from typing import Dict, List

from .config import Config
from .hardware import SystemProfile


def apply_common_autofixes(
    env: Dict[str, str],
    dll_overrides: Dict[str, str],
    selected_backend: str,
    profile: SystemProfile,
    config: Config,
    notes: List[str],
) -> None:
    """Apply automatic macOS compatibility fixes to launch env & DLL overrides."""
    applied: List[str] = []

    # 1. Cyrillic / non-Latin keyboard layout WASD fix
    if config.autofix_wasd:
        env.setdefault("WINE_KEYBOARD_LAYOUT", "00000409")
        env.setdefault("WINEMAC_USE_UNICODE_INPUT", "0")
        env.setdefault("MACTONIUM_AUTOFIX_WASD", "1")
        applied.append("WASD/раскладка")

    # 2. Disable fullscreen optimizations (prevents black screen & alt-tab freeze)
    if config.autofix_fullscreen:
        compat = env.get("__COMPAT_LAYER", "")
        if "DisableFullscreenOptimizations" not in compat:
            env["__COMPAT_LAYER"] = (
                f"{compat} DisableFullscreenOptimizations".strip()
                if compat
                else "DisableFullscreenOptimizations"
            )
        env.setdefault("WINE_DISABLE_FULLSCREEN_OPTIMIZATIONS", "1")
        applied.append("FullscreenOpt=off")

    # 3. Video cutscene black-screen fix (mfplat / quartz)
    if config.autofix_video:
        for dll in ("mfplat", "mf", "mfreadwrite", "quartz", "wmvcore"):
            dll_overrides.setdefault(dll, "n,b")
        env.setdefault("MACTONIUM_AUTOFIX_VIDEO", "1")
        applied.append("mfplat/quartz")

    # 4. Auto-configure MetalFX / FSR upscaling
    if config.autofix_upscaling:
        if selected_backend == "dxmt":
            if profile.is_apple_silicon or (
                profile.primary_gpu and profile.primary_gpu.metal_version == "metal3"
            ):
                env["DXMT_METALFX_SPATIAL_SWAPCHAIN"] = "1"
                applied.append("MetalFX")
        elif selected_backend == "d3dmetal":
            if profile.is_apple_silicon:
                env.setdefault("D3DMETAL_METALFX", "1")
                applied.append("MetalFX")
        elif selected_backend == "dxvk":
            env.setdefault("WINE_FULLSCREEN_FSR", "1")
            env.setdefault("WINE_FULLSCREEN_FSR_STRENGTH", "2")
            applied.append("FSR")

    # 5. Smart window manager & 3D shooter mouse capture (winemac.drv)
    if config.autofix_mouse_window:
        env.setdefault("WINEMAC_CAPTURE_CURSOR", "1")
        env.setdefault("MACTONIUM_MOUSE_WARP", "1")
        applied.append("winemac-mouse")

    # 6. CoreAudio / AirPods mic & crackle fix
    if config.autofix_audio:
        env.setdefault("WINE_COREAUDIO_LATENCY", "10")
        env.setdefault("MACTONIUM_AUDIO_FIX", "1")
        applied.append("CoreAudio")

    # 7. Co-op / LAN multiplayer network DLL preset
    if config.autofix_coop_net:
        for dll in ("winhttp", "dplayx", "dpnet", "ws2_32"):
            dll_overrides.setdefault(dll, "n,b")
        applied.append("coop-net")

    if applied:
        notes.append(f"Автофиксы MAC-TONIUM: {', '.join(applied)}.")
