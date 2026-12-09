# Runtime and tools

Python 3.10+ performs selection, file operations, collection, assembly, and validation.
`setup` installs requirements.txt into .runtime/deps on Windows and .runtime/deps-linux
on Debian. `doctor` checks the current
interpreter and imports. Runtime files are machine-specific and excluded from the
portable backup; run setup when moving the workspace to another machine.
Run Tasker.sh creates a local Debian virtual environment; see DEBIAN.md.

Direct public-caption access uses youtube-transcript-api. Channel enumeration uses
yt-dlp with flat extraction and download=False. Video/audio files are not saved.
No OpenAI API integration, API key, Gmail, Google Drive connector, or Claude runtime
is required. Existing Codex file/shell tools are enough for the normal path.

For browser fallback the operator needs a connected browser automation tool, such
as Chrome DevTools or computer use, that can navigate the normal YouTube website.
Check the tools available in that session. Follow their initialization instructions;
authentication and browser capabilities are not installed or granted by TASKER.md.
Read BROWSER-FALLBACK.md only when this branch is needed.

Local skill: .agents/skills/youtube-transcript-tasker/SKILL.md routes back to TASKER.md.
It is scoped to this workspace. If your client does not discover local skills, use
the full TASKER.md prompt; automatic skill discovery is not required for operation.

Upstream documentation:
- https://github.com/jdepoix/youtube-transcript-api
- https://github.com/yt-dlp/yt-dlp
- https://learn.chatgpt.com/docs/agent-configuration/agents-md
