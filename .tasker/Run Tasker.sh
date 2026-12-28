#!/bin/sh
# Debian/XFCE launcher. All paths are relative to this file; spaces are supported.
set -eu

TASKER_DIR=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)

# A desktop launch needs a terminal for input. CLI commands remain pipe-friendly.
if [ "$#" -eq 0 ] && [ ! -t 0 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    if command -v xfce4-terminal >/dev/null 2>&1; then
        exec xfce4-terminal --disable-server --hold \
            --title="YouTube Transcript Tasker" --working-directory="$TASKER_DIR" \
            --execute /bin/sh "$TASKER_DIR/Run Tasker.sh"
    fi
    printf '%s\n' 'Open a terminal in this folder and run: sh "./Run Tasker.sh"' >&2
    exit 1
fi

if [ ! -f "$TASKER_DIR/scripts/tasker.py" ]; then
    printf '%s\n' 'Keep Run Tasker.sh inside the complete YouTube Transcript Tasker folder.' \
        'The required scripts/tasker.py file is missing.' >&2
    exit 1
fi

PYTHON_CMD=${YOUTUBE_TASKER_PYTHON:-python3}
if ! command -v "$PYTHON_CMD" >/dev/null 2>&1; then
    printf '%s\n' 'Python 3.10 or newer is required.' \
        'On Debian, install it with: sudo apt install python3 python3-venv' >&2
    exit 1
fi
if ! "$PYTHON_CMD" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    printf '%s\n' 'Python 3.10 or newer is required; this Python is older or could not run.' >&2
    exit 1
fi

if [ "${1:-}" = setup ] && [ -f "$TASKER_DIR/scripts/desktop.py" ]; then
    exec "$PYTHON_CMD" -B "$TASKER_DIR/scripts/desktop.py" setup
fi

VENV_DIR="$TASKER_DIR/.runtime/debian-venv"
if [ ! -x "$VENV_DIR/bin/python" ]; then
    printf '%s\n' 'Creating the tasker-local Debian Python environment...'
    if ! "$PYTHON_CMD" -m venv "$VENV_DIR"; then
        printf '%s\n' 'Virtual environment creation failed.' \
            'On Debian, install venv support with: sudo apt install python3-venv' \
            'Then rerun this launcher.' >&2
        exit 1
    fi
fi
if ! "$VENV_DIR/bin/python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    printf '%s\n' 'The saved Debian environment could not run. Recreate it on this machine.' \
        'See docs/DEBIAN.md for portable-copy and setup instructions.' >&2
    exit 1
fi

exec "$VENV_DIR/bin/python" "$TASKER_DIR/scripts/tasker.py" "$@"
