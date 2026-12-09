# Prepare a public release

Work from this clean source tree. Keep a used tasker workspace separate.
`PUBLIC_FILES.json` is the reviewed source-file allowlist.

## Check and package

1. Run the tests in [Verification](VERIFICATION.md).
2. Run `python scripts/check_public.py --strict-tree`.
3. Review the allowlist and all staged files. A pattern scan is not a full privacy audit.
4. Run `python scripts/package_release.py`.
5. Verify the ZIP with `python scripts/package_release.py --verify ZIP_PATH`.

The packager writes a versioned ZIP and `SHA256SUMS.txt` under `dist/`. It verifies
every payload hash and the exact ZIP inventory. The ZIP contains a release manifest.
It excludes Git metadata, real runtime data, attached PDFs and local checkpoints.
An existing release ZIP is not overwritten; use a new output folder or version.

## Publish after review

The prepared package does not create or publish a GitHub repository. Create an
empty repository under your account when ready. The suggested name, description
and topics are in `repository-metadata.json`. Those settings are not applied by
editing the JSON file alone.

From the clean extracted source folder, initialize a new Git history if needed:

```sh
git init -b main
git add .
python scripts/check_public.py --strict-tree
git diff --cached --stat
```

Review the staged files before the first commit. Then commit, set your own remote
and push. Do not reuse the history of a private working folder. Enable the prepared
Actions workflow and inspect its first result. Until then, do not show a passing CI badge.

Attach the verified source ZIP and checksum file to a versioned release. Keep the
license, notices, verification scope and known limits with it. Local source checks
and pending remote CI are different kinds of evidence.
