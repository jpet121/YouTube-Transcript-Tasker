# Learn from a series, then use what you find

I usually come to a video series with a question. I want to understand an idea well
enough to use it in a build, a workflow or daily life. Collecting the transcripts
lets me work across the series without watching every minute and taking notes by hand.

AI can help compare examples and find details I might miss. It can also overlook
material or misread a speaker. Original captions and source links let me check the
answer and return to a demonstration when the visuals matter.

## Collect once

Choose the exact videos or explicitly define a channel range. Review the titles
and count before caption requests. On completion, open the combined transcript,
individual files and collection report. Keep the source captions with the results.

The tasker collects existing captions and verifies files. Analysis happens afterward
in the AI tool you choose. No analysis service or LLM account is built into the collector.

## Ask a question across the material

For example:

> Which principles come up in more than one video? Show how the speakers apply each
> principle and link each example to its source. Suggest steps I could use in my
> current project. Identify which steps come from the speakers and which ones you propose.

Follow up with questions about assumptions, disagreements, exceptions or the smallest
useful change to your own work. Ask for source references when an answer matters.
Check important claims against the captions or video before applying them.

The same collection can support a different question later. Preserve the teaching
and distinguish it from the model's interpretation and your own decisions.

## Let the folder carry continuity

A conversation is a useful entry point. The files retain instructions, scope,
decisions, sources, progress and outputs. When changing chats or agents, read
`TASKER.md`, the relevant decisions and the saved state before continuing.

Python handles selection, collection, file writing and checks. An agent with file
access can read the folder directly; Python is not a connector required to expose it.
Another environment still needs its own runtime, tools and permissions. Files are
portable, but account access and model behavior are not transferred with them.

## Reduce repeated context work

An agent can use the routing files to read the active stage and its inputs rather
than loading the whole project. Saved decisions and progress can reduce repeated
explanations and retries. Scripts keep mechanical steps repeatable without asking
the model to reconstruct those steps for each item.

These are opportunities for token savings, not a measured guarantee. Loading all
transcripts into every prompt can still use substantial context. Read selectively,
keep source pointers and save useful results so they can be reused.

## Apply the same systems engineering order elsewhere

1. Define the goal.
2. Set the requirements and boundaries.
3. Choose the simplest solution that meets them.
4. Identify likely failures and address them.
5. Verify the result against the requirements.
6. Save the instructions and progress needed to use it again.

For this task, a folder, menu and scripts meet the need. In another project, the
result might be a document, spreadsheet, script or full application. Add complexity
when a requirement needs it. The tasker does not itself create those other products.

Use [the human controls](HUMAN-FIRST.md) to preserve scope and existing work while
collecting. Use [the architecture guide](ARCHITECTURE.md) to see where the files live.
