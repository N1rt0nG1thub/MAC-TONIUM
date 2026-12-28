#!/usr/bin/env bash
# Double-click Finder installer for MAC-TONIUM on macOS

set -euo pipefail

echo "🚀 Запуск установки MAC-TONIUM..."
curl -fsSL https://raw.githubusercontent.com/N1rt0nG1thub/MAC-TONIUM/main/scripts/install.sh | bash

if command -v mac-tonium >/dev/null 2>&1; then
  mac-tonium setup --dry-run || true
  echo ""
  echo "Хотите запустить GUI-лаунчер прямо сейчас? (Нажмите Enter)"
  read -r _
  mac-tonium gui --open
fi
