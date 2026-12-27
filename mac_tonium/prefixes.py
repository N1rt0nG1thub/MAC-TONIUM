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

from .config import Config, Paths, VALID_WIN_VERSIONS, get_paths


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
) -> str:
    """Generate a Wine .reg file with sane gaming defaults for macOS & Hackintosh."""
    version_map = {
        "win11": ("10.0", "22631"),
        "win10": ("10.0", "19045"),
        "win81": ("6.3", "9600"),
        "win7": ("6.1", "7601"),
    }
    nt_ver, build = version_map.get(win_version, version_map["win10"])
    dpi = 192 if retina_mode else 96
    audio_driver = "coreaudio" if not hackintosh_safe else "coreaudio"

    return (
        "Windows Registry Editor Version 5.00\n\n"
        "; MAC-TONIUM Gaming Prefix Defaults\n\n"
        "[HKEY_CURRENT_USER\\Software\\Wine]\n"
        f'"Version"="{win_version}"\n\n'
        "[HKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows NT\\CurrentVersion]\n"
        f'"CurrentVersion"="{nt_ver}"\n'
        f'"CurrentBuildNumber"="{build}"\n\n'
        "[HKEY_CURRENT_USER\\Software\\Wine\\Mac Driver]\n"
        f'"RetinaMode"="{"Y" if retina_mode else "N"}"\n'
        '"AllowSetGamma"="N"\n'
        '"CaptureDisplaysForFullscreen"="N"\n\n'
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
    initialize_layout(info)
    return info


def initialize_layout(info: PrefixInfo) -> None:
    """Only used for a new managed prefix. Let Wine create dosdevices and its links."""
    prefix = Path(info.path)
    prefix.mkdir(parents=True, exist_ok=False)
    for relative in ("Program Files", "Program Files (x86)", "windows/system32"):
        (prefix / "drive_c" / relative).mkdir(parents=True, exist_ok=True)
    (prefix / "mac-tonium-defaults.reg").write_text(
        build_mac_registry_patch(info.win_version, info.retina_mode), encoding="utf-8",
    )
    save_prefix_meta(info)


def plan_prefix(name: str, paths: Paths, config: Config, compat_path: Optional[str] = None) -> PrefixInfo:
    """Resolve a named bottle or a Proton compatdata/pfx directory without writing."""
    if compat_path:
        base = Path(compat_path).expanduser().absolute()
        root = base / "pfx"
        name = base.name or "compat"
    else:
        name = sanitize_prefix_name(name)
        root = get_prefix_dir(name, paths)
    existing = _read_prefix(root)
    if existing is not None:
        return existing
    return PrefixInfo(name=name, path=str(root), win_version=config.default_win_version,
                      retina_mode=config.retina_mode, esync=config.esync, msync=config.msync)


def compat_data_path() -> Optional[str]:
    return os.environ.get("MACTONIUM_COMPAT_DATA_PATH") or os.environ.get("STEAM_COMPAT_DATA_PATH")


def save_prefix_meta(info: PrefixInfo) -> Path:
    meta_path = Path(info.path) / META_FILENAME
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(
        json.dumps(info.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return meta_path


def get_prefix(name: str, paths: Optional[Paths] = None) -> Optional[PrefixInfo]:
    return _read_prefix(get_prefix_dir(name, paths))


def _read_prefix(prefix_dir: Path) -> Optional[PrefixInfo]:
    meta_path = prefix_dir / META_FILENAME
    if not meta_path.exists():
        return None
    try:
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        # Bottles can be moved. The directory being opened is authoritative.
        raw["path"] = str(prefix_dir)
        return PrefixInfo.from_dict(raw)
    except (OSError, ValueError, TypeError):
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
        items.append(_read_prefix(entry) or PrefixInfo(name=entry.name, path=str(entry)))
    return items


def clone_prefix(source_name: str, target_name: str, paths: Optional[Paths] = None) -> PrefixInfo:
    paths = (paths or get_paths()).ensure()
    src = get_prefix(source_name, paths)
    if not src:
        raise FileNotFoundError(f"Исходный префикс '{source_name}' не найден.")
    dst_safe = sanitize_prefix_name(target_name)
    dst_dir = paths.prefixes_dir / dst_safe
    if dst_dir.exists():
        raise FileExistsError(f"Целевой префикс '{dst_safe}' уже существует.")
    shutil.copytree(src.path, dst_dir, symlinks=True)
    cloned = PrefixInfo.from_dict(src.to_dict())
    cloned.name = dst_safe
    cloned.path = str(dst_dir)
    cloned.created_at = time.time()
    cloned.last_used = 0.0
    save_prefix_meta(cloned)
    return cloned


def delete_prefix(name: str, paths: Optional[Paths] = None) -> bool:
    prefix_dir = get_prefix_dir(name, paths)
    if not prefix_dir.exists():
        return False
    shutil.rmtree(prefix_dir)
    return True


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
        if drive == "z" and not (prefix_path / "dosdevices" / "z:").exists():
            return prefix_dir_join(Path("/"), rest)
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
