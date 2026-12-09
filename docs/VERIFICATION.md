# Verification and evidence

The public source uses synthetic captions in tests and in the demo. It ships no
real collection as proof. A test passing does not guarantee future YouTube access.

## Local checks for version 1.0.0

| Check | Observed result | Scope |
| --- | --- | --- |
| Python suite | 58 tests passed on Windows, Python 3.12 | Temporary synthetic workspaces, including equivalent root spellings |
| Browser capture helper | 5 fixture cases passed | Node fixtures; no live browser or network |
| Offline demo | 2 of 2 fictional transcripts verified | Real pipeline in a separate new workspace |
| Windows launcher | Status and failure exit-code tests passed | Real local command processes |
| Debian launcher | Shell fixtures passed | Git Bash on Windows; native Debian UI not tested |
| Public source and release ZIP | Checked by the release scripts and final packaging receipt | Allowlist, common-secret checks and checksums |
| GitHub Actions | Results are recorded in [Actions](https://github.com/jpet121/YouTube-Transcript-Tasker/actions/workflows/ci.yml) and release notes | Windows 3.12 and Ubuntu 3.10/3.14 matrix |

The first hosted run passed on both Ubuntu versions. Windows exposed a comparison
between short and long spellings of one temporary path. A local reproduction failed
on that behavior, then passed with canonical workspace paths. The Windows shell
fixtures now also use physical Git Bash paths. The failing run remains in Actions;
inspect the checks on the exact release commit for the final result.

## Reproduce

```sh
python -B -m unittest discover -s tests -v
node tests/test_browser_capture.cjs
python scripts/demo.py
python scripts/check_public.py --strict-tree
python scripts/package_release.py
```

Python tests and the offline demo need no third-party packages. Node is needed only
for the JavaScript fixture tests. The POSIX launcher tests need a shell. Platform-only
tests may be skipped on other systems; inspect the actual test output.

The package includes regression cases for exact list/order, malformed and duplicate
URLs, declined menu review, legacy receipt compatibility, tampering, archive corruption,
shared caches, partial cleanup, path escape/junction refusal, read-only Windows folders,
and public-package leakage. The demo refuses to overwrite an existing destination.

## What verification proves

For a finished run, the tasker recomputes scope, unique IDs, source hashes, rendered
words, file inventory, provenance and stage dependencies. The final manifest records
the delivery hashes. These checks detect byte changes and obvious timing gaps.
They do not prove that automatic captions contain every spoken word, or that an AI
operator always understands an ambiguous request. Scope review remains a human step.
