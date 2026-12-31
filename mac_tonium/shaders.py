"""Shader cache & Metal/DXVK/DXMT state cache management."""

from __future__ import annotations

import shutil
import tarfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Paths, get_paths


@dataclass
class ShaderCacheStats:
    """Disk usage summary for MAC-TONIUM shader caches."""

    scope: str
    path: str
    file_count: int
    size_bytes: int
    size_mb: float

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def get_shader_cache_root(paths: Optional[Paths] = None) -> Path:
    paths = paths or get_paths()
    return paths.cache_dir / "shaders"


def get_game_shader_cache_dir(game_id: str, paths: Optional[Paths] = None) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in (game_id or "global"))[:64]
    target = get_shader_cache_root(paths) / safe
    target.mkdir(parents=True, exist_ok=True)
    return target


def build_shader_cache_env(
    game_id: str,
    backend: str,
    paths: Optional[Paths] = None,
    enabled: bool = True,
) -> Dict[str, str]:
    """Return DXVK/DXMT/Metal shader cache environment variables for a game."""
    if not enabled:
        return {
            "DXVK_STATE_CACHE": "0",
            "DXMT_SHADER_CACHE": "0",
        }
    cache_dir = get_game_shader_cache_dir(game_id, paths)
    env: Dict[str, str] = {
        "MACTONIUM_SHADER_CACHE_DIR": str(cache_dir),
    }
    if backend == "dxvk":
        env["DXVK_STATE_CACHE"] = "1"
        env["DXVK_STATE_CACHE_PATH"] = str(cache_dir)
    elif backend == "dxmt":
        env["DXMT_SHADER_CACHE"] = "1"
        env["DXMT_SHADER_CACHE_PATH"] = str(cache_dir)
    elif backend == "d3dmetal":
        env["MTL_SHADER_VALIDATION"] = "0"
    return env


def _measure_dir(folder: Path, scope: str) -> ShaderCacheStats:
    if not folder.exists():
        return ShaderCacheStats(scope=scope, path=str(folder), file_count=0, size_bytes=0, size_mb=0.0)
    count = 0
    total = 0
    for f in folder.rglob("*"):
        if f.is_file() and not f.is_symlink():
            count += 1
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return ShaderCacheStats(
        scope=scope,
        path=str(folder),
        file_count=count,
        size_bytes=total,
        size_mb=round(total / (1024 * 1024), 2),
    )


def inspect_shader_caches(paths: Optional[Paths] = None) -> List[ShaderCacheStats]:
    """Inspect global and per-game shader caches."""
    root = get_shader_cache_root(paths)
    stats: List[ShaderCacheStats] = [_measure_dir(root, "total")]
    if root.exists():
        for entry in sorted(root.iterdir()):
            if entry.is_dir():
                stats.append(_measure_dir(entry, entry.name))
    return stats


def clear_shader_cache(game_id: Optional[str] = None, paths: Optional[Paths] = None) -> int:
    """Delete cached shaders for a specific game or all games; returns removed file count."""
    root = get_shader_cache_root(paths)
    target = (
        root / "".join(c if c.isalnum() or c in "-_." else "_" for c in game_id)[:64]
        if game_id
        else root
    )
    if not target.exists():
        return 0
    removed = _measure_dir(target, game_id or "total").file_count
    shutil.rmtree(target)
    return removed


def inspect_shader_breakdown(paths: Optional[Paths] = None) -> Dict[str, Any]:
    """Return shader cache size breakdown across DXMT, DXVK, and MoltenVK."""
    root = get_shader_cache_root(paths)
    dxmt_bytes = 0
    dxvk_bytes = 0
    mvk_bytes = 0
    corrupt_count = 0
    if root.exists():
        for f in root.rglob("*"):
            if not f.is_file() or f.is_symlink():
                continue
            try:
                sz = f.stat().st_size
            except OSError:
                continue
            if sz == 0:
                corrupt_count += 1
            low = f.name.lower()
            if "dxvk" in low or low.endswith(".dxvk-cache"):
                dxvk_bytes += sz
            elif "mvk" in low or "molten" in low:
                mvk_bytes += sz
            else:
                dxmt_bytes += sz
    total = dxmt_bytes + dxvk_bytes + mvk_bytes
    return {
        "dxmt_mb": round(dxmt_bytes / (1024 * 1024), 2),
        "dxvk_mb": round(dxvk_bytes / (1024 * 1024), 2),
        "moltenvk_mb": round(mvk_bytes / (1024 * 1024), 2),
        "total_mb": round(total / (1024 * 1024), 2),
        "total_gb": round(total / (1024 * 1024 * 1024), 3),
        "corrupt_files": corrupt_count,
    }


