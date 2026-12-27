"""Shader cache & Metal/DXVK/DXMT state cache management."""

from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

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


def get_game_shader_cache_dir(game_id: str, paths: Optional[Paths] = None, create: bool = True) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in (game_id or "global"))[:64]
    if safe in (".", ".."):
        raise ValueError("Некорректное имя кэша.")
    target = get_shader_cache_root(paths) / safe
    if create:
        target.mkdir(parents=True, exist_ok=True)
    return target


def build_shader_cache_env(
    game_id: str,
    backend: str,
    paths: Optional[Paths] = None,
    enabled: bool = True,
    create: bool = True,
) -> Dict[str, str]:
    """Return DXVK/DXMT/Metal shader cache environment variables for a game."""
    if not enabled:
        return {
            "DXVK_STATE_CACHE": "0",
            "DXMT_SHADER_CACHE": "0",
        }
    cache_dir = get_game_shader_cache_dir(game_id, paths, create=create)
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
    target = get_game_shader_cache_dir(game_id, paths, create=False) if game_id else root
    if not target.exists():
        return 0
    removed = _measure_dir(target, game_id or "total").file_count
    shutil.rmtree(target)
    return removed
