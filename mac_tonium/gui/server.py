"""Zero-dependency localhost HTTP API & static asset server for MAC-TONIUM GUI."""

from __future__ import annotations

import json
import mimetypes
import secrets
import shlex
import subprocess
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from .. import __app_name__, __version__
from ..config import Config, get_paths, load_config, save_config
from ..diagnostics import analyze_log_text, build_diagnostic_report, format_report_markdown
from ..gamedb import BUILTIN_FIXES, add_game, load_library, remove_game, search_fixes
from ..hardware import detect_system
from ..launcher import LaunchPlan, execute_launch, prepare_launch
from ..prefixes import clone_prefix, create_prefix, delete_prefix, list_prefixes, prefix_size_mb
from ..runtimes import RUNTIME_MANIFEST, discover_runtimes
from ..scanners import import_discovered_games, scan_folder, scan_heroic_library, scan_steam_library
from ..shaders import clear_shader_cache, inspect_shader_caches
from ..tuning import list_tuning_presets


STATIC_DIR = Path(__file__).resolve().parent / "static"


class MacToniumAPI:
    """Reusable request dispatcher for tests and HTTP server."""

    def __init__(self, mock: Optional[str] = None, base_dir: Optional[Path] = None,
                 allow_launch: bool = False) -> None:
        self.mock = mock
        self.base_dir = base_dir
        self.allow_launch = allow_launch and not mock
        self._plans: Dict[str, tuple[float, LaunchPlan]] = {}
        self._plan_lock = threading.Lock()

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
                extra_args=shlex.split(str(payload.get("args") or "")),
                paths=paths,
                config=config,
                profile=profile,
                preset=payload.get("preset") or None,
            )
            # Only a local, live UI can start a previously displayed plan. The
            # execute endpoint never accepts a client-provided command or env.
            plan_id = None
            if self.allow_launch and profile.is_macos and not plan.mock and not plan.errors:
                plan_id = secrets.token_urlsafe(24)
                with self._plan_lock:
                    if len(self._plans) >= 32:
                        self._plans.pop(next(iter(self._plans)))
                    self._plans[plan_id] = (time.monotonic() + 300, plan)
            return 200, {"plan": plan.to_dict(), "plan_id": plan_id}

        if path == "/api/launch/run":
            if not self.allow_launch:
                return 403, {"error": "Для запуска нужен локальный сервер macOS без --mock."}
            with self._plan_lock:
                saved = self._plans.pop(str(payload.get("plan_id", "")), None)
            if not saved or saved[0] < time.monotonic():
                return 409, {"error": "Обновите план запуска."}
            plan = saved[1]
            execute_launch(plan, wait=False)
            return 202, {"title": plan.title, "log_file": plan.log_file}

        if path == "/api/analyze":
            log_text = str(payload.get("log_text", ""))
            issues = analyze_log_text(log_text)
            return 200, {"issues": [i.to_dict() for i in issues]}

        if path == "/api/scan":
            source = str(payload.get("source", "all"))
            folder = payload.get("path")
            found = []
            if source in ("all", "steam"):
                found.extend(scan_steam_library(Path(folder) if folder and source == "steam" else None, paths))
            if source in ("all", "heroic"):
                found.extend(scan_heroic_library(Path(folder) if folder and source == "heroic" else None))
            if source == "folder" and folder:
                found.extend(scan_folder(folder))
            imported = (
                import_discovered_games(found, prefix=payload.get("prefix") or None, paths=paths)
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
        def _local_request(self, require_origin: bool = False) -> bool:
            host = self.headers.get("Host")
            port = self.server.server_port
            origin = self.headers.get("Origin")
            if api.allow_launch and host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return False
            if require_origin or origin:
                return origin == f"http://{host}"
            return True

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, data: Any) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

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
            self.send_response(200)
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if not self._local_request():
                self.send_error(HTTPStatus.FORBIDDEN)
                return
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
            if (not self._local_request(require_origin=parsed.path == "/api/launch/run")
                    or self.headers.get_content_type() != "application/json"):
                self._send_json(403, {"error": "Expected a same-origin JSON request."})
                return
            if not parsed.path.startswith("/api/"):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            try:
                code, data = api.handle_post(parsed.path, self._read_json_body())
            except (ValueError, OSError, subprocess.CalledProcessError) as exc:
                code, data = 400, {"error": str(exc)}
            self._send_json(code, data)

        def do_DELETE(self) -> None:  # noqa: N802
            if not self._local_request():
                self.send_error(HTTPStatus.FORBIDDEN)
                return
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
    api = MacToniumAPI(mock=mock, base_dir=base_dir, allow_launch=host in ("127.0.0.1", "localhost"))
    return ThreadingHTTPServer((host, port), _make_handler(api))


def serve_gui(
    host: str = "127.0.0.1",
    port: int = 7788,
    open_browser: bool = False,
    mock: Optional[str] = None,
) -> int:
    server = create_server(host=host, port=port, mock=mock)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}"
    print(f"=== {__app_name__} v{__version__} GUI ===")
    print(f"Откройте в браузере: {url}")
    print("Нажмите Ctrl+C для остановки.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановка сервера MAC-TONIUM...")
    finally:
        server.server_close()
    return 0
