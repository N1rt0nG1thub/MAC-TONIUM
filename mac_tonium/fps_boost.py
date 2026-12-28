"""FPS Boost & macOS/Wine performance optimization engine (v2.6.0)."""

from __future__ import annotations

import platform
import shutil
from typing import Dict, List

from .hardware import SystemProfile


def apply_fps_boost(
    env: Dict[str, str],
    selected_backend: str,
    profile: SystemProfile,
    notes: List[str],
    enabled: bool = True,
) -> None:
    """Apply zero-overhead FPS & frame-pacing optimizations for macOS & Hackintosh."""
    if not enabled:
        return

    # 1. Eliminate Wine debug logging overhead during gameplay
    env["WINEDEBUG"] = "-all"

    # 2. 32-bit Large Address Aware (4 GB RAM) & fast copy-on-write memory
    env.setdefault("WINE_LARGE_ADDRESS_AWARE", "1")
    env.setdefault("STAGING_WRITECOPY", "1")

    # 3. Disable Metal validation/debug layers for maximum GPU throughput
    env["MTL_SHADER_VALIDATION"] = "0"
    env["MTL_DEBUG_LAYER"] = "0"
    env["MACTONIUM_FPS_BOOST"] = "1"

    # 4. Prefer Apple Silicon P-cores (Performance cores) hint
    if profile.is_apple_silicon:
        env.setdefault("MACTONIUM_PREFER_PCORES", "1")

    # 5. Backend-specific async pipeline & frame pacing tweaks
    if selected_backend == "dxvk":
        env["DXVK_ASYNC"] = "1"
        env["DXVK_GPLASYNCCACHE"] = "1"
        env["MVK_CONFIG_FAST_MATH_ENABLED"] = "1"
        env["MVK_CONFIG_USE_METAL_ARGUMENT_BUFFERS"] = "1"
        env["MVK_CONFIG_SYNCHRONOUS_QUEUE_SUBMITS"] = "0"
    elif selected_backend == "dxmt":
        env["DXMT_SHADER_CACHE"] = "1"
        env["DXMT_ENABLE_NVEXT"] = "0"
    elif selected_backend == "d3dmetal":
        env["D3DMETAL_ENABLED"] = "1"

    notes.append("FPS Boost v2.6: WINEDEBUG=-all, MTL_SHADER_VALIDATION=0, GPLAsyncCache, LAA=1.")


def wrap_command_for_performance(command: List[str], enabled: bool = True) -> List[str]:
    """Wrap Wine command with macOS `caffeinate` (prevent throttling/sleep) when available."""
    if not enabled or platform.system() != "Darwin":
        return command
    caffeinate = shutil.which("caffeinate")
    if caffeinate:
        return [caffeinate, "-dimsu", *command]
    return command
