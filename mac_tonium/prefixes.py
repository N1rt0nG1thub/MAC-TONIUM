"""Wine prefix (bottle) management — MAC-TONIUM equivalent of Proton compatdata."""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Paths, VALID_WIN_VERSIONS, get_paths


META_FILENAME = "mac-tonium-prefix.json"


@dataclass
class PrefixInfo:
    """Metadata stored inside each MAC-TONIUM prefix."""

    name: str
    path: str
    win_version: str = "win10"
    arch: str = "win64"
    backend: str = "auto"
    retina_mode: bool = False
    esync: bool = True
    msync: bool = True
    created_at: float = field(default_factory=time.time)
    last_used: float = 0.0
    installed_verbs: List[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PrefixInfo":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)


def sanitize_prefix_name(name: str) -> str:
    """Normalize a prefix name into a safe directory identifier."""
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\.]+", "-", (name or "").strip()).strip("-.")
    if not cleaned:
        raise ValueError("Имя префикса не может быть пустым.")
    return cleaned[:64]


def build_mac_registry_patch(
    win_version: str = "win10",
    retina_mode: bool = False,
    hackintosh_safe: bool = False,
    vram_mb: int = 4096,
    csmt: bool = True,
) -> str:
    """Generate a Wine .reg file with gaming & performance defaults for macOS & Hackintosh."""
    version_map = {
        "win11": ("10.0", "22631"),
        "win10": ("10.0", "19045"),
        "win81": ("6.3", "9600"),
        "win7": ("6.1", "7601"),
    }
    nt_ver, build = version_map.get(win_version, version_map["win10"])
    dpi = 192 if retina_mode else 96
    audio_driver = "coreaudio" if not hackintosh_safe else "coreaudio"
    csmt_val = "dword:00000001" if csmt else "dword:00000000"

    return (
        "Windows Registry Editor Version 5.00\n\n"
        "; MAC-TONIUM Gaming Prefix Defaults (v2.7.0)\n\n"
        "[HKEY_CURRENT_USER\\Software\\Wine]\n"
        f'"Version"="{win_version}"\n\n'
        "[HKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows NT\\CurrentVersion]\n"
        f'"CurrentVersion"="{nt_ver}"\n'
        f'"CurrentBuildNumber"="{build}"\n\n'
        "[HKEY_CURRENT_USER\\Software\\Wine\\Mac Driver]\n"
        f'"RetinaMode"="{"Y" if retina_mode else "N"}"\n'
        '"AllowSetGamma"="N"\n'
        '"CaptureDisplaysForFullscreen"="N"\n\n'
        "[HKEY_CURRENT_USER\\Software\\Wine\\Direct3D]\n"
        f'"VideoMemorySize"="{max(1024, int(vram_mb))}"\n'
        f'"csmt"={csmt_val}\n'
        '"StrictDrawOrdering"="disabled"\n'
        '"OffscreenRenderingMode"="fbo"\n\n'
        "[HKEY_CURRENT_USER\\Software\\Wine\\WineDbg]\n"
        '"ShowCrashDialog"=dword:00000000\n\n'
        "[HKEY_CURRENT_USER\\Control Panel\\Desktop]\n"
        f'"LogPixels"=dword:{dpi:08x}\n\n'
        "[HKEY_CURRENT_USER\\Software\\Wine\\DirectInput]\n"
        '"MouseWarpOverride"="enable"\n\n'
        "[HKEY_CURRENT_USER\\Software\\Wine\\Drivers]\n"
        f'"Audio"="{audio_driver}"\n'
    )


def get_prefix_dir(name: str, paths: Optional[Paths] = None) -> Path:
    paths = paths or get_paths()
    safe_name = sanitize_prefix_name(name)
    return paths.prefixes_dir / safe_name


def create_prefix(
    name: str,
    win_version: str = "win10",
    backend: str = "auto",
    retina_mode: bool = False,
    esync: bool = True,
    msync: bool = True,
    notes: str = "",
    paths: Optional[Paths] = None,
    overwrite: bool = False,
) -> PrefixInfo:
    """Create a MAC-TONIUM prefix directory skeleton and metadata."""
    paths = (paths or get_paths()).ensure()
    safe_name = sanitize_prefix_name(name)
    if win_version not in VALID_WIN_VERSIONS:
        raise ValueError(f"Unsupported Windows version: {win_version}")

    prefix_dir = paths.prefixes_dir / safe_name
    if prefix_dir.exists() and not overwrite:
        raise FileExistsError(f"Префикс '{safe_name}' уже существует: {prefix_dir}")

    if prefix_dir.exists() and overwrite:
        shutil.rmtree(prefix_dir)

    # Create standard Wine drive_c layout so path resolvers & bundlers work immediately
    (prefix_dir / "drive_c" / "Program Files").mkdir(parents=True, exist_ok=True)
    (prefix_dir / "drive_c" / "Program Files (x86)").mkdir(parents=True, exist_ok=True)
    (prefix_dir / "drive_c" / "windows" / "system32").mkdir(parents=True, exist_ok=True)
    (prefix_dir / "drive_c" / "users" / "crossover" / "Documents").mkdir(parents=True, exist_ok=True)
    (prefix_dir / "dosdevices").mkdir(parents=True, exist_ok=True)

    # Save default macOS registry patch for wineboot application
    reg_file = prefix_dir / "mac-tonium-defaults.reg"
    reg_file.write_text(
        build_mac_registry_patch(win_version=win_version, retina_mode=retina_mode),
        encoding="utf-8",
    )

    info = PrefixInfo(
        name=safe_name,
        path=str(prefix_dir),
        win_version=win_version,
        backend=backend,
        retina_mode=retina_mode,
        esync=esync,
        msync=msync,
        notes=notes,
    )
    save_prefix_meta(info)
    return info


