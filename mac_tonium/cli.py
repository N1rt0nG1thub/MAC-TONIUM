"""Command-line interface for MAC-TONIUM."""

from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
import zipfile
import sys
from pathlib import Path
from typing import List, Optional

from . import __app_name__, __description__, __version__
from .bundler import create_game_app_bundle, create_launcher_app_bundle
from .config import Config, VALID_BACKENDS, VALID_WIN_VERSIONS, get_paths, load_config, save_config
from .diagnostics import analyze_log_file, export_diagnostic_report
from .gamedb import add_game, load_library, remove_game, search_fixes
from .hardware import detect_system
from .graphics import native_files, restore_graphics
from .launcher import execute_launch, prepare_launch, setup_game
from .prefixes import (
    clone_prefix,
    compat_data_path,
    plan_prefix,
    create_prefix,
    delete_prefix,
    get_prefix,
    list_prefixes,
    prefix_size_mb,
    unix_to_win_path,
    win_to_unix_path,
)
from .runtimes import RUNTIME_MANIFEST, discover_runtimes, install_runtime_archive
from .scanners import (
    import_discovered_games,
    scan_folder,
    scan_heroic_library,
    scan_steam_library,
)
from .shaders import clear_shader_cache, inspect_shader_caches
from .steam_compat import export_steam_compat_tool
from .tuning import VALID_PRESETS, list_tuning_presets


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
    plan = prepare_launch(
        args.target, prefix_name=args.prefix, backend=args.backend,
        profile=detect_system(mock=args.mock), extra_args=args.game_args, wine_path=args.wine,
    )
    ac = plan.anticheat or {}
    if args.json:
        _print_json({
            "target": args.target,
            "matched_fix": plan.matched_fix,
            "rating": plan.rating,
            "recommended_backend": plan.recommended_backend,
            "selected_backend": plan.backend,
            "alternatives": plan.alternatives,
            "graphics_api": plan.graphics_api,
            "executable": plan.to_dict()["executable"],
            "prefix": plan.prefix.path,
            "wine_binary": plan.wine_binary,
            "winetricks": plan.winetricks_hints,
            "winetricks_command": plan.winetricks_command,
            "launch_args": plan.game_args,
            "launch_command": plan.launcher_command,
            "anticheat": ac,
            "notes": plan.notes,
            "warnings": plan.warnings,
            "errors": plan.errors,
        })
        return 0

    print(f"=== Проверка совместимости: {plan.title} ===")
    print(f"Профиль:       {plan.matched_fix or 'автоматический'} (рейтинг: {plan.rating})")
    print(f"Файл:          {plan.executable.format} · {plan.executable.architecture}")
    print(f"API:           {', '.join(plan.executable.graphics_apis) or 'нет явного импорта'}")
    print(f"Рекомендация:  {plan.recommended_backend.upper()}")
    print(f"Выбран:        {plan.backend.upper()} · префикс {plan.prefix.name}")
    print(f"Wine:          {plan.wine_binary}")
    if plan.alternatives:
        print(f"Другие варианты: {', '.join(plan.alternatives)}")
    if plan.winetricks_command:
        print(f"Возможные зависимости (при необходимости):\n  {plan.winetricks_command}")
    if plan.game_args:
        print(f"Аргументы:     {' '.join(plan.game_args)}")
    print(f"Античит:       {ac.get('anti_cheat') or 'не обнаружен'} [{ac.get('status')}]")
    for note in plan.notes + list(ac.get("recommendations", [])):
        print(f"  • {note}")
    for warn in plan.warnings + plan.errors:
        print(f"  ! {warn}")
    if not plan.errors:
        print(f"Запуск: {plan.launcher_command}")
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
    plan = prepare_launch(
        target=args.target, prefix_name=args.prefix, backend=args.backend, extra_args=args.game_args,
        profile=detect_system(mock=args.mock), preset=args.preset, wine_path=args.wine,
    )
    if args.json:
        _print_json(plan.to_dict())
    else:
        print(f"=== {__app_name__}: {plan.title} ===")
        print(f"Бэкенд:     {plan.backend.upper()} (запрошен: {plan.requested_backend})")
        print(f"Файл:       {plan.target} · {plan.executable.architecture} · {plan.graphics_api or 'API неизвестен'}")
        print(f"Префикс:    {plan.prefix.name} ({plan.prefix.path})")
        print(f"Wine:       {plan.wine_binary}")
        print(f"Hackintosh: {'safe mode' if plan.hackintosh_safe else 'off'}")
        if plan.matched_fix:
            print(f"Фикс БД:    {plan.matched_fix}")
        if plan.winetricks_hints:
            print(f"Winetricks: {' '.join(plan.winetricks_hints)}")
        if plan.log_file:
            print(f"Лог:        {plan.log_file}")
        print(f"Команда:    {plan.launcher_command}")
        for note in plan.notes:
            print(f"  • {note}")
        for warn in plan.warnings + plan.errors:
            print(f"  ! {warn}")

    if args.dry_run or plan.mock:
        if not args.json:
            print("\n[dry-run] Запуск не выполнялся.")
        return 0
    if plan.errors:
        return 1
    code = execute_launch(plan, wait=not args.detach)
    if code and not args.json and plan.log_file:
        print(f"Wine завершился с кодом {code}. Лог: {plan.log_file}", file=sys.stderr)
        for issue in analyze_log_file(plan.log_file):
            print(f"  ! {issue.title}. {issue.fix}", file=sys.stderr)
    return code


