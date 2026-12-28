#!/usr/bin/env bash
# MAC-TONIUM One-Line Web Installer for macOS (Apple Silicon / Intel) & Hackintosh
# Usage: curl -fsSL https://raw.githubusercontent.com/N1rt0nG1thub/MAC-TONIUM/main/scripts/install.sh | bash

set -euo pipefail

REPO="N1rt0nG1thub/MAC-TONIUM"
BRANCH="${MACTONIUM_BRANCH:-main}"
INSTALL_BIN="${HOME}/.local/bin"
SRC_DIR="${HOME}/.local/share/mac-tonium-src"

# Detect if running from a local checkout or via curl | bash
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  if [[ -d "$SCRIPT_DIR/../mac_tonium" ]]; then
    PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
  else
    PROJECT_DIR=""
  fi
else
  PROJECT_DIR=""
fi

echo "========================================="
echo "  MAC-TONIUM v2.5.0 — Установка в 1 клик"
echo "========================================="

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ Python 3 не найден. Установите его: brew install python" >&2
  exit 1
fi

if [[ -z "$PROJECT_DIR" ]]; then
  echo "↓ Загрузка MAC-TONIUM (${REPO}@${BRANCH}) без git..."
  mkdir -p "$SRC_DIR"
  TMP_TAR="$(mktemp /tmp/mac-tonium-XXXXXX.tar.gz)"
  curl -fsSL "https://github.com/${REPO}/archive/refs/heads/${BRANCH}.tar.gz" -o "$TMP_TAR"
  rm -rf "${SRC_DIR:?}/"*
  tar -xzf "$TMP_TAR" --strip-components=1 -C "$SRC_DIR"
  rm -f "$TMP_TAR"
  PROJECT_DIR="$SRC_DIR"
fi

if [[ "$(uname -s)" == "Darwin" && "$(uname -m)" == "arm64" ]]; then
  if [[ ! -f "/Library/Apple/usr/share/rosetta/rosetta" ]]; then
    echo "ℹ Установка Rosetta 2..."
    softwareupdate --install-rosetta --agree-to-license || true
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

if [[ -f "$PROJECT_DIR/scripts/mac-tonium-run" ]]; then
  cp "$PROJECT_DIR/scripts/mac-tonium-run" "$INSTALL_BIN/mac-tonium-run"
  chmod +x "$INSTALL_BIN/mac-tonium-run"
fi

# Auto-add ~/.local/bin to ~/.zshrc / ~/.bash_profile if missing
if [[ ":$PATH:" != *":$INSTALL_BIN:"* ]]; then
  for rc in "${HOME}/.zshrc" "${HOME}/.bash_profile"; do
    if [[ -f "$rc" ]] && ! grep -q '\.local/bin' "$rc"; then
      echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$rc"
    fi
  done
  export PATH="$INSTALL_BIN:$PATH"
fi

"$INSTALL_BIN/mac-tonium" init
"$INSTALL_BIN/mac-tonium" doctor || true

if [[ "$(uname -s)" == "Darwin" ]]; then
  APP_TARGET="/Applications/MAC-TONIUM.app"
  [[ -w "/Applications" ]] || APP_TARGET="${HOME}/Applications/MAC-TONIUM.app"
  "$INSTALL_BIN/mac-tonium" bundle-app --launcher --output "$APP_TARGET" >/dev/null 2>&1 || true
  echo "✓ Ярлык лаунчера создан: $APP_TARGET"
fi

echo ""
echo "✓ Готово! Просто откройте MAC-TONIUM.app или выполните: mac-tonium"
