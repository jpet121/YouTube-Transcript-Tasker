# Manage saved pulls

Inspect data list before starting another pull.
Choose archive, delete, keep, or cancel when active pulls exist.
For agent operation, obtain the actual user's choice before archive or deletion.
Treat permission for a new collection separately from permission to erase previous pulls.
Use --existing-data keep, archive, or delete-all for noninteractive starts with existing data.
Preview archive/deletion and supply its exact current token.
Replan after any relevant data change; treat blank or mismatched confirmation as cancellation.
Interpret --all as all active pulls within this workspace.

## Preview and execute
```text
python scripts/tasker.py data list
python scripts/tasker.py data plan --action archive --all
python scripts/tasker.py data archive --all --confirm TOKEN --reason "Keep prior pulls before collecting"
python scripts/tasker.py data plan --action delete --run-id RUN_ID
python scripts/tasker.py data delete --run-id RUN_ID --confirm TOKEN --reason "Remove duplicate pull"
python scripts/tasker.py data plan --action delete --all
python scripts/tasker.py data delete --all --confirm TOKEN --reason "Clear active pulls"
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --all --existing-data keep
```

Inspect the displayed workspace, run IDs, file count, bytes, and token before confirming.
Treat delete as permanent removal of selected payloads; retain verified archives when recovery matters.
Expect metadata receipts to preserve paths, hashes, action, and reason rather than transcript bodies.

## Inspect archives and scope
Verify saved archives before recovery:

```text
python scripts/tasker.py data verify-archive --archive archives/ARCHIVE_NAME.zip
```

Extract into a separate compatible tasker copy, preserving recorded paths.
Avoid overwriting current work or merging historical root decisions blindly.
Expect one archive per selected pull, including run inputs, history, outputs, captions, decisions, checksums, and recovery notes.
Treat archives as pull-data backups, rather than installers or runtime copies.
Keep archives, code, configuration, root decisions, checkpoints, receipts, and cooldown metadata during active-pull cleanup.
Preserve runs/attempt-history and caption caches needed by kept pulls or historical attempts.
Inspect delivery/LATEST.json after cleanup to locate the newest kept completed delivery.
Manage copies outside tasker directories separately.

## Recover interruptions
Inspect locks before removing them; confirm their processes have stopped.
Keep managed paths free of symlinks and junctions.
For Windows filesystem errors, inspect the reported path and permissions.
Expect retries to clear only read-only attributes on validated empty managed folders.
Resolve pending cleanup before starting another collection or moving the workspace.
Inspect data list and the atomic journal under data/actions/.
Fix the reported lock or permission problem, then resume with the saved token:

```text
python scripts/tasker.py data finish --transaction TRANSACTION_ID --confirm SAVED_TOKEN
```

Investigate changed bytes, new unplanned files, or invalid archives before retrying.
Preserve the pending journal when conflicts remain.
Recover from a verified archive when available; avoid treating partial deletion as reversible.
Keep completed pulls and verified archives portable; recreate machine runtimes after moving.
