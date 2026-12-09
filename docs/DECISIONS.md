# Decisions and visible changes

DECISIONS.md at the workspace root is for lasting operating choices. runs/<id>/DECISIONS.md
is for one pull's scope, selection interpretation, transcript corrections and other material
choices. Read the applicable logs at session start, resume/context handoff and whenever an
agreement is uncertain. These files preserve the what and the why outside the chat; they
do not guarantee model adherence or replace actual output verification.

## Record a material choice or correction

Use the same Python/launcher prefix as the other tasker commands:

```text
python scripts/tasker.py decision add --what "Keep English captions as the default" --why "The reader needs English material" --actor user
python scripts/tasker.py decision add --run-id RUN_ID --kind correction --what "Correct the speaker's name" --why "User supplied the proper spelling" --before "Old spelling" --after "Correct spelling" --rejected "Changing the raw caption was ruled out because originals must be preserved" --files runs/RUN_ID/edits/VIDEO_ID.txt
python scripts/tasker.py decision check --run-id RUN_ID
python scripts/tasker.py decision show --run-id RUN_ID
```

For an actual file change, record after applying the reviewed change so the entry binds the
observed old/new hashes. Specify every affected tracked file with --files. Run-level tracking
covers the request, explicit catalog inputs, saved selection and text overrides. Root tracking
covers operating instructions, settings, code, references, docs and stage contracts. Routine
state/events and generated captions/outputs remain governed by their existing receipt checks.

Each entry is one compact Markdown table row: ID, UTC, kind, actor, status, what, why,
ruled-out alternatives/reasons, before/after, supersession and linked file hashes. The
recorder preserves earlier rows. Use --supersedes DECISION_ID to replace a decision within
that scope without erasing history. Use --status proposed for an unsettled proposal; it does
not explain/accept outstanding byte changes. Missing reasons are labelled Not supplied.
Source-derived scope/selection facts are recorded automatically and identified as system
observations; the program cannot infer an unspoken human rationale.

## Changed files and unknown history

decision check compares the tracked bytes with the last recorded versions. Unexplained
changes remain visible until an actual decision/correction links those files. Recording an
unrelated note does not silently accept every changed file. Raw-caption or rendered-output
changes still fail the collection's original integrity checks; a note cannot bless corruption.

Existing pulls are not rewritten during software upgrade. If a legacy pull has no decision
baseline, a check reports that future changes cannot yet be compared with one. Its first
authorized resume establishes a clearly labelled baseline without inventing older decisions.

The recorder also fingerprints its own Markdown log. A manual edit to that log is reported
instead of silently treated as original history. Preserve the edited file and review it against
the last checkpoint before reconciling the tracker. After that review, use decision add with
--kind correction --accept-log-change --what "Accept reviewed manual edit" --why "the actual reason"
and --run-id where applicable. The edited content is preserved and its old/new fingerprint is
recorded; a missing reason is refused for this explicit acknowledgment. Decision hashes are local change detection,
not authenticated proof of who made a decision.

The root operating log and data-management receipts survive active-pull deletion. Run-specific
decision logs travel inside that run's archive, or are deleted with the run when deletion is
explicitly chosen. The logs contain metadata/reasons, not copied full transcript bodies.
