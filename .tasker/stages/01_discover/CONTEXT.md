# 01 - Channel catalog

## Inputs
_config/settings.json; runs/<id>/request.json. Read references/FORMATS.md for the catalog schema.

## Process
Enumerate Videos and, if requested, Live with flat metadata extraction. Use an explicit supplied catalog only for snapshot replay. Validate channel and IDs. Preserve newest-first order.

## Outputs and completion
catalog.json; receipt.json. Done when the requested tabs are fully enumerated or an explicit snapshot is validated.

Use `scripts/tasker.py stage discover --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
