#!/usr/bin/env bash
# MAC-TONIUM Uninstaller

set -euo pipefail

INSTALL_BIN="${HOME}/.local/bin"
rm -f "$INSTALL_BIN/mac-tonium" "$INSTALL_BIN/mac-tonium-run"

echo "✓ Команды MAC-TONIUM удалены из $INSTALL_BIN."
echo "ℹ Пользовательские префиксы и игры сохранены в:"
echo "  ~/Library/Application Support/MAC-TONIUM"
echo "  (удалите вручную, если они больше не нужны)."
