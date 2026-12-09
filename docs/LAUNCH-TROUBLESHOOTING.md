# Windows host-policy launch issue

Use `python scripts/tasker.py new ...` for fresh collections. The menu uses the
same command. The legacy `start` alias remains for compatibility.

Some Windows Codex sessions classify a separate `start` argument plus a URL as a
shell URL-launch request, even when they are arguments to a harmless Python command.
The [upstream report](https://github.com/openai/codex/issues/45793) includes an
output-only reproducer. Rejection occurs before Python starts, so it cannot be fixed
by changing caption settings inside the tasker.

The `new` command avoids that shell-name collision. It uses the same collection
logic, visible URL arguments and data controls. It does not change global rules,
sandbox settings or approval policy. It does not patch Codex itself.

An unknown rejection needs separate diagnosis. Do not hide or encode arguments to
evade it. A later YouTube caption block is also a separate issue; use the saved
cooldown and [normal browser fallback](BROWSER-FALLBACK.md).
