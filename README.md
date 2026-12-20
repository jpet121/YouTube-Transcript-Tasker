# YouTube Transcript Tasker

Collect YouTube transcripts in batches, keep source links and resume interrupted work without starting over.

**Who it helps**

Researchers who review video captions.

## Why it matters

A long list of videos makes it hard to track what you collected.

Saved progress and source links let you check each transcript against its video.

## Quick start

Use Python and the [offline demo](docs/DEMO.md).

1. Open a terminal in the project folder.
2. Run `python scripts/demo.py`.

**Expected result**

You can inspect sample output before collecting live captions.

## Limits

Caption errors can change meaning. Check key claims against the video.

## Help

See [commands](docs/RUNNING.md) for the available options.

[Start here](START_HERE.md) · [Desktop instructions](<START HERE.txt>) · [Offline demo](docs/DEMO.md) · [Commands](docs/RUNNING.md)

## Use the visible Desktop launcher

[Download the latest source ZIP](https://github.com/jpet121/YouTube-Transcript-Tasker/archive/refs/heads/main.zip), extract the complete folder, and install Python 3.10+.

1. Double-click **Run Transcripts.cmd** on Windows.
2. Choose **1** to edit **Input/Collection request.txt**, then save it.
3. Choose **2** to start; review the channel, selected titles and count before collecting.
4. Find verified **Transcripts.txt** and **Collection report.csv** inside **Output**.

The Input request supports newest-through-title ranges or an explicit all-videos selection, with optional completed Live replays.
The launcher also resumes interrupted collections and recovers completed reading copies.
It offers local dependency setup when needed; no AI account or API key is required.
Missing or blocked captions leave a visible next-step note in Output.
The browser fallback still requires a browser-capable operator.

The download contains a blank request and an Output placeholder, with no personal transcripts or run history.
Existing Collections reading files stay intact; publication refuses edited or unrecognized destinations.
Keep the complete extracted folder together.

## Try a first result

Install Python 3.10+, clone or download this source tree, and run:

```sh
python scripts/demo.py
```

Look for `PASS: 2 of 2 fictional transcripts verified.`
Open the printed combined-file path.
Use this invented example without network requests, dependency setup, or private collections.
Read [Demo](docs/DEMO.md) before choosing an output directory.

## Choose your scope

| Task | Control |
| --- | --- |
| Select a named list | Repeat exact --video-url URLs or --video-id IDs, preserving order |
| Select newest through a title | Supply --through-title |
| Select a bounded range | Supply --from-title and --through-title |
| Collect all Videos | Choose --all explicitly |
| Include completed Live replays | Add --include-live |
| Preview before captions | Use --until select or --review-selection |
| Start another pull | Choose archive, delete, keep, or cancel |
| Correct wording | Save an override and record its decision; retain original captions |

Use the existing Run Tasker.cmd menu for exact URLs, IDs and bounded ranges on Windows.
Use Run Tasker.sh on Linux, or `python scripts/desktop.py` for the Input/Output interface.
Follow [Start here](START_HERE.md) for setup and existing-collection discovery.
Review every selected title and count before collecting.
Read [data management](docs/DATA-MANAGEMENT.md) before archiving or deleting saved work.

## Continue and learn

Follow [the learning workflow](docs/LEARNING-WORKFLOW.md) to compare ideas across collected material.
Read TASKER.md, applicable decisions, and saved state when switching chats or agents.
Use [CONTEXT.md](CONTEXT.md) for file routing and [the ICM reference](references/ICM-ADAPTATION.md) for architecture.
Load only relevant stage inputs; treat token savings as conditional rather than measured or guaranteed.
Provide each agent's own filesystem, Python, and browser capabilities where required.

## Check boundaries

Retrieve existing captions rather than transcribing audio or downloading media.
Expect missing captions or request restrictions; follow [recovery](docs/TROUBLESHOOTING.md) and [browser fallback](docs/BROWSER-FALLBACK.md).
Keep incomplete work visible; inspect verification before reporting completion.
Check important quotes against videos because caption checks cannot establish spoken-word completeness.
Read [privacy](docs/PRIVACY.md), [known limits](KNOWN_LIMITS.md), and [verification](docs/VERIFICATION.md) before broader claims.

## Maintain or share

Follow [maintenance](docs/MAINTENANCE.md), [contributing](CONTRIBUTING.md), and [release preparation](docs/RELEASING.md).
Keep runtime data outside Git; package only reviewed PUBLIC_FILES.json entries.
Retain the [MIT license](LICENSE), [third-party notices](THIRD_PARTY_NOTICES.md), and [security guidance](SECURITY.md).
Use plain language inspired by ASD-STE100 without claiming certification or a controlled-dictionary audit.
Inspect the exact commit's [CI results](https://github.com/jpet121/YouTube-Transcript-Tasker/actions/workflows/ci.yml).
