# Debian and XFCE launcher

Copy the complete workspace to Debian, preferably from the portable backup. The
backup excludes machine-specific .runtime files. The folder can be renamed or
placed anywhere you can write; the launcher resolves its own location.

## First use

Install Python and virtual-environment support if they are missing:

```sh
sudo apt install python3 python3-venv
```

Open a terminal inside the copied YouTube Transcript Tasker folder and run:

```sh
sh "./Run Tasker.sh" setup
sh "./Run Tasker.sh"
```

The first command creates .runtime/debian-venv if needed and installs the pinned
requirements into .runtime/deps-linux. It does not install into Debian's system
Python. The second command opens the normal tasker menu. Choose New collection
and supply the new channel, exact video URLs or an explicit range/all scope, and Live preference.
The launcher makes no LLM calls; a browser-capable AI is needed only for that
fallback or for operating the folder by natural-language instructions.

## XFCE file-manager launch

To make the shell launcher executable:

```sh
chmod +x "Run Tasker.sh"
```

When the file manager executes it outside a terminal in a graphical session, it
opens xfce4-terminal for the menu. File-manager settings may instead offer to run
the script or open it as text. Running `sh "./Run Tasker.sh"` from a terminal
always works without changing the executable bit. If xfce4-terminal is unavailable,
the launcher asks you to open a terminal yourself.

## Commands

```sh
sh "./Run Tasker.sh" doctor
sh "./Run Tasker.sh" status
sh "./Run Tasker.sh" resume
sh "./Run Tasker.sh" new --channel 'https://www.youtube.com/@CHANNEL' --all --include-live
```

Arguments, spaces in paths and titles, and the Python runner's exit status are
preserved. The commands work from another directory too when you give the path to
Run Tasker.sh. Python 3.10+ is required; to choose a particular installed version:

```sh
YOUTUBE_TASKER_PYTHON=python3.12 sh "./Run Tasker.sh" setup
```

## Moving between computers

Do not transfer .runtime from Windows. The Linux dependency directory is separate
from Windows' .runtime/deps, and the Debian virtual environment is created locally.
Virtual environments should also be recreated when moving to another Linux machine
or moving a folder containing an existing environment. Use the portable backup, or
rename the existing .runtime/debian-venv directory to preserve it before recreating
the environment with this launcher. Keep runs/, cache/ and stage outputs when you
want to retain the actual work. Browser access must be configured for that AI's
Debian environment; the shell launcher does not supply browser connectors.

## Validation limits

The shell launcher is syntax-checked and exercised with isolated process/terminal
fixtures. Native Debian/XFCE execution is not claimed by the local release checks.
No real YouTube collection is used for these launcher checks.

Official references:
- Debian virtual-environment package: https://packages.debian.org/stable/python3-venv
- Xfce terminal flags: https://docs.xfce.org/apps/xfce4-terminal/command-line
