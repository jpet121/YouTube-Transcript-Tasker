# Try the offline demo

The demo shows the whole workflow before you install network libraries or collect
real captions. All example text and video records are fictional.

## Run

From the repository folder:

```sh
python scripts/demo.py
```

Expected first line:

```text
PASS: 2 of 2 fictional transcripts verified. No network requests were made.
```

The next line gives the combined file to open. Its folder is under
`demo-output/<unique-id>/`. It is a separate workspace. Existing demo folders are
never overwritten. You can choose a new location with `--output NEW_FOLDER`.

## Inspect

Open `Combined transcripts.txt`. It has two titled sections, source URL fields and
the synthetic caption source label. Open `Collection report.csv` beside it. Both
rows should have status `ok`. `Verification.json` should report `ok: true` and
`selected: 2`.

The fixture URLs are identifiers for the example, not real source claims. The demo
reads the local example catalog and uses `--offline`; it does not fetch those URLs.

## Repeat or remove

Run the same command again to create another isolated demo. To remove a demo, close
its files and delete only the folder printed as **Workspace**. Your normal tasker
data stays outside that workspace. `demo-output/` is ignored by Git and excluded
from release packages.
