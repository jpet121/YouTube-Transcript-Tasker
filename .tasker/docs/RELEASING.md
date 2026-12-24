# Prepare a source release

Work from a clean checkout rather than a used collection workspace.
Review scripts/PUBLIC_FILES.json as the authoritative public-source allowlist.

1. Run the commands in [Verification](VERIFICATION.md).
2. Run `python scripts/check_public.py --strict-tree`.
3. Inspect staged files, the allowlist, licenses, and current limits.
4. Choose the intended VERSION before creating release assets.
5. Run `python scripts/package_release.py`.
6. Run `python scripts/package_release.py --verify ZIP_PATH`.

Find the verified source ZIP and SHA256SUMS.txt in dist/.
Preserve existing release artifacts; choose a fresh output folder when rebuilding locally.
Keep generated assets, private decisions, run data, machine runtimes, and audit exhaust out of Git.
Publish only after checking the exact commit's CI and source inventory.
Attach checked assets to a matching versioned release without replacing older tagged history.
Distinguish default-branch updates from separately published release assets.
