# Try the fictional demo

Use Python 3.10+ without accounts, third-party packages, or internet access.
From the extracted folder, open a terminal and run the following commands.

```sh
cd .tasker
```

```sh
python scripts/demo.py
```

Look for `PASS: 2 of 2 fictional transcripts verified.`
Open the printed combined-file path and its neighboring Collection report.csv.
Find each fresh example under demo-output/; keep that generated directory out of Git.
Optionally choose a new destination:

```sh
python scripts/demo.py --output NEW_FOLDER
```

Choose a nonexistent folder; preserve any existing destination.
Use `python scripts/tasker.py demo` or menu option 7 to create a fictional run in the current workspace.
Treat examples/offline/catalog.json and captions.json as invented teaching fixtures.
Expect automatic keep records to name the system actor rather than inventing a human choice.
Limit conclusions to saved-data mechanics; validate live captions, browser operation, and native desktop behavior separately.