def _cmd_setup(args: argparse.Namespace) -> int:
    plan = prepare_launch(
        args.target, prefix_name=args.prefix, backend=args.backend, profile=detect_system(mock=args.mock),
        setup_graphics=args.graphics, wine_path=args.wine,
    )
    component = plan.graphics_package
    print(f"Префикс: {plan.prefix.path}")
    if args.graphics:
        print(f"Графика: {plan.backend.upper()}")
        if component and component.native_dirs:
            for name in native_files(component, plan.prefix):
                print(f"  • drive_c/windows/{name}")
        elif component and component.installed:
            print("Встроенный пакет подключается при запуске без копирования DLL.")
    if args.winetricks:
        print(plan.winetricks_command or "Дополнительных библиотек не предложено.")
    for message in plan.warnings + plan.errors:
        print(f"  ! {message}")
    if args.dry_run or plan.mock:
        print("[dry-run] Префикс не изменён.")
        return 0
    if plan.errors:
        return 1
    setup_game(plan, graphics=args.graphics, winetricks=args.winetricks)
    print("Подготовка префикса завершена.")
    return 0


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

    if args.prefix_cmd == "delete":
        ok = delete_prefix(args.name, paths=paths)
        if not ok:
            print(f"Префикс '{args.name}' не найден.", file=sys.stderr)
            return 1
        print(f"Удалён префикс '{args.name}'.")
        return 0

    if args.prefix_cmd == "restore-graphics":
        prefix = plan_prefix(args.name, paths, load_config(paths), compat_data_path() if args.compat else None)
        restore_graphics(prefix)
        print(f"Восстановлены исходные DLL в {prefix.path}.")
        return 0

    if args.prefix_cmd == "path":
        if args.compat and compat_data_path():
            info = plan_prefix(args.name, paths, load_config(paths), compat_data_path())
        else:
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
            wine_path=args.wine,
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
        elif isinstance(current, int):
            data[key] = int(value)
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


def _cmd_presets(args: argparse.Namespace) -> int:
    presets = list_tuning_presets()
    if args.json:
        _print_json([p.to_dict() for p in presets])
        return 0
    for p in presets:
        print(f"  {p.id:<20} {p.title:<28} {p.description}")
    return 0


