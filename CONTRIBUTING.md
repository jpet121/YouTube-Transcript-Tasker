# Contribute

Start with README and `TASKER.md`. Run the offline demo to see the expected files.
Read [Architecture](docs/ARCHITECTURE.md) before changing stage boundaries.

1. State the problem and expected behavior. Keep the solution proportional.
2. Use synthetic inputs in temporary workspaces. Keep real captions and user history out of tests and issues.
3. For a behavior change, add a test that fails on the old behavior at the real boundary.
4. Preserve raw sources, scope checks, archive verification and explicit cleanup confirmations.
5. Run the relevant checks, then the suite when shared behavior changes.
6. Update the human guide and `PUBLIC_FILES.json` for any new public file.
7. Run `check_public.py --strict-tree` and inspect staged files before a pull request.

Use the commands in [Verification](docs/VERIFICATION.md). Mention what passed and
what was not tested. Do not infer a native Debian result from a Windows shell fixture,
or a successful live collection from an offline fixture.

The issue forms ask for small, synthetic reproductions. [Security](SECURITY.md)
explains how to handle a suspected leak. Follow the [conduct guide](CODE_OF_CONDUCT.md).
