# Run collections

Run the commands in this guide from the `.tasker` folder. The Windows launcher, Input and Output are one level above it.

For the visible Input/Output workflow, double-click Run Transcripts.cmd on Windows or run `python scripts/desktop.py`.
Read START HERE.txt for the editable request, scope preview and completed reading folders.
Use `python scripts/experience.py publish --run-id ID --output-folder Output` to expose a verified saved delivery without recollecting captions.
The existing commands below retain exact-video, bounded-range and other advanced selection controls.

Open Run Tasker.cmd on Windows or Run Tasker.sh on Debian/XFCE.
Read DEBIAN.md for first-use setup.
For agent operation, request an initial read of the absolute TASKER.md path.

## Choose scope
- Specify repeated --video-url values for exact watch URLs or youtu.be links, preserving order.
- Specify repeated --video-id values for exact named membership in the requested order.
- Specify --from-title and --through-title for an inclusive first-to-last range.
- Specify --through-title alone for newest through the exact cutoff.
- Specify --all for the saved catalog's Videos; add --include-live for completed Live replays.
- For named lists, use --include-live only to permit explicitly named completed replays; avoid appending unrequested items.
- Treat a supplied --catalog PATH as a snapshot, rather than the live channel's current inventory.
- Use --until select to save a preview before captions.
- Use --review-selection to request confirmation on new or resume.
- Resume the saved scope explicitly after declining a preview; start a fresh run for different scope.
- Read DATA-MANAGEMENT.md before choosing how to handle existing pulls.

## Commands

After collection, [review caption gaps](GAP-RECOVERY.md) before quoting a passage.
Prefix commands with the available Python executable, or pass their arguments to the launcher.
Use absolute launcher paths when working outside this folder.

```text
python scripts/tasker.py doctor
python scripts/tasker.py setup
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --video-url https://youtu.be/VIDEO_ID_01 --video-url https://youtu.be/VIDEO_ID_02 --review-selection
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --through-title "Exact last title" --include-live
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --from-title "First title" --through-title "Last title" --review-selection
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --video-id VIDEO_ID_01 --video-id VIDEO_ID_02 --review-selection
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --all --until select
python scripts/tasker.py status
python scripts/tasker.py resume --run-id RUN_ID
python scripts/tasker.py stage assemble --run-id RUN_ID
python scripts/tasker.py verify --run-id RUN_ID
python scripts/tasker.py import-caption --run-id RUN_ID --file captions.json
python scripts/tasker.py demo
```

Prefer new for fresh requests; retain start only for legacy command compatibility.
Use --offline to restrict collection to saved captions.
Consult LAUNCH-TROUBLESHOOTING.md for host rejection before Python starts.

## Correct text
Place the complete approved transcript body in runs/<id>/edits/<video-id>.txt.
Record its actual reason and affected file using DECISIONS.md.
Rerun assemble, verify, and deliver after assembly changes.
Inspect the edited label and provenance while preserving original captions and history.
Explicitly rerun the owning stage after reviewing any other changed stage output.

## Locate results
Read status and runs/<id>/state.json to locate progress.
Follow delivery/LATEST.json to the verified delivery folder.
Open its combined text, CSV, verification, provenance, and hashes.
Find individual transcripts in stages/04_assemble/output/<id>/individual/.
For missing captions, follow stages/03_collect/output/<id>/partial/LATEST.json to incomplete diagnostics.
Use the verified delivery after a successful resume supersedes those diagnostics.
Interpret exit 0 as success, 1 as a runtime/input-data error, and 2 as blocked/incomplete or invalid CLI syntax.
