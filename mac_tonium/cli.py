"""Command-line interface for MAC-TONIUM."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __app_name__, __description__, __version__
from .anticheat import check_game_anticheat
from .bundler import create_game_app_bundle, create_launcher_app_bundle
from .config import Config, VALID_BACKENDS, VALID_WIN_VERSIONS, get_paths, load_config, save_config
from .cs2 import check_cs2_readiness, prepare_cs2_launch
from .fortnite import (
    FORTNITE_RISK_WARNING,
    check_fortnite_readiness,
    launch_fortnite_cloud,
    prepare_fortnite_launch,
)
from .diagnostics import (
    analyze_log_file,
    collect_crash_logs,
    export_diagnostic_report,
    run_deep_doctor,
)
from .engine_detect import detect_game_engine
from .fps_boost import compute_vram_mb, get_performance_telemetry, run_performance_benchmark
from .gamedb import add_game, load_library, remove_game, search_fixes, sync_recipes_from_github
from .hardware import detect_system
from .installer_helper import run_installer
from .launcher import execute_launch, prepare_launch
from .prefixes import (
    clone_prefix,
    create_prefix,
    delete_prefix,
    get_prefix,
    list_prefixes,
    move_prefix,
    optimize_prefix,
    prefix_size_mb,
    unix_to_win_path,
    win_to_unix_path,
)
from .runtimes import (
    RUNTIME_MANIFEST,
    UPDATABLE_RUNTIMES,
    discover_runtimes,
    install_runtime_archive,
    update_all_runtimes,
    update_runtime,
)
from .saves import backup_saves, clean_storage, restore_saves
from .scanners import (
    import_discovered_games,
    scan_epic_library,
    scan_folder,
    scan_heroic_library,
    scan_rockstar_library,
    scan_steam_library,
)
from .setup_wizard import run_setup, self_update
from .shaders import (
    clear_shader_cache,
    export_shader_cache,
    import_shader_cache,
    inspect_shader_caches,
    prewarm_shader_cache,
)
from .steam_compat import export_steam_compat_tool, inject_native_steam
from .tuning import VALID_HUD_MODES, VALID_PRESETS, VALID_VSYNC_MODES, list_tuning_presets
from .wine_manager import (
    SILENT_WINETRICKS_PRESETS,
    discover_wine_builds,
    install_dependencies,
    install_wine_build,
    run_wine_tool,
    use_wine_build,
)


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _cmd_doctor(args: argparse.Namespace) -> int:
    paths = get_paths()
    config = load_config(paths)
    profile = detect_system(mock=args.mock)
    runtimes = discover_runtimes(paths, config)

    if args.export:
        out_path = export_diagnostic_report(args.export, profile, runtimes, config)
        print(f"Отчёт диагностики сохранён: {out_path}")
        if not args.json:
            return 0

    if args.json:
        _print_json(
            {
                "version": __version__,
                "profile": profile.to_dict(),
                "runtimes": {k: v.to_dict() for k, v in runtimes.items()},
                "paths": {k: str(v) for k, v in vars(paths).items()},
            }
        )
        return 0

    print(f"=== {__app_name__} v{__version__} — Диагностика системы ===")
    print(f"ОС:           {profile.os_name} {profile.os_version} ({profile.arch})")
    print(f"Модель:       {profile.model_identifier}")
    print(f"Платформа:    {profile.platform_kind}")
    print(f"CPU:          {profile.cpu_brand} ({profile.cpu_cores} cores)")
    print(f"RAM:          {profile.memory_gb} GB")
    if profile.is_hackintosh:
        exts = ", ".join(profile.hackintosh_kexts) if profile.hackintosh_kexts else "нет"
        print(f"Hackintosh:   ДА ({profile.bootloader or 'custom'} {profile.bootloader_version or ''})")
        print(f"Кексты:       {exts}")
    if profile.primary_gpu:
        g = profile.primary_gpu
        print(f"Primary GPU:  {g.name} [{g.vendor.upper()}, {g.metal_version}, {g.vram_mb} MB]")
    print(f"Rosetta 2:    {'OK' if profile.rosetta2_installed else 'не установлена'}")
    print(f"AVX2:         {'OK' if profile.avx2_supported else 'нет'}")
    print(f"Рекомендация: {profile.recommended_backend.upper()}")

    print("\n--- Runtime-компоненты ---")
    for comp in runtimes.values():
        status = "OK" if comp.installed else "НЕТ"
        loc = comp.path or RUNTIME_MANIFEST.get(comp.id, {}).get("brew", "")
        print(f"  [{status:^3}] {comp.name:<30} {loc}")

    if profile.notes:
        print("\n--- Заметки ---")
        for note in profile.notes:
            print(f"  • {note}")
    if profile.warnings:
        print("\n--- Предупреждения ---")
        for warn in profile.warnings:
            print(f"  ! {warn}")
    return 0


def _cmd_check_game(args: argparse.Namespace) -> int:
    from .gamedb import find_game, match_game_fix

    paths = get_paths()
    config = load_config(paths)
    profile = detect_system(mock=args.mock)
    game = find_game(args.target, paths)
    exe_path = game.exe_path if game else args.target
    title = game.title if game else args.target
    fix = match_game_fix(exe_path, title=title)
    eng = detect_game_engine(exe_path)
    ac = check_game_anticheat(exe_path, fix_id=fix.id if fix else None)

    backend = (
        (fix.hackintosh_backend if profile.is_hackintosh else fix.recommended_backend)
        if fix
        else (eng.hackintosh_backend if profile.is_hackintosh else eng.recommended_backend)
    )
    winetricks = list(fix.winetricks) if fix else []
    payload = {
        "target": args.target,
        "matched_fix": fix.id if fix else None,
        "rating": fix.rating if fix else "unknown",
        "detected_engine": eng.to_dict(),
        "recommended_backend": backend,
        "winetricks": winetricks,
        "winetricks_command": f"winetricks {' '.join(winetricks)}" if winetricks else None,
        "launch_args": list(fix.launch_args) if fix else [],
        "anticheat": ac.to_dict(),
    }
    if args.json:
        _print_json(payload)
        return 0

    print(f"=== Проверка совместимости: {title} ===")
    print(f"Профиль:       {fix.id if fix else 'автодетект (не в ручной базе)'} (рейтинг: {payload['rating']})")
    print(f"Движок / API:  {eng.engine} ({eng.dx_version.upper()})")
    print(f"Бэкенд:        {backend.upper()} ({profile.platform_kind})")
    if winetricks:
        print(f"Зависимости:   winetricks {' '.join(winetricks)}")
    if fix and fix.launch_args:
        print(f"Аргументы:     {' '.join(fix.launch_args)}")
    print(f"Античит:       {ac.anti_cheat or 'не обнаружен'} [{ac.status.upper()}]")
    print(f"Статус:        {ac.summary}")
    for rec in ac.recommendations:
        print(f"  • {rec}")
    return 0


def _cmd_init(_args: argparse.Namespace) -> int:
    paths = get_paths().ensure()
    cfg = load_config(paths)
    cfg_path = save_config(cfg, paths)
    existing = get_prefix(cfg.default_prefix, paths)
    if not existing:
        existing = create_prefix(cfg.default_prefix, win_version=cfg.default_win_version, paths=paths)
    print(f"{__app_name__} инициализирован.")
    print(f"  Данные:   {paths.data_dir}")
    print(f"  Конфиг:   {cfg_path}")
    print(f"  Префикс:  {existing.path}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    profile = detect_system(mock=args.mock)
    extra = list(args.game_args or [])
    if extra and extra[0] == "--":
        extra = extra[1:]

    paths = get_paths()
    cfg = load_config(paths)
    if getattr(args, "hud", None):
        cfg.hud_mode = args.hud
    if getattr(args, "hdr", False):
        cfg.hdr_enabled = True
    if getattr(args, "vsync", None):
        cfg.vsync_mode = args.vsync
    if getattr(args, "coop_net", False):
        cfg.autofix_coop_net = True
    if getattr(args, "fps_boost", False):
        cfg.fps_boost = True
        if not args.preset:
            args.preset = "performance"

    plan = prepare_launch(
        target=args.target,
        prefix_name=args.prefix,
        backend=args.backend,
        extra_args=extra,
        paths=paths,
        config=cfg,
        profile=profile,
        preset=args.preset,
    )

    if args.json:
        _print_json(plan.to_dict())
        return 0 if args.dry_run else execute_launch(plan, dry_run=False, wait=not args.detach)

    print(f"=== {__app_name__}: {plan.title} ===")
    print(f"Бэкенд:     {plan.backend.upper()} (запрошен: {plan.requested_backend})")
    print(f"Префикс:    {plan.prefix.name} ({plan.prefix.path})")
    print(f"Hackintosh: {'safe mode' if plan.hackintosh_safe else 'off'}")
    if plan.matched_fix:
        print(f"Фикс БД:    {plan.matched_fix}")
    if plan.winetricks_hints:
        print(f"Winetricks: {' '.join(plan.winetricks_hints)}")
    if plan.log_file:
        print(f"Лог:        {plan.log_file}")
    print(f"Команда:    {plan.shell_command}")

    for note in plan.notes:
        print(f"  • {note}")
    for warn in plan.warnings:
        print(f"  ! {warn}")

    if args.dry_run:
        print("\n[dry-run] Запуск не выполнялся.")
        return 0
    return execute_launch(plan, dry_run=False, wait=not args.detach)


def _cmd_prefix(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.prefix_cmd == "list":
        items = list_prefixes(paths)
        if args.json:
            _print_json([i.to_dict() | {"size_mb": prefix_size_mb(i.name, paths)} for i in items])
            return 0
        if not items:
            print("Префиксы ещё не созданы. Выполните: mac-tonium prefix create default")
            return 0
        for item in items:
            size = prefix_size_mb(item.name, paths)
            print(f"  {item.name:<18} {item.win_version:<6} {item.backend:<10} {size:>7.2f} MB  {item.path}")
        return 0

    if args.prefix_cmd == "create":
        info = create_prefix(
            name=args.name,
            win_version=args.win_version,
            backend=args.backend,
            retina_mode=args.retina,
            notes=args.notes or "",
            paths=paths,
            overwrite=args.force,
        )
        print(f"Создан префикс '{info.name}': {info.path}")
        return 0

    if args.prefix_cmd == "clone":
        info = clone_prefix(args.source, args.target, paths=paths)
        print(f"Клонирован префикс '{args.source}' → '{info.name}': {info.path}")
        return 0

    if args.prefix_cmd == "move":
        res = move_prefix(args.name, args.dest, paths=paths)
        print(f"Префикс '{res['prefix']}' перенесён в {res['moved_to']} (симлинк: {res['symlink']})")
        return 0

    if args.prefix_cmd == "delete":
        ok = delete_prefix(args.name, paths=paths)
        if not ok:
            print(f"Префикс '{args.name}' не найден.", file=sys.stderr)
            return 1
        print(f"Удалён префикс '{args.name}'.")
        return 0

    if args.prefix_cmd == "path":
        info = get_prefix(args.name, paths)
        if not info:
            print(f"Префикс '{args.name}' не найден.", file=sys.stderr)
            return 1
        pfx = Path(info.path)
        if args.to_unix:
            print(win_to_unix_path(args.to_unix, pfx))
        elif args.to_win:
            print(unix_to_win_path(args.to_win, pfx))
        else:
            print(info.path)
        return 0

    return 1


def _cmd_runtime(args: argparse.Namespace) -> int:
    paths = get_paths()
    config = load_config(paths)
    if args.runtime_cmd == "list":
        comps = discover_runtimes(paths, config)
        if args.json:
            _print_json({k: v.to_dict() for k, v in comps.items()})
            return 0
        for comp in comps.values():
            st = "OK" if comp.installed else "НЕТ"
            print(f"  [{st:^3}] {comp.id:<12} {comp.name:<30} {comp.path or '-'}")
            if not comp.installed:
                print(f"        Установка: {RUNTIME_MANIFEST[comp.id]['brew']}")
        return 0

    if args.runtime_cmd == "install":
        target = install_runtime_archive(
            component_id=args.component,
            source=args.source,
            expected_sha256=args.sha256,
            paths=paths,
            dry_run=args.dry_run,
        )
        prefix = "[dry-run] " if args.dry_run else ""
        print(f"{prefix}Компонент '{args.component}' установлен в: {target}")
        return 0

    if args.runtime_cmd == "update":
        comp = getattr(args, "component", None)
        if comp and comp != "all":
            results = [update_runtime(comp, paths=paths, dry_run=args.dry_run)]
        else:
            results = update_all_runtimes(paths=paths, dry_run=args.dry_run)
        if args.json:
            _print_json(results)
            return 0
        for item in results:
            if item.get("status") == "error":
                print(f"  [ERR] {item.get('component')}: {item.get('error')}", file=sys.stderr)
            else:
                tag = "[dry-run] " if item.get("dry_run") else ""
                print(f"  {tag}[OK] {item.get('component')} ({item.get('version')}) -> {item.get('installed_path')}")
        return 0 if all(r.get("status") != "error" for r in results) else 1

    return 1


def _cmd_games(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.games_cmd == "list":
        games = load_library(paths)
        if args.json:
            _print_json([g.to_dict() for g in games])
            return 0
        if not games:
            print("Библиотека пуста. Добавьте игру: mac-tonium games add \"Название\" /path/to/game.exe")
            return 0
        for g in games:
            print(f"  {g.id:<26} {g.title:<28} [{g.rating}] ({g.backend}) -> {g.exe_path}")
        return 0

    if args.games_cmd == "add":
        entry = add_game(
            title=args.title,
            exe_path=args.exe,
            prefix=args.prefix,
            backend=args.backend,
            notes=args.notes or "",
            paths=paths,
        )
        print(f"Добавлена игра '{entry.title}' (id: {entry.id}, rating: {entry.rating}).")
        return 0

    if args.games_cmd == "remove":
        if not remove_game(args.game_id, paths=paths):
            print(f"Игра '{args.game_id}' не найдена.", file=sys.stderr)
            return 1
        print(f"Игра '{args.game_id}' удалена.")
        return 0

    if args.games_cmd == "fixes":
        fixes = search_fixes(args.query or "")
        if args.json:
            _print_json([f.to_dict() for f in fixes])
            return 0
        for f in fixes:
            print(
                f"  [{f.rating:<8}] {f.title:<32} mac:{f.recommended_backend:<8} hack:{f.hackintosh_backend:<8} ({', '.join(f.exe_patterns)})"
            )
        return 0

    return 1


def _cmd_config(args: argparse.Namespace) -> int:
    paths = get_paths()
    cfg = load_config(paths)
    if args.config_cmd == "show":
        _print_json(cfg.to_dict())
        return 0
    if args.config_cmd == "set":
        data = cfg.to_dict()
        key, value = args.key, args.value
        if key not in data:
            print(f"Неизвестный ключ конфигурации: {key}", file=sys.stderr)
            return 1
        current = data[key]
        if isinstance(current, bool):
            data[key] = value.strip().lower() in ("1", "true", "yes", "on")
        elif isinstance(current, dict) or isinstance(current, list):
            data[key] = json.loads(value)
        else:
            data[key] = value
        updated = Config.from_dict(data)
        save_config(updated, paths)
        print(f"{key} = {getattr(updated, key)}")
        return 0
    return 1


def _cmd_bundle(args: argparse.Namespace) -> int:
    if args.launcher:
        bundle = create_launcher_app_bundle(args.output or "dist/MAC-TONIUM.app")
        print(f"Создан launcher bundle: {bundle}")
        return 0
    if not args.exe or not args.name:
        print("Укажите --launcher или пару --name и --exe.", file=sys.stderr)
        return 1
    out = args.output or f"dist/{args.name}.app"
    bundle = create_game_app_bundle(
        app_name=args.name,
        exe_path=args.exe,
        output_path=out,
        prefix=args.prefix,
        backend=args.backend,
    )
    print(f"Создан .app bundle игры: {bundle}")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    found = []
    if args.source in ("all", "steam"):
        found.extend(scan_steam_library(Path(args.path) if args.path and args.source == "steam" else None))
    if args.source in ("all", "heroic"):
        found.extend(scan_heroic_library(Path(args.path) if args.path and args.source == "heroic" else None))
    if args.source in ("all", "epic"):
        found.extend(scan_epic_library(Path(args.path) if args.path and args.source == "epic" else None))
    if args.source in ("all", "rockstar"):
        found.extend(scan_rockstar_library(Path(args.path) if args.path and args.source == "rockstar" else None))
    if args.source == "folder":
        if not args.path:
            print("Укажите --path для сканирования папки.", file=sys.stderr)
            return 1
        found.extend(scan_folder(args.path))

    imported = import_discovered_games(found, prefix=args.prefix) if args.do_import else []
    if args.json:
        _print_json(
            {
                "discovered": [g.to_dict() for g in found],
                "imported": [g.to_dict() for g in imported],
            }
        )
        return 0
    if not found:
        print("Игры не найдены.")
        return 0
    for g in found:
        print(f"  [{g.source:<6}] {g.title:<32} [{g.rating:<7}] {g.exe_path or g.install_dir}")
    if args.do_import:
        print(f"\nИмпортировано новых игр: {len(imported)}")
    return 0


def _cmd_shaders(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.shaders_cmd == "clear":
        removed = clear_shader_cache(game_id=args.game, paths=paths)
        print(f"Очищено файлов шейдерного кэша: {removed}")
        return 0
    if args.shaders_cmd == "export":
        res = export_shader_cache(args.archive, game_id=args.game, paths=paths)
        if args.json:
            _print_json(res)
            return 0
        print(f"Шейдеры экспортированы: {res['archive']} ({res['file_count']} файлов, {res['size_mb']} MB)")
        return 0
    if args.shaders_cmd == "import":
        res = import_shader_cache(args.archive, paths=paths)
        if args.json:
            _print_json(res)
            return 0
        print(f"Шейдеры импортированы в {res['target']} ({res['imported_entries']} записей)")
        return 0
    stats = inspect_shader_caches(paths)
    if args.json:
        _print_json([s.to_dict() for s in stats])
        return 0
    for s in stats:
        print(f"  {s.scope:<24} {s.file_count:>5} files  {s.size_mb:>7.2f} MB  {s.path}")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    issues = analyze_log_file(args.logfile)
    if args.json:
        _print_json([i.to_dict() for i in issues])
        return 0
    if not issues:
        print("Известные проблемы в логе не обнаружены.")
        return 0
    for iss in issues:
        print(f"  [{iss.severity.upper():<8}] {iss.title}")
        print(f"             Строка: {iss.evidence}")
        print(f"             Решение: {iss.fix}")
    return 0


def _cmd_steam_compat(args: argparse.Namespace) -> int:
    target = export_steam_compat_tool(args.output)
    print(f"Экспортирован Steam Play compatibility tool: {target}")
    print("Перезапустите Steam и выберите «MAC-TONIUM» в настройках совместимости игры.")
    return 0


def _cmd_steam_inject(args: argparse.Namespace) -> int:
    res = inject_native_steam(
        steam_root=args.steam_root,
        app_ids=args.app_id,
        enable_global=not args.no_global,
        restart_steam=getattr(args, "restart_steam", False),
        dry_run=args.dry_run,
    )
    if args.json:
        _print_json(res)
        return 0
    prefix = "[dry-run] " if res.get("dry_run") else ""
    print(f"{prefix}Нативный Steam инъектирован: {res['compat_dir']}")
    print(f"  config.vdf: {res['config_vdf']}")
    print(f"  AppID привязаны: {', '.join(res['injected_app_ids'])}")
    return 0


def _cmd_db(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.db_cmd == "sync":
        res = sync_recipes_from_github(
            repo=args.repo,
            branch=args.branch,
            paths=paths,
            dry_run=args.dry_run,
        )
        if args.json:
            _print_json(res)
            return 0
        prefix = "[dry-run] " if res.get("dry_run") else ""
        print(f"{prefix}Синхронизация базы рецептов ({res['repo']}@{res['branch']}): {res['recipes_dir']}")
        if not res.get("dry_run"):
            print(f"  Обновлено файлов: {len(res['synced_files'])}, рецептов: {res['synced_recipes']}, всего в базе: {res['total_loaded']}")
        return 0

    if args.db_cmd == "list":
        fixes = search_fixes(args.query or "", paths=paths)
        if args.json:
            _print_json([f.to_dict() for f in fixes])
            return 0
        print(f"Всего рецептов: {len(fixes)}")
        for f in fixes:
            print(f"  {f.id:<26} {f.title:<32} [{f.rating}] ({f.recommended_backend})")
        return 0

    return 1


def _cmd_presets(args: argparse.Namespace) -> int:
    presets = list_tuning_presets()
    if args.json:
        _print_json([p.to_dict() for p in presets])
        return 0
    for p in presets:
        print(f"  {p.id:<20} {p.title:<28} {p.description}")
    return 0


def _cmd_perf(args: argparse.Namespace) -> int:
    paths = get_paths()
    profile = detect_system(mock=args.mock)
    result: dict = {"telemetry": get_performance_telemetry(profile, paths)}

    if args.optimize:
        vram = compute_vram_mb(profile)
        result["optimized"] = optimize_prefix(args.prefix, vram_mb=vram, paths=paths)
    if args.prewarm:
        result["prewarm"] = prewarm_shader_cache(paths=paths)
    if args.bench:
        result["benchmark"] = run_performance_benchmark(paths=paths)

    if args.json:
        _print_json(result)
        return 0

    t = result["telemetry"]
    print(f"=== {__app_name__} v{__version__} — Performance Engine ===")
    print(f"Compiler Threads:  {t['compiler_threads']} (CPU cores: {t['cpu_cores']})")
    print(f"Auto VRAM:         {t['vram_mb']} MB")
    print(f"Shader Cache:      {t['shader_cache_mb']} MB ({t['shader_cache_files']} files)")
    if "optimized" in result:
        o = result["optimized"]
        print(f"Prefix Optimized:  {o['prefix']} (VRAM={o['vram_mb']} MB, cleaned {o['removed_files']} files / {o['freed_mb']} MB)")
    if "prewarm" in result:
        w = result["prewarm"]
        print(f"Shaders Prewarmed: {w['files_warmed']} files ({w['size_mb']} MB) in {w['duration_ms']} ms")
    if "benchmark" in result:
        b = result["benchmark"]
        print(f"Benchmark:         {b['recipes_loaded']} recipes in {b['load_ms']} ms | {b['lookups']} lookups in {b['lookup_total_ms']} ms ({b['avg_lookup_us']} us/op)")
    return 0


def _cmd_cs2(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.prepare or args.run:
        res = prepare_cs2_launch(
            cs2_path=args.path,
            offline=args.offline,
            mode=args.mode,
            use_vulkan=args.vulkan,
            write_cfg=not args.no_cfg,
            install_deps=args.install_deps,
            dry_run_deps=args.dry_run,
            paths=paths,
            mock=args.mock,
        )
        if args.run:
            from .launcher import LaunchPlan
            from .prefixes import ensure_prefix

            plan_dict = dict(res["plan"])
            plan_dict["prefix"] = ensure_prefix(plan_dict["prefix"]["name"], paths)
            plan = LaunchPlan(**plan_dict)
            rc = execute_launch(plan, dry_run=args.dry_run)
            if args.json:
                res["exit_code"] = rc
                _print_json(res)
            else:
                print(f"CS2 запущен (код выхода: {rc})" if not args.dry_run else f"CS2 dry-run: {plan.shell_command}")
            return rc
        if args.json:
            _print_json(res)
            return 0
        r = res["readiness"]
        print(f"=== {__app_name__} v{__version__} — CS2 Подготовка ===")
        print(f"Префикс:   {r['prefix_name']} (VRAM {res['optimized_prefix']['vram_mb']} MB)")
        print(f"Бэкенд:    {r['recommended_backend'].upper()}")
        print(f"Потоки:    {r['compiler_threads']}")
        if res["cfg_file"]:
            print(f"Автоконфиг:{res['cfg_file']}")
        print(f"Команда:   {res['plan']['shell_command']}")
        return 0

    status = check_cs2_readiness(cs2_path=args.path, use_vulkan=args.vulkan, paths=paths, mock=args.mock)
    if args.json:
        _print_json(status)
        return 0
    print(f"=== {__app_name__} v{__version__} — CS2 Readiness ===")
    print(f"cs2.exe:   {status['exe_path'] or 'не найден (укажите --path)'}")
    print(f"Бэкенд:    {status['recommended_backend'].upper()} ({'OK' if status['backend_installed'] else 'НЕТ'})")
    print(f"Wine:      {'OK' if status['wine_installed'] else 'НЕТ'}")
    print(f"Префикс:   {status['prefix_name']} ({'OK' if status['prefix_ready'] else 'будет создан при --prepare'})")
    print(f"Флаги:     {' '.join(status['launch_flags'])}")
    return 0


def _cmd_fortnite(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.cloud:
        res = launch_fortnite_cloud(provider=args.cloud_provider, force_browser=args.browser)
        if args.json:
            _print_json(res)
        else:
            print(f"Fortnite Cloud ({res['provider']}): {res['url']} [{res['window_backend']}]")
        return 0

    if args.prepare or args.run:
        res = prepare_fortnite_launch(
            fortnite_path=args.path,
            dx11=args.dx11,
            install_deps=args.install_deps,
            dry_run_deps=args.dry_run,
            paths=paths,
            mock=args.mock,
        )
        if args.run:
            from .launcher import LaunchPlan
            from .prefixes import ensure_prefix

            plan_dict = dict(res["plan"])
            plan_dict["prefix"] = ensure_prefix(plan_dict["prefix"]["name"], paths)
            plan = LaunchPlan(**plan_dict)
            rc = execute_launch(plan, dry_run=args.dry_run)
            if args.json:
                res["exit_code"] = rc
                _print_json(res)
            else:
                print(f"Fortnite запущен (код выхода: {rc})" if not args.dry_run else f"Fortnite dry-run: {plan.shell_command}")
            return rc
        if args.json:
            _print_json(res)
            return 0
        r = res["readiness"]
        print(f"=== {__app_name__} v{__version__} — Fortnite Подготовка ===")
        print(f"Префикс:   {r['prefix_name']} (VRAM {res['optimized_prefix']['vram_mb']} MB)")
        print(f"Бэкенд:    {r['recommended_backend'].upper()} ({r['rhi'].upper()})")
        print(f"UE5 INI:   {res['cfg_file']}")
        print(f"Античит:   {r['anticheat']['anti_cheat']} [{r['anticheat']['status']}]")
        print(f"Команда:   {res['plan']['shell_command']}")
        return 0

    status = check_fortnite_readiness(fortnite_path=args.path, dx11=args.dx11, paths=paths, mock=args.mock)
    if args.json:
        _print_json(status)
        return 0
    print(f"=== {__app_name__} v{__version__} — Fortnite Readiness ===")
    print(f"Exe:       {status['exe_path'] or 'не найден (укажите --path)'}")
    print(f"Бэкенд:    {status['recommended_backend'].upper()} ({status['rhi'].upper()})")
    print(f"Wine:      {'OK' if status['wine_installed'] else 'НЕТ'}")
    print(f"Античит:   {status['anticheat']['anti_cheat']} — {status['anticheat']['summary']}")
    return 0


def _cmd_gui(args: argparse.Namespace) -> int:
    from .gui.server import serve_gui

    return serve_gui(
        host=args.host,
        port=args.port,
        open_browser=args.browser or args.open,
        native=not (args.browser or args.open),
        server_only=args.server_only,
        mock=args.mock,
    )


def _cmd_wine(args: argparse.Namespace) -> int:
    paths = get_paths()
    config = load_config(paths)
    if args.wine_cmd == "list":
        builds = discover_wine_builds(paths, config)
        if args.json:
            _print_json([b.to_dict() for b in builds])
            return 0
        if not builds:
            print("Сборки Wine не найдены.")
            return 0
        for b in builds:
            mark = "*" if b.active else " "
            print(f"  [{mark}] {b.id:<20} {b.source:<14} {b.binary}")
        return 0
    if args.wine_cmd == "install":
        dest = install_wine_build(args.name, args.source, expected_sha256=args.sha256, paths=paths, dry_run=args.dry_run)
        print(f"{'[dry-run] ' if args.dry_run else ''}Сборка Wine '{args.name}' установлена: {dest}")
        return 0
    if args.wine_cmd == "use":
        res = use_wine_build(args.name, target_game_or_prefix=args.target, paths=paths)
        print(f"Привязана сборка Wine '{res['build_id']}' для '{res['target']}'.")
        return 0
    if args.wine_cmd in ("cfg", "regedit", "taskmgr", "kill"):
        res = run_wine_tool(args.wine_cmd, prefix_name=args.prefix, paths=paths, config=config, dry_run=args.dry_run)
        if args.json:
            _print_json(res)
        else:
            print(f"{'[dry-run] ' if args.dry_run else ''}Wine {args.wine_cmd} ({args.prefix}) -> rc={res['returncode']}")
        return int(res["returncode"])
    if args.wine_cmd == "deps":
        res = install_dependencies(args.prefix, args.packages, paths=paths, dry_run=args.dry_run)
        if args.json:
            _print_json(res)
        else:
            print(f"{'[dry-run] ' if args.dry_run else ''}Winetricks ({', '.join(args.packages)}) -> rc={res['returncode']}")
        return int(res["returncode"])
    return 1


def _cmd_setup(args: argparse.Namespace) -> int:
    res = run_setup(
        skip_runtimes=args.skip_runtimes,
        skip_steam=args.skip_steam,
        dry_run=args.dry_run,
    )
    if args.json:
        _print_json(res)
        return 0
    print(f"MAC-TONIUM setup ({res['status']}): {res['data_dir']}")
    return 0


def _cmd_self_update(args: argparse.Namespace) -> int:
    res = self_update(repo=args.repo, branch=args.branch, dry_run=args.dry_run)
    if args.json:
        _print_json(res)
        return 0
    print(f"MAC-TONIUM self-update ({res['status']}): {res['install_dir']}")
    return 0


def _cmd_saves(args: argparse.Namespace) -> int:
    paths = get_paths()
    if args.saves_cmd == "backup":
        res = backup_saves(prefix_name=args.prefix, use_icloud=args.icloud, paths=paths)
        if args.json:
            _print_json(res)
            return 0
        print(f"Бэкап сохранений создан: {res['archive']}")
        return 0
    if args.saves_cmd == "restore":
        res = restore_saves(args.archive, prefix_name=args.prefix, paths=paths)
        if args.json:
            _print_json(res)
            return 0
        print(f"Сохранения восстановлены в префикс '{res['prefix']}' ({res['restored_entries']} записей)")
        return 0
    return 1


def _cmd_clean(args: argparse.Namespace) -> int:
    res = clean_storage(paths=get_paths(), dry_run=args.dry_run)
    if args.json:
        _print_json(res)
        return 0
    print(f"{'[dry-run] ' if args.dry_run else ''}Очищено: cache={len(res['cache_cleaned'])}, shaders={len(res['empty_shader_caches'])}, prefixes={len(res['orphaned_prefixes'])}")
    return 0


def _cmd_install(args: argparse.Namespace) -> int:
    res = run_installer(
        installer_exe=args.setup_exe,
        prefix_name=args.prefix,
        silent=args.silent,
        dry_run=args.dry_run,
    )
    if args.json:
        _print_json(res)
        return 0
    inst = res["installer"]
    print(f"Установщик ({inst['installer_type']}): {inst['notes']}")
    return int(res["returncode"])


def _cmd_logs(args: argparse.Namespace) -> int:
    res = collect_crash_logs(get_paths(), game_query=args.game, output_path=args.out)
    if args.json:
        _print_json(res)
        return 0
    print(f"Собрано логов: {len(res['files'])}, найдено проблем: {len(res['issues'])}")
    if res.get("output"):
        print(f"Сохранено в: {res['output']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mac-tonium",
        description=f"{__app_name__} v{__version__} — {__description__}",
    )
    parser.add_argument("--version", action="version", version=f"{__app_name__} {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # doctor
    p_doc = sub.add_parser("doctor", help="Диагностика macOS/Hackintosh, GPU, Metal и runtime")
    p_doc.add_argument("--json", action="store_true", help="Вывод в формате JSON")
    p_doc.add_argument("--mock", help="Профиль симуляции: apple-silicon | hackintosh-amd | hackintosh-intel | intel-mac")
    p_doc.add_argument("--export", help="Сохранить отчёт в .json или .md")
    p_doc.set_defaults(func=_cmd_doctor)

    # init
    p_init = sub.add_parser("init", help="Инициализировать директории, конфиг и префикс по умолчанию")
    p_init.set_defaults(func=_cmd_init)

    # run
    p_run = sub.add_parser("run", help="Запустить Windows .exe или игру из библиотеки")
    p_run.add_argument("target", help="Путь к .exe или ID/название игры")
    p_run.add_argument("-p", "--prefix", help="Имя префикса (bottle)")
    p_run.add_argument("-b", "--backend", choices=VALID_BACKENDS, help="Графический бэкенд")
    p_run.add_argument("--preset", choices=VALID_PRESETS, help="Пресет производительности")
    p_run.add_argument("--hud", choices=VALID_HUD_MODES, help="Оверлей телеметрии (minimal | full | off)")
    p_run.add_argument("--hdr", action="store_true", help="Включить HDR (XDR / Studio Display)")
    p_run.add_argument("--vsync", choices=VALID_VSYNC_MODES, help="Профиль vSync")
    p_run.add_argument("--coop-net", action="store_true", help="Сетевой патч для кооператива/LAN")
    p_run.add_argument("--fps-boost", action="store_true", help="Максимальный FPS Boost + пресет performance")
    p_run.add_argument("--dry-run", action="store_true", help="Показать план запуска без выполнения")
    p_run.add_argument("--detach", action="store_true", help="Запустить в фоне")
    p_run.add_argument("--json", action="store_true", help="Вывести план запуска в JSON")
    p_run.add_argument("--mock", help="Симулировать платформу при планировании")
    p_run.add_argument("game_args", nargs=argparse.REMAINDER, help="Аргументы игры после --")
    p_run.set_defaults(func=_cmd_run)

    # prefix
    p_pfx = sub.add_parser("prefix", help="Управление префиксами (compatdata/bottles)")
    sp_pfx = p_pfx.add_subparsers(dest="prefix_cmd", required=True)

    p_pl = sp_pfx.add_parser("list", help="Список префиксов")
    p_pl.add_argument("--json", action="store_true")

    p_pc = sp_pfx.add_parser("create", help="Создать префикс")
    p_pc.add_argument("name")
    p_pc.add_argument("--win-version", choices=VALID_WIN_VERSIONS, default="win10")
    p_pc.add_argument("--backend", choices=VALID_BACKENDS, default="auto")
    p_pc.add_argument("--retina", action="store_true")
    p_pc.add_argument("--notes")
    p_pc.add_argument("--force", action="store_true")

    p_pcl = sp_pfx.add_parser("clone", help="Клонировать префикс (APFS CoW)")
    p_pcl.add_argument("source")
    p_pcl.add_argument("target")

    p_pmv = sp_pfx.add_parser("move", help="Перенести префикс на внешний SSD с симлинком")
    p_pmv.add_argument("name")
    p_pmv.add_argument("dest")

    p_pd = sp_pfx.add_parser("delete", help="Удалить префикс")
    p_pd.add_argument("name")

    p_pp = sp_pfx.add_parser("path", help="Получить путь префикса или конвертировать Win/Unix путь")
    p_pp.add_argument("name")
    p_pp.add_argument("--to-unix", dest="to_unix")
    p_pp.add_argument("--to-win", dest="to_win")
    p_pfx.set_defaults(func=_cmd_prefix)

    # runtime
    p_rt = sub.add_parser("runtime", help="Runtime-компоненты (Wine, DXMT, D3DMetal, DXVK)")
    sp_rt = p_rt.add_subparsers(dest="runtime_cmd", required=True)
    p_rl = sp_rt.add_parser("list", help="Показать статус компонентов")
    p_rl.add_argument("--json", action="store_true")
    p_ri = sp_rt.add_parser("install", help="Установить архив компонента")
    p_ri.add_argument("component", choices=list(RUNTIME_MANIFEST.keys()))
    p_ri.add_argument("source", help="Локальный путь или HTTPS URL")
    p_ri.add_argument("--sha256", help="Ожидаемый SHA-256 хэш")
    p_ri.add_argument("--dry-run", action="store_true")
    p_ru = sp_rt.add_parser("update", help="Скачать и обновить рантаймы из GitHub Releases")
    p_ru.add_argument("component", nargs="?", default="all", choices=["all", *UPDATABLE_RUNTIMES])
    p_ru.add_argument("--dry-run", action="store_true")
    p_ru.add_argument("--json", action="store_true")
    p_rt.set_defaults(func=_cmd_runtime)

    # games
    p_gm = sub.add_parser("games", help="Библиотека игр и база фиксов")
    sp_gm = p_gm.add_subparsers(dest="games_cmd", required=True)
    p_gl = sp_gm.add_parser("list", help="Показать библиотеку")
    p_gl.add_argument("--json", action="store_true")
    p_ga = sp_gm.add_parser("add", help="Добавить игру")
    p_ga.add_argument("title")
    p_ga.add_argument("exe")
    p_ga.add_argument("-p", "--prefix", default="default")
    p_ga.add_argument("-b", "--backend", choices=VALID_BACKENDS, default="auto")
    p_ga.add_argument("--notes")
    p_gr = sp_gm.add_parser("remove", help="Удалить игру по ID")
    p_gr.add_argument("game_id")
    p_gf = sp_gm.add_parser("fixes", help="Поиск по базе фиксов игр")
    p_gf.add_argument("query", nargs="?")
    p_gf.add_argument("--json", action="store_true")
    p_gm.set_defaults(func=_cmd_games)

    # config
    p_cfg = sub.add_parser("config", help="Глобальные настройки MAC-TONIUM")
    sp_cfg = p_cfg.add_subparsers(dest="config_cmd", required=True)
    sp_cfg.add_parser("show", help="Показать текущую конфигурацию")
    p_cs = sp_cfg.add_parser("set", help="Установить параметр")
    p_cs.add_argument("key")
    p_cs.add_argument("value")
    p_cfg.set_defaults(func=_cmd_config)

    # bundle-app
    p_b = sub.add_parser("bundle-app", help="Собрать macOS .app bundle для MAC-TONIUM или игры")
    p_b.add_argument("--launcher", action="store_true", help="Собрать главный MAC-TONIUM.app")
    p_b.add_argument("--name", help="Название игры")
    p_b.add_argument("--exe", help="Путь к .exe")
    p_b.add_argument("-p", "--prefix", default="default")
    p_b.add_argument("-b", "--backend", choices=VALID_BACKENDS, default="auto")
    p_b.add_argument("-o", "--output", help="Путь выходного .app")
    p_b.set_defaults(func=_cmd_bundle)

    # scan
    p_sc = sub.add_parser("scan", help="Автопоиск игр в Steam, Heroic, Epic, Rockstar или папке")
    p_sc.add_argument("--source", choices=("all", "steam", "heroic", "epic", "rockstar", "folder"), default="all")
    p_sc.add_argument("--path", help="Путь для сканирования")
    p_sc.add_argument("-p", "--prefix", default="default")
    p_sc.add_argument("--import", dest="do_import", action="store_true", help="Импортировать найденные игры")
    p_sc.add_argument("--json", action="store_true")
    p_sc.set_defaults(func=_cmd_scan)

    # shaders
    p_sh = sub.add_parser("shaders", help="Управление шейдерным кэшем DXVK / DXMT")
    sp_sh = p_sh.add_subparsers(dest="shaders_cmd", required=True)
    p_shl = sp_sh.add_parser("list", help="Показать размер кэша")
    p_shl.add_argument("--json", action="store_true")
    p_shc = sp_sh.add_parser("clear", help="Очистить кэш")
    p_shc.add_argument("--game", help="Очистить только кэш конкретной игры")
    p_she = sp_sh.add_parser("export", help="Экспортировать кэш шейдеров в .tar.gz")
    p_she.add_argument("archive")
    p_she.add_argument("--game", help="Только для конкретной игры")
    p_she.add_argument("--json", action="store_true")
    p_shi = sp_sh.add_parser("import", help="Импортировать кэш шейдеров из .tar.gz")
    p_shi.add_argument("archive")
    p_shi.add_argument("--json", action="store_true")
    p_sh.set_defaults(func=_cmd_shaders)

    # analyze
    p_an = sub.add_parser("analyze", help="Анализатор логов Wine/DXVK/DXMT/Metal")
    p_an.add_argument("logfile", help="Путь к файлу лога")
    p_an.add_argument("--json", action="store_true")
    p_an.set_defaults(func=_cmd_analyze)

    # steam-compat
    p_stm = sub.add_parser("steam-compat", help="Экспортировать MAC-TONIUM в Steam compatibilitytools.d")
    p_stm.add_argument("-o", "--output", help="Кастомный путь вывода")
    p_stm.set_defaults(func=_cmd_steam_compat)

    # steam-inject
    p_si = sub.add_parser("steam-inject", help="Интегрировать MAC-TONIUM в нативный клиент Steam на macOS")
    p_si.add_argument("--steam-root", help="Путь к папке Steam")
    p_si.add_argument("--app-id", action="append", help="Конкретный Steam AppID для привязки")
    p_si.add_argument("--no-global", action="store_true", help="Не включать глобальный CompatToolMapping=0")
    p_si.add_argument("--restart-steam", action="store_true", help="Мягко перезапустить Steam на macOS")
    p_si.add_argument("--dry-run", action="store_true")
    p_si.add_argument("--json", action="store_true")
    p_si.set_defaults(func=_cmd_steam_inject)

    # db
    p_db = sub.add_parser("db", help="Управление базой рецептов игр (recipes/*.json)")
    sp_db = p_db.add_subparsers(dest="db_cmd", required=True)
    p_dbs = sp_db.add_parser("sync", help="Синхронизировать рецепты с GitHub")
    p_dbs.add_argument("--repo", default="N1rt0nG1thub/MAC-TONIUM", help="GitHub репозиторий (owner/repo)")
    p_dbs.add_argument("--branch", default="main", help="Ветка репозитория")
    p_dbs.add_argument("--dry-run", action="store_true")
    p_dbs.add_argument("--json", action="store_true")
    p_dbl = sp_db.add_parser("list", help="Показать загруженные рецепты")
    p_dbl.add_argument("query", nargs="?")
    p_dbl.add_argument("--json", action="store_true")
    p_db.set_defaults(func=_cmd_db)

    # check-game
    p_cg = sub.add_parser("check-game", help="Проверить игру на античит, бэкенд и зависимости")
    p_cg.add_argument("target", help="ID игры, название или путь к .exe / папке")
    p_cg.add_argument("--mock", help="Симуляция платформы")
    p_cg.add_argument("--json", action="store_true")
    p_cg.set_defaults(func=_cmd_check_game)

    # presets
    p_pr = sub.add_parser("presets", help="Показать пресеты производительности")
    p_pr.add_argument("--json", action="store_true")
    p_pr.set_defaults(func=_cmd_presets)

    # wine
    p_wn = sub.add_parser("wine", help="Управление сборками Wine и утилитами префикса")
    sp_wn = p_wn.add_subparsers(dest="wine_cmd", required=True)
    p_wnl = sp_wn.add_parser("list", help="Список установленных сборок Wine")
    p_wnl.add_argument("--json", action="store_true")
    p_wni = sp_wn.add_parser("install", help="Установить сборку Wine")
    p_wni.add_argument("name")
    p_wni.add_argument("source")
    p_wni.add_argument("--sha256")
    p_wni.add_argument("--dry-run", action="store_true")
    p_wnu = sp_wn.add_parser("use", help="Привязать сборку Wine к игре или префиксу")
    p_wnu.add_argument("name")
    p_wnu.add_argument("--target", default="default")
    for _tool in ("cfg", "regedit", "taskmgr", "kill"):
        _pt = sp_wn.add_parser(_tool, help=f"Запустить {_tool} для префикса")
        _pt.add_argument("-p", "--prefix", default="default")
        _pt.add_argument("--dry-run", action="store_true")
        _pt.add_argument("--json", action="store_true")
    p_wnd = sp_wn.add_parser("deps", help="Тихая установка зависимостей (winetricks)")
    p_wnd.add_argument("packages", nargs="+", help=f"Пакеты (напр. {', '.join(SILENT_WINETRICKS_PRESETS[:5])})")
    p_wnd.add_argument("-p", "--prefix", default="default")
    p_wnd.add_argument("--dry-run", action="store_true")
    p_wnd.add_argument("--json", action="store_true")
    p_wn.set_defaults(func=_cmd_wine)

    # setup
    p_sup = sub.add_parser("setup", help="Мастер быстрой настройки (Rosetta 2, рантаймы, Gatekeeper, Steam)")
    p_sup.add_argument("--skip-runtimes", action="store_true")
    p_sup.add_argument("--skip-steam", action="store_true")
    p_sup.add_argument("--dry-run", action="store_true")
    p_sup.add_argument("--json", action="store_true")
    p_sup.set_defaults(func=_cmd_setup)

    # self-update
    p_su = sub.add_parser("self-update", help="Обновить MAC-TONIUM с GitHub с сохранением префиксов и рецептов")
    p_su.add_argument("--repo", default="N1rt0nG1thub/MAC-TONIUM")
    p_su.add_argument("--branch", default="main")
    p_su.add_argument("--dry-run", action="store_true")
    p_su.add_argument("--json", action="store_true")
    p_su.set_defaults(func=_cmd_self_update)

    # saves
    p_sv = sub.add_parser("saves", help="Резервное копирование и восстановление сохранений")
    sp_sv = p_sv.add_subparsers(dest="saves_cmd", required=True)
    p_svb = sp_sv.add_parser("backup", help="Создать бэкап сохранений префикса")
    p_svb.add_argument("-p", "--prefix", default="default")
    p_svb.add_argument("--icloud", action="store_true", help="Сохранить в iCloud Drive")
    p_svb.add_argument("--json", action="store_true")
    p_svr = sp_sv.add_parser("restore", help="Восстановить сохранения из архива")
    p_svr.add_argument("archive")
    p_svr.add_argument("-p", "--prefix", default="default")
    p_svr.add_argument("--json", action="store_true")
    p_sv.set_defaults(func=_cmd_saves)

    # clean
    p_cln = sub.add_parser("clean", help="Очистить старые рантаймы, битые кэши и временные файлы")
    p_cln.add_argument("--dry-run", action="store_true")
    p_cln.add_argument("--json", action="store_true")
    p_cln.set_defaults(func=_cmd_clean)

    # install
    p_ins = sub.add_parser("install", help="Умный запуск сторонних установщиков (Inno Setup, NSIS, GOG)")
    p_ins.add_argument("setup_exe", help="Путь к setup.exe")
    p_ins.add_argument("-p", "--prefix", default="default")
    p_ins.add_argument("--silent", action="store_true")
    p_ins.add_argument("--dry-run", action="store_true")
    p_ins.add_argument("--json", action="store_true")
    p_ins.set_defaults(func=_cmd_install)

    # logs
    p_lg = sub.add_parser("logs", help="Собрать логи Wine/DXMT/DXVK/Metal в один отчёт")
    p_lg.add_argument("--game", help="Фильтр по названию игры")
    p_lg.add_argument("--out", help="Сохранить объединённый лог в файл")
    p_lg.add_argument("--json", action="store_true")
    p_lg.set_defaults(func=_cmd_logs)

    # perf
    p_perf = sub.add_parser("perf", help="Телеметрия, оптимизация префикса, прогрев шейдеров и бенчмарк")
    p_perf.add_argument("-p", "--prefix", default="default")
    p_perf.add_argument("--optimize", action="store_true", help="Оптимизировать реестр и очистить temp префикса")
    p_perf.add_argument("--prewarm", action="store_true", help="Прогреть шейдерный кэш в RAM")
    p_perf.add_argument("--bench", action="store_true", help="Запустить микро-бенчмарк")
    p_perf.add_argument("--mock", help="Симуляция платформы")
    p_perf.add_argument("--json", action="store_true")
    p_perf.set_defaults(func=_cmd_perf)

    # cs2
    p_cs2 = sub.add_parser("cs2", help="Выделенный профиль, автонастройка и запуск Counter-Strike 2 (Wine + DXMT/DXVK)")
    p_cs2.add_argument("--path", help="Путь к cs2.exe")
    p_cs2.add_argument("--mode", choices=("steam", "direct", "offline"), default="steam", help="steam (Steam-in-Prefix), direct или offline")
    p_cs2.add_argument("--vulkan", action="store_true", help="Использовать -vulkan + DXVK вместо -dx11 + DXMT")
    p_cs2.add_argument("--no-cfg", action="store_true", help="Не перезаписывать mac_tonium.cfg")
    p_cs2.add_argument("--prepare", action="store_true", help="Создать/оптимизировать префикс cs2 и mac_tonium.cfg")
    p_cs2.add_argument("--install-deps", action="store_true", help="Установить vcrun2022, d3dcompiler_47, corefonts в префикс cs2")
    p_cs2.add_argument("--run", action="store_true", help="Подготовить и запустить CS2")
    p_cs2.add_argument("--offline", action="store_true", help="Добавить -insecure для игры с ботами/LAN")
    p_cs2.add_argument("--dry-run", action="store_true")
    p_cs2.add_argument("--mock", help="Симуляция платформы")
    p_cs2.add_argument("--json", action="store_true")
    p_cs2.set_defaults(func=_cmd_cs2)

    # fortnite
    p_fn = sub.add_parser("fortnite", help="Нативная подготовка, UE5-конфиг, Cloud Mode и запуск Fortnite")
    p_fn.add_argument("--path", help="Путь к FortniteClient-Win64-Shipping.exe")
    p_fn.add_argument("--dx11", action="store_true", help="Использовать DX11 (DXMT/DXVK) вместо DX12 (D3DMetal)")
    p_fn.add_argument("--prepare", action="store_true", help="Создать/оптимизировать префикс fortnite и GameUserSettings.ini")
    p_fn.add_argument("--install-deps", action="store_true", help="Установить vcrun2022, d3dcompiler_47, corefonts, dotnet48")
    p_fn.add_argument("--run", action="store_true", help="Подготовить и запустить Fortnite")
    p_fn.add_argument("--cloud", action="store_true", help="Открыть официальный Fortnite Cloud (Xbox/GeForce NOW) в окне MAC-TONIUM")
    p_fn.add_argument("--cloud-provider", choices=("xbox", "gfn"), default="xbox", help="Провайдер облачного запуска (xbox или gfn)")
    p_fn.add_argument("--browser", action="store_true", help="Открыть Cloud Mode в системном браузере")
    p_fn.add_argument("--dry-run", action="store_true")
    p_fn.add_argument("--mock", help="Симуляция платформы")
    p_fn.add_argument("--json", action="store_true")
    p_fn.set_defaults(func=_cmd_fortnite)

    # gui
    p_gui = sub.add_parser("gui", help="Запустить нативное приложение MAC-TONIUM (или веб-интерфейс)")
    p_gui.add_argument("--host", default="127.0.0.1")
    p_gui.add_argument("--port", type=int, default=7788)
    p_gui.add_argument("--open", action="store_true", help="Открыть в браузере вместо нативного окна")
    p_gui.add_argument("--browser", action="store_true", help="Открыть в системном браузере")
    p_gui.add_argument("--server-only", action="store_true", help="Запустить только HTTP-сервер без окна")
    p_gui.add_argument("--mock", help="Запустить с симуляцией платформы")
    p_gui.set_defaults(func=_cmd_gui)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if not raw_argv:
        raw_argv = ["gui"]
    elif not raw_argv[0].startswith("-") and (
        raw_argv[0].lower().endswith((".exe", ".msi")) or Path(raw_argv[0]).is_file()
    ):
        raw_argv = ["run", *raw_argv]

    parser = build_parser()
    args = parser.parse_args(raw_argv)
    return int(args.func(args))
