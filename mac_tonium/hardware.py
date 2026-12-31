"""Hardware, macOS version, Rosetta 2, Metal, and Hackintosh detection."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


HACKINTOSH_KEXTS = (
    "as.vit9696.Lilu",
    "as.vit9696.WhateverGreen",
    "as.vit9696.VirtualSMC",
    "as.vit9696.AppleALC",
    "com.ChefKissInc.NootRX",
    "com.ChefKissInc.NootedRed",
    "org.acidanthera.NVMeFix",
)

SUPPORTED_AMD_KEYWORDS = (
    "radeon",
    "radeon pro",
    "5300m",
    "5500m",
    "5600m",
    "555x",
    "560x",
    "570x",
    "575x",
    "580x",
    "rx 4",
    "rx 5",
    "rx 580",
    "rx 5500",
    "rx 5600",
    "rx 5700",
    "rx 6600",
    "rx 6650",
    "rx 6700",
    "rx 6800",
    "rx 6900",
    "rx 6950",
    "vega",
    "vega 16",
    "vega 20",
    "vega 48",
    "vega 56",
    "vega 64",
    "navi",
    "pro w",
    "w5500x",
    "w5700x",
    "w6800x",
    "w6900x",
    "pro 5",
    "pro 6",
    "pro vega",
)


@dataclass
class GPUInfo:
    name: str = "Unknown GPU"
    vendor: str = "unknown"  # "apple" | "amd" | "intel" | "nvidia" | "unknown"
    vram_mb: int = 0
    metal_version: str = "unknown"  # "metal3" | "metal2" | "none" | "unknown"
    is_discrete: bool = False


@dataclass
class SystemProfile:
    os_name: str = "unknown"
    os_version: str = "0.0"
    os_major: int = 0
    arch: str = "unknown"  # "arm64" | "x86_64" | other
    cpu_brand: str = "Unknown CPU"
    cpu_cores: int = 0
    memory_gb: float = 0.0
    model_identifier: str = "Unknown"
    platform_kind: str = "other"  # "apple_silicon" | "intel_mac" | "hackintosh" | "other"
    is_macos: bool = False
    is_apple_silicon: bool = False
    is_hackintosh: bool = False
    bootloader: Optional[str] = None  # "OpenCore" | "Clover" | None
    bootloader_version: Optional[str] = None
    hackintosh_kexts: List[str] = field(default_factory=list)
    rosetta2_installed: bool = False
    avx2_supported: bool = False
    gpus: List[GPUInfo] = field(default_factory=list)
    primary_gpu: Optional[GPUInfo] = None
    recommended_backend: str = "wined3d"
    warnings: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    is_mock: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _run_cmd(cmd: List[str], timeout: float = 4.0) -> str:
    """Safely run a read-only probe command and return stdout text."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return (proc.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_macos_major(version_str: str) -> int:
    match = re.match(r"^(\d+)", (version_str or "").strip())
    return int(match.group(1)) if match else 0


def classify_gpu_vendor(name: str) -> str:
    low = (name or "").lower()
    if any(k in low for k in ("apple m", "apple g", "apple silicon")):
        return "apple"
    if any(k in low for k in ("amd", "radeon", "ati", "navi", "vega", "polaris", "rx ")):
        return "amd"
    if any(k in low for k in ("intel", "iris", "uhd", "hd graphics")):
        return "intel"
    if any(k in low for k in ("nvidia", "geforce", "rtx", "gtx", "quadro")):
        return "nvidia"
    return "unknown"


def _parse_vram_mb(raw_vram: str) -> int:
    if not raw_vram:
        return 0
    match = re.search(r"(\d+)\s*(GB|MB|TB)", raw_vram, re.IGNORECASE)
    if not match:
        return 0
    amount = int(match.group(1))
    unit = match.group(2).upper()
    if unit == "TB":
        return amount * 1024 * 1024
    if unit == "GB":
        return amount * 1024
    return amount


