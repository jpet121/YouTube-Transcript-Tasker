# Verify actual behavior

Run from a clean source checkout with installed Python 3.10+ and Node:

```sh
python -B -m unittest discover -s tests -v
node tests/test_browser_capture.cjs
python scripts/demo.py
python scripts/check_public.py --strict-tree
python scripts/package_release.py
```

Inspect each exit status and actual output; record results against the exact commit.
Inspect [GitHub Actions](https://github.com/jpet121/YouTube-Transcript-Tasker/actions/workflows/ci.yml) for Ubuntu and Windows matrix results.
Credit platform-specific skips only as skips.
Use the POSIX shell fixtures separately from native Debian/XFCE interaction.
Treat DOM fixtures as isolated JavaScript checks rather than real-browser evidence.

## Inspect contracts

Check named IDs/URLs, ordered membership, ranges, Shorts exclusions, and malformed input refusal.
Exercise the visible launcher, flat and hidden layouts, Input validation, Output recovery and edited-copy preservation.
Verify that filled Input requests and runtime reading files cannot enter the public package.
Check selection review before captions, original wording, edited labels, partial diagnostics, and verified delivery.
Exercise receipt tampering, interrupted cleanup, shared caches, archives, and unplanned-file conflicts.
Verify public allowlists, secret sentinels, ZIP inventories, checksums, and refusal to overwrite existing destinations.
Keep fixtures fictional and local; avoid using private collections as public proof.

## Preserve known boundaries

Distinguish current source checks from historical release results.
Avoid claiming current caption availability, spoken-word completeness, native desktop usability, or arbitrary agent equivalence.
Read [Known limits](../KNOWN_LIMITS.md) and [Maintenance](MAINTENANCE.md) for unresolved literal cleanup targets.
Retain the pinned historical source for old-receipt verification rather than changing its checksum to satisfy metrics.
