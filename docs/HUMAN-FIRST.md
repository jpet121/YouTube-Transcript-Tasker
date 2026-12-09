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

## Models and deliberate choices

[FilingLens](https://github.com/jpet121/FilingLens) and
[Codex Token Mods](https://github.com/jpet121/Codex-Token-Mods) informed the clear start
routes, runnable examples, task/result tables, evidence and privacy boundaries.
The tasker applies those ideas to a CLI; it does not copy either project's UI or
claim features such as task extraction, a dashboard, speech transcription or a scheduler.

The [editorial review](editorial-review.md) records the plain-language checks.
The [repository settings](../repository-metadata.json) contain truthful search terms.
The [release guide](RELEASING.md) separates a prepared local package from a published release.
