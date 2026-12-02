#!/usr/bin/env sh
# PLTS Toolkit launcher for macOS and Linux:   sh run.sh   (or ./run.sh after chmod +x run.sh)
# The first time it creates a private Python environment in .venv and installs the requirements
# (a few minutes, needs the internet); after that it starts the app directly. Nothing is installed
# system-wide: deleting the .venv folder undoes it.
# Choose the interpreter with PYTHON, e.g.  PYTHON=python3.12 sh run.sh
set -e
cd "$(dirname "$0")"

find_python() {
    for c in "${PYTHON:-}" python3.14 python3.13 python3.12 python3.11 python3 python; do
        if [ -n "$c" ] && command -v "$c" >/dev/null 2>&1 &&
            "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
            echo "$c"
            return 0
        fi
    done
    return 1
}

venv_ok() { [ -x .venv/bin/python ] && .venv/bin/python -m pip --version >/dev/null 2>&1; }

# Install when .venv is missing or incomplete, or when requirements.txt has changed since.
if ! venv_ok || ! cmp -s requirements.txt .venv/requirements.installed; then
    if ! PY=$(find_python); then
        echo "Python 3.11 or newer was not found." >&2
        echo "  macOS:         install it from https://www.python.org/downloads/ (or: brew install python)" >&2
        echo "  Debian/Ubuntu: sudo apt install python3 python3-venv   (Ubuntu 22.04 has 3.10: see the README)" >&2
        echo "  Fedora:        sudo dnf install python3" >&2
        echo "Then run  sh run.sh  again (or choose one with PYTHON=python3.12 sh run.sh)." >&2
        exit 1
    fi
    echo "Installing the requirements into .venv with $PY (first start or updated requirements; a few minutes) ..."
    if ! venv_ok; then
        rm -rf .venv
        if ! "$PY" -m venv .venv; then
            rm -rf .venv
            echo "Could not create the environment. On Debian/Ubuntu install the venv module:" >&2
            echo "  sudo apt install python3-venv     (for a specific version: python3.12-venv)" >&2
            exit 1
        fi
    fi
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
    cp requirements.txt .venv/requirements.installed
fi

if ! .venv/bin/python -c 'import PyQt6.QtWebEngineWidgets, matplotlib, networkx'; then
    echo "The requirements are installed but cannot be loaded (see the message above)." >&2
    echo "On Linux this usually means missing system libraries; see 'Linux system libraries' in the README." >&2
    exit 1
fi
exec .venv/bin/python app.py "$@"
