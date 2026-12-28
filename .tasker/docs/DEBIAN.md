# Use Debian and XFCE

Copy the portable workspace to a writable location.
Install missing Python and virtual-environment support through your normal system process:

```sh
sudo apt install python3 python3-venv
```

Open a terminal in the hidden `.tasker` folder. Setup can bootstrap pip from a checksum-verified PyPI wheel if ensurepip is missing.

```sh
sh "./Run Tasker.sh" setup
sh "./Run Tasker.sh"
```

Use setup to create .runtime/debian-venv and install pinned requirements in .runtime/deps-linux.
Choose New collection and follow START_HERE.md.
Use a browser-capable agent only when browser collection or natural-language operation requires one.

## Launch from XFCE
Optionally enable file-manager execution:

```sh
chmod +x "Run Tasker.sh"
```

Choose execution rather than text editing in the file manager.
Use xfce4-terminal for graphical menu launch; open a terminal manually when unavailable.
Use sh directly without changing executable permissions.

## Run commands
```sh
sh "./Run Tasker.sh" doctor
sh "./Run Tasker.sh" status
sh "./Run Tasker.sh" resume
sh "./Run Tasker.sh" new --channel 'https://www.youtube.com/@CHANNEL' --all --include-live
YOUTUBE_TASKER_PYTHON=python3.12 sh "./Run Tasker.sh" setup
```

Give an absolute launcher path when running from another directory.
Use Python 3.10+; select a particular interpreter through YOUTUBE_TASKER_PYTHON.

## Move between computers
Recreate .runtime locally; avoid transferring Windows dependencies or existing virtual environments.
Preserve an old environment by renaming its directory before setup when needed.
Keep runs/, cache/, and stage outputs to retain actual work.
Configure browser connectors in the destination agent environment.
Finish pending cleanup before moving; consult DATA-MANAGEMENT.md.

## Respect evidence limits
Credit isolated shell/process/terminal fixtures only within their scope.
Validate natively on Debian/XFCE before claiming native operation; consult KNOWN_LIMITS.md.
Consult official package and terminal documentation when diagnosing setup:
- https://packages.debian.org/stable/python3-venv
- https://docs.xfce.org/apps/xfce4-terminal/command-line
