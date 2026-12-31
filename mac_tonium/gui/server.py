"""Zero-dependency localhost HTTP API & static asset server for MAC-TONIUM GUI."""

from __future__ import annotations

import gzip
import hashlib
import json
import mimetypes
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from .. import __app_name__, __version__
from ..community import export_mactonium_preset, get_community_recipes, import_mactonium_preset
from ..config import Config, get_paths, load_config, save_config
from ..cs2 import check_cs2_readiness, prepare_cs2_launch
from ..fortnite import check_fortnite_readiness, prepare_fortnite_launch
from ..diagnostics import analyze_log_text, build_diagnostic_report, format_report_markdown
from ..fps_boost import (
    compute_benchmark_summary,
    compute_vram_mb,
    get_performance_telemetry,
    get_system_sensors,
    run_performance_benchmark,
)
from ..game_doctor import apply_crash_autofix, diagnose_crash, fetch_game_metadata, inspect_game_executable
from ..gamedb import BUILTIN_FIXES, add_game, get_all_fixes, load_library, remove_game, search_fixes
from ..hardware import detect_system
from ..launcher import prepare_launch
from ..peripherals import build_sdl_controller_config, list_audio_devices
from ..prefixes import (
    clone_prefix,
    create_prefix,
    delete_prefix,
    list_prefix_snapshots,
    list_prefixes,
    optimize_prefix,
    prefix_size_mb,
    restore_prefix_snapshot,
    snapshot_prefix,
)
from ..runtimes import RUNTIME_MANIFEST, discover_runtimes
from ..saves import backup_saves, restore_saves
from ..scanners import import_discovered_games, scan_folder, scan_heroic_library, scan_steam_library
from ..setup_wizard import check_self_update, download_latest_release
from ..shaders import (
    clear_shader_cache,
    clear_stale_shader_caches,
    inspect_shader_breakdown,
    inspect_shader_caches,
    prewarm_shader_cache,
)
from ..tuning import list_tuning_presets
from ..wine_manager import LIBRARY_CATALOG, SILENT_WINETRICKS_PRESETS, run_wine_tool


STATIC_DIR = Path(__file__).resolve().parent / "static"


