"""Game saves backup/restore (local & iCloud Drive) and smart storage cleaner."""

from __future__ import annotations

import shutil
import tarfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Paths, get_paths
from .gamedb import load_library
from .prefixes import get_prefix_dir, sanitize_prefix_name
from .shaders import get_shader_cache_root


SAVE_SUBPATHS = (
    "drive_c/users/steamuser/Saved Games",
    "drive_c/users/steamuser/Documents",
    "drive_c/users/steamuser/AppData/Roaming",
    "drive_c/users/steamuser/AppData/LocalLow",
    "drive_c/users/crossover/Saved Games",
    "drive_c/users/crossover/Documents",
)


def default_icloud_saves_dir() -> Path:
    return (
        Path.home()
        / "Library"
        / "Mobile Documents"
        / "com~apple~CloudDocs"
        / "MAC-TONIUM-Saves"
    )


def discover_save_dirs(prefix_dir: Path) -> List[Path]:
    """Find existing Windows save directories inside a Wine prefix."""
    found: List[Path] = []
    for rel in SAVE_SUBPATHS:
        cand = prefix_dir / rel
        if cand.exists() and cand.is_dir():
            found.append(cand)
    # Also scan drive_c/users/<current_user>
    users_dir = prefix_dir / "drive_c" / "users"
    if users_dir.exists():
        for u in users_dir.iterdir():
            if not u.is_dir() or u.name.lower() in ("public", "steamuser", "crossover"):
                continue
            for sub in ("Saved Games", "Documents", "AppData/Roaming", "AppData/LocalLow"):
                cand = u / sub
                if cand.exists() and cand.is_dir() and cand not in found:
                    found.append(cand)
    return found


def backup_saves(
    prefix_name: str = "default",
    use_icloud: bool = False,
    output_dir: Optional[Path | str] = None,
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Create a versioned .tar.gz backup of save directories inside a prefix."""
    paths = (paths or get_paths()).ensure()
    safe_name = sanitize_prefix_name(prefix_name)
    pfx_dir = get_prefix_dir(safe_name, paths)
    if not pfx_dir.exists():
        raise FileNotFoundError(f"Префикс '{safe_name}' не найден.")

    save_dirs = discover_save_dirs(pfx_dir)
    dest_dir = (
        Path(output_dir).expanduser().resolve()
        if output_dir
        else (default_icloud_saves_dir() if use_icloud else (paths.data_dir / "saves"))
    )
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    archive = dest_dir / f"saves-{safe_name}-{ts}.tar.gz"

    with tarfile.open(archive, "w:gz") as tf:
        for sdir in save_dirs:
            rel = sdir.relative_to(pfx_dir)
            tf.add(sdir, arcname=str(rel))

    return {
        "prefix": safe_name,
        "archive": str(archive),
        "save_dirs": [str(d.relative_to(pfx_dir)) for d in save_dirs],
        "icloud": use_icloud,
    }


def restore_saves(
    archive_path: Path | str,
    prefix_name: str = "default",
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Restore a versioned saves .tar.gz archive into a Wine prefix."""
    inp = Path(archive_path).expanduser().resolve()
    if not inp.exists():
        raise FileNotFoundError(f"Архив сохранений не найден: {inp}")

    paths = (paths or get_paths()).ensure()
    safe_name = sanitize_prefix_name(prefix_name)
    pfx_dir = get_prefix_dir(safe_name, paths)
    pfx_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = pfx_dir.resolve()

    with tarfile.open(inp, "r:*") as tf:
        members = tf.getmembers()
        for member in members:
            target = (pfx_dir / member.name).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise ValueError(f"Unsafe path in saves archive: {member.name}")
        tf.extractall(pfx_dir)

    return {
        "prefix": safe_name,
        "archive": str(inp),
        "restored_entries": len(members),
    }


def clean_storage(
    paths: Optional[Paths] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Clean old runtime archives, empty shader caches, temp files, and orphaned prefixes."""
    paths = paths or get_paths()
    removed_cache_files: List[str] = []
    removed_empty_shaders: List[str] = []
    orphaned_prefixes: List[str] = []

    # 1. Downloaded runtime archives & temp files in cache_dir
    if paths.cache_dir.exists():
        for entry in paths.cache_dir.iterdir():
            if entry.name == "shaders" or entry.name == "pe_cache.json":
                continue
            removed_cache_files.append(entry.name)
            if not dry_run:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)

    # 2. Empty shader cache dirs
    shader_root = get_shader_cache_root(paths)
    if shader_root.exists():
        for sdir in shader_root.iterdir():
            if sdir.is_dir() and not any(sdir.rglob("*")):
                removed_empty_shaders.append(sdir.name)
                if not dry_run:
                    shutil.rmtree(sdir, ignore_errors=True)

    # 3. Orphaned prefixes (not default and not referenced by any game in library)
    used_prefixes = {"default"} | {g.prefix for g in load_library(paths)}
    if paths.prefixes_dir.exists():
        for pfx in paths.prefixes_dir.iterdir():
            if pfx.is_dir() and pfx.name not in used_prefixes and not (pfx / "drive_c").exists():
                orphaned_prefixes.append(pfx.name)
                if not dry_run:
                    shutil.rmtree(pfx, ignore_errors=True)

    return {
        "dry_run": dry_run,
        "cache_cleaned": removed_cache_files,
        "empty_shader_caches": removed_empty_shaders,
        "orphaned_prefixes": orphaned_prefixes,
    }
