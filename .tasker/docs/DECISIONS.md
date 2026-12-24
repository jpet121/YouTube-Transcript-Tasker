# Record and apply decisions

Use root DECISIONS.md for lasting operating choices; use runs/<id>/DECISIONS.md for one pull.
Read applicable logs at start, resume, handoff, and whenever agreement becomes uncertain.
Apply settled authorized choices before the next affected action.
Distinguish proposals, superseded decisions, and unrelated-run notes.
Resolve material meaning conflicts before affected work; continue independent work.
Preserve earlier artifacts, change actual parameters or files, then verify the result.
Treat decision check as a read-only change report, rather than a freeform decision interpreter.

## Record
Use the actual what, why, actor, rejected alternatives, before/after, supersession, and affected files.
Record after applying reviewed file changes so the entry binds observed hashes.
Preserve unknown reasons as Not supplied; avoid inventing personal rationales.
Use --status proposed for unsettled ideas and --supersedes ID for replacements within the same scope.

```text
python scripts/tasker.py decision add --what "Keep English captions as default" --why "The reader needs English material" --actor user
python scripts/tasker.py decision add --run-id RUN_ID --kind correction --what "Correct speaker name" --why "User supplied spelling" --before "Old spelling" --after "Correct spelling" --files runs/RUN_ID/edits/VIDEO_ID.txt
python scripts/tasker.py decision check --run-id RUN_ID
python scripts/tasker.py decision show --run-id RUN_ID
```

Link every affected tracked file with --files; avoid copying whole conversations into rows.
For transcript corrections, save the approved body in edits/ID.txt, then rerun assemble and resume verification/delivery.
Check the corrected body, edited label, provenance, and unchanged original-caption hash.
Start a fresh run for changed scope.

## Investigate changes
Review unexplained byte changes before accepting them as settled requirements.
Keep original caption and output integrity checks authoritative; never bless corruption with a decision row.
Treat a missing legacy baseline as unknown history; establish future tracking on authorized resume.
Review manual log edits against the last checkpoint before reconciling their fingerprints.
Preserve the edited file and acknowledge the actual reason explicitly:

```text
python scripts/tasker.py decision add --kind correction --accept-log-change --what "Accept reviewed manual edit" --why "Actual reason"
```

Add --run-id for run-specific reconciliation.
Treat local hashes as change detection, rather than authenticated authorship.
Consult DATA-MANAGEMENT.md before deleting or archiving run-specific decision history.
