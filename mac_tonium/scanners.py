"""Auto-scanner for installed Steam, Heroic, and local Windows games."""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

from .config import Paths, get_paths
from .gamedb import LibraryGame, add_game, load_library, match_game_fix, normalize_target
from .prefixes import list_prefixes, win_to_unix_path


DEFAULT_STEAM_ROOTS = (
    Path.home() / "Library" / "Application Support" / "Steam",
    Path.home() / ".local" / "share" / "Steam",
    Path.home() / ".steam" / "steam",
)

DEFAULT_HEROIC_CONFIGS = (
    Path.home() / ".config" / "heroic" / "installed.json",
    Path.home() / ".config" / "legendary" / "installed.json",
    Path.home() / "Library" / "Application Support" / "heroic" / "legendaryConfig" / "legendary" / "installed.json",
    Path.home() / "Library" / "Application Support" / "heroic" / "installed.json",
)


@dataclass
class DiscoveredGame:
    """A game detected from Steam, Heroic, or a local directory scan."""

    source: str  # "steam" | "heroic" | "folder"
    title: str
    install_dir: str
    exe_path: Optional[str] = None
    app_id: Optional[str] = None
    matched_fix_id: Optional[str] = None
    rating: str = "unknown"
    recommended_backend: str = "auto"
    prefix: Optional[str] = None
    steam_exe: Optional[str] = None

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


def _executables(folder: Path, depth: int = 6):
    """Prune utility folders before descending, including on case-sensitive volumes."""
    ignore_dirs = {"_commonredist", "redist", "directx", "dotnet", "support", "prereq",
                   "easyanticheat", "battleye", "__installer", "vcredist", "engine"}
    ignore_prefixes = ("unins", "crashreport", "unitycrashhandler", "vc_redist", "vcredist",
                       "dxsetup", "setup", "updater", "ue4prereq", "ueprereq", "easyanticheat",
                       "dotnetfx", "installscript", "dxwebsetup", "steamwebhelper")
    for current, dirs, files in os.walk(folder):
        directory = Path(current)
        level = len(directory.relative_to(folder).parts) + 1
        dirs[:] = [] if level >= depth else sorted(
            d for d in dirs if not d.startswith(".") and d.casefold() not in ignore_dirs
        )
        for name in sorted(files):
            low = name.casefold()
            if (not low.endswith(".exe") or low.startswith(ignore_prefixes)
                    or low.endswith(("helper.exe", "crashhandler.exe", "uninstall.exe"))):
                continue
            candidate = directory / name
            if candidate.is_file() and not candidate.is_symlink():
                yield candidate


def find_game_executable(install_dir: Path, title: Optional[str] = None) -> Optional[Path]:
    """Select a likely main binary; prefer a recognised game or engine over a helper."""
    def rank(path: Path):
        stem = path.stem.casefold()
        compact = re.sub(r"\W+", "", stem)
        try:
            size = path.stat().st_size
        except OSError:
            size = -1
        return (
            bool(match_game_fix(path.name)), stem.endswith(("-win64-shipping", "-win32-shipping")),
            (path.parent / (path.stem + "_Data")).is_dir(),
            compact in {re.sub(r"\W+", "", n.casefold()) for n in (title or "", install_dir.name)},
            "launcher" not in stem, size, -len(path.parts),
        )

    return max(_executables(install_dir), key=rank, default=None)


def _steam_roots(paths: Paths, steam_root: Optional[Path]):
    for prefix in list_prefixes(paths):
        base = Path(prefix.path)
        for program_files in ("Program Files (x86)", "Program Files"):
            root = base / "drive_c" / program_files / "Steam"
            if steam_root is None or root.absolute() == steam_root.absolute():
                if (root / "steam.exe").is_file():
                    yield root, prefix.name, base
    for root in ([steam_root] if steam_root else DEFAULT_STEAM_ROOTS):
        yield root, None, None


