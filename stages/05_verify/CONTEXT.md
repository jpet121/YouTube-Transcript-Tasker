# 05 - Scope and integrity

## Inputs
01-04 stage receipts and output for this run; runs/<id>/request.json; references/FORMATS.md.

## Process
Recompute the approved selection and hashes. Compare every rendered transcript against original captions or its explicit override. Check order, counts, unique URLs, timing coverage, and missing IDs. Reject tampering and unexplained changes.

## Outputs and completion
Verification.json; receipt.json. Pass only when all selected items exist and all checks pass. Never label a partial run complete.

Use `scripts/tasker.py stage verify --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