def _cmd_gui(args: argparse.Namespace) -> int:
    from .gui.server import serve_gui

    return serve_gui(host=args.host, port=args.port, open_browser=args.open, mock=args.mock)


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
    p_run = sub.add_parser("run", help="Запустить Windows .exe, .msi, папку или игру из библиотеки")
    p_run.add_argument("target", help="Путь к файлу, папке или ID/название игры")
    p_run.add_argument("-p", "--prefix", help="Имя префикса (bottle)")
    p_run.add_argument("-b", "--backend", choices=VALID_BACKENDS, help="Графический бэкенд")
    p_run.add_argument("--preset", choices=VALID_PRESETS, help="Пресет производительности")
    p_run.add_argument("--dry-run", action="store_true", help="Показать план запуска без выполнения")
    p_run.add_argument("--detach", action="store_true", help="Запустить в фоне")
    p_run.add_argument("--json", action="store_true", help="Вывести план запуска в JSON")
    p_run.add_argument("--mock", help="Симулировать платформу при планировании")
    p_run.add_argument("game_args", nargs="*", help="Аргументы игры после --")
    p_run.set_defaults(func=_cmd_run)

    p_setup = sub.add_parser("setup", help="Подготовить префикс, не запуская игру")
    p_setup.add_argument("target", help="Путь к игре или название в библиотеке")
    p_setup.add_argument("-p", "--prefix")
    p_setup.add_argument("-b", "--backend", choices=VALID_BACKENDS)
    p_setup.add_argument("--graphics", action="store_true", help="Установить нативные DLL с резервной копией")
    p_setup.add_argument("--winetricks", action="store_true", help="Установить предложенные библиотеки через Winetricks")
    p_setup.add_argument("--dry-run", action="store_true", help="Показать изменения без установки")
    p_setup.add_argument("--mock", help="Симуляция системы без установки")
    p_setup.set_defaults(func=_cmd_setup)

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

    p_pcl = sp_pfx.add_parser("clone", help="Клонировать префикс")
    p_pcl.add_argument("source")
    p_pcl.add_argument("target")

    p_pd = sp_pfx.add_parser("delete", help="Удалить префикс")
    p_pd.add_argument("name")

    p_restore = sp_pfx.add_parser("restore-graphics", help="Восстановить файлы до установки графических DLL")
    p_restore.add_argument("name")
    p_restore.add_argument("--compat", action="store_true")

    p_pp = sp_pfx.add_parser("path", help="Получить путь префикса или конвертировать Win/Unix путь")
    p_pp.add_argument("name")
    p_pp.add_argument("--compat", action="store_true", help="Использовать каталог compatdata/pfx")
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
    p_sc = sub.add_parser("scan", help="Автопоиск игр в Steam, Heroic или локальной папке")
    p_sc.add_argument("--source", choices=("all", "steam", "heroic", "folder"), default="all")
    p_sc.add_argument("--path", help="Путь для сканирования")
    p_sc.add_argument("-p", "--prefix", help="Переопределить префикс при импорте")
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

    # check-game
    p_cg = sub.add_parser("check-game", help="Проверить игру на античит, бэкенд и зависимости")
    p_cg.add_argument("target", help="ID игры, название или путь к .exe / папке")
    p_cg.add_argument("-p", "--prefix", help="Имя префикса")
    p_cg.add_argument("-b", "--backend", choices=VALID_BACKENDS)
    p_cg.add_argument("game_args", nargs="*", help="Аргументы игры после --")
    p_cg.add_argument("--mock", help="Симуляция платформы")
    p_cg.add_argument("--json", action="store_true")
    p_cg.set_defaults(func=_cmd_check_game)

    for cmd in (p_run, p_cg, p_setup, p_ga):
        cmd.add_argument("--wine", help="Путь к wine, wine64 или приложению Wine .app")

    # presets
    p_pr = sub.add_parser("presets", help="Показать пресеты производительности")
    p_pr.add_argument("--json", action="store_true")
    p_pr.set_defaults(func=_cmd_presets)

    # gui
    p_gui = sub.add_parser("gui", help="Запустить графический лаунчер MAC-TONIUM (localhost)")
    p_gui.add_argument("--host", default="127.0.0.1")
    p_gui.add_argument("--port", type=int, default=7788)
    p_gui.add_argument("--open", action="store_true", help="Открыть браузер автоматически")
    p_gui.add_argument("--mock", help="Запустить с симуляцией платформы")
    p_gui.set_defaults(func=_cmd_gui)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    tokens = list(sys.argv[1:] if argv is None else argv)
    # argparse.REMAINDER swallowed --dry-run, --prefix etc. after the target.
    # Split exactly once; game flags after -- are never parsed by the launcher.
    extra = []
    if tokens[:1] in (["run"], ["check-game"]) and "--" in tokens:
        separator = tokens.index("--")
        tokens, extra = tokens[:separator], tokens[separator + 1:]
    args = parser.parse_args(tokens)
    if extra:
        args.game_args.extend(extra)
    try:
        return int(args.func(args))
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError, zipfile.BadZipFile) as exc:
        print(f"MAC-TONIUM: {exc}", file=sys.stderr)
        return 1
