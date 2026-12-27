"""Runtime component discovery & manifest registry (Wine, DXMT, D3DMetal, DXVK)."""

from __future__ import annotations

import hashlib
import os
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from dataclasses import asdict, dataclass, field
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
    # Architecture -> DLL stems. Builtin packages are Wine search roots.
    libraries: Dict[str, List[str]] = field(default_factory=dict)
    native_dirs: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


# Candidate system locations on macOS / Hackintosh
GPTK_HOME = "/Applications/Game Porting Toolkit.app/Contents/Resources/wine"
WINE_CANDIDATES = tuple(
    f"/Applications/{app}.app/Contents/Resources/wine/bin/{binary}"
    for app in ("Wine Crossover", "Wine Stable", "Wine Staging", "Wine Devel", "Game Porting Toolkit")
    for binary in ("wine64", "wine")
) + (
    "/opt/homebrew/bin/wine64",
    "/opt/homebrew/bin/wine",
    "/usr/local/bin/wine64",
    "/usr/local/bin/wine",
    "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine64",
    "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine",
)

D3DMETAL_CANDIDATES = (
    f"{GPTK_HOME}/lib/external",
    "/opt/local/libexec/d3dmetal/wine",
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
        "brew": "brew install --cask gcenx/wine/wine-stable",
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


def _find_first_existing(candidates: List[str], executable: bool = False) -> Optional[Path]:
    for item in candidates:
        if not item:
            continue
        p = Path(item).expanduser()
        if p.is_file() and (not executable or os.access(p, os.X_OK)):
            return p.absolute()
    return None


def _wine_candidates(path: Path) -> List[str]:
    """Accept a loader, a Wine directory or a macOS .app including GPTK."""
    if not path.is_dir():
        return [str(path)]
    return [
        str(path / subdir / binary)
        for subdir in ("bin", "Contents/Resources/wine/bin", "Contents/SharedSupport/CrossOver/bin", "")
        for binary in ("wine64", "wine")
    ]


def _discover_wine(paths: Paths, config: Config) -> RuntimeComponent:
    custom = config.custom_runtime_paths.get("wine")
    if custom:
        # A missing explicitly selected engine must not migrate the bottle to a different Wine.
        found = _find_first_existing(_wine_candidates(Path(custom).expanduser()), executable=True)
        source = "custom"
    else:
        root = paths.runtimes_dir / "wine"
        managed = _wine_candidates(root)
        if root.is_dir():
            for child in sorted(root.iterdir()):
                if child.is_dir() and not child.name.startswith("."):
                    managed.extend(_wine_candidates(child))
        found = _find_first_existing(managed, executable=True)
        source = "managed"
        if not found:
            which_wine = shutil.which("wine64") or shutil.which("wine")
            found = _find_first_existing([*WINE_CANDIDATES, which_wine or ""], executable=True)
            source = "system"
    return RuntimeComponent(
        id="wine", name="Wine Engine", kind="wine", installed=found is not None,
        path=str(found) if found else None, source=source, description=RUNTIME_MANIFEST["wine"]["note"],
    )


# DXMT/DXVK releases may put these directories inside a versioned folder.
BUILTIN_DIRS = {"x86_64-windows": "x64", "i386-windows": "x86"}
NATIVE_DIRS = {"x64": "x64", "x32": "x86", "x86": "x86", "system32": "x64", "syswow64": "x86"}
GRAPHICS_DLLS = ("d3d8", "d3d9", "d3d10", "d3d10_1", "d3d10core", "d3d11", "d3d12", "dxgi", "winemetal")


def _package_roots(path: Path):
    """Search only a few levels; never follow directory links inside archives."""
    if not path.is_dir():
        return
    if path.name in BUILTIN_DIRS or path.name in NATIVE_DIRS:
        path = path.parent
    for root, dirs, _ in os.walk(path):
        current = Path(root)
        yield current
        dirs[:] = [] if len(current.parts) - len(path.parts) >= 3 else sorted(
            d for d in dirs if d not in BUILTIN_DIRS and d not in NATIVE_DIRS
            and not d.startswith((".", "__MACOSX"))
        )


def _discover_graphics(component: str, paths: Paths, config: Config) -> RuntimeComponent:
    system = {"dxmt": DXMT_CANDIDATES, "dxvk": DXVK_CANDIDATES, "d3dmetal": D3DMETAL_CANDIDATES}
    manifest = RUNTIME_MANIFEST[component]
    result = RuntimeComponent(component, manifest["name"], "backend",
                              apple_silicon_only=component == "d3dmetal",
                              description=manifest["note"])
    custom = config.custom_runtime_paths.get(component)
    candidates = [("custom", Path(custom).expanduser())] if custom else []
    candidates.append(("managed", paths.runtimes_dir / component))
    if component == "d3dmetal":
        candidates.append(("managed", paths.runtimes_dir / "gptk" / "lib" / "external"))
    candidates.extend(("system", Path(p)) for p in system[component])
    for source, path in candidates:
        for root in _package_roots(path.absolute()):
            if component == "d3dmetal" and (
                (root / "D3DMetal.framework").is_dir() or (root / "libd3dshared.dylib").is_file()
            ):
                result.source, result.installed, result.path = source, True, str(root)
                return result
            for layout in (BUILTIN_DIRS, NATIVE_DIRS):
                libs = {}
                native = {}
                for subdir, arch in layout.items():
                    folder = root / subdir
                    if not folder.is_dir():
                        continue
                    names = [name for name in GRAPHICS_DLLS if (folder / f"{name}.dll").is_file()]
                    required = {"dxmt": {"d3d11"}, "dxvk": {"d3d11", "d3d9", "d3d10core"},
                                "d3dmetal": {"d3d12"}}[component]
                    if required.intersection(names):
                        libs[arch] = names
                        if layout is NATIVE_DIRS:
                            native[arch] = str(folder)
                if libs:
                    result.source, result.installed, result.path = source, True, str(root)
                    result.libraries, result.native_dirs = libs, native
                    return result
    return result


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
    root = paths.runtimes_dir / "winetricks"
    managed = [str(root / "winetricks"), str(root / "bin" / "winetricks"), str(root)]
    which_wt = shutil.which("winetricks")
    found = _find_first_existing(
        [
            custom or "",
            *managed,
            "/opt/homebrew/bin/winetricks",
            "/usr/local/bin/winetricks",
            which_wt or "",
        ],
        executable=True,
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
    wine = _discover_wine(paths, config)
    components = [
        wine,
        *(_discover_graphics(k, paths, config) for k in ("dxmt", "d3dmetal", "dxvk")),
        _discover_moltenvk(paths, config),
        _discover_winetricks(paths, config),
    ]
    resolved = {comp.id: comp for comp in components}
    if wine.path and not config.custom_runtime_paths.get("d3dmetal"):
        external = Path(wine.path).parent.parent / "lib" / "external"
        if (external / "D3DMetal.framework").is_dir() or (external / "libd3dshared.dylib").is_file():
            gptk = resolved["d3dmetal"]
            gptk.installed, gptk.source, gptk.path = True, wine.source, str(external)
    return resolved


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

    # Stage on the same filesystem so a bad archive cannot destroy a working runtime.
    with tempfile.TemporaryDirectory(dir=paths.runtimes_dir, prefix=".install-") as work:
        staging = Path(work) / "new"
        staging.mkdir()
        if source.startswith(("http://", "https://")):
            if not source.startswith("https://"):
                raise ValueError("Only HTTPS URLs are allowed for runtime downloads.")
            archive_path = Path(work) / "download"
            urllib.request.urlretrieve(source, archive_path)
        else:
            archive_path = Path(source).expanduser().resolve()
            if not archive_path.is_file():
                raise FileNotFoundError(f"Archive not found: {archive_path}")

        if expected_sha256 is not None:
            actual = sha256_file(archive_path)
            if actual.lower() != expected_sha256.strip().lower():
                raise ValueError(
                    f"SHA-256 mismatch for {component_id}: expected {expected_sha256}, got {actual}"
                )

        if zipfile.is_zipfile(archive_path):
            with zipfile.ZipFile(archive_path) as zf:
                _safe_extract_zip(zf, staging)
        elif tarfile.is_tarfile(archive_path):
            with tarfile.open(archive_path, "r:*") as tf:
                _safe_extract_tar(tf, staging)
        elif component_id in ("winetricks", "moltenvk") and not archive_path.name.lower().endswith(
            (".zip", ".tar", ".gz", ".xz", ".bz2")
        ):
            name = "winetricks" if component_id == "winetricks" else "libMoltenVK.dylib"
            shutil.copy2(archive_path, staging / name)
            if component_id == "winetricks":
                (staging / name).chmod(0o755)
        else:
            raise ValueError("Нужен неповреждённый архив ZIP или TAR с компонентом.")
        if not any(p.is_file() for p in staging.rglob("*")):
            raise ValueError("В архиве нет файлов.")

        previous = Path(work) / "previous"
        if target_dir.is_symlink():
            raise ValueError("Путь компонента не должен быть символической ссылкой.")
        if target_dir.exists():
            target_dir.rename(previous)
        try:
            staging.rename(target_dir)
        except OSError:
            if previous.exists():
                previous.rename(target_dir)
            raise
    return target_dir


def _safe_extract_zip(zf: zipfile.ZipFile, dest: Path) -> None:
    dest_resolved = dest.resolve()
    for member in zf.namelist():
        target = (dest / member).resolve()
        if dest_resolved not in target.parents and target != dest_resolved:
            raise ValueError(f"Unsafe path in zip archive: {member}")
    zf.extractall(dest)
    for member in zf.infolist():
        if not member.is_dir() and (member.external_attr >> 16) & 0o111:
            (dest / member.filename).chmod(0o755)


def _safe_extract_tar(tf: tarfile.TarFile, dest: Path) -> None:
    dest_resolved = dest.resolve()
    for member in tf.getmembers():
        target = (dest / member.name).resolve()
        if dest_resolved not in target.parents and target != dest_resolved:
            raise ValueError(f"Unsafe path in tar archive: {member.name}")
        if not hasattr(tarfile, "data_filter") and not (member.isfile() or member.isdir()):
            raise ValueError(f"Unsupported tar member: {member.name}")
    if hasattr(tarfile, "data_filter"):
        tf.extractall(dest, filter="data")
    else:  # Python 3.9 builds without the backported data filter
        tf.extractall(dest)
