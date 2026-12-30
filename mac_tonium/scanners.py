"""Auto-scanner for installed Steam, Heroic, and local Windows games."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

from .config import Paths, get_paths
from .engine_detect import detect_game_engine
from .gamedb import LibraryGame, add_game, load_library, match_game_fix


DEFAULT_STEAM_ROOTS = (
    Path.home() / "Library" / "Application Support" / "Steam",
    Path.home() / ".local" / "share" / "Steam",
    Path.home() / ".steam" / "steam",
)

DEFAULT_HEROIC_CONFIGS = (
    Path.home() / ".config" / "heroic" / "installed.json",
    Path.home() / "Library" / "Application Support" / "heroic" / "installed.json",
)

DEFAULT_EPIC_MANIFEST_DIRS = (
    Path.home() / "Library" / "Application Support" / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests",
)


@dataclass
class DiscoveredGame:
    """A game detected from Steam, Heroic, Epic, Rockstar, or a local directory scan."""

    source: str  # "steam" | "heroic" | "epic" | "rockstar" | "folder"
    title: str
    install_dir: str
    exe_path: Optional[str] = None
    app_id: Optional[str] = None
    matched_fix_id: Optional[str] = None
    rating: str = "unknown"
    recommended_backend: str = "auto"
    engine: Optional[str] = None

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def parse_vdf_key_values(text: str) -> Dict[str, str]:
    """Extract flat \"key\" \"value\" string pairs from Valve VDF/ACF files."""
    result: Dict[str, str] = {}
    for match in re.finditer(r'"([^"]+)"\s+"([^"]*)"', text):
        result[match.group(1)] = match.group(2).replace("\\\\", "\\")
    return result


def parse_steam_library_folders(vdf_path: Path) -> List[Path]:
    """Parse Steam libraryfolders.vdf to list all library roots."""
    if not vdf_path.exists():
        return []
    text = vdf_path.read_text(encoding="utf-8", errors="ignore")
    folders: List[Path] = []
    for match in re.finditer(r'"path"\s+"([^"]+)"', text):
        raw = match.group(1).replace("\\\\", "\\")
        p = Path(raw)
        if p not in folders:
            folders.append(p)
    return folders


def _find_best_exe(install_dir: Path) -> Optional[Path]:
    """Pick the most likely main game executable inside a directory."""
    if not install_dir.exists() or not install_dir.is_dir():
        return None
    skip_words = ("unins", "crash", "redist", "vc_redist", "dxsetup", "setup", "updater", "helper")
    candidates: List[Path] = []
    try:
        for f in install_dir.rglob("*.exe"):
            low = f.name.lower()
            if any(w in low for w in skip_words):
                continue
            candidates.append(f)
    except OSError:
        return None
    if not candidates:
        return None
    # Prefer exe matching a known DB fix, otherwise largest non-helper executable
    for exe in candidates:
        if match_game_fix(exe.name):
            return exe
    return max(
        candidates,
        key=lambda p: (
            -len(p.relative_to(install_dir).parts),
            p.stat().st_size if p.exists() else 0,
        ),
    )


def scan_steam_library(steam_root: Optional[Path] = None) -> List[DiscoveredGame]:
    """Scan Steam libraryfolders.vdf and appmanifest_*.acf files."""
    roots = [steam_root] if steam_root else list(DEFAULT_STEAM_ROOTS)
    discovered: List[DiscoveredGame] = []
    seen_ids: set[str] = set()

    for root in roots:
        if not root or not root.exists():
            continue
        lib_vdf = root / "steamapps" / "libraryfolders.vdf"
        lib_roots = [root] + parse_steam_library_folders(lib_vdf)
        for lib in lib_roots:
            steamapps = lib / "steamapps"
            if not steamapps.exists():
                continue
            for manifest in sorted(steamapps.glob("appmanifest_*.acf")):
                kv = parse_vdf_key_values(manifest.read_text(encoding="utf-8", errors="ignore"))
                app_id = kv.get("appid")
                title = kv.get("name")
                install_name = kv.get("installdir")
                if not app_id or not title or not install_name or app_id in seen_ids:
                    continue
                if any(k in title.lower() for k in ("proton", "steamworks", "steam linux runtime")):
                    continue
                seen_ids.add(app_id)
                install_path = steamapps / "common" / install_name
                exe = _find_best_exe(install_path)
                fix = match_game_fix(exe.name if exe else title, title=title)
                eng = detect_game_engine(exe if exe else install_path)
                discovered.append(
                    DiscoveredGame(
                        source="steam",
                        title=title,
                        install_dir=str(install_path),
                        exe_path=str(exe) if exe else None,
                        app_id=app_id,
                        matched_fix_id=fix.id if fix else None,
                        rating=fix.rating if fix else "unknown",
                        recommended_backend=fix.recommended_backend if fix else eng.recommended_backend,
                        engine=eng.engine,
                    )
                )
    return discovered


