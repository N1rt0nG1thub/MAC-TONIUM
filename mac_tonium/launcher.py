"""Resolve a game once for diagnostics, the GUI and actual Wine execution."""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional

from .anticheat import check_game_anticheat
from .backends import build_launch_env
from .config import Config, Paths, get_paths, load_config
from .executable import API_FLAGS, ExecutableInfo, graphics_hint, inspect_executable
from .gamedb import GameFix, find_game, is_windows_path, match_game_fix, normalize_target
from .graphics import install_graphics, native_ready
from .hardware import SystemProfile, detect_system
from .prefixes import (
    META_FILENAME, PrefixInfo, compat_data_path, initialize_layout, plan_prefix,
    save_prefix_meta, unix_to_win_path, win_to_unix_path,
)
from .runtimes import GPTK_HOME, RUNTIME_MANIFEST, RuntimeComponent, discover_runtimes
from .scanners import find_game_executable


@dataclass
class LaunchPlan:
    """All paths and arguments are resolved before any Wine process is started."""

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
    cwd: str
    executable: ExecutableInfo
    recommended_backend: str
    graphics_api: Optional[str] = None
    alternatives: List[str] = field(default_factory=list)
    game_args: List[str] = field(default_factory=list)
    launcher_command: str = ""
    log_file: Optional[str] = None
    matched_fix: Optional[str] = None
    rating: str = "unknown"
    winetricks_hints: List[str] = field(default_factory=list)
    winetricks_command: Optional[str] = None
    notes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    anticheat: Optional[Dict[str, object]] = None
    mock: bool = False
    graphics_package: Optional[RuntimeComponent] = None
    winetricks_binary: Optional[str] = None

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _dependencies(fix: Optional[GameFix], exe: ExecutableInfo) -> List[str]:
    verbs = list(fix.winetricks) if fix else []
    # vcrun2015 through 2022 provide the same CRT family. Don't suggest two installers.
    for verb in exe.winetricks:
        if verb == "vcrun2022" and set(verbs).intersection({"vcrun2015", "vcrun2017", "vcrun2019"}):
            continue
        if verb not in verbs:
            verbs.append(verb)
    return verbs


