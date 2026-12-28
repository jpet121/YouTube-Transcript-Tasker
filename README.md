# YouTube Transcript Tasker

Save a channel’s captions in one searchable text file. Each transcript includes its video link, and a CSV report shows which videos you collected.

**[Download Tasker for Windows or Linux](https://github.com/jpet121/YouTube-Transcript-Tasker/archive/refs/heads/main.zip)** · [Offline demo](.tasker/docs/DEMO.md) · [Troubleshooting](.tasker/docs/TROUBLESHOOTING.md)

## Start a collection

Install [Python 3.10 or newer](https://www.python.org/downloads/) and extract the entire ZIP. Keep the hidden `.tasker` folder in place.

| Windows | Linux |
| --- | --- |
| Double-click **Run Transcripts.cmd** | In the extracted folder, run `python3 -B .tasker/scripts/desktop.py` |

On Linux, the first collection offers to install the pinned libraries locally. For unattended setup, run `python3 -B .tasker/scripts/desktop.py setup` first. Check both libraries with `python3 -B .tasker/scripts/desktop.py doctor`. Setup uses a private virtual environment. If Python lacks ensurepip, it downloads and verifies a pinned pip wheel from PyPI.

1. Choose **1** to edit `Input/Collection request.txt`. Paste the channel URL and save your selection.
2. Choose **2** to review the video titles and count. Confirm when the list looks right.
3. Open **Output** to find `Transcripts.txt` and `Collection report.csv`.

**Through title** includes every upload from the newest through the title you enter. For **all videos**, leave the last title blank. To collect only specific links, use the [video selection guide](.tasker/docs/RUNNING.md).

## If a collection stops

Choose **Resume incomplete collection** to continue the saved selection. If YouTube blocks captions, open the **Needs attention** note in **Output**. Tasker uses existing captions and cannot transcribe missing audio.

[Setup and recovery](.tasker/START_HERE.md) · [Privacy](.tasker/docs/PRIVACY.md) · [Third-party notices](.tasker/THIRD_PARTY_NOTICES.md) · [MIT license](LICENSE)
