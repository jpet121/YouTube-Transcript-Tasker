# 02 - Exact selection

## Inputs
stages/01_discover/output/<id>/catalog.json; runs/<id>/request.json; references/FORMATS.md.

## Process
For exact video IDs, select only those channel members in the requested order; reject a missing member. Otherwise match the cutoff title uniquely, including it, or honor explicit all-Videos scope. For range/all scope, deduplicate IDs and append opted-in completed Live replays. For an exact list, include only named eligible replays. Stop on absent or ambiguous boundaries.

## Outputs and completion
selection.json; receipt.json. Done when every selected ID is justified by the saved catalog and request.

Use `scripts/tasker.py stage select --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
