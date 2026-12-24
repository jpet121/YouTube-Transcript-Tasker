# 04 - Readable document

## Inputs
stages/02_select/output/<id>/selection.json; stages/03_collect/output/<id>/captions/; optional runs/<id>/edits/<video-id>.txt; references/FORMATS.md.

## Process
Keep selection order. Add title, source link, type, and caption source above each transcript. Apply explicit text overrides with an edited label and recorded hash. Preserve all caption words, normalizing whitespace only. Show missing items explicitly.

## Outputs and completion
Combined transcripts.txt; individual/<id>.txt; Collection report.csv; provenance.json; receipt.json. Done when every selected item has a documented representation.

Use `scripts/tasker.py stage assemble --run-id ID` for an explicit single-stage rerun.
Per-run files go in this stage's output/<run-id>/ directory.