class MacToniumAPI:
    """Reusable request dispatcher for tests and HTTP server."""

    def __init__(self, mock: Optional[str] = None, base_dir: Optional[Path] = None) -> None:
        self.mock = mock
        self.base_dir = base_dir

    def _paths(self):
        return get_paths(self.base_dir)

    def handle_get(self, path: str, query: Dict[str, list[str]]) -> tuple[int, Any]:
        paths = self._paths()
        config = load_config(paths)
        mock = (query.get("mock") or [self.mock])[0]

        if path == "/api/status":
            profile = detect_system(mock=mock)
            runtimes = discover_runtimes(paths, config)
            return 200, {
                "app": __app_name__,
                "version": __version__,
                "profile": profile.to_dict(),
                "runtimes": [
                    r.to_dict() | {"manifest": RUNTIME_MANIFEST.get(r.id, {})}
                    for r in runtimes.values()
                ],
                "config": config.to_dict(),
                "paths": {k: str(v) for k, v in vars(paths).items()},
            }

        if path == "/api/games":
            return 200, {"games": [g.to_dict() for g in load_library(paths)]}

        if path == "/api/fixes":
            q = (query.get("q") or [""])[0]
            items = search_fixes(q) if q else BUILTIN_FIXES
            return 200, {"fixes": [f.to_dict() for f in items]}

        if path == "/api/prefixes":
            items = list_prefixes(paths)
            return 200, {
                "prefixes": [
                    p.to_dict() | {"size_mb": prefix_size_mb(p.name, paths)}
                    for p in items
                ]
            }

        if path == "/api/config":
            return 200, {"config": config.to_dict()}

        if path == "/api/presets":
            return 200, {"presets": [p.to_dict() for p in list_tuning_presets()]}

        if path == "/api/shaders":
            return 200, {"caches": [s.to_dict() for s in inspect_shader_caches(paths)]}

        if path == "/api/perf/metrics":
            profile = detect_system(mock=mock)
            return 200, {"telemetry": get_performance_telemetry(profile, paths)}

        if path == "/api/cs2/status":
            cs2_path = (query.get("path") or [None])[0]
            use_vulkan = (query.get("vulkan") or ["0"])[0] in ("1", "true", "yes")
            return 200, {"cs2": check_cs2_readiness(cs2_path=cs2_path, use_vulkan=use_vulkan, paths=paths, mock=mock)}

        if path == "/api/fortnite/status":
            fn_path = (query.get("path") or [None])[0]
            return 200, {"fortnite": check_fortnite_readiness(fortnite_path=fn_path, paths=paths, mock=mock)}

        if path == "/api/libraries":
            return 200, {
                "libraries": [
                    {"id": lib_id, **LIBRARY_CATALOG.get(lib_id, {"category": "Runtime", "note": ""})}
                    for lib_id in SILENT_WINETRICKS_PRESETS
                ]
            }

        if path == "/api/self-update/check":
            repo = (query.get("repo") or ["N1rt0nG1thub/MAC-TONIUM"])[0]
            return 200, {"update": check_self_update(repo=repo)}

        if path == "/api/sensors":
            profile = detect_system(mock=mock)
            return 200, {"sensors": get_system_sensors(profile)}

        if path == "/api/shaders/breakdown":
            return 200, {"breakdown": inspect_shader_breakdown(paths)}

        if path == "/api/audio/devices":
            return 200, {"devices": list_audio_devices()}

        if path == "/api/community/recipes":
            tag = (query.get("tag") or [""])[0]
            return 200, {"recipes": get_community_recipes(tag)}

        if path == "/api/prefixes/snapshots":
            name = (query.get("name") or [config.default_prefix])[0]
            return 200, {"snapshots": list_prefix_snapshots(name, paths)}

        if path == "/api/dashboard":
            profile = detect_system(mock=mock)
            runtimes = discover_runtimes(paths, config)
            prefixes = list_prefixes(paths)
            return 200, {
                "app": __app_name__,
                "version": __version__,
                "profile": profile.to_dict(),
                "runtimes": [
                    r.to_dict() | {"manifest": RUNTIME_MANIFEST.get(r.id, {})}
                    for r in runtimes.values()
                ],
                "config": config.to_dict(),
                "paths": {k: str(v) for k, v in vars(paths).items()},
                "games": [g.to_dict() for g in load_library(paths)],
                "fixes": [f.to_dict() for f in get_all_fixes(paths)],
                "prefixes": [
                    p.to_dict() | {"size_mb": prefix_size_mb(p.name, paths)}
                    for p in prefixes
                ],
                "presets": [p.to_dict() for p in list_tuning_presets()],
                "caches": [s.to_dict() for s in inspect_shader_caches(paths)],
                "telemetry": get_performance_telemetry(profile, paths),
            }

        return 404, {"error": f"Unknown endpoint: {path}"}

    def handle_post(self, path: str, payload: Dict[str, Any]) -> tuple[int, Any]:
        paths = self._paths()
        config = load_config(paths)
        mock = payload.get("mock") or self.mock

        if path == "/api/config":
            updated = Config.from_dict(config.to_dict() | payload)
            save_config(updated, paths)
            return 200, {"config": updated.to_dict()}

        if path == "/api/games":
            title = str(payload.get("title", "")).strip()
            exe_path = str(payload.get("exe_path", "")).strip()
            if not title or not exe_path:
                return 400, {"error": "title and exe_path are required"}
            entry = add_game(
                title=title,
                exe_path=exe_path,
                prefix=str(payload.get("prefix", config.default_prefix)),
                backend=str(payload.get("backend", "auto")),
                notes=str(payload.get("notes", "")),
                paths=paths,
            )
            return 201, {"game": entry.to_dict()}

        if path == "/api/prefixes":
            name = str(payload.get("name", "")).strip()
            if not name:
                return 400, {"error": "name is required"}
            info = create_prefix(
                name=name,
                win_version=str(payload.get("win_version", config.default_win_version)),
                backend=str(payload.get("backend", "auto")),
                retina_mode=bool(payload.get("retina_mode", False)),
                notes=str(payload.get("notes", "")),
                paths=paths,
            )
            return 201, {"prefix": info.to_dict()}

        if path == "/api/prefixes/clone":
            src = str(payload.get("source", "")).strip()
            dst = str(payload.get("target", "")).strip()
            if not src or not dst:
                return 400, {"error": "source and target are required"}
            info = clone_prefix(src, dst, paths=paths)
            return 201, {"prefix": info.to_dict()}

        if path == "/api/launch/plan":
            target = str(payload.get("target", "")).strip()
            if not target:
                return 400, {"error": "target is required"}
            profile = detect_system(mock=mock)
            plan = prepare_launch(
                target=target,
                prefix_name=payload.get("prefix") or None,
                backend=payload.get("backend") or None,
                paths=paths,
                config=config,
                profile=profile,
                preset=payload.get("preset") or None,
            )
            return 200, {"plan": plan.to_dict()}

        if path == "/api/analyze":
            log_text = str(payload.get("log_text", ""))
            issues = analyze_log_text(log_text)
            return 200, {"issues": [i.to_dict() for i in issues]}

        if path == "/api/scan":
            source = str(payload.get("source", "all"))
            folder = payload.get("path")
            found = []
            if source in ("all", "steam"):
                found.extend(scan_steam_library(Path(folder) if folder and source == "steam" else None))
            if source in ("all", "heroic"):
                found.extend(scan_heroic_library(Path(folder) if folder and source == "heroic" else None))
            if source == "folder" and folder:
                found.extend(scan_folder(folder))
            imported = (
                import_discovered_games(found, prefix=str(payload.get("prefix", config.default_prefix)), paths=paths)
                if payload.get("import")
                else []
            )
            return 200, {
                "discovered": [g.to_dict() for g in found],
                "imported": [g.to_dict() for g in imported],
            }

        if path == "/api/report":
            profile = detect_system(mock=mock)
            runtimes = discover_runtimes(paths, config)
            report = build_diagnostic_report(profile, runtimes, config)
            return 200, {"report": report, "markdown": format_report_markdown(report)}

        if path == "/api/perf/benchmark":
            return 200, {"benchmark": run_performance_benchmark(paths)}

        if path == "/api/self-update/download":
            repo = str(payload.get("repo") or "N1rt0nG1thub/MAC-TONIUM")
            dry_run = bool(payload.get("dry_run", False))
            return 200, {"update": download_latest_release(repo=repo, paths=paths, dry_run=dry_run)}

        if path == "/api/doctor/inspect":
            exe_path = str(payload.get("exe_path") or "").strip()
            if not exe_path:
                return 400, {"error": "exe_path is required"}
            inspect_res = inspect_game_executable(exe_path)
            meta_res = fetch_game_metadata(exe_path, online=bool(payload.get("online", False)))
            return 200, {"inspection": inspect_res, "metadata": meta_res}

        if path == "/api/doctor/crash":
            log_text = str(payload.get("log_text") or "")
            runtime_sec = float(payload.get("runtime_seconds") or 0.0)
            prefix_name = str(payload.get("prefix") or config.default_prefix)
            return 200, {"crash": diagnose_crash(log_text, runtime_sec, prefix_name)}

        if path == "/api/doctor/autofix":
            code = str(payload.get("code") or "").strip()
            prefix_name = str(payload.get("prefix") or config.default_prefix)
            dry_run = bool(payload.get("dry_run", False))
            return 200, {"autofix": apply_crash_autofix(code, prefix_name, paths=paths, dry_run=dry_run)}

        if path == "/api/perf/benchmark-summary":
            samples = payload.get("fps_samples") or []
            return 200, {"summary": compute_benchmark_summary(samples)}

        if path == "/api/prefixes/snapshot":
            name = str(payload.get("name") or config.default_prefix)
            label = str(payload.get("label") or "clean")
            return 201, {"snapshot": snapshot_prefix(name, label=label, paths=paths)}

        if path == "/api/prefixes/restore-snapshot":
            name = str(payload.get("name") or config.default_prefix)
            snap_id = str(payload.get("snapshot_id") or "").strip()
            if not snap_id:
                return 400, {"error": "snapshot_id is required"}
            return 200, {"restore": restore_prefix_snapshot(name, snap_id, paths=paths)}

        if path == "/api/shaders/clean-stale":
            days = int(payload.get("max_age_days") or 30)
            return 200, {"cleaned": clear_stale_shader_caches(max_age_days=days, paths=paths)}

        if path == "/api/wine/kill":
            prefix_name = str(payload.get("prefix") or config.default_prefix)
            dry_run = bool(payload.get("dry_run", False))
            return 200, {"killed": run_wine_tool("kill", prefix_name=prefix_name, paths=paths, config=config, dry_run=dry_run)}

        if path == "/api/community/export":
            return 200, {"content": export_mactonium_preset(payload)}

        if path == "/api/community/import":
            raw = str(payload.get("content") or "")
            return 200, {"preset": import_mactonium_preset(raw)}

        if path == "/api/cs2/prepare":
            return 200, prepare_cs2_launch(
                cs2_path=payload.get("path") or None,
                offline=bool(payload.get("offline", False)),
                mode=str(payload.get("mode", "steam")),
                use_vulkan=bool(payload.get("use_vulkan", False)),
                write_cfg=bool(payload.get("write_cfg", True)),
                install_deps=bool(payload.get("install_deps", False)),
                dry_run_deps=bool(payload.get("dry_run_deps", True)),
                paths=paths,
                mock=mock,
            )

        if path == "/api/fortnite/prepare":
            return 200, prepare_fortnite_launch(
                fortnite_path=payload.get("path") or None,
                dx11=bool(payload.get("dx11", False)),
                install_deps=bool(payload.get("install_deps", False)),
                dry_run_deps=bool(payload.get("dry_run_deps", True)),
                paths=paths,
                mock=mock,
            )

        if path == "/api/shaders/prewarm":
            game_id = payload.get("game_id") or None
            return 200, {"prewarm": prewarm_shader_cache(game_id=game_id, paths=paths)}

        if path == "/api/prefixes/optimize":
            name = str(payload.get("name", "")).strip() or config.default_prefix
            profile = detect_system(mock=mock)
            vram_mb = int(payload.get("vram_mb") or compute_vram_mb(profile))
            return 200, {"optimized": optimize_prefix(name=name, vram_mb=vram_mb, paths=paths)}

        if path == "/api/saves/backup":
            prefix_name = str(payload.get("prefix", "")).strip() or config.default_prefix
            out_dir = paths.data_dir / "backups"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"{prefix_name}-saves.tar.gz"
            return 200, {"backup": backup_saves(prefix_name, out_file, paths=paths)}

        if path == "/api/saves/restore":
            archive = str(payload.get("archive", "")).strip()
            prefix_name = str(payload.get("prefix", "")).strip() or config.default_prefix
            if not archive:
                return 400, {"error": "archive is required"}
            return 200, {"restore": restore_saves(archive, prefix_name, paths=paths)}

        return 404, {"error": f"Unknown endpoint: {path}"}

    def handle_delete(self, path: str) -> tuple[int, Any]:
        paths = self._paths()
        if path == "/api/shaders":
            return 200, {"removed": clear_shader_cache(paths=paths)}
        if path.startswith("/api/shaders/"):
            game_id = path.removeprefix("/api/shaders/")
            return 200, {"removed": clear_shader_cache(game_id=game_id, paths=paths)}
        if path.startswith("/api/games/"):
            game_id = path.removeprefix("/api/games/")
            if not remove_game(game_id, paths=paths):
                return 404, {"error": "Game not found"}
            return 200, {"deleted": game_id}

        if path.startswith("/api/prefixes/"):
            name = path.removeprefix("/api/prefixes/")
            if not delete_prefix(name, paths=paths):
                return 404, {"error": "Prefix not found"}
            return 200, {"deleted": name}

        return 404, {"error": f"Unknown endpoint: {path}"}