def scan_steam_library(steam_root: Optional[Path] = None, paths: Optional[Paths] = None) -> List[DiscoveredGame]:
    """Scan Steam libraryfolders.vdf and appmanifest_*.acf files."""
    discovered: List[DiscoveredGame] = []
    seen_ids: set[str] = set()

    for root, prefix, base in _steam_roots(paths or get_paths(), steam_root):
        if not root or not root.exists():
            continue
        lib_vdf = root / "steamapps" / "libraryfolders.vdf"
        try:
            lib_roots = [root] + parse_steam_library_folders(lib_vdf)
        except OSError:
            lib_roots = [root]
        for lib in lib_roots:
            if base and lib != root and re.match(r"^[A-Za-z]:[\\/]", str(lib)):
                lib = win_to_unix_path(str(lib), base)
            steamapps = lib / "steamapps"
            if not steamapps.exists():
                continue
            for manifest in sorted(steamapps.glob("appmanifest_*.acf")):
                try:
                    kv = parse_vdf_key_values(manifest.read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    continue
                app_id = kv.get("appid")
                title = kv.get("name")
                install_name = kv.get("installdir")
                if (not app_id or not app_id.isdecimal() or not title or not install_name
                        or app_id in seen_ids or Path(install_name).name != install_name
                        or install_name in (".", "..")):
                    continue
                if any(k in title.lower() for k in ("proton", "steamworks", "steam linux runtime")):
                    continue
                seen_ids.add(app_id)
                install_path = steamapps / "common" / install_name
                exe = find_game_executable(install_path, title)
                fix = match_game_fix(exe.name if exe else title, title=title)
                discovered.append(
                    DiscoveredGame(
                        source="steam",
                        title=title,
                        install_dir=str(install_path),
                        exe_path=str(exe) if exe else None,
                        app_id=app_id,
                        prefix=prefix,
                        steam_exe=str(root / "steam.exe") if prefix else None,
                        matched_fix_id=fix.id if fix else None,
                        rating=fix.rating if fix else "unknown",
                        recommended_backend=fix.recommended_backend if fix else "auto",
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
        if isinstance(items, dict):
            items = list(items.values())
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or item.get("app_name") or "").strip()
            install_path_str = str(item.get("install_path") or "").strip()
            if not title or not install_path_str:
                continue
            install_path = Path(install_path_str).expanduser()
            supplied = str(item.get("executable") or "").replace("\\", "/")
            named = (install_path / supplied).resolve()
            if (supplied and named.is_relative_to(install_path.resolve()) and named.is_file()
                    and named.suffix.lower() == ".exe"):
                exe = named
            else:
                exe = find_game_executable(install_path, title)
            fix = match_game_fix(exe.name if exe else title, title=title)
            results.append(
                DiscoveredGame(
                    source="heroic",
                    title=title,
                    install_dir=install_path_str,
                    exe_path=str(exe) if exe else None,
                    app_id=str(item.get("app_name") or ""),
                    matched_fix_id=fix.id if fix else None,
                    rating=fix.rating if fix else "unknown",
                    recommended_backend=fix.recommended_backend if fix else "auto",
                )
            )
    return results


def scan_folder(folder: Path | str, max_depth: int = 6) -> List[DiscoveredGame]:
    """Scan a user directory for Windows game executables."""
    root = Path(folder).expanduser()
    if not root.exists() or not root.is_dir():
        return []
    found: List[DiscoveredGame] = []
    for exe in _executables(root, max_depth):
        title = exe.parent.name if exe.parent != root else exe.stem
        if title.lower() in ("win64", "win32", "x64", "x86", "bin", "binaries"):
            title = re.sub(r"-win(64|32)-shipping$", "", exe.stem, flags=re.I)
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
    prefix: Optional[str] = None,
    paths: Optional[Paths] = None,
) -> List[LibraryGame]:
    """Import discovered games that aren't already present in the MAC-TONIUM library."""
    paths = paths or get_paths()
    existing_paths = {normalize_target(g.exe_path).casefold() for g in load_library(paths)}
    imported: List[LibraryGame] = []
    for item in games:
        if not item.exe_path or normalize_target(item.exe_path).casefold() in existing_paths:
            continue
        entry = add_game(
            title=item.title,
            exe_path=item.exe_path,
            prefix=prefix or item.prefix or "default",
            backend="auto",
            steam_app_id=item.app_id if item.steam_exe and prefix in (None, item.prefix) else None,
            steam_exe=item.steam_exe if prefix in (None, item.prefix) else None,
            notes=f"Импортировано из {item.source}"
            + (f" (app_id: {item.app_id})" if item.app_id else ""),
            paths=paths,
        )
        imported.append(entry)
        existing_paths.add(entry.exe_path.casefold())
    return imported
