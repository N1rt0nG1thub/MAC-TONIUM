"""Opt-in native Direct3D DLL installation in one Wine prefix."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Dict

from .prefixes import PrefixInfo
from .runtimes import GRAPHICS_DLLS, RuntimeComponent, sha256_file


BACKUP = ".mac-tonium-graphics"
SUBDIRS = {"x64": "system32", "x86": "syswow64"}


def native_files(component: RuntimeComponent, prefix: PrefixInfo) -> Dict[str, Path]:
    """Only deploy renderer DLLs. Never copy a whole package into Windows."""
    result = {}
    for arch, directory in component.native_dirs.items():
        if arch not in SUBDIRS or (prefix.arch == "win32" and arch == "x64"):
            continue
        target = "system32" if prefix.arch == "win32" else SUBDIRS[arch]
        for name in component.libraries[arch]:
            if name in GRAPHICS_DLLS:
                result[f"{target}/{name}.dll"] = Path(directory) / f"{name}.dll"
    return result


def _target(prefix: Path, relative: str) -> Path:
    if relative not in {f"{d}/{name}.dll" for d in SUBDIRS.values() for name in GRAPHICS_DLLS}:
        raise ValueError(f"Неверный путь DLL: {relative}")
    dest = prefix / "drive_c" / "windows" / relative
    if not dest.parent.resolve().is_relative_to(prefix.resolve()) or dest.is_symlink():
        raise ValueError(f"Путь DLL перенаправлен: {dest}")
    return dest


def native_ready(component: RuntimeComponent, prefix: PrefixInfo) -> bool:
    root = Path(prefix.path)
    files = native_files(component, prefix)
    for relative, source in files.items():
        dest = _target(root, relative)
        if not dest.is_file() or dest.stat().st_size != source.stat().st_size:
            return False
        if sha256_file(source) != sha256_file(dest):
            return False
    return bool(files)


def _replace(source: Path, dest: Path) -> None:
    """Avoid writing through a hard link to the Wine engine or to another prefix."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / dest.name
        shutil.copy2(source, staged)
        staged.replace(dest)


def install_graphics(component: RuntimeComponent, prefix: PrefixInfo) -> None:
    root = Path(prefix.path)
    files = native_files(component, prefix)
    if not files:
        raise ValueError("В пакете нет подходящих нативных DLL.")
    if native_ready(component, prefix):
        return
    backup = root / BACKUP
    if backup.exists():
        raise ValueError("Сначала восстановите предыдущие DLL командой prefix restore-graphics.")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        records = {}
        for relative, source in files.items():
            dest = _target(root, relative)
            if dest.exists():
                saved = Path(tmp) / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved)
            records[relative] = {
                "new": sha256_file(source),
                "old": sha256_file(dest) if dest.exists() else None,
            }
        (Path(tmp) / "files.json").write_text(json.dumps(records), encoding="utf-8")
        Path(tmp).rename(backup)

    try:
        for relative, source in files.items():
            _replace(source, _target(root, relative))
    except OSError:
        restore_graphics(prefix)
        raise


def restore_graphics(prefix: PrefixInfo) -> None:
    """Check all files before restoring. Leave later manual changes untouched."""
    root = Path(prefix.path)
    backup = root / BACKUP
    if backup.is_symlink() or not (backup / "files.json").is_file():
        raise ValueError("Нет резервной копии графических DLL для этого префикса.")
    records = json.loads((backup / "files.json").read_text(encoding="utf-8"))
    for relative, hashes in records.items():
        dest = _target(root, relative)
        if dest.exists() and sha256_file(dest) not in (hashes["new"], hashes["old"]):
            raise ValueError(f"Изменён файл {dest}. Восстановление остановлено.")
        if hashes["old"] and sha256_file(backup / relative) != hashes["old"]:
            raise ValueError(f"Неполная резервная копия {relative}.")
    for relative, hashes in records.items():
        dest = _target(root, relative)
        if hashes["old"]:
            _replace(backup / relative, dest)
        else:
            dest.unlink(missing_ok=True)
    shutil.rmtree(backup)