def _make_handler(api: MacToniumAPI):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def _accepts_gzip(self) -> bool:
            enc = self.headers.get("Accept-Encoding", "")
            return "gzip" in enc.lower()

        def _send_json(self, code: int, data: Any) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            use_gzip = len(raw) > 512 and self._accepts_gzip()
            body = gzip.compress(raw, compresslevel=5) if use_gzip else raw
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            if use_gzip:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                return {}

        def _serve_static(self, req_path: str) -> None:
            rel = "index.html" if req_path in ("", "/") else req_path.lstrip("/")
            if rel in ("favicon.ico", "favicon.png", "favicon.svg"):
                rel = "logo.png"
            target = (STATIC_DIR / rel).resolve()
            if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            if not target.exists() or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            ctype, _ = mimetypes.guess_type(str(target))
            if target.suffix == ".svg":
                ctype = "image/svg+xml"
            raw = target.read_bytes()
            etag = f'"{hashlib.sha1(raw).hexdigest()[:16]}"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.end_headers()
                return

            use_gzip = len(raw) > 512 and target.suffix in (".html", ".css", ".js", ".svg", ".json") and self._accepts_gzip()
            body = gzip.compress(raw, compresslevel=5) if use_gzip else raw
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "public, max-age=300")
            if use_gzip:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                try:
                    code, data = api.handle_get(parsed.path, parse_qs(parsed.query))
                except (ValueError, FileNotFoundError, FileExistsError) as exc:
                    code, data = 400, {"error": str(exc)}
                self._send_json(code, data)
                return
            self._serve_static(parsed.path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if not parsed.path.startswith("/api/"):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            try:
                code, data = api.handle_post(parsed.path, self._read_json_body())
            except (ValueError, FileNotFoundError, FileExistsError) as exc:
                code, data = 400, {"error": str(exc)}
            self._send_json(code, data)

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if not parsed.path.startswith("/api/"):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            try:
                code, data = api.handle_delete(parsed.path)
            except (ValueError, FileNotFoundError) as exc:
                code, data = 400, {"error": str(exc)}
            self._send_json(code, data)

    return Handler


def create_server(
    host: str = "127.0.0.1",
    port: int = 7788,
    mock: Optional[str] = None,
    base_dir: Optional[Path] = None,
) -> ThreadingHTTPServer:
    api = MacToniumAPI(mock=mock, base_dir=base_dir)
    return ThreadingHTTPServer((host, port), _make_handler(api))


def serve_gui(
    host: str = "127.0.0.1",
    port: int = 7788,
    open_browser: bool = False,
    native: bool = True,
    server_only: bool = False,
    mock: Optional[str] = None,
) -> int:
    import threading
    from .native_app import launch_native_window

    server = create_server(host=host, port=port, mock=mock)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}"
    print(f"=== {__app_name__} v{__version__} ===")
    print(f"URL: {url}")

    if server_only:
        print("Режим сервера (без окна). Нажмите Ctrl+C для остановки.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nОстановка сервера MAC-TONIUM...")
        finally:
            server.server_close()
        return 0

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        backend = launch_native_window(
            url,
            title=f"{__app_name__} v{__version__}",
            force_browser=open_browser or not native,
        )
        print(f"Окно запущено ({backend}).")
        if backend in ("macos-wkwebview", "pywebview"):
            # Blocking native window closed by user -> clean shutdown
            server.shutdown()
            return 0
        # Non-blocking browser/chromium-app: wait for Ctrl+C
        thread.join()
    except KeyboardInterrupt:
        print("\nОстановка MAC-TONIUM...")
    finally:
        server.shutdown()
        server.server_close()
    return 0
