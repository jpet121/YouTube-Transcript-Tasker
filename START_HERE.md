# Start here

Use Python 3.10+ and a writable source copy.
Try `python scripts/demo.py` first; follow [Demo](docs/DEMO.md) to find the fictional output.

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