def parse_system_profiler_gpus(json_text: str, os_major: int) -> List[GPUInfo]:
    """Parse `system_profiler SPDisplaysDataType -json` output."""
    if not json_text:
        return []
    try:
        payload = json.loads(json_text)
    except json.JSONDecodeError:
        return []

    gpus: List[GPUInfo] = []
    for entry in payload.get("SPDisplaysDataType", []):
        name = entry.get("sppci_model") or entry.get("_name") or "Unknown GPU"
        vendor = classify_gpu_vendor(name)
        vram_raw = entry.get("spdisplays_vram") or entry.get("spdisplays_vram_shared") or ""
        metal_raw = (
            entry.get("spdisplays_metal")
            or entry.get("spdisplays_mtlgpufamilysupport")
            or ""
        ).lower()
        if "metal3" in metal_raw or "metal 3" in metal_raw:
            metal_version = "metal3"
        elif "metal" in metal_raw:
            metal_version = "metal2"
        elif vendor == "apple" and os_major >= 13:
            metal_version = "metal3"
        elif vendor == "apple":
            metal_version = "metal2"
        elif vendor == "amd" and os_major >= 13 and any(
            k in name.lower()
            for k in (
                "rx 5",
                "rx 6",
                "vega",
                "navi",
                "pro w",
                "w5500x",
                "w5700x",
                "w6800x",
                "5300m",
                "5500m",
                "5600m",
                "555x",
                "560x",
                "570x",
                "580x",
                "radeon pro",
            )
        ):
            metal_version = "metal3"
        else:
            metal_version = "none" if "not supported" in metal_raw else "unknown"

        is_discrete = vendor in ("amd", "nvidia") and "shared" not in str(
            entry.get("spdisplays_vram_shared", "")
        ).lower()
        gpus.append(
            GPUInfo(
                name=name,
                vendor=vendor,
                vram_mb=_parse_vram_mb(str(vram_raw)),
                metal_version=metal_version,
                is_discrete=is_discrete,
            )
        )
    return gpus


def pick_primary_gpu(gpus: List[GPUInfo]) -> Optional[GPUInfo]:
    """Prefer discrete AMD/Apple Silicon GPU with highest Metal capability."""
    if not gpus:
        return None
    metal_rank = {"metal3": 3, "metal2": 2, "unknown": 1, "none": 0}
    vendor_rank = {"apple": 4, "amd": 3, "nvidia": 2, "intel": 1, "unknown": 0}
    return max(
        gpus,
        key=lambda g: (
            1 if g.is_discrete else 0,
            metal_rank.get(g.metal_version, 0),
            vendor_rank.get(g.vendor, 0),
            g.vram_mb,
        ),
    )


def detect_bootloader_and_kexts(
    nvram_output: str, kext_output: str
) -> Tuple[Optional[str], Optional[str], List[str]]:
    """Detect OpenCore/Clover bootloader signatures and Hackintosh kexts."""
    bootloader: Optional[str] = None
    version: Optional[str] = None

    oc_match = re.search(r"opencore-version\s+([A-Za-z0-9\.\-]+)", nvram_output)
    if oc_match:
        bootloader = "OpenCore"
        version = oc_match.group(1)
    elif "clover" in nvram_output.lower():
        bootloader = "Clover"

    found_kexts: List[str] = []
    for kext in HACKINTOSH_KEXTS:
        if kext in kext_output:
            found_kexts.append(kext.split(".")[-1])

    if not bootloader and found_kexts:
        bootloader = "OpenCore/Clover"

    return bootloader, version, found_kexts


def recommend_backend_for_profile(profile: SystemProfile) -> Tuple[str, List[str], List[str]]:
    """Choose the best default D3D translation backend for a system profile."""
    warnings: List[str] = []
    notes: List[str] = []
    gpu = profile.primary_gpu

    if not profile.is_macos:
        warnings.append(
            "Текущая ОС не macOS — MAC-TONIUM работает в режиме планирования/тестирования."
        )
        return "dxvk", warnings, notes

    if profile.is_apple_silicon:
        if not profile.rosetta2_installed:
            warnings.append(
                "Rosetta 2 не обнаружена. Выполните: softwareupdate --install-rosetta --agree-to-license"
            )
        if profile.os_major >= 14:
            notes.append(
                "Apple Silicon + macOS 14+: поддерживаются D3DMetal (GPTK) и DXMT. "
                "Активирован режим M-серии v3.3.0 (P-core QoS, Unified Memory zero-copy, Metal 3). "
                "По умолчанию выбран DXMT, для DX12-игр используйте D3DMetal."
            )
            return "dxmt", warnings, notes
        notes.append(
            "Apple Silicon + macOS < 14: активирован P-core планировщик; рекомендуется DXMT или DXVK-macOS."
        )
        return "dxmt", warnings, notes

    # Intel Mac or Hackintosh
    if profile.is_hackintosh:
        notes.append(
            f"Обнаружен Hackintosh ({profile.bootloader or 'custom EFI'})"
            + (f" с кекстами: {', '.join(profile.hackintosh_kexts)}" if profile.hackintosh_kexts else "")
            + "."
        )
        notes.append(
            "D3DMetal (Apple GPTK) недоступен на x86_64/Hackintosh — активирован безопасный профиль."
        )

    if gpu is None:
        warnings.append("Видеокарта не определена — выбран безопасный fallback WineD3D.")
        return "wined3d", warnings, notes

    if gpu.vendor == "amd":
        if profile.platform_kind == "intel_mac":
            notes.append(
                f"Intel Mac / MacBook с дискретной AMD ({gpu.name}): включено переключение на dGPU, "
                "буферизация команд Metal и профиль пониженного фреймтайма (8.4 ms)."
            )
        if gpu.metal_version == "metal3":
            notes.append(
                f"AMD GPU ({gpu.name}) с поддержкой Metal 3: оптимальны DXMT (DX11/10) и DXVK-macOS (DX9/10/11)."
            )
            return "dxmt", warnings, notes
        notes.append(
            f"AMD GPU ({gpu.name}): рекомендуется DXVK-macOS + MoltenVK для лучшей совместимости."
        )
        return "dxvk", warnings, notes

    if gpu.vendor == "nvidia":
        warnings.append(
            f"Nvidia GPU ({gpu.name}): на современных macOS Metal-драйверы ограничены. "
            "Рекомендуется WineD3D (OpenGL) или legacy Web Drivers."
        )
        return "wined3d", warnings, notes

    if gpu.vendor == "intel":
        warnings.append(
            f"Встроенная графика Intel ({gpu.name}): возможны ограничения VRAM и Metal. "
            "Для DX9–DX11 лучше пробовать DXVK-macOS, при артефактах — WineD3D."
        )
        return "dxvk", warnings, notes

    return "wined3d", warnings, notes


