"""Steam Play compatibilitytools.d exporter for MAC-TONIUM."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Optional

from . import __version__


def default_steam_compat_dir() -> Path:
    if os.name == "posix" and Path("/Library").exists():
        return Path.home() / "Library" / "Application Support" / "Steam" / "compatibilitytools.d" / "MAC-TONIUM"
    return Path.home() / ".steam" / "root" / "compatibilitytools.d" / "MAC-TONIUM"


def export_steam_compat_tool(output_dir: Optional[Path | str] = None) -> Path:
    """Generate a Valve Steam Play compatibilitytools.d entry for MAC-TONIUM."""
    target = Path(output_dir).expanduser().resolve() if output_dir else default_steam_compat_dir()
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
    (target / "compatibilitytool.vdf").write_bytes(compat_vdf.encode("utf-8"))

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
    (target / "toolmanifest.vdf").write_bytes(manifest_vdf.encode("utf-8"))

    proton_script = (
        "#!/usr/bin/env bash\n"
        "# MAC-TONIUM Steam Play Proton entry point\n"
        "set -euo pipefail\n"
        'export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"\n'
        'if command -v mac-tonium-run >/dev/null 2>&1; then\n'
        '  exec mac-tonium-run "$@"\n'
        "fi\n"
        'prefix="${MACTONIUM_PREFIX:-default}"\n'
        'target="${2:?Missing target}"\n'
        'case "${1:-}" in\n'
        '  run) exec python3 -m mac_tonium run "$target" --detach -- "${@:3}" ;;\n'
        '  waitforexitandrun) exec python3 -m mac_tonium run "$target" -- "${@:3}" ;;\n'
        '  getnativepath) exec python3 -m mac_tonium prefix path "$prefix" --compat --to-unix "$target" ;;\n'
        '  getcompatpath) exec python3 -m mac_tonium prefix path "$prefix" --compat --to-win "$target" ;;\n'
        '  *) echo "Unknown Proton verb" >&2; exit 2 ;;\n'
        'esac\n'
    )
    proton_path = target / "proton"
    proton_path.write_bytes(proton_script.encode("utf-8"))
    try:
        proton_path.chmod(proton_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass

    return target