def _wine_binary(backend: str, runtimes: Dict[str, RuntimeComponent], config: Config) -> Optional[str]:
    wine = runtimes.get("wine")
    if backend == "d3dmetal" and not config.custom_runtime_paths.get("wine"):
        gptk = runtimes.get("d3dmetal")
        if gptk and gptk.path and gptk.path.startswith(GPTK_HOME + "/"):
            binary = Path(GPTK_HOME) / "bin" / "wine64"
            if binary.is_file() and os.access(binary, os.X_OK):
                return str(binary)
    return wine.path if wine and wine.installed else None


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
    setup_graphics: bool = False,
    wine_path: Optional[str] = None,
) -> LaunchPlan:
    """Plan an EXE, MSI, directory or library title. Planning never writes to disk."""
    if not target.strip():
        raise ValueError("Укажите игру, папку или путь к файлу.")
    paths = paths or get_paths()
    config = config or load_config(paths)
    profile = profile or detect_system()
    game = find_game(target, paths)
    custom_wine = wine_path or os.environ.get("MACTONIUM_WINE") or (game and game.wine_path)
    if custom_wine:
        config = replace(config, custom_runtime_paths={**config.custom_runtime_paths, "wine": custom_wine})
    if runtimes is None or custom_wine:
        runtimes = discover_runtimes(paths, config)
    name = prefix_name or os.environ.get("MACTONIUM_PREFIX") or (game and game.prefix) or config.default_prefix
    compat = None if prefix_name else compat_data_path()
    prefix = plan_prefix(name, paths, config, compat)
    root = Path(prefix.path)
    raw = game.exe_path if game else target
    exe_path = normalize_target(raw)
    windows = is_windows_path(exe_path) or exe_path.startswith("\\\\")
    local = win_to_unix_path(exe_path, root) if windows else Path(exe_path)
    game_dir = local if local.is_dir() else None
    errors: List[str] = []
    notes: List[str] = []
    if game_dir:
        candidate = find_game_executable(game_dir)
        if candidate:
            local = candidate
            exe_path = str(candidate)
            notes.append(f"В папке выбран файл {candidate.name}.")
        else:
            errors.append(f"Не найден исполняемый файл игры в {game_dir}.")
    elif not local.is_file() and (not windows or exe_path[0].lower() == "c"):
        errors.append(f"Файл не найден: {local}. Проверьте путь или имя игры в библиотеке.")

    title = game.title if game else (game_dir.name if game_dir else local.stem) or target
    fix = match_game_fix(exe_path, title=title)
    info = inspect_executable(local)
    game_args = list(game.launch_args if game else (fix.launch_args if fix else []))
    if any(arg.lower() in API_FLAGS for arg in extra_args or []):
        game_args = [arg for arg in game_args if arg.lower() not in API_FLAGS]
    game_args.extend(extra_args or [])
    api = graphics_hint(info, game_args, bool(fix and fix.prefer_dx12))
    preferred = None
    if fix:
        preferred = fix.hackintosh_backend if profile.is_hackintosh else fix.recommended_backend
    requested = backend or os.environ.get("MACTONIUM_BACKEND") or next(
        (opt for opt in (game and game.backend, prefix.backend, config.default_backend)
         if opt and opt != "auto"), "auto"
    )
    log_path = None
    if config.enable_logging:
        ts = time.strftime("%Y%m%d-%H%M%S")
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in title)[:40]
        log_path = paths.logs_dir / f"{safe}-{ts}-{time.time_ns() % 1_000_000_000:09d}.log"

    usable = dict(runtimes)
    pending = []
    if not setup_graphics:
        for key, component in runtimes.items():
            if component.native_dirs and not native_ready(component, prefix):
                pending.append(key)
                if requested == "auto":
                    del usable[key]
    plan = build_launch_env(
        prefix_path=root, profile=profile, runtimes=usable,
        config=replace(config, esync=config.esync and prefix.esync, msync=config.msync and prefix.msync,
                       retina_mode=config.retina_mode or prefix.retina_mode),
        requested_backend=requested, preferred=preferred, architecture=info.architecture, api=api,
        game_overrides={**(fix.dll_overrides if fix else {}), **(game.dll_overrides if game else {})},
        game_env={**(fix.env if fix else {}), **(game.env if game else {})},
        log_file=log_path, game_id=game.id if game else (fix.id if fix else title),
        paths=paths, preset_override=preset,
    )
    plan.env["WINEARCH"] = prefix.arch
    warnings = list(profile.warnings) + plan.warnings
    for key in pending:
        if key in (plan.recommended_backend, plan.selected_backend):
            setup = ["mac-tonium", "setup", game.id if game else exe_path, "--backend", key, "--graphics"]
            if not compat:
                setup.extend(["--prefix", prefix.name])
            warnings.append(f"Нативный пакет {key.upper()} не подключён. Команда для префикса: {shlex.join(setup)}")
    if info.warning:
        warnings.append(info.warning)
    if info.architecture == "x86":
        notes.append("32-битная игра: нужен Wine с WoW64 или wine32on64.")
    elif info.architecture in ("arm64", "arm64ec", "x16"):
        warnings.append("Архитектура файла требует специальной сборки Wine. Обычная x64 может не подойти.")
    if info.architecture == "x64" and prefix.arch == "win32":
        errors.append("64-битная игра не работает в префиксе win32. Выберите префикс win64.")
    if len(info.graphics_apis) > 1:
        notes.append("У игры несколько графических API. Уточните режим через поддерживаемые игрой аргументы.")
    if not api and local.suffix.lower() == ".exe":
        notes.append("Графический API не определён. Игра может загружать библиотеки во время запуска.")

    wine = _wine_binary(plan.selected_backend, runtimes, config)
    if not wine:
        errors.append("Wine не найден. Установка: " + RUNTIME_MANIFEST["wine"]["brew"])
        if config.custom_runtime_paths.get("wine"):
            errors.append(f"Проверьте путь к выбранной сборке Wine: {config.custom_runtime_paths['wine']}")
    wine_binary = wine or "wine"
    ac = check_game_anticheat(str(game_dir or local), fix_id=fix.id if fix else None)
    if ac.status != "clear":
        warnings.append(f"Античит ({ac.anti_cheat}): {ac.summary}")
    hints = _dependencies(fix, info)
    tricks = runtimes.get("winetricks")
    tricks_command = None
    if hints:
        tool = tricks.path if tricks and tricks.path else "winetricks"
        tricks_command = shlex.join(["env", f"WINEPREFIX={root}", f"WINE={wine_binary}", tool, *hints])
        if not tricks or not tricks.installed:
            notes.append("Winetricks нужен только для установки дополнительных библиотек: brew install winetricks")

    cwd = local.parent if local.parent.is_dir() else root
    if game and game.steam_exe and game.steam_app_id:
        steam = Path(game.steam_exe)
        if not game.steam_app_id.isdecimal() or not steam.is_file():
            errors.append("Проверьте путь к Windows Steam и AppID игры.")
        if prefix.name != game.prefix or compat:
            errors.append(f"Для этой игры используйте префикс Windows Steam «{game.prefix}».")
        command = [wine_binary, str(steam), "-applaunch", game.steam_app_id, *game_args]
        cwd = steam.parent
        notes.append("Запуск через Windows Steam. Для смены графики полностью закройте Steam перед запуском.")
    elif local.suffix.lower() == ".msi":
        msi = exe_path if windows else unix_to_win_path(exe_path, root)
        command = [wine_binary, "msiexec", "/i", msi, *game_args]
    else:
        command = [wine_binary, exe_path, *game_args]

    # Copying the launcher command also reproduces first-run setup and the working directory.
    replay = ["mac-tonium", "run", game.id if game else exe_path]
    if not compat:
        replay += ["--prefix", prefix.name]
    if custom_wine:
        replay += ["--wine", custom_wine]
    replay += ["--backend", requested, "--preset", plan.env["MACTONIUM_PRESET"]]
    if profile.is_mock:
        replay += ["--dry-run"]
    if extra_args:
        replay += ["--", *extra_args]
    env_args = [f"{key}={value}" for key, value in sorted(plan.env.items())]
    shell = f"cd {shlex.quote(str(cwd))} && " + shlex.join(["env", *env_args, *command])
    return LaunchPlan(
        target=exe_path, title=title, prefix=prefix, backend=plan.selected_backend,
        recommended_backend=plan.recommended_backend, requested_backend=plan.requested_backend,
        hackintosh_safe=plan.hackintosh_safe, wine_binary=wine_binary, command=command, cwd=str(cwd),
        launcher_command=shlex.join(replay), shell_command=shell, env=plan.env,
        executable=info, graphics_api=api, alternatives=plan.alternatives, game_args=game_args,
        log_file=str(log_path) if log_path else None, matched_fix=fix.id if fix else None,
        rating=fix.rating if fix else "unknown", winetricks_hints=hints, winetricks_command=tricks_command,
        notes=notes + plan.notes, warnings=warnings, errors=errors, anticheat=ac.to_dict(),
        mock=profile.is_mock,
        graphics_package=usable.get(plan.selected_backend) if plan.selected_backend not in ("wine", "wined3d") else None,
        winetricks_binary=tricks.path if tricks and tricks.installed else None,
    )


