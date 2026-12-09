# Human-first behavior

A useful first result comes before technical detail. The project stays folder-first:
its interface is a menu, a command line and files you can open with ordinary tools.

| Need | Implemented behavior | Evidence or limit |
| --- | --- | --- |
| Understand the value | README starts with a person, task and result | Start routes are above architecture |
| Try it safely | One-command offline demo with fictional captions | Runs the real six-stage pipeline |
| Choose a few videos | Repeat exact watch URLs or paste them in the menu | Exact selection tests reject scope expansion |
| Check the scope | Menu shows ordered titles and count before captions | Declined-preview test leaves collect pending |
| Keep control of old work | Archive/delete/keep/cancel with an exact cleanup token | Archive, shared-cache and interruption tests |
| Know whether work finished | Missing items stop completion; verification and manifests remain readable | Caption checks do not replace audio review |
| Recover a choice | Local workspace/run decision logs and text overrides | Local hashes are not authenticated actor proof |
| Recover a stop | Saved progress, locks, receipts and explicit reruns | Forced kills can need stale-lock inspection |
| Use either supported desktop | Windows and Debian/XFCE launchers | Native Debian UI is not claimed as locally tested |
| Share safely | Runtime ignore rules, public allowlist, source scanner and ZIP checks | Human review is still required for new content |

## Previous collections are an explicit choice

| Choice | What happens |
| --- | --- |
| Archive | One ZIP per selected pull is verified before its active data is cleared |
| Delete | The confirmed selected active payloads are permanently removed; single-run and all-active scopes are available |
| Keep | Existing active pulls remain alongside the new collection |
| Cancel | The new pull stops and previous data remains |

With one active pull, the menu offers deletion of that pull. With several, it names
the delete-all action explicitly. The CLI also supports deleting a selected run.
Archive/delete requires the exact token for the previewed scope. The tasker protects
existing archives, program/configuration files and workspace-level operating decisions.
Run-specific decisions travel in that run's archive, or are removed with an explicitly
deleted run. Copies saved outside managed folders are outside cleanup scope.

## Stops, changes and completion remain visible

Resume continues the same saved selection. A new scope gets a new run. A stopped
collection keeps progress; interrupted cleanup keeps a journal and remains pending
until recovered with `data finish`. Neither is reported as complete early.

Record material choices and their actual reasons at workspace or run level. A text
correction can be saved as an override while the original caption stays available.
Unexplained tracked changes remain visible. A decision note cannot make a failed
integrity check pass. See [decisions](DECISIONS.md), [data management](DATA-MANAGEMENT.md)
and [recovery](TROUBLESHOOTING.md) for the operating steps.

A successful setup or selection command is not a completed collection. Completion
requires all six stages and checked delivery. [The learning workflow](LEARNING-WORKFLOW.md)
explains what to do with the material after that collection is ready.

## Models and deliberate choices

[FilingLens](https://github.com/jpet121/FilingLens) and
[Codex Token Mods](https://github.com/jpet121/Codex-Token-Mods) informed the clear start
routes, runnable examples, task/result tables, evidence and privacy boundaries.
The tasker applies those ideas to a CLI; it does not copy either project's UI or
claim features such as task extraction, a dashboard, speech transcription or a scheduler.

The [editorial review](editorial-review.md) records the plain-language checks.
The [repository settings](../repository-metadata.json) contain truthful search terms.
The [release guide](RELEASING.md) separates a prepared local package from a published release.
