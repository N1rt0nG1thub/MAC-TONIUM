#!/usr/bin/env bash
# MAC-TONIUM Installer for macOS (Apple Silicon / Intel) & Hackintosh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
INSTALL_BIN="${HOME}/.local/bin"

echo "====================================="
echo "  MAC-TONIUM v2.0.0 — Установка"
echo "====================================="

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "⚠ Внимание: обнаружена ОС $(uname -s). Установка продолжится в совместимом режиме."
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ Python 3 не найден. Установите его через Homebrew: brew install python" >&2
  exit 1
fi

ARCH="$(uname -m)"
if [[ "$(uname -s)" == "Darwin" && "$ARCH" == "arm64" ]]; then
  if [[ ! -f "/Library/Apple/usr/share/rosetta/rosetta" ]]; then
    echo "ℹ Rosetta 2 не установлена. Рекомендуется выполнить:"
    echo "  softwareupdate --install-rosetta --agree-to-license"
  else
    echo "✓ Rosetta 2 обнаружена."
  fi
fi

mkdir -p "$INSTALL_BIN"

cat > "$INSTALL_BIN/mac-tonium" <<EOF
#!/usr/bin/env bash
PYTHONPATH="$PROJECT_DIR\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m mac_tonium "\$@"
EOF
chmod +x "$INSTALL_BIN/mac-tonium"

cp "$PROJECT_DIR/scripts/mac-tonium-run" "$INSTALL_BIN/mac-tonium-run"
chmod +x "$INSTALL_BIN/mac-tonium-run"

echo "✓ Установлены команды:"
echo "  - $INSTALL_BIN/mac-tonium"
echo "  - $INSTALL_BIN/mac-tonium-run"

"$INSTALL_BIN/mac-tonium" init

if [[ ":$PATH:" != *":$INSTALL_BIN:"* ]]; then
  echo ""
  echo "Добавьте в ~/.zshrc:"
  echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
fi

echo ""
echo "Проверка системы:"
"$INSTALL_BIN/mac-tonium" doctor || true

if [[ "$(uname -s)" == "Darwin" ]]; then
  echo ""
  echo "Для сборки MAC-TONIUM.app в /Applications выполните:"
  echo "  mac-tonium bundle-app --launcher --output /Applications/MAC-TONIUM.app"
fi

echo ""
echo "✓ Готово! Запустите лаунчер командой: mac-tonium gui --open"
