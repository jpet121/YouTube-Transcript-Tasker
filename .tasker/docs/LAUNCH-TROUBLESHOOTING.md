# Diagnose Windows launcher rejection

Prefer tasker.py new for fresh collections.
Retain start only for legacy command compatibility.
Distinguish host rejection before Python starts from application errors or caption-network failures.

Compare arguments using output-only reproductions when the host rejects a command.
Consult the recorded 2026-12-09 finding: this session rejected the separate token start with an HTTPS URL.
Treat that finding as a scoped command-classification false positive, rather than a diagnosis of every future rejection.
Consult the related upstream report when relevant: https://github.com/openai/codex/issues/45793

Keep URLs visible and host protections intact.
Avoid hidden or encoded retries to evade unexplained rejection.
Use BROWSER-FALLBACK.md for a separate caption-library network block after successful launch.
Report the actual acquisition method and inspect verification before claiming completion.
