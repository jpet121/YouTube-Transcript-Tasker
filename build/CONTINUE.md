# Public source handoff

Read `TASKER.md` and `REQUIREMENTS.md` before changing this tool. The public package
starts without collected data or saved user runs. `docs/VERIFICATION.md` records
the release checks and their limits.

Use synthetic workspaces for destructive tests. Keep real working folders separate.
Run the public-source scanner before staging or packaging. Save local build
checkpoints when needed; the release packager excludes them.
