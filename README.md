# YouTube Transcript Tasker

**Choose your videos. Keep the words, sources and proof in one folder.**

You have several videos to read, compare or cite. Copying each transcript by hand
takes time. This tool collects existing captions and produces a combined text file,
one file per video, and a checked collection report.

[Start here](START_HERE.md) · [Try the offline demo](docs/DEMO.md) ·
[Commands](docs/RUNNING.md) · [Verification](docs/VERIFICATION.md) ·
[Privacy and limits](docs/PRIVACY.md) · [CI results](https://github.com/jpet121/YouTube-Transcript-Tasker/actions/workflows/ci.yml)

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
human review, batch collection, provenance, resumable automation, Windows, Debian.
