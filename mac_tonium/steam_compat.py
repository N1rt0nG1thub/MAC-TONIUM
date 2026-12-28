"""Steam Play compatibilitytools.d exporter & native macOS Steam injector."""

from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__


def default_steam_roots() -> List[Path]:
    return [
        Path.home() / "Library" / "Application Support" / "Steam",
        Path.home() / ".local" / "share" / "Steam",
        Path.home() / ".steam" / "steam",
    ]


def find_steam_root(steam_root: Optional[Path | str] = None) -> Optional[Path]:
    if steam_root:
        p = Path(steam_root).expanduser().resolve()
        return p if p.exists() else p
    for root in default_steam_roots():
        if root.exists():
            return root
    return None


def default_steam_compat_dir(steam_root: Optional[Path | str] = None) -> Path:
    if steam_root:
        return Path(steam_root).expanduser().resolve() / "compatibilitytools.d" / "MAC-TONIUM"
    if os.name == "posix" and Path("/Library").exists():
        return Path.home() / "Library" / "Application Support" / "Steam" / "compatibilitytools.d" / "MAC-TONIUM"
    return Path.home() / ".steam" / "root" / "compatibilitytools.d" / "MAC-TONIUM"


def export_steam_compat_tool(
    output_dir: Optional[Path | str] = None,
    steam_root: Optional[Path | str] = None,
) -> Path:
    """Generate a Valve Steam Play compatibilitytools.d entry for MAC-TONIUM."""
    target = (
        Path(output_dir).expanduser().resolve()
        if output_dir
        else default_steam_compat_dir(steam_root)
    )
    target.mkdir(parents=True, exist_ok=True)

    compat_vdf = (
        '"compatibilitytools"\n'
        "{\n"
        '  "compat_tools"\n'
        "  {\n"
        '    "MAC-TONIUM"\n'
        "    {\n"
        '      "install_path" "."\n'
        f'      "display_name" "MAC-TONIUM {__version__}"\n'
        '      "from_oslist" "windows"\n'
        '      "to_oslist" "macos"\n'
        "    }\n"
        "  }\n"
        "}\n"
    )
    (target / "compatibilitytool.vdf").write_text(compat_vdf, encoding="utf-8", newline="\n")

    manifest_vdf = (
        '"manifest"\n'
        "{\n"
        '  "version" "2"\n'
        '  "commandline" "/proton %verb%"\n'
        '  "require_tool_appid" "0"\n'
        '  "use_sessions" "1"\n'
        '  "compatmanager_layer_name" "mac-tonium"\n'
        "}\n"
    )
    (target / "toolmanifest.vdf").write_text(manifest_vdf, encoding="utf-8", newline="\n")

    proton_script = (
        "#!/usr/bin/env bash\n"
        "# MAC-TONIUM Native Steam Play Proton-ish entry point\n"
        "set -euo pipefail\n"
        'export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"\n'
        'VERB="${1:-waitforexitandrun}"\n'
        'EXE="${2:-}"\n'
        'if [ -z "$EXE" ]; then\n'
        "  exit 0\n"
        "fi\n"
        'PREFIX_ARG=""\n'
        'if [ -n "${SteamAppId:-}" ]; then\n'
        '  PREFIX_ARG="steam-${SteamAppId}"\n'
        "fi\n"
        'if command -v mac-tonium-run >/dev/null 2>&1; then\n'
        '  exec mac-tonium-run "$VERB" "$EXE" "${@:3}"\n'
        "fi\n"
        'if [ -n "$PREFIX_ARG" ]; then\n'
        '  exec python3 -m mac_tonium run "$EXE" -p "$PREFIX_ARG" -- "${@:3}"\n'
        "fi\n"
        'exec python3 -m mac_tonium run "$EXE" -- "${@:3}"\n'
    )
    proton_path = target / "proton"
    proton_path.write_text(proton_script, encoding="utf-8", newline="\n")
    try:
        proton_path.chmod(proton_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass

    return target


def _build_compat_mapping_block(app_ids: List[str], tool_name: str = "MAC-TONIUM") -> str:
    lines = ['\t\t\t\t"CompatToolMapping"', "\t\t\t\t{"]
    for aid in app_ids:
        lines.extend(
            [
                f'\t\t\t\t\t"{aid}"',
                "\t\t\t\t\t{",
                f'\t\t\t\t\t\t"name"\t\t"{tool_name}"',
                '\t\t\t\t\t\t"config"\t\t""',
                '\t\t\t\t\t\t"priority"\t\t"250"',
                "\t\t\t\t\t}",
            ]
        )
    lines.append("\t\t\t\t}")
    return "\n".join(lines)


def _inject_compat_mapping_into_vdf(vdf_text: str, app_ids: List[str], tool_name: str = "MAC-TONIUM") -> str:
    """Insert or update CompatToolMapping entries inside Steam's config.vdf."""
    if '"CompatToolMapping"' in vdf_text:
        # Insert missing app_ids right after CompatToolMapping\n\s*{
        pattern = re.compile(r'("CompatToolMapping"\s*\{)', re.MULTILINE)
        match = pattern.search(vdf_text)
        if match:
            existing_ids = set(re.findall(r'"(\d+)"\s*\{\s*"name"\s+"[^"]*"', vdf_text))
            to_add = [aid for aid in app_ids if aid not in existing_ids]
            if not to_add:
                return vdf_text
            snippets = []
            for aid in to_add:
                snippets.append(
                    f'\n\t\t\t\t\t"{aid}"\n\t\t\t\t\t{{\n\t\t\t\t\t\t"name"\t\t"{tool_name}"\n\t\t\t\t\t\t"config"\t\t""\n\t\t\t\t\t\t"priority"\t\t"250"\n\t\t\t\t\t}}'
                )
            pos = match.end()
            return vdf_text[:pos] + "".join(snippets) + vdf_text[pos:]

    block = _build_compat_mapping_block(app_ids, tool_name=tool_name)
    # Try inserting inside "Steam" { ... } section
    steam_sec = re.search(r'("Steam"\s*\{)', vdf_text)
    if steam_sec:
        pos = steam_sec.end()
        return vdf_text[:pos] + "\n" + block + vdf_text[pos:]

    # Fallback: minimal valid config.vdf wrapper
    return (
        '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
        + block
        + "\n\t\t\t}\n\t\t}\n\t}\n}\n"
    )


def is_steam_running() -> bool:
    """Check if native macOS Steam (steam_osx) is currently running."""
    import platform
    import subprocess

    if platform.system() != "Darwin":
        return False
    proc = subprocess.run(["pgrep", "-x", "steam_osx"], capture_output=True, check=False)
    return proc.returncode == 0


def restart_steam_client(dry_run: bool = False) -> bool:
    """Gracefully quit and reopen Steam on macOS."""
    import platform
    import subprocess
    import time

    if platform.system() != "Darwin" or dry_run:
        return False
    subprocess.run(["osascript", "-e", 'tell application "Steam" to quit'], capture_output=True, check=False)
    time.sleep(2)
    subprocess.run(["open", "-a", "Steam"], capture_output=True, check=False)
    return True


def inject_native_steam(
    steam_root: Optional[Path | str] = None,
    app_ids: Optional[List[str]] = None,
    enable_global: bool = True,
    restart_steam: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Bind MAC-TONIUM as a native Steam Play compatibility tool on macOS.

    Exports compatibilitytools.d/MAC-TONIUM and updates Steam's config/config.vdf
    CompatToolMapping so Windows games launch directly from the native macOS Steam client.
    """
    resolved_root = find_steam_root(steam_root)
    if resolved_root is None:
        resolved_root = default_steam_roots()[0]

    compat_dir = default_steam_compat_dir(resolved_root)
    config_vdf = resolved_root / "config" / "config.vdf"

    target_ids: List[str] = []
    if enable_global:
        target_ids.append("0")
    if app_ids:
        for aid in app_ids:
            s = str(aid).strip()
            if s and s not in target_ids:
                target_ids.append(s)

    # Also auto-discover installed Steam appmanifests if present
    steamapps = resolved_root / "steamapps"
    if steamapps.exists():
        for manifest in sorted(steamapps.glob("appmanifest_*.acf")):
            m = re.search(r"appmanifest_(\d+)\.acf", manifest.name)
            if m and m.group(1) not in target_ids:
                target_ids.append(m.group(1))

    if dry_run:
        return {
            "steam_root": str(resolved_root),
            "compat_dir": str(compat_dir),
            "config_vdf": str(config_vdf),
            "injected_app_ids": target_ids,
            "enable_global": enable_global,
            "dry_run": True,
            "status": "planned",
        }

    export_steam_compat_tool(output_dir=compat_dir, steam_root=resolved_root)

    config_vdf_updated = False
    backup_path: Optional[str] = None
    if config_vdf.parent.exists() or resolved_root.exists():
        config_vdf.parent.mkdir(parents=True, exist_ok=True)
        if config_vdf.exists():
            bak = config_vdf.with_suffix(".vdf.mactonium.bak")
            shutil.copy2(config_vdf, bak)
            backup_path = str(bak)
            original = config_vdf.read_text(encoding="utf-8", errors="ignore")
        else:
            original = ""
        updated = _inject_compat_mapping_into_vdf(original, target_ids)
        config_vdf.write_text(updated, encoding="utf-8", newline="\n")
        config_vdf_updated = True

    steam_running = is_steam_running()
    restarted = restart_steam_client(dry_run=dry_run) if (restart_steam and steam_running) else False

    return {
        "steam_root": str(resolved_root),
        "compat_dir": str(compat_dir),
        "config_vdf": str(config_vdf),
        "config_vdf_updated": config_vdf_updated,
        "backup_path": backup_path,
        "injected_app_ids": target_ids,
        "enable_global": enable_global,
        "steam_was_running": steam_running,
        "restarted_steam": restarted,
        "dry_run": False,
        "status": "injected",
    }