def _initialize_wine(plan: LaunchPlan, env: Dict[str, str], output: dict) -> None:
    """Bootstrap only empty prefixes. Never overwrite an existing Windows registry."""
    root = Path(plan.prefix.path)
    if not root.exists():
        plan.prefix.retina_mode = plan.env.get("MACTONIUM_RETINA_MODE") == "1"
        initialize_layout(plan.prefix)
    managed = (root / META_FILENAME).is_file()
    reg = root / "mac-tonium-defaults.reg"
    pending = root / ".mac-tonium-import-pending"
    if not (root / "system.reg").is_file():
        if managed and reg.is_file():
            pending.touch()
        subprocess.run([plan.wine_binary, "wineboot", "-i"], cwd=str(root), env=env, check=True, **output)
    if managed and pending.is_file() and reg.is_file():
        subprocess.run([plan.wine_binary, "regedit", "/S", str(reg)], cwd=str(root),
                       env=env, check=True, **output)
        pending.unlink()
    if managed:
        plan.prefix.last_used = time.time()
        save_prefix_meta(plan.prefix)


def setup_game(plan: LaunchPlan, *,
               graphics: bool = False, winetricks: bool = False) -> None:
    """Explicit prefix setup. No game launch, no implied downloads."""
    if plan.mock or plan.errors:
        raise ValueError("\n".join(plan.errors) or "Для установки уберите --mock.")
    component = plan.graphics_package
    if graphics and (not component or not component.installed or component.kind != "backend"):
        raise ValueError("Не найден графический пакет. Проверьте mac-tonium runtime list.")
    if winetricks and plan.winetricks_hints and not plan.winetricks_binary:
        raise ValueError("Winetricks не найден. Установка: brew install winetricks")
    env = {**os.environ, **plan.env}
    _initialize_wine(plan, env, {})
    if graphics and component and component.native_dirs:
        install_graphics(component, plan.prefix)
    if winetricks and plan.winetricks_hints:
        env["WINE"] = plan.wine_binary
        env["PATH"] = str(Path(plan.wine_binary).parent) + os.pathsep + env.get("PATH", "")
        subprocess.run([plan.winetricks_binary, *plan.winetricks_hints], env=env, cwd=plan.prefix.path, check=True)
        if (Path(plan.prefix.path) / META_FILENAME).is_file():
            plan.prefix.installed_verbs = list(dict.fromkeys(plan.prefix.installed_verbs + plan.winetricks_hints))
            save_prefix_meta(plan.prefix)


def execute_launch(plan: LaunchPlan, dry_run: bool = False, wait: bool = True) -> int:
    """Launch once. Never restart an installer, game or online client after a crash."""
    if dry_run:
        return 0
    if plan.mock:
        raise ValueError("Уберите --mock для настоящего запуска.")
    if plan.errors:
        raise ValueError("\n".join(plan.errors))

    env = {**os.environ, **plan.env}
    log = None
    try:
        output = {}
        if plan.log_file:
            Path(plan.log_file).parent.mkdir(parents=True, exist_ok=True)
            log = open(plan.log_file, "w", encoding="utf-8")
            # Do not copy user arguments or environment variables into support logs.
            log.write(f"# MAC-TONIUM: {plan.title}\n# Backend: {plan.backend}\n\n")
            log.flush()
            output = {"stdout": log, "stderr": subprocess.STDOUT}
        _initialize_wine(plan, env, output)
        cache = plan.env.get("MACTONIUM_SHADER_CACHE_DIR")
        if cache:
            Path(cache).mkdir(parents=True, exist_ok=True)
        if wait:
            proc = subprocess.run(plan.command, env=env, cwd=plan.cwd, check=False, **output)
            return int(proc.returncode)
        subprocess.Popen(plan.command, env=env, cwd=plan.cwd, start_new_session=True, **output)
        return 0
    finally:
        if log:
            log.close()
