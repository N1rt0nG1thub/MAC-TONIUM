"""Full game launch orchestrator for MAC-TONIUM."""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .anticheat import AntiCheatReport, check_game_anticheat
from .backends import BackendPlan, build_launch_env
from .config import Config, Paths, get_paths, load_config
from .engine_detect import EngineDetection, detect_game_engine
from .fps_boost import wrap_command_for_performance
from .gamedb import GameFix, LibraryGame, find_game, match_game_fix
from .hardware import SystemProfile, detect_system
from .prefixes import PrefixInfo, ensure_prefix, save_prefix_meta
from .runtimes import RuntimeComponent, discover_runtimes
from .wine_manager import ensure_open_files_limit, resolve_wine_binary


@dataclass
class LaunchPlan:
    """Resolved execution plan before spawning Wine."""

    target: str
    title: str
    prefix: PrefixInfo
    backend: str
    requested_backend: str
    hackintosh_safe: bool
    wine_binary: str
    command: List[str]
    shell_command: str
    env: Dict[str, str]
    log_file: Optional[str] = None
    matched_fix: Optional[str] = None
    winetricks_hints: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    anticheat: Optional[Dict[str, object]] = None
    detected_engine: Optional[str] = None

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def prepare_launch(
    target: str,
    prefix_name: Optional[str] = None,
    backend: Optional[str] = None,
    extra_args: Optional[List[str]] = None,
    paths: Optional[Paths] = None,
    config: Optional[Config] = None,
    profile: Optional[SystemProfile] = None,
    runtimes: Optional[Dict[str, RuntimeComponent]] = None,
    preset: Optional[str] = None,
) -> LaunchPlan:
    """Build a complete Proton-style launch plan for an .exe path or library game ID."""
    paths = (paths or get_paths()).ensure()
    config = config or load_config(paths)
    profile = profile or detect_system()
    runtimes = runtimes if runtimes is not None else discover_runtimes(paths, config)

    game: Optional[LibraryGame] = find_game(target, paths)
    if game:
        exe_path = game.exe_path
        title = game.title
        resolved_prefix = prefix_name or game.prefix or config.default_prefix
        requested_backend = backend or game.backend or config.default_backend
        game_args = list(game.launch_args) + list(extra_args or [])
        game_env = dict(game.env)
        game_overrides = dict(game.dll_overrides)
    else:
        exe_path = target
        title = Path(target.replace("\\", "/")).stem or target
        resolved_prefix = prefix_name or config.default_prefix
        requested_backend = backend or config.default_backend
        game_args = list(extra_args or [])
        game_env = {}
        game_overrides = {}

    fix: Optional[GameFix] = match_game_fix(exe_path, title=title)
    eng: EngineDetection = detect_game_engine(exe_path)
    prefer_dx12 = bool(fix.prefer_dx12) if fix else eng.prefer_dx12
    for k, v in eng.auto_dll_overrides.items():
        game_overrides.setdefault(k, v)
    if fix:
        for k, v in fix.dll_overrides.items():
            game_overrides.setdefault(k, v)
        for k, v in fix.env.items():
            game_env.setdefault(k, v)
        if not game and not extra_args and fix.launch_args:
            game_args = list(fix.launch_args)
        if requested_backend == "auto":
            requested_backend = (
                fix.hackintosh_backend if profile.is_hackintosh else fix.recommended_backend
            )
    elif requested_backend == "auto" and eng.engine != "Generic Windows":
        requested_backend = (
            eng.hackintosh_backend if profile.is_hackintosh else eng.recommended_backend
        )

    prefix_info = ensure_prefix(resolved_prefix, paths)
    log_path: Optional[Path] = None
    if config.enable_logging:
        ts = time.strftime("%Y%m%d-%H%M%S")
        safe_title = "".join(c if c.isalnum() or c in "-_" else "_" for c in title)[:40]
        log_path = paths.logs_dir / f"{safe_title}-{ts}.log"

    plan: BackendPlan = build_launch_env(
        prefix_path=Path(prefix_info.path),
        profile=profile,
        config=config,
        runtimes=runtimes,
        requested_backend=requested_backend,
        game_overrides=game_overrides,
        game_env=game_env,
        prefer_dx12=prefer_dx12,
        log_file=log_path,
        game_id=(game.id if game else (fix.id if fix else title)),
        paths=paths,
        preset_override=preset,
    )

    wine_comp = runtimes.get("wine")
    bound_wine = resolve_wine_binary(game.id if game else resolved_prefix, paths, config)
    wine_binary = bound_wine or (wine_comp.path if (wine_comp and wine_comp.installed and wine_comp.path) else "wine64")
    warnings = list(plan.warnings)
    if not (wine_comp and wine_comp.installed):
        warnings.append(
            "Wine не обнаружен. Установите: brew install --cask --no-quarantine gcenx/wine/wine-crossover"
        )

    ac_report: AntiCheatReport = check_game_anticheat(exe_path, fix_id=fix.id if fix else None)
    if ac_report.status in ("blocked", "partial"):
        warnings.append(f"Античит ({ac_report.anti_cheat}): {ac_report.summary}")

    command = wrap_command_for_performance([wine_binary, exe_path] + game_args, enabled=config.fps_boost)
    env_exports = " ".join(f"{k}={shlex.quote(v)}" for k, v in sorted(plan.env.items()))
    cmd_part = " ".join(shlex.quote(part) for part in command)
    shell_cmd = f"{env_exports} {cmd_part}"

    merged_winetricks: List[str] = []
    for item in (list(fix.winetricks) if fix else []) + list(eng.required_winetricks):
        if item not in merged_winetricks:
            merged_winetricks.append(item)

    merged_notes = list(plan.notes)
    for note in eng.notes:
        if note not in merged_notes:
            merged_notes.append(note)

    return LaunchPlan(
        target=exe_path,
        title=title,
        prefix=prefix_info,
        backend=plan.selected_backend,
        requested_backend=plan.requested_backend,
        hackintosh_safe=plan.hackintosh_safe,
        wine_binary=wine_binary,
        command=command,
        shell_command=shell_cmd,
        env=plan.env,
        log_file=str(log_path) if log_path else None,
        matched_fix=fix.id if fix else None,
        winetricks_hints=merged_winetricks,
        notes=merged_notes,
        warnings=warnings,
        anticheat=ac_report.to_dict(),
        detected_engine=eng.engine,
    )


