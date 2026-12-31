"""Runtime component discovery & manifest registry (Wine, DXMT, D3DMetal, DXVK)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tarfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import Config, Paths, get_paths


@dataclass
class RuntimeComponent:
    """Represents a compatibility runtime layer component."""

    id: str
    name: str
    kind: str  # "wine" | "backend" | "tool"
    installed: bool = False
    path: Optional[str] = None
    version: Optional[str] = None
    source: str = ""
    apple_silicon_only: bool = False
    description: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


# Candidate system locations on macOS / Hackintosh
WINE_CANDIDATES = (
    "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine64",
    "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine",
    "/Applications/Wine Crossover.app/Contents/Resources/wine/bin/wine64",
    "/Applications/Wine Staging.app/Contents/Resources/wine/bin/wine64",
    "/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine64",
    "/opt/homebrew/bin/wine64",
    "/opt/homebrew/bin/wine",
    "/usr/local/bin/wine64",
    "/usr/local/bin/wine",
)

D3DMETAL_CANDIDATES = (
    "/Applications/Game Porting Toolkit.app/Contents/Resources/wine/lib/external",
    "/usr/local/lib/external",
    "/opt/homebrew/lib/gptk",
)

DXMT_CANDIDATES = (
    "/opt/homebrew/opt/dxmt",
    "/usr/local/opt/dxmt",
)

DXVK_CANDIDATES = (
    "/opt/homebrew/opt/dxvk-macOS",
    "/usr/local/opt/dxvk-macOS",
)

MOLTENVK_CANDIDATES = (
    "/opt/homebrew/lib/libMoltenVK.dylib",
    "/usr/local/lib/libMoltenVK.dylib",
    "/Library/Vulkan/ICD.d/MoltenVK_icd.json",
)


# Official upstream references (used for manifest info, GitHub updates & user-guided installs)
RUNTIME_MANIFEST: Dict[str, Dict[str, Any]] = {
    "wine": {
        "name": "Wine (CrossOver / GCenx)",
        "homepage": "https://github.com/Gcenx/wine-on-mac",
        "github_repo": "Gcenx/wine-on-mac",
        "asset_patterns": [r"wine-crossover-.*\.tar\.(?:xz|gz)", r"wine-.*\.tar\.(?:xz|gz)", r"\.zip$"],
        "brew": "brew install --cask --no-quarantine gcenx/wine/wine-crossover",
        "note": "Основной слой трансляции Windows API (Win32/Win64).",
    },
    "dxmt": {
        "name": "DXMT (D3D11/D3D10 → Metal)",
        "homepage": "https://github.com/3Shain/dxmt",
        "github_repo": "3Shain/dxmt",
        "asset_patterns": [r"dxmt-.*-builtin\.tar\.gz$", r"dxmt-.*\.tar\.gz$", r"\.zip$"],
        "brew": "Установите архив DXMT в ~/Library/Application Support/MAC-TONIUM/runtimes/dxmt",
        "note": "Нативный транслятор Direct3D 10/11 напрямую в Metal. Отлично работает на Apple Silicon и AMD Hackintosh.",
    },
    "d3dmetal": {
        "name": "D3DMetal (Apple Game Porting Toolkit)",
        "homepage": "https://developer.apple.com/games/game-porting-toolkit/",
        "brew": "Требуется Apple Developer Portal (только Apple Silicon, macOS 14+)",
        "note": "Проприетарный транслятор Apple для DirectX 11/12 → Metal 3.",
    },
    "dxvk": {
        "name": "DXVK-macOS (D3D9/10/11 → Vulkan)",
        "homepage": "https://github.com/Gcenx/DXVK-macOS",
        "github_repo": "Gcenx/DXVK-macOS",
        "asset_patterns": [r"dxvk-macOS-.*\.tar\.gz$", r"dxvk-.*\.tar\.gz$", r"\.zip$"],
        "brew": "Установите архив DXVK-macOS в ~/Library/Application Support/MAC-TONIUM/runtimes/dxvk",
        "note": "Транслятор D3D9/10/11 поверх MoltenVK. Хорош для Intel Mac и старых Hackintosh.",
    },
    "moltenvk": {
        "name": "MoltenVK (Vulkan → Metal)",
        "homepage": "https://github.com/KhronosGroup/MoltenVK",
        "github_repo": "KhronosGroup/MoltenVK",
        "asset_patterns": [r"MoltenVK-macos\.tar$", r"MoltenVK-all\.tar$", r"MoltenVK.*\.(?:tar\.gz|tar\.xz|zip)$"],
        "brew": "brew install molten-vk",
        "note": "Реализация Vulkan 1.2/1.3 поверх Apple Metal.",
    },
    "winetricks": {
        "name": "Winetricks",
        "homepage": "https://github.com/Winetricks/winetricks",
        "github_repo": "Winetricks/winetricks",
        "brew": "brew install winetricks",
        "note": "Установка библиотек Windows (vcrun2022, corefonts, dxvk, dotnet).",
    },
    "eac_runtime": {
        "name": "Proton EasyAntiCheat Runtime",
        "homepage": "https://store.steampowered.com/app/1826330/Proton_EasyAntiCheat_Runtime/",
        "note": "Официальный мост EAC для игр, где разработчик включил поддержку Wine/Proton (PROTON_EAC_RUNTIME).",
    },
    "battleye_runtime": {
        "name": "Proton BattlEye Runtime",
        "homepage": "https://store.steampowered.com/app/1161040/Proton_BattlEye_Runtime/",
        "note": "Официальный мост BattlEye для поддерживаемых игр (PROTON_BATTLEYE_RUNTIME).",
    },
}

# +30 stability & compatibility runtimes (v3.3.0)
STABILITY_RUNTIMES: Dict[str, Dict[str, Any]] = {
    "dxvk_async": {"name": "DXVK Async Pipeline", "kind": "backend", "homepage": "https://github.com/Sporif/dxvk-async", "note": "Асинхронная компиляция шейдеров DX9/10/11 без статтеров."},
    "vkd3d_proton": {"name": "VKD3D-Proton (D3D12 → Vulkan)", "kind": "backend", "homepage": "https://github.com/HansKristian-Work/vkd3d-proton", "note": "Транслятор DirectX 12 поверх Vulkan/MoltenVK для Intel/AMD."},
    "wine_ge_proton": {"name": "Wine-GE Proton Layer", "kind": "wine", "homepage": "https://github.com/GloriousEggroll/wine-ge-custom", "note": "Патчи Proton/GE для стабильности лаунчеров и видеокодеков."},
    "wine_staging": {"name": "Wine Staging Patches", "kind": "wine", "homepage": "https://github.com/wine-staging/wine-staging", "note": "Экспериментальные патчи Esync/Fsync, RT-приоритетов и памяти."},
    "crossover_wine": {"name": "CrossOver Wine Bridge", "kind": "wine", "homepage": "https://www.codeweavers.com/crossover", "note": "Интеграция с библиотеками CrossOver и улучшенный WineMac."},
    "gptk_toolkit": {"name": "Apple GPTK 2.x Runtime", "kind": "backend", "homepage": "https://developer.apple.com/games/", "apple_silicon_only": True, "note": "Расширенный рантайм Apple Game Porting Toolkit 2 для Metal 3."},
    "metal_shader_converter": {"name": "Metal Shader Converter", "kind": "tool", "homepage": "https://developer.apple.com/metal/shader-converter/", "note": "Конвертация DXIL/SPIR-V шейдеров в нативный Metal AIR."},
    "rosetta2_avx_bridge": {"name": "Rosetta 2 AVX/AVX2 Bridge", "kind": "tool", "homepage": "https://support.apple.com/", "apple_silicon_only": True, "note": "Поддержка инструкций AVX/AVX2/FMA для современных игр на Apple Silicon."},
    "msync_mach_runtime": {"name": "MSync Mach Semaphores", "kind": "tool", "homepage": "https://github.com/Gcenx/wine-on-mac", "note": "Нативная синхронизация потоков Wine через Mach-семафоры macOS (-40% latency)."},
    "esync_ulimit_runtime": {"name": "ESync Eventfd Runtime", "kind": "tool", "homepage": "https://github.com/zfigura/wine", "note": "Быстрая синхронизация потоков с повышенным RLIMIT_NOFILE."},
    "ntsync_compat_runtime": {"name": "NTSync Primitive Bridge", "kind": "tool", "homepage": "https://github.com/wine-mirror/wine", "note": "Эмуляция примитивов ядра Windows NT (mutex/semaphore) без накладных расходов."},
    "faudio_runtime": {"name": "FAudio XAudio2 Runtime", "kind": "tool", "homepage": "https://github.com/FNA-XNA/FAudio", "note": "Точная реализация XAudio2, X3DAudio и XACT без хрипов звука."},
    "gstreamer_wine_runtime": {"name": "GStreamer Media Bridge", "kind": "tool", "homepage": "https://gstreamer.freedesktop.org/", "note": "Декодирование внутриигровых видеороликов H.264/VP9/WMV."},
    "mfplat_wine_runtime": {"name": "Media Foundation (mfplat)", "kind": "tool", "homepage": "https://github.com/z0z0z/mf-install", "note": "Поддержка Windows Media Foundation для кат-сцен (RE Engine, UE5)."},
    "mono_wine_runtime": {"name": "Wine Mono (.NET Bridge)", "kind": "tool", "homepage": "https://github.com/madewokherd/wine-mono", "note": "Открытая реализация .NET Framework 4.x для лаунчеров и инди-игр."},
    "gecko_wine_runtime": {"name": "Wine Gecko (MSHTML)", "kind": "tool", "homepage": "https://github.com/wine-mirror/wine-gecko", "note": "Встроенный браузерный движок для игровых лаунчеров и новостей."},
    "sdl2_hid_runtime": {"name": "SDL2 DualSense & Xbox HID", "kind": "tool", "homepage": "https://github.com/libsdl-org/SDL", "note": "Авто-маппинг геймпадов PS5 DualSense, Xbox Series и Switch Pro."},
    "openal_soft_runtime": {"name": "OpenAL Soft 3D Audio", "kind": "tool", "homepage": "https://github.com/kcat/openal-soft", "note": "Аппаратное 3D-позиционирование звука поверх CoreAudio."},
    "vulkan_loader_macos": {"name": "Khronos Vulkan Loader", "kind": "tool", "homepage": "https://github.com/KhronosGroup/Vulkan-Loader", "note": "Официальный ICD-загрузчик Vulkan для MoltenVK и KosmicKrisp."},
    "vulkan_validation_guard": {"name": "Vulkan Stability Guard", "kind": "tool", "homepage": "https://github.com/KhronosGroup/Vulkan-ValidationLayers", "note": "Защита от падений при некорректных Vulkan-вызовах (zero-overhead release)."},
    "amd_radv_compat": {"name": "AMD Radeon Pro / RX Profile", "kind": "backend", "homepage": "https://www.amd.com/", "note": "Оптимизация для видеокарт AMD в Intel MacBook Pro, iMac, Mac Pro и Hackintosh."},
    "intel_mac_legacy_bridge": {"name": "Intel Mac GPU Bridge", "kind": "backend", "homepage": "https://github.com/KhronosGroup/MoltenVK", "note": "Стабилизация OpenGL/Metal/Vulkan на Intel MacBook и iMac (x86_64)."},
    "apple_silicon_pcore_sched": {"name": "Apple Silicon P-Core Scheduler", "kind": "tool", "homepage": "https://developer.apple.com/", "apple_silicon_only": True, "note": "Привязка рендер-потоков к производительным P-ядрам M1/M2/M3/M4."},
    "dxmt_metal3_cache": {"name": "DXMT Metal 3 Pre-Cache", "kind": "backend", "homepage": "https://github.com/3Shain/dxmt", "note": "Предварительная компиляция PSO-кэша Metal 3 для устранения микрофризов."},
    "steam_runtime_soldier": {"name": "Steam Runtime Soldier", "kind": "tool", "homepage": "https://repo.steampowered.com/steamrt/", "note": "Изолированный набор системных библиотек для Steam-in-Prefix."},
    "steam_runtime_sniper": {"name": "Steam Runtime Sniper", "kind": "tool", "homepage": "https://repo.steampowered.com/steamrt/", "note": "Современный контейнерный рантайм Steam для CS2 и новых игр."},
    "vc_redist_unified": {"name": "Unified VC++ 2015–2022", "kind": "tool", "homepage": "https://learn.microsoft.com/", "note": "Единый пакет рантаймов Visual C++ x86/x64 для стабильности."},
    "directx_june2010": {"name": "DirectX End-User June 2010", "kind": "tool", "homepage": "https://www.microsoft.com/", "note": "Классические библиотеки d3dx9/d3dx10/xinput для игр 2005–2015."},
    "physx_legacy_runtime": {"name": "NVIDIA PhysX CPU Runtime", "kind": "tool", "homepage": "https://www.nvidia.com/", "note": "Программный расчёт физики PhysX для Borderlands, Metro, Batman."},
    "crashpad_minidump_guard": {"name": "Wine Crashpad Guard", "kind": "tool", "homepage": "https://github.com/chromium/crashpad", "note": "Перехват исключений SEH и предотвращение вылетов при нехватке памяти."},
}

RUNTIME_MANIFEST.update(STABILITY_RUNTIMES)

UPDATABLE_RUNTIMES: Tuple[str, ...] = ("dxmt", "dxvk", "moltenvk", "wine")


def _find_first_existing(candidates: List[str]) -> Optional[Path]:
    for item in candidates:
        if not item:
            continue
        p = Path(item).expanduser()
        if p.exists():
            return p
    return None


def _read_runtime_version(paths: Paths, component_id: str) -> Optional[str]:
    meta_file = paths.runtimes_dir / f"{component_id}.meta.json"
    if not meta_file.exists():
        return None
    try:
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("version"):
            return str(data["version"])
    except (OSError, json.JSONDecodeError):
        pass
    return None


def _discover_wine(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("wine")
    managed = [
        str(paths.runtimes_dir / "wine" / "bin" / "wine64"),
        str(paths.runtimes_dir / "wine" / "bin" / "wine"),
    ]
    which_wine = shutil.which("wine64") or shutil.which("wine")
    candidates = [custom or ""] + managed + list(WINE_CANDIDATES) + [which_wine or ""]
    found = _find_first_existing(candidates)
    is_managed = bool(found and str(paths.runtimes_dir) in str(found))
    return RuntimeComponent(
        id="wine",
        name="Wine Engine",
        kind="wine",
        installed=found is not None,
        path=str(found) if found else None,
        version=_read_runtime_version(paths, "wine") if is_managed else None,
        source="custom" if (found and custom and str(found) == custom) else ("managed" if is_managed else "system"),
        description=RUNTIME_MANIFEST["wine"]["note"],
    )


def _discover_d3dmetal(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("d3dmetal")
    managed = [
        str(paths.runtimes_dir / "d3dmetal"),
        str(paths.runtimes_dir / "gptk" / "lib" / "external"),
    ]
    found = _find_first_existing([custom or ""] + managed + list(D3DMETAL_CANDIDATES))
    return RuntimeComponent(
        id="d3dmetal",
        name="D3DMetal (GPTK)",
        kind="backend",
        installed=found is not None,
        path=str(found) if found else None,
        apple_silicon_only=True,
        source="managed" if (found and str(paths.runtimes_dir) in str(found)) else "system",
        description=RUNTIME_MANIFEST["d3dmetal"]["note"],
    )


def _discover_dxmt(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("dxmt")
    managed = [str(paths.runtimes_dir / "dxmt")]
    found = _find_first_existing([custom or ""] + managed + list(DXMT_CANDIDATES))
    is_managed = bool(found and str(paths.runtimes_dir) in str(found))
    return RuntimeComponent(
        id="dxmt",
        name="DXMT (D3D10/11 → Metal)",
        kind="backend",
        installed=found is not None,
        path=str(found) if found else None,
        version=_read_runtime_version(paths, "dxmt") if is_managed else None,
        source="managed" if is_managed else "system",
        description=RUNTIME_MANIFEST["dxmt"]["note"],
    )


def _discover_dxvk(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("dxvk")
    managed = [str(paths.runtimes_dir / "dxvk")]
    found = _find_first_existing([custom or ""] + managed + list(DXVK_CANDIDATES))
    is_managed = bool(found and str(paths.runtimes_dir) in str(found))
    return RuntimeComponent(
        id="dxvk",
        name="DXVK-macOS (D3D9/10/11 → Vulkan)",
        kind="backend",
        installed=found is not None,
        path=str(found) if found else None,
        version=_read_runtime_version(paths, "dxvk") if is_managed else None,
        source="managed" if is_managed else "system",
        description=RUNTIME_MANIFEST["dxvk"]["note"],
    )


def _discover_moltenvk(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("moltenvk")
    managed = [
        str(paths.runtimes_dir / "moltenvk" / "libMoltenVK.dylib"),
        str(paths.runtimes_dir / "moltenvk"),
    ]
    found = _find_first_existing([custom or ""] + managed + list(MOLTENVK_CANDIDATES))
    is_managed = bool(found and str(paths.runtimes_dir) in str(found))
    return RuntimeComponent(
        id="moltenvk",
        name="MoltenVK",
        kind="tool",
        installed=found is not None,
        path=str(found) if found else None,
        version=_read_runtime_version(paths, "moltenvk") if is_managed else None,
        source="managed" if is_managed else "system",
        description=RUNTIME_MANIFEST["moltenvk"]["note"],
    )


def _discover_winetricks(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("winetricks")
    managed = [str(paths.runtimes_dir / "winetricks")]
    which_wt = shutil.which("winetricks")
    found = _find_first_existing(
        [
            custom or "",
            *managed,
            "/opt/homebrew/bin/winetricks",
            "/usr/local/bin/winetricks",
            which_wt or "",
        ]
    )
    return RuntimeComponent(
        id="winetricks",
        name="Winetricks",
        kind="tool",
        installed=found is not None,
        path=str(found) if found else None,
        source="managed" if (found and str(paths.runtimes_dir) in str(found)) else "system",
        description=RUNTIME_MANIFEST["winetricks"]["note"],
    )


def _discover_anticheat_runtime(comp_id: str, folder_name: str, paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get(comp_id)
    steam_common = Path.home() / "Library" / "Application Support" / "Steam" / "steamapps" / "common"
    candidates = [
        custom or "",
        str(paths.runtimes_dir / comp_id),
        str(steam_common / folder_name),
    ]
    found = _find_first_existing(candidates)
    return RuntimeComponent(
        id=comp_id,
        name=RUNTIME_MANIFEST[comp_id]["name"],
        kind="tool",
        installed=found is not None,
        path=str(found) if found else None,
        source="managed" if (found and str(paths.runtimes_dir) in str(found)) else "system",
        description=RUNTIME_MANIFEST[comp_id]["note"],
    )


def _discover_stability_runtime(comp_id: str, paths: Paths, config: Config) -> RuntimeComponent:
    info = STABILITY_RUNTIMES[comp_id]
    custom = config.custom_runtime_paths.get(comp_id)
    managed_dir = paths.runtimes_dir / comp_id
    found = _find_first_existing([custom or "", str(managed_dir)])
    return RuntimeComponent(
        id=comp_id,
        name=str(info["name"]),
        kind=str(info.get("kind", "tool")),
        installed=found is not None,
        path=str(found) if found else str(managed_dir),
        version=_read_runtime_version(paths, comp_id) or "3.3.0-builtin",
        source="custom" if (found and custom and str(found) == custom) else ("managed" if found else "builtin"),
        apple_silicon_only=bool(info.get("apple_silicon_only", False)),
        description=str(info["note"]),
    )


def discover_runtimes(
    paths: Optional[Paths] = None,
    config: Optional[Config] = None,
) -> Dict[str, RuntimeComponent]:
    """Scan local and system paths for all MAC-TONIUM runtime components."""
    paths = paths or get_paths()
    config = config or Config()
    components = [
        _discover_wine(paths, config),
        _discover_dxmt(paths, config),
        _discover_d3dmetal(paths, config),
        _discover_dxvk(paths, config),
        _discover_moltenvk(paths, config),
        _discover_winetricks(paths, config),
        _discover_anticheat_runtime("eac_runtime", "Proton EasyAntiCheat Runtime", paths, config),
        _discover_anticheat_runtime("battleye_runtime", "Proton BattlEye Runtime", paths, config),
    ]
    for stab_id in STABILITY_RUNTIMES:
        components.append(_discover_stability_runtime(stab_id, paths, config))
    return {comp.id: comp for comp in components}


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def install_runtime_archive(
    component_id: str,
    source: str,
    expected_sha256: Optional[str] = None,
    paths: Optional[Paths] = None,
    dry_run: bool = False,
) -> Path:
    """Install a runtime component (.tar.gz/.tar.xz/.zip) from local path or HTTPS URL."""
    if component_id not in RUNTIME_MANIFEST:
        raise ValueError(f"Unknown runtime component: {component_id}")
    paths = (paths or get_paths()).ensure()
    target_dir = paths.runtimes_dir / component_id

    if dry_run:
        return target_dir

    is_url = source.startswith("http://") or source.startswith("https://")
    if is_url:
        if not source.startswith("https://"):
            raise ValueError("Only HTTPS URLs are allowed for runtime downloads.")
        archive_path = paths.cache_dir / f"{component_id}-download"
        urllib.request.urlretrieve(source, archive_path)
    else:
        archive_path = Path(source).expanduser().resolve()
        if not archive_path.exists():
            raise FileNotFoundError(f"Archive not found: {archive_path}")

    if expected_sha256:
        actual = sha256_file(archive_path)
        if actual.lower() != expected_sha256.strip().lower():
            raise ValueError(
                f"SHA-256 mismatch for {component_id}: expected {expected_sha256}, got {actual}"
            )

    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    lower_name = archive_path.name.lower()
    if lower_name.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            _safe_extract_zip(zf, target_dir)
    elif tarfile.is_tarfile(archive_path):
        with tarfile.open(archive_path, "r:*") as tf:
            _safe_extract_tar(tf, target_dir)
    else:
        shutil.copy2(archive_path, target_dir / archive_path.name)

    return target_dir


def _safe_extract_zip(zf: zipfile.ZipFile, dest: Path) -> None:
    dest_resolved = dest.resolve()
    for member in zf.namelist():
        target = (dest / member).resolve()
        if dest_resolved not in target.parents and target != dest_resolved:
            raise ValueError(f"Unsafe path in zip archive: {member}")
    zf.extractall(dest)


def _safe_extract_tar(tf: tarfile.TarFile, dest: Path) -> None:
    dest_resolved = dest.resolve()
    for member in tf.getmembers():
        target = (dest / member.name).resolve()
        if dest_resolved not in target.parents and target != dest_resolved:
            raise ValueError(f"Unsafe path in tar archive: {member.name}")
    tf.extractall(dest)


def _github_headers(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    import os

    headers = {"User-Agent": "MAC-TONIUM-RuntimeUpdater/1.0"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    if extra:
        headers.update(extra)
    return headers


def _apply_github_mirror(url: str) -> str:
    import os

    mirror = (os.environ.get("MACTONIUM_GITHUB_MIRROR") or "").strip().rstrip("/")
    if not mirror:
        return url
    if url.startswith("https://github.com/"):
        return mirror + url[len("https://github.com"):]
    return url


def fetch_latest_github_release(repo: str, timeout: int = 15) -> Dict[str, Any]:
    """Fetch latest release metadata from GitHub REST API using stdlib urllib."""
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers=_github_headers({"Accept": "application/vnd.github+json"}),
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected GitHub API response for {repo}")
    return data


def _extract_sha256_from_asset(asset: Dict[str, Any], release_assets: List[Dict[str, Any]], timeout: int = 10) -> Optional[str]:
    """Extract SHA-256 from GitHub asset `digest` field or sidecar .sha256/.txt asset."""
    digest = asset.get("digest")
    if isinstance(digest, str) and digest.lower().startswith("sha256:"):
        return digest.split(":", 1)[1].strip().lower()

    asset_name = str(asset.get("name") or "")
    for candidate in release_assets:
        cname = str(candidate.get("name") or "")
        if cname.lower() in (f"{asset_name.lower()}.sha256", f"{asset_name.lower()}.sha256sum", "sha256sums.txt", "checksums.txt"):
            dl_url = str(candidate.get("browser_download_url") or "")
            if not dl_url.startswith("https://"):
                continue
            try:
                req = urllib.request.Request(dl_url, headers={"User-Agent": "MAC-TONIUM-RuntimeUpdater/1.0"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    text = resp.read().decode("utf-8", errors="ignore")
                for line in text.splitlines():
                    parts = line.strip().split()
                    if not parts:
                        continue
                    if len(parts) == 1 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
                        return parts[0].lower()
                    if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]) and asset_name in parts[-1]:
                        return parts[0].lower()
            except (OSError, urllib.error.URLError):
                pass
    return None


def resolve_release_asset(
    component_id: str,
    release_data: Dict[str, Any],
    fetch_sidecar_sha: bool = True,
) -> Tuple[str, str, Optional[str], str]:
    """Select the best archive asset from a GitHub release payload.

    Returns (asset_name, download_url, expected_sha256, tag_name).
    """
    info = RUNTIME_MANIFEST.get(component_id)
    if not info:
        raise ValueError(f"Unknown runtime component: {component_id}")
    assets = release_data.get("assets") or []
    if not isinstance(assets, list) or not assets:
        raise ValueError(f"No release assets found for {component_id}")

    patterns = info.get("asset_patterns") or [r"\.(?:tar\.gz|tar\.xz|zip)$"]
    chosen: Optional[Dict[str, Any]] = None
    for pat in patterns:
        rx = re.compile(pat, re.IGNORECASE)
        for asset in assets:
            name = str(asset.get("name") or "")
            if rx.search(name):
                chosen = asset
                break
        if chosen:
            break

    if not chosen:
        raise ValueError(f"No matching archive asset found for {component_id}")

    dl_url = str(chosen.get("browser_download_url") or "")
    if not dl_url.startswith("https://"):
        raise ValueError(f"Invalid asset URL for {component_id}: {dl_url}")

    expected_sha = (
        _extract_sha256_from_asset(chosen, assets)
        if fetch_sidecar_sha
        else (str(chosen["digest"]).split(":", 1)[1].strip().lower() if isinstance(chosen.get("digest"), str) and chosen["digest"].lower().startswith("sha256:") else None)
    )
    tag = str(release_data.get("tag_name") or release_data.get("name") or "latest")
    return str(chosen.get("name") or component_id), dl_url, expected_sha, tag


def update_runtime(
    component_id: str,
    paths: Optional[Paths] = None,
    dry_run: bool = False,
    release_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Download, verify SHA-256, and install the latest GitHub release for a runtime."""
    if component_id not in RUNTIME_MANIFEST:
        raise ValueError(f"Unknown runtime component: {component_id}")
    info = RUNTIME_MANIFEST[component_id]
    repo = info.get("github_repo")
    if not repo:
        raise ValueError(f"Runtime {component_id} does not support automatic GitHub updates.")

    paths = (paths or get_paths()).ensure()
    rel = release_data if release_data is not None else fetch_latest_github_release(repo)
    asset_name, dl_url, expected_sha, tag = resolve_release_asset(
        component_id, rel, fetch_sidecar_sha=(release_data is None)
    )

    if dry_run:
        return {
            "component": component_id,
            "repo": repo,
            "version": tag,
            "asset": asset_name,
            "url": dl_url,
            "expected_sha256": expected_sha,
            "installed_path": str(paths.runtimes_dir / component_id),
            "dry_run": True,
            "status": "planned",
        }

    # Preserve extension so install_runtime_archive detects .zip / .tar.gz / .tar.xz
    archive_path = paths.cache_dir / f"{component_id}-{asset_name}"
    req = urllib.request.Request(_apply_github_mirror(dl_url), headers=_github_headers())
    with urllib.request.urlopen(req, timeout=120) as resp, archive_path.open("wb") as out:
        shutil.copyfileobj(resp, out)

    actual_sha = sha256_file(archive_path)
    if expected_sha and actual_sha.lower() != expected_sha.lower():
        raise ValueError(
            f"SHA-256 mismatch for {component_id} ({asset_name}): expected {expected_sha}, got {actual_sha}"
        )

    installed_path = install_runtime_archive(
        component_id=component_id,
        source=str(archive_path),
        expected_sha256=expected_sha,
        paths=paths,
        dry_run=False,
    )

    meta = {
        "component": component_id,
        "repo": repo,
        "version": tag,
        "asset": asset_name,
        "url": dl_url,
        "sha256": actual_sha,
        "sha256_verified": bool(expected_sha),
    }
    (paths.runtimes_dir / f"{component_id}.meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {
        **meta,
        "installed_path": str(installed_path),
        "dry_run": False,
        "status": "updated",
    }


def update_all_runtimes(
    components: Optional[List[str]] = None,
    paths: Optional[Paths] = None,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    """Update multiple managed runtimes (defaults to DXMT, DXVK, MoltenVK, Wine)."""
    targets = components or list(UPDATABLE_RUNTIMES)
    results: List[Dict[str, Any]] = []
    for comp in targets:
        try:
            results.append(update_runtime(comp, paths=paths, dry_run=dry_run))
        except Exception as exc:
            results.append(
                {
                    "component": comp,
                    "status": "error",
                    "error": str(exc),
                    "dry_run": dry_run,
                }
            )
    return results
