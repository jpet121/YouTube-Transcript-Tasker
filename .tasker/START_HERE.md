# Start here

Run the commands in this guide from the `.tasker` folder. The Windows launcher, Input and Output are one level above it.

Use Python 3.10+ and a writable source copy.
Try `python scripts/demo.py` first; follow [Demo](docs/DEMO.md) to find the fictional output.

## Use Input and Output on Windows

1. Extract the complete source folder and double-click **Run Transcripts.cmd**.
2. Choose **1** and fill in **Input/Collection request.txt**; save it before returning to the menu.
3. Choose **2**; review the requested range, then the selected titles and count before caption requests.
4. Open **Output** for the verified transcript and report files.

Read [the simple instructions](<START HERE.txt>) for range semantics, Live replays and recovery.
The blank request never silently selects all uploads.
Use the menu's Resume option for the same interrupted selection.
Use Recover completed output after interrupted publication or to expose a verified saved delivery.
Existing Collections copies and edited reading files are preserved.
Blocked work leaves a visible Needs attention note in Output; use the normal browser fallback when required.

The existing menu and CLI below retain exact URLs, IDs and bounded-range selection.
Their technical deliveries remain available; the new launcher publishes reading copies through the same verification gates.

## Set up live collection

| Environment | Setup | Open menu |
| --- | --- | --- |
| Windows Command Prompt | "Run Tasker.cmd" setup | Double-click Run Tasker.cmd |
| Windows PowerShell | & ".\Run Tasker.cmd" setup | & ".\Run Tasker.cmd" |
| Debian/XFCE | sh "./Run Tasker.sh" setup | sh "./Run Tasker.sh" |
| Another Python environment | python scripts/tasker.py setup | python scripts/tasker.py |

Use Doctor to check the interpreter and installed dependencies.
Read [Debian setup](docs/DEBIAN.md) before configuring that environment.

## Collect

1. Choose New collection and enter the channel URL.
2. Choose exact URLs, newest-through, all Videos, a bounded range, or exact IDs.
3. For URLs, enter one per line; finish with a blank line.
4. Choose whether completed Live replays belong in scope.
5. Choose archive, delete, keep, or cancel when previous pulls exist.
6. Inspect the displayed cleanup scope and token before archive or deletion.
7. Review every selected title and count; confirm only the intended membership.

Decline collection to retain a preview without requesting captions.
Use Resume for the same saved scope; create a new run for changed membership.
Follow [data management](docs/DATA-MANAGEMENT.md) for exact cleanup and interruption recovery.

## Find existing results

Choose Status to locate the latest run and progress.
Choose Verify latest run to check saved output.
Open delivery/LATEST.json and follow its directory path.
Open Combined transcripts.txt and Collection report.csv there.
Find individual transcripts under stages/04_assemble/output/<id>/individual/.
Use [Running](docs/RUNNING.md) for incomplete diagnostics and [Troubleshooting](docs/TROUBLESHOOTING.md) for recovery.

## Use an agent

Open this folder with a filesystem-capable agent and request:

```text
Read TASKER.md. Collect these exact video URLs: [links], from this channel: [URL].
Show titles and count first. Ask how to handle existing pulls. Verify and deliver the agreed selection.
```

Read [Decisions](docs/DECISIONS.md) before changing settled choices.
Configure browser tools separately when using the transcript-panel fallback.