def execute_launch(plan: LaunchPlan, dry_run: bool = False, wait: bool = True) -> int:
    """Execute a prepared LaunchPlan (or return 0 cleanly in dry-run mode)."""
    if dry_run:
        return 0

    ensure_open_files_limit(524288)
    plan.prefix.last_used = time.time()
    save_prefix_meta(plan.prefix)

    env = dict(os.environ)
    env.update(plan.env)

    exe_parent = Path(plan.target).expanduser().parent
    cwd = str(exe_parent) if exe_parent.exists() else str(plan.prefix.path)

    log_handle = None
    try:
        if plan.log_file:
            Path(plan.log_file).parent.mkdir(parents=True, exist_ok=True)
            log_handle = open(plan.log_file, "w", encoding="utf-8")
            log_handle.write(f"# MAC-TONIUM launch log: {plan.title}\n")
            log_handle.write(f"# Command: {plan.shell_command}\n\n")
            log_handle.flush()

        if wait:
            proc = subprocess.run(
                plan.command,
                env=env,
                cwd=cwd,
                stdout=log_handle if log_handle else None,
                stderr=subprocess.STDOUT if log_handle else None,
                check=False,
            )
            return int(proc.returncode)

        subprocess.Popen(
            plan.command,
            env=env,
            cwd=cwd,
            stdout=log_handle if log_handle else None,
            stderr=subprocess.STDOUT if log_handle else None,
            start_new_session=True,
        )
        return 0
    finally:
        if log_handle:
            log_handle.close()