def save_prefix_meta(info: PrefixInfo) -> Path:
    meta_path = Path(info.path) / META_FILENAME
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(
        json.dumps(info.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return meta_path


def get_prefix(name: str, paths: Optional[Paths] = None) -> Optional[PrefixInfo]:
    prefix_dir = get_prefix_dir(name, paths)
    meta_path = prefix_dir / META_FILENAME
    if not meta_path.exists():
        return None
    try:
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        return PrefixInfo.from_dict(raw)
    except (OSError, json.JSONDecodeError):
        return None


def ensure_prefix(name: str, paths: Optional[Paths] = None) -> PrefixInfo:
    existing = get_prefix(name, paths)
    if existing:
        return existing
    return create_prefix(name, paths=paths)


def list_prefixes(paths: Optional[Paths] = None) -> List[PrefixInfo]:
    paths = paths or get_paths()
    if not paths.prefixes_dir.exists():
        return []
    items: List[PrefixInfo] = []
    for entry in sorted(paths.prefixes_dir.iterdir()):
        if not entry.is_dir():
            continue
        meta_path = entry / META_FILENAME
        if meta_path.exists():
            try:
                raw = json.loads(meta_path.read_text(encoding="utf-8"))
                items.append(PrefixInfo.from_dict(raw))
                continue
            except (OSError, json.JSONDecodeError):
                pass
        items.append(PrefixInfo(name=entry.name, path=str(entry)))
    return items


def _apfs_clone_dir(src: Path, dst: Path) -> bool:
    """Try APFS Copy-on-Write clone via os.clonefile or `cp -cR` on macOS."""
    import platform
    import subprocess

    if platform.system() != "Darwin":
        return False
    if hasattr(os, "clonefile"):
        try:
            os.clonefile(str(src), str(dst))  # type: ignore[attr-defined]
            return True
        except OSError:
            pass
    proc = subprocess.run(["cp", "-cR", str(src), str(dst)], capture_output=True, check=False)
    return proc.returncode == 0


def clone_prefix(source_name: str, target_name: str, paths: Optional[Paths] = None) -> PrefixInfo:
    paths = (paths or get_paths()).ensure()
    src = get_prefix(source_name, paths)
    if not src:
        raise FileNotFoundError(f"Исходный префикс '{source_name}' не найден.")
    dst_safe = sanitize_prefix_name(target_name)
    dst_dir = paths.prefixes_dir / dst_safe
    if dst_dir.exists():
        raise FileExistsError(f"Целевой префикс '{dst_safe}' уже существует.")
    if not _apfs_clone_dir(Path(src.path), dst_dir):
        if dst_dir.exists():
            shutil.rmtree(dst_dir, ignore_errors=True)
        shutil.copytree(src.path, dst_dir, symlinks=True)
    cloned = PrefixInfo.from_dict(src.to_dict())
    cloned.name = dst_safe
    cloned.path = str(dst_dir)
    cloned.created_at = time.time()
    cloned.last_used = 0.0
    save_prefix_meta(cloned)
    return cloned


def move_prefix(
    name: str,
    dest_root: Path | str,
    paths: Optional[Paths] = None,
) -> Dict[str, str]:
    """Move a heavy prefix to an external SSD and replace it with a symlink."""
    paths = (paths or get_paths()).ensure()
    src_dir = get_prefix_dir(name, paths)
    if not src_dir.exists():
        raise FileNotFoundError(f"Префикс '{name}' не найден.")
    if src_dir.is_symlink():
        raise ValueError(f"Префикс '{name}' уже является симлинком -> {src_dir.resolve()}")

    dest_base = Path(dest_root).expanduser().resolve()
    dest_base.mkdir(parents=True, exist_ok=True)
    target_dir = dest_base / src_dir.name
    if target_dir.exists():
        raise FileExistsError(f"Целевая папка уже существует: {target_dir}")

    shutil.move(str(src_dir), str(target_dir))
    os.symlink(str(target_dir), str(src_dir), target_is_directory=True)
    return {"prefix": src_dir.name, "moved_to": str(target_dir), "symlink": str(src_dir)}


def delete_prefix(name: str, paths: Optional[Paths] = None) -> bool:
    prefix_dir = get_prefix_dir(name, paths)
    if not prefix_dir.exists():
        return False
    shutil.rmtree(prefix_dir)
    return True


def snapshot_prefix(
    name: str,
    label: str = "clean",
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Create a fast snapshot of a prefix before installing heavy libs or mods."""
    paths = (paths or get_paths()).ensure()
    safe_name = sanitize_prefix_name(name)
    src_dir = get_prefix_dir(safe_name, paths)
    if not src_dir.exists():
        raise FileNotFoundError(f"Префикс '{safe_name}' не найден.")
    snap_root = paths.data_dir / "snapshots" / safe_name
    snap_root.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    safe_label = sanitize_prefix_name(label) or "snap"
    snap_id = f"{ts}-{safe_label}"
    snap_dir = snap_root / snap_id
    if not _apfs_clone_dir(src_dir, snap_dir):
        shutil.copytree(src_dir, snap_dir, symlinks=True)
    return {"prefix": safe_name, "snapshot_id": snap_id, "path": str(snap_dir)}


def list_prefix_snapshots(name: str, paths: Optional[Paths] = None) -> List[Dict[str, str]]:
    """List available snapshots for a prefix."""
    paths = paths or get_paths()
    safe_name = sanitize_prefix_name(name)
    snap_root = paths.data_dir / "snapshots" / safe_name
    if not snap_root.exists():
        return []
    return [
        {"snapshot_id": d.name, "path": str(d)}
        for d in sorted(snap_root.iterdir(), reverse=True)
        if d.is_dir()
    ]


def restore_prefix_snapshot(
    name: str,
    snapshot_id: str,
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Restore a prefix from a previously saved snapshot."""
    paths = (paths or get_paths()).ensure()
    safe_name = sanitize_prefix_name(name)
    snap_dir = paths.data_dir / "snapshots" / safe_name / snapshot_id
    if not snap_dir.exists():
        raise FileNotFoundError(f"Снапшот '{snapshot_id}' не найден.")
    target_dir = get_prefix_dir(safe_name, paths)
    if target_dir.exists():
        shutil.rmtree(target_dir)
    if not _apfs_clone_dir(snap_dir, target_dir):
        shutil.copytree(snap_dir, target_dir, symlinks=True)
    return {"prefix": safe_name, "snapshot_id": snapshot_id, "status": "restored"}


def prefix_size_mb(name: str, paths: Optional[Paths] = None) -> float:
    prefix_dir = get_prefix_dir(name, paths)
    if not prefix_dir.exists():
        return 0.0
    total = 0
    for f in prefix_dir.rglob("*"):
        if f.is_file() and not f.is_symlink():
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return round(total / (1024 * 1024), 2)


def win_to_unix_path(win_path: str, prefix_path: Path) -> Path:
    """Convert a Windows path like C:\\Games\\App.exe to prefix drive_c path."""
    norm = win_path.replace("\\", "/")
    if len(norm) >= 2 and norm[1] == ":":
        drive = norm[0].lower()
        rest = norm[2:].lstrip("/")
        if drive == "c":
            return prefix_dir_join(prefix_path / "drive_c", rest)
        return prefix_dir_join(prefix_path / "dosdevices" / f"{drive}:", rest)
    return Path(norm)


def unix_to_win_path(unix_path: str, prefix_path: Path) -> str:
    """Convert a Unix path inside drive_c into a Windows Z:\\ or C:\\ path."""
    target = Path(unix_path).resolve()
    drive_c = (prefix_path / "drive_c").resolve()
    try:
        rel = target.relative_to(drive_c)
        return "C:\\" + "\\".join(rel.parts)
    except ValueError:
        raw = str(target).replace("/", "\\")
        return f"Z:{raw}" if raw.startswith("\\") else f"Z:\\{raw}"


def prefix_dir_join(base: Path, rest: str) -> Path:
    parts = [p for p in rest.split("/") if p]
    return base.joinpath(*parts)


def optimize_prefix(
    name: str,
    vram_mb: int = 4096,
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Apply performance registry tweaks and clean temporary files inside a prefix."""
    info = ensure_prefix(name, paths)
    prefix_dir = Path(info.path)

    # 1. Write updated performance registry patch
    reg_file = prefix_dir / "mac-tonium-defaults.reg"
    reg_file.write_text(
        build_mac_registry_patch(
            win_version=info.win_version,
            retina_mode=info.retina_mode,
            vram_mb=vram_mb,
            csmt=True,
        ),
        encoding="utf-8",
    )

    # 2. Clean stale temp/log files inside drive_c
    freed_bytes = 0
    removed_files = 0
    temp_dirs = [prefix_dir / "drive_c" / "windows" / "Temp"]
    users_dir = prefix_dir / "drive_c" / "users"
    if users_dir.exists():
        for user_dir in users_dir.iterdir():
            if user_dir.is_dir():
                temp_dirs.append(user_dir / "Temp")

    for tdir in temp_dirs:
        if not tdir.exists():
            continue
        for item in list(tdir.rglob("*")):
            if item.is_file() and not item.is_symlink():
                try:
                    freed_bytes += item.stat().st_size
                    item.unlink()
                    removed_files += 1
                except OSError:
                    pass

    return {
        "prefix": info.name,
        "reg_file": str(reg_file),
        "vram_mb": max(1024, int(vram_mb)),
        "removed_files": removed_files,
        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
    }