def clear_stale_shader_caches(max_age_days: int = 30, paths: Optional[Paths] = None) -> Dict[str, int]:
    """Remove corrupt (0-byte) and stale shader cache files older than max_age_days."""
    root = get_shader_cache_root(paths)
    if not root.exists():
        return {"removed_corrupt": 0, "removed_stale": 0}
    cutoff = time.time() - (max_age_days * 86400)
    removed_corrupt = 0
    removed_stale = 0
    for f in root.rglob("*"):
        if not f.is_file() or f.is_symlink():
            continue
        try:
            st = f.stat()
            if st.st_size == 0:
                f.unlink()
                removed_corrupt += 1
            elif st.st_mtime < cutoff:
                f.unlink()
                removed_stale += 1
        except OSError:
            pass
    return {"removed_corrupt": removed_corrupt, "removed_stale": removed_stale}


def export_shader_cache(
    output_archive: Path | str,
    game_id: Optional[str] = None,
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Export compiled shader cache (all or per-game) into a portable .tar.gz archive."""
    root = get_shader_cache_root(paths)
    safe_game = (
        "".join(c if c.isalnum() or c in "-_." else "_" for c in game_id)[:64]
        if game_id
        else None
    )
    src = (root / safe_game) if safe_game else root
    src.mkdir(parents=True, exist_ok=True)
    out = Path(output_archive).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    stats = _measure_dir(src, safe_game or "total")
    with tarfile.open(out, "w:gz") as tf:
        arcname = safe_game or "shaders"
        tf.add(src, arcname=arcname)

    return {
        "archive": str(out),
        "scope": stats.scope,
        "file_count": stats.file_count,
        "size_mb": stats.size_mb,
    }


def import_shader_cache(
    input_archive: Path | str,
    paths: Optional[Paths] = None,
) -> Dict[str, Any]:
    """Import a portable shader cache .tar.gz archive into local shader cache root."""
    inp = Path(input_archive).expanduser().resolve()
    if not inp.exists():
        raise FileNotFoundError(f"Shader cache archive not found: {inp}")

    root = get_shader_cache_root(paths)
    root.mkdir(parents=True, exist_ok=True)
    dest_resolved = root.resolve()

    with tarfile.open(inp, "r:*") as tf:
        members = tf.getmembers()
        for member in members:
            target = (root / member.name).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise ValueError(f"Unsafe path in shader archive: {member.name}")
        tf.extractall(root)

    # Normalize if archive had top-level "shaders/" folder
    nested = root / "shaders"
    if nested.exists() and nested.is_dir():
        for child in nested.iterdir():
            dst = root / child.name
            if child.is_dir():
                shutil.copytree(child, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(child, dst)
        shutil.rmtree(nested)

    return {
        "archive": str(inp),
        "target": str(root),
        "imported_entries": len(members),
    }


def prewarm_shader_cache(
    game_id: Optional[str] = None,
    paths: Optional[Paths] = None,
    max_bytes: int = 256 * 1024 * 1024,
) -> Dict[str, Any]:
    """Pre-read compiled shader cache files into OS page cache to reduce first-frame stutter."""
    t0 = time.perf_counter()
    root = get_shader_cache_root(paths)
    safe_game = (
        "".join(c if c.isalnum() or c in "-_." else "_" for c in game_id)[:64]
        if game_id
        else None
    )
    target = (root / safe_game) if safe_game else root
    if not target.exists():
        return {
            "scope": safe_game or "total",
            "files_warmed": 0,
            "bytes_warmed": 0,
            "size_mb": 0.0,
            "duration_ms": 0.0,
        }

    files_warmed = 0
    bytes_warmed = 0
    chunk_size = 1024 * 1024
    for file_path in sorted(target.rglob("*")):
        if not file_path.is_file() or file_path.is_symlink():
            continue
        if bytes_warmed >= max_bytes:
            break
        try:
            with file_path.open("rb") as fh:
                while bytes_warmed < max_bytes:
                    chunk = fh.read(chunk_size)
                    if not chunk:
                        break
                    bytes_warmed += len(chunk)
            files_warmed += 1
        except OSError:
            continue

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "scope": safe_game or "total",
        "files_warmed": files_warmed,
        "bytes_warmed": bytes_warmed,
        "size_mb": round(bytes_warmed / (1024 * 1024), 2),
        "duration_ms": duration_ms,
    }
