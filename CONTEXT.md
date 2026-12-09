# Workspace routing

| Request | Read | Command |
| --- | --- | --- |
| New channel collection | docs/RUNNING.md, then stages/01_discover/CONTEXT.md | tasker.py new |
| Exact named videos | docs/EXAMPLES.md, then stages/02_select/CONTEXT.md | tasker.py new --video-url (repeat per URL) |
| Resume an interrupted collection | runs/<id>/state.json, then first incomplete stage contract | tasker.py resume |
| Review selected videos before collecting | stages/02_select/CONTEXT.md | new --until select |
| Retry or rebuild one stage | that stage's CONTEXT.md | tasker.py stage <name> --run-id <id> |
| Import normal browser captions | docs/BROWSER-FALLBACK.md | tasker.py import-caption |
| Check a finished collection | stages/05_verify/CONTEXT.md | tasker.py verify |
| Check installation | docs/TOOLS.md | tasker.py doctor |
| Record a decision or correction | docs/DECISIONS.md | tasker.py decision add |
| See changed inputs without a recorded reason | docs/DECISIONS.md | tasker.py decision check --run-id <id> |
| Inspect active pulls and saved archives | docs/DATA-MANAGEMENT.md | tasker.py data list |
| Archive/delete only an explicitly confirmed selection | docs/DATA-MANAGEMENT.md | tasker.py data plan, then data archive/delete |
| Continue building the workspace | build/CONTINUE.md | scripts/checkpoint.py |

Execution order: discover -> select -> collect -> assemble -> verify -> deliver.
Paths in stage contracts are relative to the workspace root unless stated otherwise.
Contracts live in stages/<number>_<name>/CONTEXT.md. Each stage writes under its
own output/<run-id>/ directory. Run scope, progress, events, and text overrides live
in runs/<run-id>/. Configuration in _config/ is copied into each run at creation.
References contain stable workflow rules; they are not video input instructions.