def detect_system(mock: Optional[str] = None) -> SystemProfile:
    """Inspect the host macOS/Hackintosh system (or return a mock profile)."""
    env_mock = mock or os.environ.get("MACTONIUM_MOCK_PROFILE")
    if env_mock:
        return mock_profile(env_mock)

    os_name = platform.system()
    machine = platform.machine().lower()
    is_macos = os_name == "Darwin"

    if not is_macos:
        profile = SystemProfile(
            os_name=os_name,
            os_version=platform.release(),
            os_major=0,
            arch=machine or "x86_64",
            cpu_brand=platform.processor() or "Host CPU",
            cpu_cores=os.cpu_count() or 1,
            memory_gb=0.0,
            model_identifier=platform.node() or "Non-macOS Host",
            platform_kind="other",
            is_macos=False,
        )
        backend, warnings, notes = recommend_backend_for_profile(profile)
        profile.recommended_backend = backend
        profile.warnings = warnings
        profile.notes = notes
        return profile

    os_version = _run_cmd(["sw_vers", "-productVersion"]) or platform.mac_ver()[0]
    os_major = parse_macos_major(os_version)
    cpu_brand = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor()
    model_id = _run_cmd(["sysctl", "-n", "hw.model"]) or "Mac"
    mem_bytes_raw = _run_cmd(["sysctl", "-n", "hw.memsize"])
    memory_gb = round(int(mem_bytes_raw) / (1024**3), 1) if mem_bytes_raw.isdigit() else 0.0
    cores_raw = _run_cmd(["sysctl", "-n", "hw.physicalcpu"])
    cpu_cores = int(cores_raw) if cores_raw.isdigit() else (os.cpu_count() or 1)

    translated = _run_cmd(["sysctl", "-n", "sysctl.proc_translated"]) == "1"
    is_apple_silicon = machine == "arm64" or translated or "apple m" in cpu_brand.lower()

    avx2_out = _run_cmd(["sysctl", "-n", "hw.optional.avx2_0"])
    avx2_supported = avx2_out == "1"

    rosetta2 = False
    if is_apple_silicon:
        rosetta_bin = Path("/Library/Apple/usr/share/rosetta/rosetta")
        rosetta2 = rosetta_bin.exists() or bool(_run_cmd(["pgrep", "oahd"]))
    else:
        rosetta2 = True

    sp_json = _run_cmd(["system_profiler", "SPDisplaysDataType", "-json"], timeout=8.0)
    gpus = parse_system_profiler_gpus(sp_json, os_major)
    primary_gpu = pick_primary_gpu(gpus)

    nvram_out = _run_cmd(
        ["nvram", "4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102:opencore-version"]
    )
    if not nvram_out:
        nvram_out = _run_cmd(["nvram", "-p"])
    kext_out = _run_cmd(["kextstat"], timeout=6.0)
    bootloader, bootloader_ver, found_kexts = detect_bootloader_and_kexts(nvram_out, kext_out)

    is_hackintosh = bool(not is_apple_silicon and (bootloader or found_kexts))
    if is_apple_silicon:
        platform_kind = "apple_silicon"
    elif is_hackintosh:
        platform_kind = "hackintosh"
    else:
        platform_kind = "intel_mac"

    profile = SystemProfile(
        os_name="macOS",
        os_version=os_version,
        os_major=os_major,
        arch="arm64" if is_apple_silicon else machine,
        cpu_brand=cpu_brand,
        cpu_cores=cpu_cores,
        memory_gb=memory_gb,
        model_identifier=model_id,
        platform_kind=platform_kind,
        is_macos=True,
        is_apple_silicon=is_apple_silicon,
        is_hackintosh=is_hackintosh,
        bootloader=bootloader,
        bootloader_version=bootloader_ver,
        hackintosh_kexts=found_kexts,
        rosetta2_installed=rosetta2,
        avx2_supported=avx2_supported,
        gpus=gpus,
        primary_gpu=primary_gpu,
    )
    backend, warnings, notes = recommend_backend_for_profile(profile)
    profile.recommended_backend = backend
    profile.warnings = warnings
    profile.notes = notes
    return profile


