# Your data and the public repository

This public source tree contains code, guides, defaults and fictional examples.
It contains no collected transcripts, personal requests, pull history, archives,
private checkpoints, credentials, screenshots or attached papers.

## During normal use

Your working data stays in the local folders listed in [Architecture](../CONTEXT.md).
Input/Collection request.txt is editable local input; source packages require its channel and title to remain blank.
Output/ and legacy Collections/ contain private reading copies; only Output/README.txt belongs in the public source allowlist.
It can include full captions, channel and video URLs, decisions, edits and history.
If the folder is inside a sync service, that service can copy these files elsewhere.

For live collection, the tool contacts YouTube through `yt-dlp` and
`youtube-transcript-api`. Setup contacts the Python package index. The offline demo
does neither. There is no built-in analytics service or LLM API call. If you use an
AI operator, that client's data handling also applies; this project cannot control it.

## Before sharing

The release packager uses `scripts/PUBLIC_FILES.json`. It copies only those reviewed files.
It refuses known runtime locations, links that escape the source tree, and common
secret patterns. It never copies a working folder wholesale. The check is a guard,
not proof that arbitrary future text contains no sensitive information.

```sh
python scripts/check_public.py
python scripts/package_release.py
```

Git ignore rules exclude runtime data, including the root decision log. They do
not remove a file that was committed in the past. Start a public repo from this clean
tree. Review `git status` and staged files before each push. Do not upload your used
Desktop workspace or a ZIP of it.

## Data choices

Archive creates verified per-run ZIPs before clearing active data. Delete permanently
clears the confirmed active payloads. Shared data-management receipts and archives
remain. Read [Data management](DATA-MANAGEMENT.md) for exact scope and recovery.
The software license covers the program. It does not grant rights to someone else's
caption or video content. Use content you are allowed to collect and share.
