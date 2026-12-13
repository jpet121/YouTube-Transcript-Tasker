# 03 - Original captions

## Inputs
stages/02_select/output/<id>/selection.json; runs/<id>/request.json; verified shared caption cache.

## Process
Read only selected video IDs. Save original English caption segments and their hashes after every success. Reuse only integrity-checked captions. On block or unavailable captions preserve report.json and run state. Consult docs/BROWSER-FALLBACK.md for the normal browser branch.

## Outputs and completion
captions/<id>.json; report.json; receipt.json only when every selected item is covered. Missing captions mean blocked/incomplete.
On missing items, write incomplete combined/CSV/provenance/available individual previews under this stage's partial/<version>/.
Withhold the completion receipt and assembly; follow partial/LATEST.json for the newest diagnostic.
Preserve prior versions; after successful resume mark the pointer superseded and
use the later verified delivery. No stale individual inventory is reused.

Use `scripts/tasker.py stage collect --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