def mock_profile(name: str) -> SystemProfile:
    """Return realistic simulated profiles for testing and preview mode."""
    key = name.strip().lower()
    if key in ("apple-silicon", "m3", "arm64", "silicon"):
        gpu = GPUInfo(
            name="Apple M3 Max (40-core)",
            vendor="apple",
            vram_mb=36864,
            metal_version="metal3",
            is_discrete=False,
        )
        profile = SystemProfile(
            os_name="macOS",
            os_version="15.2",
            os_major=15,
            arch="arm64",
            cpu_brand="Apple M3 Max",
            cpu_cores=16,
            memory_gb=36.0,
            model_identifier="Mac15,9",
            platform_kind="apple_silicon",
            is_macos=True,
            is_apple_silicon=True,
            rosetta2_installed=True,
            avx2_supported=True,
            gpus=[gpu],
            primary_gpu=gpu,
            is_mock=True,
        )
    elif key in ("hackintosh-amd", "hackintosh", "opencore", "amd"):
        gpu = GPUInfo(
            name="AMD Radeon RX 6800 XT",
            vendor="amd",
            vram_mb=16384,
            metal_version="metal3",
            is_discrete=True,
        )
        profile = SystemProfile(
            os_name="macOS",
            os_version="14.7",
            os_major=14,
            arch="x86_64",
            cpu_brand="AMD Ryzen 7 5800X3D 8-Core Processor",
            cpu_cores=8,
            memory_gb=32.0,
            model_identifier="MacPro7,1",
            platform_kind="hackintosh",
            is_macos=True,
            is_apple_silicon=False,
            is_hackintosh=True,
            bootloader="OpenCore",
            bootloader_version="REL-101-2024-08-05",
            hackintosh_kexts=["Lilu", "WhateverGreen", "VirtualSMC", "AppleALC"],
            rosetta2_installed=True,
            avx2_supported=True,
            gpus=[gpu],
            primary_gpu=gpu,
            is_mock=True,
        )
    elif key in ("hackintosh-intel", "intel-igpu", "igpu"):
        gpu = GPUInfo(
            name="Intel UHD Graphics 630",
            vendor="intel",
            vram_mb=1536,
            metal_version="metal2",
            is_discrete=False,
        )
        profile = SystemProfile(
            os_name="macOS",
            os_version="13.6.9",
            os_major=13,
            arch="x86_64",
            cpu_brand="Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz",
            cpu_cores=6,
            memory_gb=16.0,
            model_identifier="iMac20,1",
            platform_kind="hackintosh",
            is_macos=True,
            is_apple_silicon=False,
            is_hackintosh=True,
            bootloader="OpenCore",
            bootloader_version="REL-099-2024-04-01",
            hackintosh_kexts=["Lilu", "WhateverGreen", "VirtualSMC", "AppleALC"],
            rosetta2_installed=True,
            avx2_supported=True,
            gpus=[gpu],
            primary_gpu=gpu,
            is_mock=True,
        )
    else:  # "intel-mac"
        gpu = GPUInfo(
            name="AMD Radeon Pro 5500M",
            vendor="amd",
            vram_mb=8192,
            metal_version="metal3",
            is_discrete=True,
        )
        profile = SystemProfile(
            os_name="macOS",
            os_version="14.6",
            os_major=14,
            arch="x86_64",
            cpu_brand="Intel(R) Core(TM) i9-9980HK CPU @ 2.40GHz",
            cpu_cores=8,
            memory_gb=32.0,
            model_identifier="MacBookPro16,1",
            platform_kind="intel_mac",
            is_macos=True,
            is_apple_silicon=False,
            is_hackintosh=False,
            rosetta2_installed=True,
            avx2_supported=True,
            gpus=[gpu],
            primary_gpu=gpu,
            is_mock=True,
        )

    backend, warnings, notes = recommend_backend_for_profile(profile)
    profile.recommended_backend = backend
    profile.warnings = warnings
    profile.notes = notes
    return profile
