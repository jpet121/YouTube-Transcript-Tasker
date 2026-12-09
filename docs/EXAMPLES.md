# Choose the result you need

Run these commands from the repository folder. Replace the uppercase placeholders.
`python` means your Python 3.10+ executable. The launchers accept the same arguments.

| Goal | Use | Expected result |
| --- | --- | --- |
| See a safe example | `python scripts/demo.py` | Two synthetic transcripts and verified output |
| Check setup | `python scripts/tasker.py doctor` | Python and library availability |
| Collect a named list | Repeat `--video-url URL` | Exactly those IDs, in your order |
| Review a channel range | `--through-title "EXACT TITLE" --until select` | Saved list; no caption requests |
| Continue the same scope | `resume --run-id RUN_ID` | Reuses only checked saved progress |
| Inspect without continuing | `status --run-id RUN_ID` | State and unexplained decision changes |
| Check final files | `verify --run-id RUN_ID` | Counts, missing items and integrity checks |

## Two exact videos

```sh
python scripts/tasker.py new --channel "https://www.youtube.com/@CHANNEL" --video-url "https://youtu.be/VIDEO_ID_1" --video-url "https://youtu.be/VIDEO_ID_2" --until select
```

The IDs must be valid 11-character video IDs. Supply actual URLs, not the placeholders
above. Playback timestamps are ignored; the full transcript is in scope. A missing
channel member or duplicate URL is an error, not permission to collect more videos.

## Every upload from newest through a title

```sh
python scripts/tasker.py new --channel "https://www.youtube.com/@CHANNEL" --through-title "EXACT OLDEST INCLUDED TITLE" --until select
```

This is a contiguous channel range, not a named list. Check the saved selection
before `resume`. Add `--include-live` only when completed Live replays are wanted.

## Existing pulls

Noninteractive use must supply an existing-data policy when active pulls exist.
Use `--existing-data keep` to retain them. Preview archive/delete with `data plan`,
then confirm the exact token. [Read the data controls](DATA-MANAGEMENT.md) first.

## Correct text without changing the source

Place the complete edited body in `runs/RUN_ID/edits/VIDEO_ID.txt`. Record the actual
reason with `decision add --kind correction --run-id RUN_ID --files ...`.
Then explicitly rerun `assemble`, `verify` and `deliver` in that order. The output
labels the override. Raw captions remain available for comparison.