def scan_heroic_library(installed_json: Optional[Path] = None) -> List[DiscoveredGame]:
    """Scan Heroic Games Launcher installed.json (Epic/GOG)."""
    candidates = [installed_json] if installed_json else list(DEFAULT_HEROIC_CONFIGS)
    results: List[DiscoveredGame] = []
    for cfg in candidates:
        if not cfg or not cfg.exists():
            continue
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items = data.get("installed", data) if isinstance(data, dict) else data
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or item.get("app_name") or "").strip()
            install_path_str = str(item.get("install_path") or "").strip()
            if not title or not install_path_str:
                continue
            install_path = Path(install_path_str)
            exe = _find_best_exe(install_path)
            fix = match_game_fix(exe.name if exe else title, title=title)
            eng = detect_game_engine(exe if exe else install_path)
            results.append(
                DiscoveredGame(
                    source="heroic",
                    title=title,
                    install_dir=install_path_str,
                    exe_path=str(exe) if exe else None,
                    app_id=str(item.get("app_name") or ""),
                    matched_fix_id=fix.id if fix else None,
                    rating=fix.rating if fix else "unknown",
                    recommended_backend=fix.recommended_backend if fix else eng.recommended_backend,
                    engine=eng.engine,
                )
            )
    return results


def _collect_prefix_subdirs(paths: Optional[Paths], rel_parts: tuple[str, ...]) -> List[Path]:
    p = paths or get_paths()
    dirs: List[Path] = []
    if p.prefixes_dir.exists():
        for pfx in sorted(p.prefixes_dir.iterdir()):
            if pfx.is_dir():
                cand = pfx.joinpath(*rel_parts)
                if cand.exists():
                    dirs.append(cand)
    return dirs


