# Existing pull data, archives and deletion

Before starting a new pull, inspect data list. With no active pull, collection can start normally.
With one, the interactive launcher offers archive, delete this pull, keep or cancel. With multiple,
it offers archive existing pulls, delete ALL active pulls, keep or cancel. Archive/delete shows
the exact run IDs, file count, byte count and a confirmation token. Blank/mismatched confirmation
cancels. Opening the launcher or asking for status never deletes or archives data.

Noninteractive starts with existing data must specify --existing-data keep, archive or delete-all.
Archive/delete also require the exact current plan token. An unattended command stops incomplete
rather than choosing for the user. AI operators must present the choices and obtain the actual
user decision; permission to run a new collection alone is not permission to erase previous pulls.

## Preview, then confirm

```text
python scripts/tasker.py data list
python scripts/tasker.py data plan --action archive --all
python scripts/tasker.py data archive --all --confirm TOKEN_FROM_PLAN --reason "Keep prior pulls before the new collection"
python scripts/tasker.py data plan --action delete --run-id RUN_ID
python scripts/tasker.py data delete --run-id RUN_ID --confirm TOKEN_FROM_PLAN --reason "Remove this duplicate pull"
python scripts/tasker.py data plan --action delete --all
python scripts/tasker.py data delete --all --confirm TOKEN_FROM_PLAN --reason "Clear all active pulls"
python scripts/tasker.py new --channel https://www.youtube.com/@CHANNEL --all --existing-data keep
```

A plan is read-only. A token binds the current workspace, selected runs, file hashes, archive
payloads and relevant state. If data changes between preview and execution, preview again.
--all means all active pulls, never all folders/files on the computer.

## Archive scope and verification

Archive creates one ZIP per selected pull in archives/. It contains that run's request, state,
events, decisions, inputs/overrides/history, stage outputs and delivery reports, associated caption
cache objects, and a historical snapshot of the root decision log when available. Workspace-relative
paths, a manifest, checksums and recovery notes are retained. It is a pull-data archive, not an
installer: program code, installed runtimes and credentials are not copied into it.

All selected archives are verified before any selected active data is removed. This includes archive-all.
An invalid archive leaves active data intact. To inspect an archive later:

```text
python scripts/tasker.py data verify-archive --archive archives/ARCHIVE_NAME.zip
```

For recovery, verify first and inspect/extract into a separate compatible tasker copy, preserving
the recorded paths. Never blindly overwrite current work. The tool does not automatically restore
files or merge a historical root DECISIONS.md over current decisions.

## What is cleared and what remains

Archive and delete clear only the selected active run folders and corresponding stage output
folders. Caption cache objects belonging to selected videos are cleared only when no kept pull
or retained historical attempt needs them. The latest-delivery pointer is repaired to the newest
kept completed delivery, or removed when none remains.

Archives, code, configuration, operating decision history, build checkpoints and data-management
receipts remain. Legacy runs/attempt-history is explicitly listed separately and preserved; it is
not an active pull and is outside --all. Network cooldown metadata remains in effect. Files a user
copied outside this tasker's managed directories are outside cleanup scope.

Delete is permanent for the selected active payloads; it does not secretly make a second archive.
Metadata receipts retain selected IDs, file paths/hashes, the action and its reason so the user can
see what happened. They are not hidden copies of transcript bodies.

## Interruption, locks and recovery

Collection and cleanup use a cooperative workspace lock. Existing run locks also block cleanup.
Linked paths/junctions and paths outside managed data are refused. A stale lock must be inspected
and removed only after its process has stopped.

On Windows, OneDrive may leave an emptied folder marked read-only. Cleanup clears only that
attribute on a validated empty folder inside the confirmed managed scope, then retries removal.
It does not change access-control lists or relax permissions on other paths. Other access errors
remain pending for inspection rather than being reported as successful cleanup.

Once removal begins, an atomic progress journal under data/actions/ records the confirmed plan and
each removed file. A filesystem interruption can leave a partial cleanup, which is reported as pending,
never complete. New collection is blocked until it is resolved. Inspect data list, then use:

```text
python scripts/tasker.py data finish --transaction TRANSACTION_ID --confirm SAVED_TOKEN
```

Fix the reported filesystem lock/permission problem first. Finish rechecks remaining bytes and, for
archive actions, the saved verified archives. It refuses changed/unplanned data rather than deleting
it. Retain the journal and investigate a conflict. Do not treat a partial delete as reversible; use a
verified archive for recovery when one was requested. Cleanup never deletes the tasker's own
program/configuration or previously saved archives.

Finish any pending cleanup before moving/copying the workspace to another location or machine.
Confirmation tokens are bound to the workspace that was previewed. Normal completed pulls and
verified archive files remain portable; native Debian execution still requires testing there.
