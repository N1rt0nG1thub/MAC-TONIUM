"""Multi-build Wine manager, per-game bindings, ulimit tuning & prefix tools."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Config, Paths, get_paths
from .prefixes import ensure_prefix
from .runtimes import WINE_CANDIDATES, _safe_extract_tar, _safe_extract_zip, sha256_file


SILENT_WINETRICKS_PRESETS = (
    "corefonts",
    "tahoma",
    "vcrun2019",
    "vcrun2022",
    "d3dcompiler_47",
    "dotnet48",
    "physx",
    "xact",
    "mfplat",
    # +10 new libraries in MAC-TONIUM v3.3.0
    "vcrun2015",
    "vcrun2017",
    "d3dx9",
    "d3dx10",
    "d3dx11_43",
    "d3dcompiler_43",
    "xinput",
    "faudio",
    "dotnet6",
    "dotnet8",
)

LIBRARY_CATALOG: Dict[str, Dict[str, str]] = {
    "corefonts": {"category": "Fonts", "note": "Базовые шрифты Windows (Arial, Times, Courier)."},
    "tahoma": {"category": "Fonts", "note": "Системный шрифт Tahoma для интерфейсов и лаунчеров."},
    "vcrun2015": {"category": "VC++", "note": "Visual C++ 2015 Redistributable."},
    "vcrun2017": {"category": "VC++", "note": "Visual C++ 2017 Redistributable."},
    "vcrun2019": {"category": "VC++", "note": "Visual C++ 2019 Redistributable."},
    "vcrun2022": {"category": "VC++", "note": "Visual C++ 2022 Redistributable (новейшие игры и CS2)."},
    "d3dx9": {"category": "DirectX", "note": "Библиотеки DirectX 9 Extensions (d3dx9_43 и др.)."},
    "d3dx10": {"category": "DirectX", "note": "Библиотеки DirectX 10 Extensions."},
    "d3dx11_43": {"category": "DirectX", "note": "Библиотеки DirectX 11 Extensions (d3dx11_43)."},
    "d3dcompiler_43": {"category": "DirectX", "note": "HLSL-компилятор шейдеров v43."},
    "d3dcompiler_47": {"category": "DirectX", "note": "HLSL-компилятор шейдеров v47 (DX11/DX12)."},
    "xinput": {"category": "Input", "note": "Библиотека XInput для геймпадов Xbox / DualSense."},
    "faudio": {"category": "Audio", "note": "Нативный аудиодвижок FAudio (XAudio2/X3DAudio)."},
    "xact": {"category": "Audio", "note": "Microsoft XACT Audio Engine."},
    "mfplat": {"category": "Media", "note": "Windows Media Foundation для видеороликов."},
    "physx": {"category": "Physics", "note": "NVIDIA PhysX System Software."},
    "dotnet48": {"category": ".NET", "note": ".NET Framework 4.8 для лаунчеров и модов."},
    "dotnet6": {"category": ".NET", "note": ".NET 6 Desktop Runtime."},
    "dotnet8": {"category": ".NET", "note": ".NET 8 Desktop Runtime."},
}

WINE_TOOL_BINARIES = {
    "cfg": "winecfg",
    "regedit": "regedit",
    "taskmgr": "taskmgr",
    "kill": "wineserver",
}


@dataclass
class WineBuild:
    """Represents an installed Wine engine build."""

    id: str
    name: str
    binary: str
    source: str  # "managed-build" | "managed" | "system" | "custom"
    active: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _bindings_file(paths: Paths) -> Path:
    return paths.data_dir / "wine_bindings.json"


def load_wine_bindings(paths: Optional[Paths] = None) -> Dict[str, str]:
    paths = paths or get_paths()
    bf = _bindings_file(paths)
    if not bf.exists():
        return {}
    try:
        data = json.loads(bf.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_wine_bindings(bindings: Dict[str, str], paths: Optional[Paths] = None) -> Path:
    paths = (paths or get_paths()).ensure()
    bf = _bindings_file(paths)
    bf.write_text(json.dumps(bindings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return bf


def discover_wine_builds(
    paths: Optional[Paths] = None,
    config: Optional[Config] = None,
) -> List[WineBuild]:
    """List all available Wine builds (managed multi-builds + system installs)."""
    paths = paths or get_paths()
    config = config or Config()
    bindings = load_wine_bindings(paths)
    default_id = bindings.get("default")
    builds: List[WineBuild] = []
    seen_bins: set[str] = set()

    builds_dir = paths.runtimes_dir / "wine-builds"
    if builds_dir.exists():
        for entry in sorted(builds_dir.iterdir()):
            if not entry.is_dir():
                continue
            for rel in ("bin/wine64", "bin/wine", "Contents/Resources/wine/bin/wine64"):
                cand = entry / rel
                if cand.exists():
                    s = str(cand)
                    if s not in seen_bins:
                        seen_bins.add(s)
                        builds.append(
                            WineBuild(
                                id=entry.name,
                                name=f"Managed ({entry.name})",
                                binary=s,
                                source="managed-build",
                                active=(default_id == entry.name),
                            )
                        )
                    break

    managed_default = [
        paths.runtimes_dir / "wine" / "bin" / "wine64",
        paths.runtimes_dir / "wine" / "bin" / "wine",
    ]
    for cand in managed_default:
        if cand.exists() and str(cand) not in seen_bins:
            seen_bins.add(str(cand))
            builds.append(
                WineBuild(
                    id="managed-wine",
                    name="MAC-TONIUM Managed Wine",
                    binary=str(cand),
                    source="managed",
                    active=(default_id == "managed-wine"),
                )
            )
            break

    if config.custom_runtime_paths.get("wine"):
        cp = Path(config.custom_runtime_paths["wine"]).expanduser()
        if cp.exists() and str(cp) not in seen_bins:
            seen_bins.add(str(cp))
            builds.append(
                WineBuild(
                    id="custom",
                    name="Custom Wine",
                    binary=str(cp),
                    source="custom",
                    active=(default_id == "custom"),
                )
            )

    for cand_str in WINE_CANDIDATES:
        cp = Path(cand_str)
        if cp.exists() and str(cp) not in seen_bins:
            seen_bins.add(str(cp))
            bid = cp.parent.parent.parent.name.lower().replace(" ", "-").replace(".app", "")
            builds.append(
                WineBuild(
                    id=bid or "system-wine",
                    name=f"System ({cp.parent.parent.parent.name})",
                    binary=str(cp),
                    source="system",
                    active=(default_id == bid),
                )
            )

    which_wine = shutil.which("wine64") or shutil.which("wine")
    if which_wine and which_wine not in seen_bins:
        builds.append(
            WineBuild(
                id="path-wine",
                name="PATH Wine",
                binary=which_wine,
                source="system",
                active=(default_id == "path-wine"),
            )
        )

    return builds


def install_wine_build(
    build_id: str,
    source: str,
    expected_sha256: Optional[str] = None,
    paths: Optional[Paths] = None,
    dry_run: bool = False,
) -> Path:
    """Install a named Wine build (e.g. wine-staging, wine-cx, wine-gcenx) into wine-builds/."""
    import tarfile
    import urllib.request
    import zipfile

    paths = (paths or get_paths()).ensure()
    safe_id = "".join(c if c.isalnum() or c in "-_." else "-" for c in build_id).strip("-") or "wine-custom"
    target_dir = paths.runtimes_dir / "wine-builds" / safe_id
    if dry_run:
        return target_dir

    if source.startswith("https://"):
        archive_path = paths.cache_dir / f"wine-build-{safe_id}"
        urllib.request.urlretrieve(source, archive_path)
    elif source.startswith("http://"):
        raise ValueError("Only HTTPS URLs are allowed for Wine build downloads.")
    else:
        archive_path = Path(source).expanduser().resolve()
        if not archive_path.exists():
            raise FileNotFoundError(f"Wine build archive not found: {archive_path}")

    if expected_sha256:
        actual = sha256_file(archive_path)
        if actual.lower() != expected_sha256.strip().lower():
            raise ValueError(f"SHA-256 mismatch for {safe_id}: expected {expected_sha256}, got {actual}")

    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    low = archive_path.name.lower()
    if low.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            _safe_extract_zip(zf, target_dir)
    elif tarfile.is_tarfile(archive_path):
        with tarfile.open(archive_path, "r:*") as tf:
            _safe_extract_tar(tf, target_dir)
    else:
        shutil.copy2(archive_path, target_dir / archive_path.name)

    return target_dir


def use_wine_build(
    build_id: str,
    target_game_or_prefix: str = "default",
    paths: Optional[Paths] = None,
) -> Dict[str, str]:
    """Bind a Wine build globally ('default') or to a specific game ID / prefix."""
    paths = (paths or get_paths()).ensure()
    bindings = load_wine_bindings(paths)
    bindings[target_game_or_prefix] = build_id
    save_wine_bindings(bindings, paths)
    return {"target": target_game_or_prefix, "build_id": build_id}


def resolve_wine_binary(
    target_key: Optional[str] = None,
    paths: Optional[Paths] = None,
    config: Optional[Config] = None,
) -> Optional[str]:
    """Resolve the bound Wine binary for a game/prefix, falling back to default build."""
    paths = paths or get_paths()
    bindings = load_wine_bindings(paths)
    desired_id = (target_key and bindings.get(target_key)) or bindings.get("default")
    if desired_id:
        for b in discover_wine_builds(paths, config):
            if b.id == desired_id:
                return b.binary
    return None


def ensure_open_files_limit(target_nofile: int = 524288) -> Dict[str, Any]:
    """Raise RLIMIT_NOFILE on POSIX (macOS/Linux) for Esync/Msync stability."""
    try:
        import resource  # type: ignore

        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        desired = min(target_nofile, hard) if hard > 0 else target_nofile
        if soft < desired:
            resource.setrlimit(resource.RLIMIT_NOFILE, (desired, hard))
            soft = desired
        return {"supported": True, "soft": soft, "hard": hard}
    except (ImportError, ValueError, OSError) as exc:
        return {"supported": False, "reason": str(exc)}


def run_wine_tool(
    tool: str,
    prefix_name: str = "default",
    paths: Optional[Paths] = None,
    config: Optional[Config] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Run a Wine prefix utility (cfg, regedit, taskmgr, kill)."""
    if tool not in WINE_TOOL_BINARIES:
        raise ValueError(f"Unknown Wine tool: {tool}. Choose from: {', '.join(WINE_TOOL_BINARIES)}")
    paths = (paths or get_paths()).ensure()
    pfx = ensure_prefix(prefix_name, paths)
    wine_bin = resolve_wine_binary(prefix_name, paths, config) or "wine64"
    wine_dir = Path(wine_bin).parent

    if tool == "kill":
        wineserver = wine_dir / "wineserver"
        cmd = [str(wineserver) if wineserver.exists() else "wineserver", "-k"]
    else:
        cmd = [wine_bin, WINE_TOOL_BINARIES[tool]]

    if dry_run:
        return {"tool": tool, "prefix": pfx.path, "command": cmd, "dry_run": True, "returncode": 0}

    env = dict(os.environ)
    env["WINEPREFIX"] = pfx.path
    proc = subprocess.run(cmd, env=env, check=False)
    return {"tool": tool, "prefix": pfx.path, "command": cmd, "dry_run": False, "returncode": int(proc.returncode)}


def install_dependencies(
    prefix_name: str,
    deps: List[str],
    paths: Optional[Paths] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Silently install Windows dependencies (corefonts, tahoma, dotnet48, physx, xact, etc.)."""
    paths = (paths or get_paths()).ensure()
    pfx = ensure_prefix(prefix_name, paths)
    wt = shutil.which("winetricks") or "winetricks"
    clean_deps = [d.strip() for d in deps if d.strip()]
    cmd = [wt, "-q", *clean_deps]
    if dry_run:
        return {"prefix": pfx.path, "deps": clean_deps, "command": cmd, "dry_run": True, "returncode": 0}

    env = dict(os.environ)
    env["WINEPREFIX"] = pfx.path
    env["WINETRICKS_SUPER_QUIET"] = "1"
    proc = subprocess.run(cmd, env=env, check=False)
    return {"prefix": pfx.path, "deps": clean_deps, "command": cmd, "dry_run": False, "returncode": int(proc.returncode)}
