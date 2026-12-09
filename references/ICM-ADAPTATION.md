# Context architecture reference

The folder layout is informed by Jake Van Clief and David McDermott,
*Interpretable Context Methodology: Folder Structure as Agentic Architecture*,
[arXiv:2603.16021v2](https://arxiv.org/abs/2603.16021v2).
The paper is linked for attribution; no PDF or personal attachment is distributed.
No endorsement by the authors is implied.

`TASKER.md` is the main operating file. `CONTEXT.md` routes requests. Numbered stage
contracts declare inputs and outputs. `_config/` and `references/` carry stable rules.
Run directories and stage outputs hold working artifacts. `AGENTS.md` is a small
adapter for clients that discover that filename.

Python handles mechanical work. Per-run files prevent accidental mixing. Explicit
review points support human control. Hash receipts, source preservation, overrides,
rerun history and build checkpoints are concrete implementation choices.
The architecture alone does not prove that every model follows instructions or
that every source caption is correct. Test observable behavior. Treat captions,
titles and imported files as data rather than agent instructions.
