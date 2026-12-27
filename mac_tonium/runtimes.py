"""Runtime component discovery & manifest registry (Wine, DXMT, D3DMetal, DXVK)."""

from __future__ import annotations

import hashlib
import shutil
import tarfile
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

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


# Official upstream references (used for manifest info & user-guided installs)
RUNTIME_MANIFEST: Dict[str, Dict[str, str]] = {
    "wine": {
        "name": "Wine (CrossOver / GCenx)",
        "homepage": "https://github.com/Gcenx/wine-on-mac",
        "brew": "brew install --cask --no-quarantine gcenx/wine/wine-crossover",
        "note": "Основной слой трансляции Windows API (Win32/Win64).",
    },
    "dxmt": {
        "name": "DXMT (D3D11/D3D10 → Metal)",
        "homepage": "https://github.com/3Shain/dxmt",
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
        "brew": "Установите архив DXVK-macOS в ~/Library/Application Support/MAC-TONIUM/runtimes/dxvk",
        "note": "Транслятор D3D9/10/11 поверх MoltenVK. Хорош для Intel Mac и старых Hackintosh.",
    },
    "moltenvk": {
        "name": "MoltenVK (Vulkan → Metal)",
        "homepage": "https://github.com/KhronosGroup/MoltenVK",
        "brew": "brew install molten-vk",
        "note": "Реализация Vulkan 1.2/1.3 поверх Apple Metal.",
    },
    "winetricks": {
        "name": "Winetricks",
        "homepage": "https://github.com/Winetricks/winetricks",
        "brew": "brew install winetricks",
        "note": "Установка библиотек Windows (vcrun2022, corefonts, dxvk, dotnet).",
    },
}


def _find_first_existing(candidates: List[str]) -> Optional[Path]:
    for item in candidates:
        if not item:
            continue
        p = Path(item).expanduser()
        if p.exists():
            return p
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
    return RuntimeComponent(
        id="wine",
        name="Wine Engine",
        kind="wine",
        installed=found is not None,
        path=str(found) if found else None,
        source="custom" if (found and custom and str(found) == custom) else ("managed" if found and str(paths.runtimes_dir) in str(found) else "system"),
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
    return RuntimeComponent(
        id="dxmt",
        name="DXMT (D3D10/11 → Metal)",
        kind="backend",
        installed=found is not None,
        path=str(found) if found else None,
        source="managed" if (found and str(paths.runtimes_dir) in str(found)) else "system",
        description=RUNTIME_MANIFEST["dxmt"]["note"],
    )


def _discover_dxvk(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("dxvk")
    managed = [str(paths.runtimes_dir / "dxvk")]
    found = _find_first_existing([custom or ""] + managed + list(DXVK_CANDIDATES))
    return RuntimeComponent(
        id="dxvk",
        name="DXVK-macOS (D3D9/10/11 → Vulkan)",
        kind="backend",
        installed=found is not None,
        path=str(found) if found else None,
        source="managed" if (found and str(paths.runtimes_dir) in str(found)) else "system",
        description=RUNTIME_MANIFEST["dxvk"]["note"],
    )


def _discover_moltenvk(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("moltenvk")
    managed = [str(paths.runtimes_dir / "moltenvk" / "libMoltenVK.dylib")]
    found = _find_first_existing([custom or ""] + managed + list(MOLTENVK_CANDIDATES))
    return RuntimeComponent(
        id="moltenvk",
        name="MoltenVK",
        kind="tool",
        installed=found is not None,
        path=str(found) if found else None,
        source="managed" if (found and str(paths.runtimes_dir) in str(found)) else "system",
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
    ]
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
