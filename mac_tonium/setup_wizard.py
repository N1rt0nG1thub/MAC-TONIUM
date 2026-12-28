"""One-click setup wizard & self-updater for MAC-TONIUM."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__
from .bundler import create_launcher_app_bundle
from .config import Paths, get_paths
from .runtimes import update_all_runtimes
from .steam_compat import inject_native_steam


def check_rosetta2(dry_run: bool = False) -> Dict[str, Any]:
    """Check (and optionally install) Rosetta 2 on Apple Silicon macOS."""
    if platform.system() != "Darwin" or platform.machine().lower() != "arm64":
        return {"required": False, "installed": False, "status": "skipped"}

    rosetta_bin = Path("/Library/Apple/usr/share/rosetta/rosetta")
    if rosetta_bin.exists():
        return {"required": True, "installed": True, "status": "ok"}

    if dry_run:
        return {"required": True, "installed": False, "status": "would_install"}

    proc = subprocess.run(
        ["softwareupdate", "--install-rosetta", "--agree-to-license"],
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "required": True,
        "installed": proc.returncode == 0,
        "status": "installed" if proc.returncode == 0 else "failed",
        "returncode": proc.returncode,
    }


def clear_gatekeeper_quarantine(target_dir: Path, dry_run: bool = False) -> Dict[str, Any]:
    """Remove Apple Gatekeeper com.apple.quarantine xattr from managed runtimes."""
    if platform.system() != "Darwin":
        return {"supported": False, "status": "skipped", "target": str(target_dir)}
    if dry_run:
        return {"supported": True, "status": "planned", "target": str(target_dir)}
    proc = subprocess.run(
        ["xattr", "-dr", "com.apple.quarantine", str(target_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "supported": True,
        "status": "cleared" if proc.returncode == 0 else "warning",
        "target": str(target_dir),
        "returncode": proc.returncode,
    }


def run_setup(
    paths: Optional[Paths] = None,
    skip_runtimes: bool = False,
    skip_steam: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Run automated 1-click setup: init dirs, Rosetta 2, runtimes, Gatekeeper, Steam."""
    paths = (paths or get_paths()).ensure()
    rosetta = check_rosetta2(dry_run=dry_run)
    runtimes_res: List[Dict[str, Any]] = []
    if not skip_runtimes:
        runtimes_res = update_all_runtimes(paths=paths, dry_run=dry_run)

    quarantine = clear_gatekeeper_quarantine(paths.runtimes_dir, dry_run=dry_run)
    steam_res: Optional[Dict[str, Any]] = None
    if not skip_steam:
        steam_res = inject_native_steam(dry_run=dry_run)

    app_bundle: Optional[str] = None
    if not dry_run and platform.system() == "Darwin":
        apps_dir = Path("/Applications") if os.access("/Applications", os.W_OK) else (Path.home() / "Applications")
        app_bundle = str(create_launcher_app_bundle(apps_dir / "MAC-TONIUM.app"))

    return {
        "version": __version__,
        "data_dir": str(paths.data_dir),
        "rosetta2": rosetta,
        "runtimes": runtimes_res,
        "gatekeeper": quarantine,
        "steam": steam_res,
        "app_bundle": app_bundle,
        "dry_run": dry_run,
        "status": "planned" if dry_run else "completed",
    }


def self_update(
    repo: str = "N1rt0nG1thub/MAC-TONIUM",
    branch: str = "main",
    install_dir: Optional[Path | str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Update MAC-TONIUM source from GitHub while preserving user recipes & prefixes."""
    target_dir = (
        Path(install_dir).expanduser().resolve()
        if install_dir
        else Path(__file__).resolve().parent.parent
    )
    tar_url = f"https://github.com/{repo}/archive/refs/heads/{branch}.tar.gz"

    if dry_run:
        return {
            "repo": repo,
            "branch": branch,
            "current_version": __version__,
            "install_dir": str(target_dir),
            "tar_url": tar_url,
            "dry_run": True,
            "status": "planned",
        }

    paths = get_paths().ensure()
    tmp_tar = paths.cache_dir / "mac-tonium-self-update.tar.gz"
    req = urllib.request.Request(tar_url, headers={"User-Agent": "MAC-TONIUM-SelfUpdate/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, tmp_tar.open("wb") as out:
        shutil.copyfileobj(resp, out)

    extract_tmp = paths.cache_dir / "self-update-extract"
    if extract_tmp.exists():
        shutil.rmtree(extract_tmp)
    extract_tmp.mkdir(parents=True, exist_ok=True)

    with tarfile.open(tmp_tar, "r:gz") as tf:
        tf.extractall(extract_tmp)

    roots = [p for p in extract_tmp.iterdir() if p.is_dir()]
    if not roots:
        raise RuntimeError("Empty update archive")
    src_root = roots[0]

    # Copy updated package & recipes without touching user data_dir (prefixes, games.json, config.json)
    updated_dirs: List[str] = []
    for folder in ("mac_tonium", "recipes", "scripts"):
        src_sub = src_root / folder
        dst_sub = target_dir / folder
        if src_sub.exists():
            shutil.copytree(src_sub, dst_sub, dirs_exist_ok=True)
            updated_dirs.append(folder)

    return {
        "repo": repo,
        "branch": branch,
        "install_dir": str(target_dir),
        "updated_dirs": updated_dirs,
        "dry_run": False,
        "status": "updated",
    }
