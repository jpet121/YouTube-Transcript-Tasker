# Command reference

Use Python 3.10 or newer. `Run Tasker.cmd` and `Run Tasker.sh` forward the same
arguments. [Start here](../START_HERE.md) is the shorter guide for menu users.

## New collection

Choose one scope. These flags cannot be combined with each other:

| Flag | Meaning |
| --- | --- |
| `--video-url URL` | One exact video; repeat the flag to form an ordered list |
| `--through-title "TITLE"` | Every upload from newest through one exact title, inclusive |
| `--all` | All uploaded Videos |

`--channel URL` is required. `--include-live` opts in to completed Live replays.
With exact URLs, only explicitly named eligible replays are selected; unrelated
replays are not appended. Live or upcoming items are not collected.

```text
python scripts/tasker.py new --channel CHANNEL_URL --video-url WATCH_URL --until select
python scripts/tasker.py new --channel CHANNEL_URL --through-title "EXACT TITLE" --until select
python scripts/tasker.py new --channel CHANNEL_URL --all --until select
```

`--until select` saves a review point before caption requests. Inspect the selected
titles/count, then `resume --run-id RUN_ID`. The interactive menu does this review
automatically. Direct CLI commands without `--until` proceed with their explicit scope.
Two-boundary ranges do not have a native from/to flag. Use exact URLs for a short
list, or an explicit verified catalog snapshot for a bounded range.

`--catalog PATH` supplies an explicit catalog snapshot. Its channel must match.
`--offline` uses saved captions only. Neither flag invents a missing caption.
See [examples](EXAMPLES.md) and [artifact formats](../references/FORMATS.md).

## Existing data

When active pulls exist, a noninteractive command must specify `--existing-data`
as `keep`, `archive` or `delete-all`. Archive/delete also requires a current exact
`--confirm` token. Add `--reason "WHY"` to record the actual rationale.
Read [Data management](DATA-MANAGEMENT.md) for previews, preserved data and recovery.

## Continue, inspect or repair

```text
python scripts/tasker.py status --run-id RUN_ID
python scripts/tasker.py resume --run-id RUN_ID
python scripts/tasker.py verify --run-id RUN_ID
python scripts/tasker.py stage assemble --run-id RUN_ID
python scripts/tasker.py stage verify --run-id RUN_ID
python scripts/tasker.py stage deliver --run-id RUN_ID
python scripts/tasker.py import-caption --run-id RUN_ID --file CAPTION_JSON
```

Use a new run for a new scope. Resume preserves the saved request. Explicit stage
reruns retain prior versions and make later stages stale. An override goes in
`runs/RUN_ID/edits/VIDEO_ID.txt`; record its reason before rebuilding the final stages.

`doctor` checks Python and libraries. `setup` installs the pinned requirements into
the workspace's `.runtime/` folder. Neither command collects captions.

## Exit status and completion

| Exit code | Meaning |
| --- | --- |
| `0` | The requested command succeeded; a review-only command may still leave a pending run |
| `1` | Invalid input, integrity error or another failure |
| `2` | Blocked or incomplete work |
| `130` | Terminal interruption |

A collection is complete only when all six stages pass and delivery hashes match.
Status, run state and verification show the actual result. A successful setup or
selection command is not evidence that collection finished.
