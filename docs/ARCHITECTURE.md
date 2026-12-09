# How the folder works

The tasker uses files as the visible interface between six stages. Python performs
selection, caption retrieval, assembly and checks. An AI operator is optional.

| Stage | Main responsibility | Completion evidence |
| --- | --- | --- |
| Discover | Save the channel metadata or supplied snapshot | Catalog and receipt |
| Select | Resolve exact IDs, a cutoff, or all uploads | Ordered selection and receipt |
| Collect | Save original caption segments | Every selected caption and source hash |
| Assemble | Render readable documents | Combined text, individual files and provenance |
| Verify | Recompute scope, content and hashes | Passing verification record |
| Deliver | Copy checked files and add a manifest | Delivery hashes and complete state |

## Files you use

| Location | Purpose | Included in a public release? |
| --- | --- | --- |
| `README.md`, `START_HERE.md` | Human entry points | Yes |
| `TASKER.md`, `AGENTS.md`, stage contracts | Agent instructions and routing | Yes |
| `scripts/`, `tests/` | Program and synthetic checks | Yes |
| `examples/` | Clearly labelled fictional demo data | Yes |
| `_config/settings.json` | Safe default options | Yes, defaults only |
| `runs/<id>/` | Your request, state, decisions and text overrides | No |
| `stages/*/output/<id>/` | Saved source and generated files | No |
| `cache/`, `archives/`, `data/`, `delivery/` | Local working data and management receipts | No |
| `DECISIONS.md` at the root | Your local operating choices | No |
| `build/checkpoints/`, `demo-output/`, `.runtime/` | Local build, demo and runtime files | No |

The code-only predecessor in `references/implementations/` supports a regression
test for old receipt compatibility. It contains no collected captions or pull state.

## Continue across chats or agents

The conversation can describe the task, while the folder retains its instructions,
scope, decisions, sources, state and outputs. An agent with suitable file access can
read those artifacts to continue. It still needs the required runtime and permissions.

Routing can reduce repeated context loading when the agent reads only the active
stage and its inputs. There is no fixed token-savings guarantee. See
[the learning and reuse workflow](LEARNING-WORKFLOW.md) for that distinction.

## Why Python and why no app?

An agent with filesystem access can read a folder directly. Python is not needed to
connect Codex to that folder. It makes repeated data operations predictable and
testable, and lets a person run the same tool without an LLM. The requirements need
files, a menu and verifiable outputs. A web app would add setup without meeting an
additional requirement.

The folder layout is informed by the [Interpretable Context Methodology reference](../references/ICM-ADAPTATION.md).
The implementation's hashes and tests are concrete checks; the paper alone does not
guarantee model behavior or software correctness.
