#!/usr/bin/env bash
# Auto-install pyctags into a private virtualenv inside the plugin directory.
# Called by lazy.nvim's `build` step or manually by users.
set -euo pipefail

PLUGIN_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$PLUGIN_DIR/.venv"

# Find a suitable python3 (>= 3.10)
find_python() {
  for cmd in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$cmd" >/dev/null 2>&1; then
      local ver
      ver="$("$cmd" -c 'import sys; print(sys.version_info[:2] >= (3, 10))' 2>/dev/null || echo "False")"
      if [ "$ver" = "True" ]; then
        echo "$cmd"
        return 0
      fi
    fi
  done
  return 1
}

PYTHON="$(find_python)" || {
  echo "ERROR: Python >= 3.10 not found. Please install Python 3.10+ and re-run." >&2
  exit 1
}

echo "pyctags: using $PYTHON ($(${PYTHON} --version 2>&1))"

# Create or reuse venv
if [ ! -d "$VENV_DIR" ]; then
  echo "pyctags: creating virtualenv at $VENV_DIR"
  "$PYTHON" -m venv "$VENV_DIR"
fi

# Install/upgrade pyctags into the venv
echo "pyctags: installing pyctags into venv..."
"$VENV_DIR/bin/pip" install --upgrade pip -q
"$VENV_DIR/bin/pip" install -e "$PLUGIN_DIR" -q

echo "pyctags: installation complete"
