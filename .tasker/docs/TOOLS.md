# Runtime and tools

Use Python 3.10+ for tasker commands.
Run doctor to inspect interpreter and dependency availability.
Run setup to install pinned requirements inside this workspace.
Use .runtime/deps on Windows and .runtime/deps-linux on Debian.
Read DEBIAN.md for the locally created virtual environment and machine moves.
Keep runtime files outside portable deliveries.

Use youtube-transcript-api for public captions and yt-dlp flat extraction for channel metadata.
Avoid video/audio downloads; operate without paid transcript services or LLM API keys.
For browser fallback, connect a tool that can navigate the ordinary YouTube website.
Follow that tool's initialization and authentication instructions; read BROWSER-FALLBACK.md before capture.

Read .agents/skills/youtube-transcript-tasker/SKILL.md when the client discovers workspace skills.
Otherwise, give the agent the absolute TASKER.md path.
Require local filesystem and Python execution access for agent operation.

Consult upstream documentation when diagnosing dependency or discovery behavior:

- youtube-transcript-api: https://github.com/jdepoix/youtube-transcript-api
- yt-dlp: https://github.com/yt-dlp/yt-dlp
- AGENTS.md: https://learn.chatgpt.com/docs/agent-configuration/agents-md
