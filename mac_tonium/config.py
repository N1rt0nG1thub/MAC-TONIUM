"""Path layout, persistent configuration, and Proton-style env constants."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List


ENV_PREFIX = "MACTONIUM_"
VALID_BACKENDS = ("auto", "d3dmetal", "dxmt", "dxvk", "wined3d")
VALID_WIN_VERSIONS = ("win11", "win10", "win81", "win7")


@dataclass
class Paths:
    """Resolved filesystem locations for MAC-TONIUM data."""

    home: Path
    data_dir: Path
    prefixes_dir: Path
    runtimes_dir: Path
    recipes_dir: Path
    games_file: Path
    config_file: Path
    logs_dir: Path
    cache_dir: Path

    def ensure(self) -> "Paths":
        """Create required directories if they do not exist."""
        for folder in (
            self.data_dir,
            self.prefixes_dir,
            self.runtimes_dir,
            self.recipes_dir,
            self.logs_dir,
            self.cache_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)
        return self


def get_paths(base_dir: Path | str | None = None) -> Paths:
    """Resolve OS-appropriate directories (macOS uses ~/Library/...)."""
    home = Path.home()
    override = base_dir or os.environ.get("MACTONIUM_HOME")
    if override:
        root = Path(override).expanduser().resolve()
        logs = root / "logs"
        cache = root / "cache"
    elif sys.platform == "darwin":
        root = home / "Library" / "Application Support" / "MAC-TONIUM"
        logs = home / "Library" / "Logs" / "MAC-TONIUM"
        cache = home / "Library" / "Caches" / "MAC-TONIUM"
    elif sys.platform == "win32":
        appdata = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        root = Path(appdata) / "MAC-TONIUM"
        logs = root / "logs"
        cache = root / "cache"
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME") or str(home / ".local" / "share")
        xdg_cache = os.environ.get("XDG_CACHE_HOME") or str(home / ".cache")
        root = Path(xdg_data) / "mac-tonium"
        logs = root / "logs"
        cache = Path(xdg_cache) / "mac-tonium"

    return Paths(
        home=home,
        data_dir=root,
        prefixes_dir=root / "prefixes",
        runtimes_dir=root / "runtimes",
        recipes_dir=root / "recipes",
        games_file=root / "games.json",
        config_file=root / "config.json",
        logs_dir=logs,
        cache_dir=cache,
    )


@dataclass
class Config:
    """User-level global defaults for MAC-TONIUM."""

    default_backend: str = "auto"
    default_prefix: str = "default"
    default_win_version: str = "win10"
    esync: bool = True
    msync: bool = True
    metal_hud: bool = False
    avx_emulate: bool = True
    retina_mode: bool = False
    fsr_enabled: bool = False
    metalfx_quality: str = "quality"  # off | ultra_quality | quality | balanced | performance
    fps_boost: bool = True
    hud_mode: str = "off"  # off | minimal | full
    hdr_enabled: bool = False
    vsync_mode: str = "auto"  # auto | on | off
    autofix_wasd: bool = True
    mouse_accel_off: bool = True
    audio_device: str = "auto"
    audio_sample_rate: int = 48000
    autofix_fullscreen: bool = True
    autofix_video: bool = True
    autofix_upscaling: bool = True
    autofix_audio: bool = True
    autofix_mouse_window: bool = True
    autofix_coop_net: bool = False
    tuning_preset: str = "balanced"  # balanced | performance | competitive | battery | hackintosh-stable
    fps_limit: int = 0
    shader_cache_enabled: bool = True
    controller_mode: str = "auto"  # auto | dualsense | xbox | switch | disabled
    hackintosh_safe_mode: str = "auto"  # "auto" | "on" | "off"
    enable_logging: bool = True
    wine_debug: str = "-all,err+all"
    language: str = "ru"
    extra_env: Dict[str, str] = field(default_factory=dict)
    custom_runtime_paths: Dict[str, str] = field(default_factory=dict)
    dll_overrides_global: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        if filtered.get("default_backend") not in VALID_BACKENDS:
            filtered["default_backend"] = "auto"
        if filtered.get("default_win_version") not in VALID_WIN_VERSIONS:
            filtered["default_win_version"] = "win10"
        if filtered.get("hackintosh_safe_mode") not in ("auto", "on", "off"):
            filtered["hackintosh_safe_mode"] = "auto"
        if filtered.get("language") not in ("ru", "en"):
            filtered["language"] = "ru"
        if filtered.get("tuning_preset") not in (
            "balanced",
            "performance",
            "competitive",
            "battery",
            "hackintosh-stable",
        ):
            filtered["tuning_preset"] = "balanced"
        if filtered.get("controller_mode") not in (
            "auto",
            "dualsense",
            "xbox",
            "switch",
            "disabled",
        ):
            filtered["controller_mode"] = "auto"
        return cls(**filtered)


def load_config(paths: Paths | None = None) -> Config:
    """Load config from disk, returning defaults if missing or invalid."""
    paths = paths or get_paths()
    if not paths.config_file.exists():
        return Config()
    try:
        raw = json.loads(paths.config_file.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return Config.from_dict(raw)
    except (OSError, json.JSONDecodeError):
        pass
    return Config()


def save_config(config: Config, paths: Paths | None = None) -> Path:
    """Persist config to JSON on disk."""
    paths = (paths or get_paths()).ensure()
    paths.config_file.write_text(
        json.dumps(config.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return paths.config_file


def bool_env(name: str, default: bool) -> bool:
    """Parse a boolean environment variable (1/true/yes/on vs 0/false/no/off)."""
    value = os.environ.get(name)
    if value is None:
        return default
    norm = value.strip().lower()
    if norm in ("1", "true", "yes", "on"):
        return True
    if norm in ("0", "false", "no", "off"):
        return False
    return default
