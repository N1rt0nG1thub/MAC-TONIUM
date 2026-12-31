"""External JSON recipes database (`recipes/*.json`), GitHub sync & user game library."""

from __future__ import annotations

import json
import re
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Paths, get_paths


@dataclass
class GameFix:
    """Curated compatibility profile for a Windows game on macOS & Hackintosh."""

    id: str
    title: str
    exe_patterns: List[str]
    rating: str  # "platinum" | "gold" | "silver" | "bronze"
    recommended_backend: str  # "d3dmetal" | "dxmt" | "dxvk" | "wined3d"
    hackintosh_backend: str = "dxmt"
    prefer_dx12: bool = False
    dll_overrides: Dict[str, str] = field(default_factory=dict)
    winetricks: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    launch_args: List[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameFix":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)


@dataclass
class LibraryGame:
    """User-added Windows game entry in MAC-TONIUM."""

    id: str
    title: str
    exe_path: str
    prefix: str = "default"
    backend: str = "auto"
    launch_args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    dll_overrides: Dict[str, str] = field(default_factory=dict)
    rating: str = "unknown"
    fix_id: Optional[str] = None
    notes: str = ""
    engine: str = ""
    status_tag: str = "playable"  # ideal | playable | cloud
    favorite: bool = False
    playtime_hours: float = 0.0
    cover_url: str = ""
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LibraryGame":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)


def _bundled_recipe_dirs() -> List[Path]:
    pkg_dir = Path(__file__).resolve().parent
    candidates = [
        pkg_dir.parent / "recipes",
        pkg_dir / "recipes",
    ]
    return [d for d in candidates if d.exists() and d.is_dir()]


def load_recipes_from_dir(directory: Path) -> List[GameFix]:
    """Load GameFix profiles from all *.json files in a directory.

    Supports both a JSON array of recipe objects and a single recipe object per file.
    """
    if not directory.exists() or not directory.is_dir():
        return []
    fixes: List[GameFix] = []
    for json_file in sorted(directory.glob("*.json")):
        try:
            raw = json.loads(json_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items = raw if isinstance(raw, list) else ([raw] if isinstance(raw, dict) else [])
        for item in items:
            if not isinstance(item, dict):
                continue
            if not item.get("id") or not item.get("title") or not item.get("exe_patterns"):
                continue
            try:
                fixes.append(GameFix.from_dict(item))
            except TypeError:
                continue
    return fixes


_RECIPES_CACHE: Dict[str, tuple[tuple[tuple[str, int], ...], List[GameFix], Dict[str, GameFix]]] = {}


def _dirs_fingerprint(dirs: List[Path]) -> tuple[tuple[str, int], ...]:
    fp: List[tuple[str, int]] = []
    for d in dirs:
        if d.exists() and d.is_dir():
            try:
                st = d.stat()
                fp.append((str(d), st.st_mtime_ns))
                for f in sorted(d.glob("*.json")):
                    fp.append((f.name, f.stat().st_mtime_ns))
            except OSError:
                fp.append((str(d), 0))
    return tuple(fp)


def _get_fixes_and_index(paths: Optional[Paths] = None) -> tuple[List[GameFix], Dict[str, GameFix]]:
    resolved_paths = paths or get_paths()
    cache_key = str(resolved_paths.recipes_dir)
    dirs = _bundled_recipe_dirs()
    if resolved_paths.recipes_dir.exists():
        dirs.append(resolved_paths.recipes_dir)

    fp = _dirs_fingerprint(dirs)
    cached = _RECIPES_CACHE.get(cache_key)
    if cached and cached[0] == fp:
        return cached[1], cached[2]

    by_id: Dict[str, GameFix] = {}
    for bdir in dirs:
        for fix in load_recipes_from_dir(bdir):
            by_id[fix.id] = fix

    fixes = list(by_id.values())
    exe_index: Dict[str, GameFix] = {}
    for fix in fixes:
        for pat in fix.exe_patterns:
            exe_index.setdefault(pat.lower(), fix)

    _RECIPES_CACHE[cache_key] = (fp, fixes, exe_index)
    return fixes, exe_index


def get_all_fixes(paths: Optional[Paths] = None) -> List[GameFix]:
    """Load all recipes from user/synced `recipes/` and bundled `recipes/*.json`.

    User/synced recipes take precedence over bundled ones when `id` collides.
    Uses an mtime-validated in-memory cache and O(1) exe index.
    """
    fixes, _ = _get_fixes_and_index(paths)
    return list(fixes)


# Populated from recipes/*.json on import for backwards compatibility
BUILTIN_FIXES: List[GameFix] = get_all_fixes()


def reload_builtin_fixes(paths: Optional[Paths] = None) -> List[GameFix]:
    """Reload BUILTIN_FIXES from disk (e.g., after `db sync`)."""
    _RECIPES_CACHE.clear()
    fixes = get_all_fixes(paths)
    BUILTIN_FIXES[:] = fixes
    return BUILTIN_FIXES


def _github_headers(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    import os

    headers = {"User-Agent": "MAC-TONIUM-DBSync/1.0"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    if extra:
        headers.update(extra)
    return headers


def sync_recipes_from_github(
    repo: str = "N1rt0nG1thub/MAC-TONIUM",
    branch: str = "main",
    paths: Optional[Paths] = None,
    dry_run: bool = False,
    contents_payload: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Sync community game recipes (`recipes/*.json`) from GitHub into local recipes_dir."""
    paths = (paths or get_paths()).ensure()
    api_url = f"https://api.github.com/repos/{repo}/contents/recipes?ref={branch}"

    if contents_payload is None:
        req = urllib.request.Request(
            api_url,
            headers=_github_headers({"Accept": "application/vnd.github+json"}),
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            contents_payload = json.loads(resp.read().decode("utf-8"))

    if not isinstance(contents_payload, list):
        raise ValueError(f"Unexpected GitHub contents response for {repo}/recipes")

    json_entries = [
        entry
        for entry in contents_payload
        if isinstance(entry, dict)
        and str(entry.get("name") or "").endswith(".json")
        and str(entry.get("download_url") or "").startswith("https://")
    ]

    if dry_run:
        return {
            "repo": repo,
            "branch": branch,
            "recipes_dir": str(paths.recipes_dir),
            "files_found": [e["name"] for e in json_entries],
            "dry_run": True,
            "status": "planned",
        }

    synced_files: List[str] = []
    total_recipes = 0
    for entry in json_entries:
        name = str(entry["name"])
        dl_url = str(entry["download_url"])
        req = urllib.request.Request(dl_url, headers={"User-Agent": "MAC-TONIUM-DBSync/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_text = resp.read().decode("utf-8")
        parsed = json.loads(raw_text)
        items = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
        valid_count = sum(
            1
            for it in items
            if isinstance(it, dict) and it.get("id") and it.get("title") and it.get("exe_patterns")
        )
        if valid_count == 0:
            continue
        target_file = paths.recipes_dir / name
        target_file.write_text(raw_text, encoding="utf-8")
        synced_files.append(name)
        total_recipes += valid_count

    reload_builtin_fixes(paths)
    return {
        "repo": repo,
        "branch": branch,
        "recipes_dir": str(paths.recipes_dir),
        "synced_files": synced_files,
        "synced_recipes": total_recipes,
        "total_loaded": len(BUILTIN_FIXES),
        "dry_run": False,
        "status": "synced",
    }


def match_game_fix(
    exe_path_or_name: str,
    title: Optional[str] = None,
    paths: Optional[Paths] = None,
) -> Optional[GameFix]:
    """Match an executable filename or title against loaded recipes (O(1) exact exe fast-path)."""
    target = Path(exe_path_or_name.replace("\\", "/")).name.lower()
    title_low = (title or "").strip().lower()
    fixes, exe_index = _get_fixes_and_index(paths)

    if target in exe_index:
        return exe_index[target]

    for fix in fixes:
        for pat in fix.exe_patterns:
            if pat.lower() in target:
                return fix
        if title_low and (
            fix.id == title_low
            or fix.title.lower() in title_low
            or title_low in fix.title.lower()
        ):
            return fix
    return None


def search_fixes(query: str = "", paths: Optional[Paths] = None) -> List[GameFix]:
    q = (query or "").strip().lower()
    fixes = get_all_fixes(paths) if paths else BUILTIN_FIXES
    if not q:
        return list(fixes)
    return [
        fix
        for fix in fixes
        if q in fix.title.lower()
        or q in fix.id.lower()
        or any(q in p.lower() for p in fix.exe_patterns)
        or q in fix.rating.lower()
    ]


def load_library(paths: Optional[Paths] = None) -> List[LibraryGame]:
    paths = paths or get_paths()
    if not paths.games_file.exists():
        return []
    try:
        raw = json.loads(paths.games_file.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [LibraryGame.from_dict(item) for item in raw if isinstance(item, dict)]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def save_library(games: List[LibraryGame], paths: Optional[Paths] = None) -> Path:
    paths = (paths or get_paths()).ensure()
    paths.games_file.write_text(
        json.dumps([g.to_dict() for g in games], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return paths.games_file


def add_game(
    title: str,
    exe_path: str,
    prefix: str = "default",
    backend: str = "auto",
    launch_args: Optional[List[str]] = None,
    notes: str = "",
    paths: Optional[Paths] = None,
) -> LibraryGame:
    """Register a Windows game in the local MAC-TONIUM library and auto-apply DB fix."""
    games = load_library(paths)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "game"
    game_id = f"{slug}-{uuid.uuid4().hex[:6]}"
    fix = match_game_fix(exe_path, title=title, paths=paths)

    entry = LibraryGame(
        id=game_id,
        title=title.strip(),
        exe_path=exe_path.strip(),
        prefix=prefix,
        backend=backend,
        launch_args=list(launch_args or (fix.launch_args if fix else [])),
        env=dict(fix.env) if fix else {},
        dll_overrides=dict(fix.dll_overrides) if fix else {},
        rating=fix.rating if fix else "unknown",
        fix_id=fix.id if fix else None,
        notes=notes or (fix.notes if fix else ""),
    )
    games.append(entry)
    save_library(games, paths)
    return entry


def remove_game(game_id: str, paths: Optional[Paths] = None) -> bool:
    games = load_library(paths)
    remaining = [g for g in games if g.id != game_id]
    if len(remaining) == len(games):
        return False
    save_library(remaining, paths)
    return True


def find_game(game_id_or_title: str, paths: Optional[Paths] = None) -> Optional[LibraryGame]:
    q = game_id_or_title.strip().lower()
    for game in load_library(paths):
        if game.id.lower() == q or game.title.lower() == q:
            return game
    return None
