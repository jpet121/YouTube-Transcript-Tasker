# Start here

You need Python 3.10 or newer and a writable copy of this folder.
You do not need Codex, Claude or an API key to use the menu.

## Try the tool without YouTube

Run `python scripts/demo.py` in this folder. Open the combined file printed by the
command. It contains two fictional transcripts. [See the demo steps](docs/DEMO.md).

## Install for real videos

| Your computer | First command | Then open the menu |
| --- | --- | --- |
| Windows | `"Run Tasker.cmd" setup` in Command Prompt | Double-click `Run Tasker.cmd` |
| Debian/XFCE | `sh "./Run Tasker.sh" setup` | `sh "./Run Tasker.sh"` |
| Another Python environment | `python scripts/tasker.py setup` | `python scripts/tasker.py` |

In PowerShell, use `& ".\Run Tasker.cmd" setup` for the first Windows command.
Setup installs the pinned libraries inside `.runtime/`. It contacts the Python
package index. It does not collect videos. Use **Doctor** to check the installation.
See [Debian setup](docs/DEBIAN.md) if Python or virtual-environment support is missing.

## Make a collection

1. Choose **New collection**. Paste the channel URL.
2. Choose **Specific video URLs**, a range, or **All uploaded Videos**.
3. For a short list, paste one watch URL per line. Press Enter on a blank line to finish.
4. Choose whether completed Live replays are in scope.
5. If old pulls exist, choose archive, delete, keep or cancel. Archive/delete shows an
   exact confirmation token. A blank or different token cancels that action.
6. Review every selected title and the count. Enter `y` only when the list is correct.

Declining the last step saves the selection without requesting captions. You can
resume it later. A range includes every upload from newest through the cutoff title;
choose exact URLs when you want only a few named videos.

## Find your files

On success, the menu prints the delivery folder. `delivery/LATEST.json` also points
to it. Open `Combined transcripts.txt` and `Collection report.csv` in that folder.
Individual files remain in the assemble stage. [See the folder map](docs/ARCHITECTURE.md).

If the tool stops, read the message. Use **Status** to inspect progress and **Resume**
for the same selection. A blocked run is incomplete. [Use the recovery guide](docs/TROUBLESHOOTING.md).

## Use an AI operator

Open this folder in an agent that can read local files and run Python. For example:

```text
Read TASKER.md. I want transcripts for these exact video URLs: [paste links].
Use this channel: [channel URL]. Show the selected titles and exact count first.
Ask how to handle any existing pulls. Then collect, verify and deliver the files.
```

Your agent needs browser tools only if normal caption access fails and you want the
transcript-panel fallback. The folder does not grant browser or account access.
