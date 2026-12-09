# 06 - Verified package

## Inputs
stages/05_verify/output/<id>/Verification.json; verified assembly files and receipt.

## Process
Require successful verification. Copy final files, add checksums and delivery manifest, and update delivery/LATEST.json. Leave all intermediate outputs and raw captions inspectable.

## Outputs and completion
Final files under this stage output/<id>/; delivery.json; SHA256SUMS.txt; receipt.json. Done when delivery hashes match and state is complete.

Use `scripts/tasker.py stage deliver --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
