# 02 - Exact selection

## Inputs
stages/01_discover/output/<id>/catalog.json; runs/<id>/request.json; references/FORMATS.md.

## Process
Honor exactly one scope mode from references/FORMATS.md.
Reject unknown/duplicate named IDs, missing/duplicate/reversed
endpoints and empty selections. Exclude Shorts, deduplicate IDs and append requested
completed Live replays; list upcoming/live exclusions. Print every actual selected
title/ID and count before any caption request. Ask to continue in the menu; preserve declined selections for explicit resume.
Never expand a named set into a range.

## Outputs and completion
selection.json; receipt.json. Done when every selected ID is justified by the saved catalog and request.

Use `scripts/tasker.py stage select --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
