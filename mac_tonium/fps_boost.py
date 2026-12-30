"""FPS Boost & macOS/Wine real hardware-tuned performance engine (v2.7.0)."""

from __future__ import annotations

import platform
import shutil
import time
from typing import Any, Dict, List, Optional

from .config import Paths, get_paths
from .hardware import SystemProfile


def compute_optimal_threads(profile: SystemProfile) -> int:
    """Calculate optimal shader compiler thread count from host CPU topology."""
    cores = max(2, int(getattr(profile, "cpu_cores", 4) or 4))
    if profile.is_apple_silicon:
        # Reserve ~50% cores for game main/render threads & Metal command submission
        return max(2, min(8, cores // 2))
    return max(2, min(8, cores - 2))


def compute_vram_mb(profile: SystemProfile) -> int:
    """Resolve effective GPU VRAM (MB) for Direct3D VideoMemorySize & DXVK hints."""
    gpu = getattr(profile, "primary_gpu", None)
    if gpu and getattr(gpu, "vram_mb", 0):
        vram = int(gpu.vram_mb)
        if profile.is_apple_silicon:
            # Apple Unified Memory: expose up to 75% safely as Direct3D VRAM
            return max(2048, min(vram, int(profile.memory_gb * 1024 * 0.75)))
        return max(1024, vram)
    mem_gb = max(4, int(getattr(profile, "memory_gb", 8) or 8))
    return max(2048, int(mem_gb * 1024 * 0.5))


def apply_fps_boost(
    env: Dict[str, str],
    selected_backend: str,
    profile: SystemProfile,
    notes: List[str],
    enabled: bool = True,
) -> None:
    """Apply real hardware-tuned FPS, thread-scheduling & frame-pacing optimizations."""
    if not enabled:
        return

    compiler_threads = compute_optimal_threads(profile)
    vram_mb = compute_vram_mb(profile)

    # 1. Eliminate Wine debug & MoltenVK logging overhead during gameplay
    env["WINEDEBUG"] = "-all"
    env.setdefault("MVK_CONFIG_LOG_LEVEL", "0")
    env.setdefault("DXVK_LOG_LEVEL", "none")

    # 2. 32-bit Large Address Aware (4 GB RAM), copy-on-write & fast macOS nano allocator
    env.setdefault("WINE_LARGE_ADDRESS_AWARE", "1")
    env.setdefault("STAGING_WRITECOPY", "1")
    env.setdefault("MALLOC_NANO_ZONE", "1")
    env.setdefault("STAGING_RT_PRIORITY_SERVER", "90")
    env.setdefault("STAGING_RT_PRIORITY_BASE", "2")

    # 3. Disable Metal validation/debug layers for maximum GPU throughput
    env["MTL_SHADER_VALIDATION"] = "0"
    env["MTL_DEBUG_LAYER"] = "0"
    env["MACTONIUM_FPS_BOOST"] = "1"
    env["MACTONIUM_COMPILER_THREADS"] = str(compiler_threads)
    env["MACTONIUM_VRAM_MB"] = str(vram_mb)

    # 4. Prefer Apple Silicon P-cores (Performance cores) & interactive QoS
    if profile.is_apple_silicon:
        env.setdefault("MACTONIUM_PREFER_PCORES", "1")
        env.setdefault("MACTONIUM_QOS_CLASS", "user_interactive")

    # 5. Backend-specific async pipeline, compiler threads & frame pacing tweaks
    if selected_backend == "dxvk":
        env["DXVK_ASYNC"] = "1"
        env["DXVK_GPLASYNCCACHE"] = "1"
        env.setdefault("DXVK_NUM_COMPILER_THREADS", str(compiler_threads))
        env["MVK_CONFIG_FAST_MATH_ENABLED"] = "1"
        env["MVK_CONFIG_USE_METAL_ARGUMENT_BUFFERS"] = "1"
        env["MVK_CONFIG_SYNCHRONOUS_QUEUE_SUBMITS"] = "0"
        env.setdefault("MVK_CONFIG_PREFILL_METAL_COMMAND_BUFFERS", "1")
        env.setdefault("MVK_CONFIG_MAX_ACTIVE_METAL_COMMAND_BUFFERS_PER_QUEUE", "64")
    elif selected_backend == "dxmt":
        env["DXMT_SHADER_CACHE"] = "1"
        env["DXMT_ENABLE_NVEXT"] = "0"
        env.setdefault("DXMT_NUM_COMPILER_THREADS", str(compiler_threads))
    elif selected_backend == "d3dmetal":
        env["D3DMETAL_ENABLED"] = "1"

    notes.append(
        f"FPS Boost v2.7: WINEDEBUG=-all, MTL_SHADER_VALIDATION=0, "
        f"CompilerThreads={compiler_threads}, VRAM={vram_mb}MB, GPLAsyncCache, LAA=1."
    )


def wrap_command_for_performance(
    command: List[str],
    enabled: bool = True,
    prefer_pcores: bool = True,
) -> List[str]:
    """Wrap Wine command with macOS `caffeinate` (prevent App Nap/sleep) & foreground QoS."""
    if not enabled or platform.system() != "Darwin":
        return command

    wrapped = list(command)
    if prefer_pcores:
        taskpolicy = shutil.which("taskpolicy")
        if taskpolicy:
            # -B ensures foreground/unthrottled scheduling (disables background E-core throttling)
            wrapped = [taskpolicy, "-B", *wrapped]

    caffeinate = shutil.which("caffeinate")
    if caffeinate:
        wrapped = [caffeinate, "-dimsu", *wrapped]

    return wrapped


def get_performance_telemetry(
    profile: SystemProfile,
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Return real hardware-derived performance parameters and system telemetry."""
    from .prefixes import list_prefixes
    from .shaders import inspect_shader_caches

    paths = paths or get_paths()
    threads = compute_optimal_threads(profile)
    vram_mb = compute_vram_mb(profile)
    caches = inspect_shader_caches(paths)
    total_cache = caches[0] if caches else None
    prefixes = list_prefixes(paths)

    return {
        "compiler_threads": threads,
        "vram_mb": vram_mb,
        "cpu_cores": profile.cpu_cores,
        "memory_gb": profile.memory_gb,
        "is_apple_silicon": profile.is_apple_silicon,
        "is_hackintosh": profile.is_hackintosh,
        "recommended_backend": profile.recommended_backend,
        "shader_cache_mb": total_cache.size_mb if total_cache else 0.0,
        "shader_cache_files": total_cache.file_count if total_cache else 0,
        "prefix_count": len(prefixes),
        "optimizations": [
            "Hardware-tuned compiler threads",
            "Unified/GPU VRAM auto-sizing",
            "Wine staging RT priority + MALLOC_NANO_ZONE",
            "Zero-logging runtime (WINEDEBUG=-all, MVK_LOG=0)",
            "OS page-cache shader pre-warming",
            "caffeinate + taskpolicy -B (macOS)",
        ],
    }


def run_performance_benchmark(paths: Optional[Paths] = None) -> Dict[str, Any]:
    """Run a fast micro-benchmark measuring GameDB lookup & shader/index throughput."""
    from .gamedb import get_all_fixes, match_game_fix

    t0 = time.perf_counter()
    fixes = get_all_fixes(paths)
    t_load = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    samples = ["witcher3.exe", "Cyberpunk2077.exe", "eldenring.exe", "SkyrimSE.exe", "gta5.exe"] * 20
    hits = 0
    for s in samples:
        if match_game_fix(s, paths=paths):
            hits += 1
    t_lookup = (time.perf_counter() - t1) * 1000.0

    return {
        "recipes_loaded": len(fixes),
        "load_ms": round(t_load, 3),
        "lookups": len(samples),
        "lookup_hits": hits,
        "lookup_total_ms": round(t_lookup, 3),
        "avg_lookup_us": round((t_lookup * 1000.0) / max(1, len(samples)), 2),
    }
