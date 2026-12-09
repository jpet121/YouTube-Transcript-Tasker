# YouTube Transcript Tasker

**Choose your videos. Keep the words, sources and proof in one folder.**

When I use a video series to learn something, I usually have a question in mind.
I want to understand an idea well enough to use it in a build, a workflow or daily
life. Watching every video, pausing and taking notes takes time.

I built this tool so I could collect a series once and return to it with better
questions. It collects existing captions into combined and individual files, with
source links and a checked collection report. I can then use AI to compare examples,
find recurring principles and surface details I might miss while watching.

Collection and analysis are separate. The tasker preserves the source material;
it does not generate the analysis. I keep the captions and links so I can check an
interpretation or watch a demonstration when the visuals matter.

[Start here](START_HERE.md) · [Try the offline demo](docs/DEMO.md) ·
[Commands](docs/RUNNING.md) · [Verification](docs/VERIFICATION.md) ·
[Privacy and limits](docs/PRIVACY.md) · [CI results](https://github.com/jpet121/YouTube-Transcript-Tasker/actions/workflows/ci.yml)

[Why folders, and how I learn from the files](docs/LEARNING-WORKFLOW.md)

## Get a first result

Install Python 3.10 or newer. Open a terminal in this folder and run:

```sh
python scripts/demo.py
```

Expected result: `PASS: 2 of 2 fictional transcripts verified.` The command prints
the file to open. This demo needs no account, API key, package install or network
access. Its caption text is synthetic. It does not use anyone's collected videos.

For real videos, follow [Start here](START_HERE.md). Windows and Debian/XFCE launchers
provide a menu. The menu shows the chosen titles and count before it requests captions.

## What you control

| Your task | Control | Result |
| --- | --- | --- |
| Read a short list | Paste exact watch URLs | Only those videos, in your order |
| Read a channel range | Choose newest through an exact title | An inclusive range you can review |
| Collect all uploads | Select All Videos explicitly | The channel's Videos list |
| Include recorded live videos | Opt in to completed Live replays | Live or upcoming streams stay excluded |
| Start another pull | Archive, delete, keep or cancel | Previous work gets an explicit choice |
| Correct a name or other text | Add an override and a decision | Original captions remain unchanged |

If a title, count or scope is unclear, resolve it before collection. Two links do
not silently become every upload between them. Exact URL selection checks channel
membership and refuses missing or duplicate inputs.

### Keep control of previous collections

- **Archive:** Create and verify a ZIP for each selected pull before clearing its active data.
- **Delete:** Permanently clear a selected pull, or explicitly clear all active pulls.
- **Keep:** Retain existing pulls alongside the new collection.
- **Cancel:** Stop the new pull and leave the existing data alone.

Archive/delete requires confirmation tied to the previewed scope. Existing archives,
program files and workspace decision history remain protected. Copies saved outside
the managed folders are separate. A stopped collection or partial cleanup stays
incomplete until the required work and checks finish. See [the human controls](docs/HUMAN-FIRST.md).

## Why use folders and files with a chat?

I can describe the work in chat. The folder retains the selected videos, requirements,
decisions, original captions, progress and checked results. A later chat or another
compatible agent can inspect those files instead of reconstructing the work from memory.

The files are portable. Tool access is environment-specific: another agent still needs
filesystem access, Python and any browser tools required for the fallback. Copying the
folder does not grant permissions or guarantee identical behavior from every model.

### Potential token savings

Clear file routing can let AI read only what the current step needs. Saved decisions
and checkpoints can reduce repeated explanations, retries and reconstruction across
chats. Scripts perform repetitive operations while AI handles interpretation and judgment.
Savings depend on what the agent actually loads; placing everything in a folder does
not itself reduce token use. This project claims no fixed savings percentage.

## What this demonstrates

This is a folder-first Python workflow with six stages and explicit artifact checks.
It shows requirements-driven scope, recoverable work, source traceability and human
control. It needs no web app, cloud database or paid AI account.

```mermaid
flowchart LR
  A[Choose scope] --> B[Review titles and count]
  B --> C[Collect existing captions]
  C --> D[Assemble readable files]
  D --> E[Verify words and hashes]
  E --> F[Deliver files and report]
```

- Each run has its own request, saved state and source captions.
- Missing captions stop completion and remain visible in the collection report.
- Resume checks prior stage receipts. Changed inputs or outputs need explicit repair.
- Archives verify before active data is removed. Interrupted cleanup stays pending.
- Scoped decisions record changes and reasons; a note cannot override failed checks.
- An optional AI operator can follow `TASKER.md`. Python performs the repeatable work;
  it is not a connector required merely to let an AI read a folder.

## Boundaries

The tool retrieves existing captions; it does not transcribe audio or download media.
YouTube can block requests or offer no transcript. A browser-capable operator can use
the normal transcript panel and the supported import path. The standalone launcher
does not automate a browser. No proxy rotation or access bypass is included.

Caption errors can remain. Timing checks detect obvious truncation, but do not prove
that every spoken word was captioned. Review important quotes against the source.

## Explore or contribute

[Architecture](docs/ARCHITECTURE.md) · [Run examples](docs/EXAMPLES.md) ·
[Data controls](docs/DATA-MANAGEMENT.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE)

Public tests and the demo use synthetic data. Runtime data is ignored by Git and
excluded by an allowlist-based release packager. See the recorded checks in
[Verification](docs/VERIFICATION.md), including platform limits and CI results.

Human guides use plain language informed by ASD-STE100. The
[editorial review](docs/editorial-review.md) states its local checklist and limits.
This project does not claim ASD-STE100 certification.

Keywords: YouTube transcripts, existing captions, Python CLI, folder-first workflow,
human review, learning from transcripts, reusable context, batch collection, provenance,
resumable automation, Windows, Debian.