def scan_epic_library(
    manifests_dir: Optional[Path] = None,
    paths: Optional[Paths] = None,
) -> List[DiscoveredGame]:
    """Scan Epic Games Launcher `*.item` JSON manifests (native and Wine prefixes)."""
    if manifests_dir is not None:
        dirs = [manifests_dir]
    else:
        dirs = list(DEFAULT_EPIC_MANIFEST_DIRS)
        dirs.extend(
            _collect_prefix_subdirs(
                paths,
                ("drive_c", "ProgramData", "Epic", "EpicGamesLauncher", "Data", "Manifests"),
            )
        )

    results: List[DiscoveredGame] = []
    seen: set[str] = set()
    for d in dirs:
        if not d or not d.exists():
            continue
        for item_file in sorted(d.glob("*.item")):
            try:
                data = json.loads(item_file.read_text(encoding="utf-8", errors="ignore"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            title = str(data.get("DisplayName") or data.get("AppName") or "").strip()
            install_loc = str(data.get("InstallLocation") or "").strip()
            app_name = str(data.get("AppName") or "").strip()
            launch_exe = str(data.get("LaunchExecutable") or "").strip()
            if not title or not install_loc or (app_name and app_name in seen):
                continue
            if app_name:
                seen.add(app_name)
            install_path = Path(install_loc)
            exe = (install_path / launch_exe) if launch_exe and (install_path / launch_exe).exists() else _find_best_exe(install_path)
            fix = match_game_fix(exe.name if exe else title, title=title)
            eng = detect_game_engine(exe if exe else install_path)
            results.append(
                DiscoveredGame(
                    source="epic",
                    title=title,
                    install_dir=install_loc,
                    exe_path=str(exe) if exe else None,
                    app_id=app_name or None,
                    matched_fix_id=fix.id if fix else None,
                    rating=fix.rating if fix else "unknown",
                    recommended_backend=fix.recommended_backend if fix else eng.recommended_backend,
                    engine=eng.engine,
                )
            )
    return results


def scan_rockstar_library(
    rockstar_dir: Optional[Path] = None,
    paths: Optional[Paths] = None,
) -> List[DiscoveredGame]:
    """Scan Rockstar Games Launcher (GTA Launcher) game directories."""
    if rockstar_dir is not None:
        roots = [rockstar_dir]
    else:
        roots = []
        roots.extend(_collect_prefix_subdirs(paths, ("drive_c", "Program Files", "Rockstar Games")))
        roots.extend(_collect_prefix_subdirs(paths, ("drive_c", "Program Files (x86)", "Rockstar Games")))

    skip_dirs = {"launcher", "social club", "redistributables", "crashpad"}
    results: List[DiscoveredGame] = []
    seen: set[str] = set()
    for root in roots:
        if not root or not root.exists() or not root.is_dir():
            continue
        for game_dir in sorted(root.iterdir()):
            if not game_dir.is_dir() or game_dir.name.lower() in skip_dirs:
                continue
            exe = _find_best_exe(game_dir)
            if not exe:
                continue
            key = str(exe).lower()
            if key in seen:
                continue
            seen.add(key)
            fix = match_game_fix(exe.name, title=game_dir.name)
            eng = detect_game_engine(exe)
            results.append(
                DiscoveredGame(
                    source="rockstar",
                    title=fix.title if fix else game_dir.name,
                    install_dir=str(game_dir),
                    exe_path=str(exe),
                    matched_fix_id=fix.id if fix else None,
                    rating=fix.rating if fix else "unknown",
                    recommended_backend=fix.recommended_backend if fix else eng.recommended_backend,
                    engine=eng.engine,
                )
            )
    return results


def scan_folder(folder: Path | str, max_depth: int = 3) -> List[DiscoveredGame]:
    """Scan a user directory for Windows game executables."""
    root = Path(folder).expanduser()
    if not root.exists() or not root.is_dir():
        return []
    found: List[DiscoveredGame] = []
    skip_words = ("unins", "crash", "redist", "setup", "updater", "dxsetup")
    for exe in sorted(root.rglob("*.exe")):
        try:
            depth = len(exe.relative_to(root).parts)
        except ValueError:
            continue
        if depth > max_depth or any(w in exe.name.lower() for w in skip_words):
            continue
        title = exe.parent.name if exe.parent != root else exe.stem
        fix = match_game_fix(exe.name, title=title)
        found.append(
            DiscoveredGame(
                source="folder",
                title=fix.title if fix else title,
                install_dir=str(exe.parent),
                exe_path=str(exe),
                matched_fix_id=fix.id if fix else None,
                rating=fix.rating if fix else "unknown",
                recommended_backend=fix.recommended_backend if fix else "auto",
            )
        )
    return found


def import_discovered_games(
    games: List[DiscoveredGame],
    prefix: str = "default",
    paths: Optional[Paths] = None,
) -> List[LibraryGame]:
    """Import discovered games that aren't already present in the MAC-TONIUM library."""
    paths = paths or get_paths()
    existing_paths = {g.exe_path.lower() for g in load_library(paths)}
    imported: List[LibraryGame] = []
    for item in games:
        if not item.exe_path or item.exe_path.lower() in existing_paths:
            continue
        entry = add_game(
            title=item.title,
            exe_path=item.exe_path,
            prefix=prefix,
            backend=item.recommended_backend,
            notes=f"Импортировано из {item.source}"
            + (f" (app_id: {item.app_id})" if item.app_id else ""),
            paths=paths,
        )
        imported.append(entry)
        existing_paths.add(item.exe_path.lower())
    return imported
