# One Idea, Three Posts

This IEC Agentic AI Developer assignment will take an idea and tone and return three platform-specific drafts as JSON for LinkedIn, X, and Instagram.

## Local setup

Open PowerShell in this directory. Use `uv` with its managed Python 3.12 runtime. Run `uv sync --locked` to install the locked development dependencies in the local environment. Run `uv run --locked python --version` to check which Python the project uses.

`.env.example` lists the three proposed Gemini model IDs in priority order. When live verification is approved, add the three model variables to your ignored `.env` and keep your existing `GEMINI_API_KEY` there or in your shell environment. One key serves all three models. Existing shell values take precedence over the file.

## Gemini fallback

The generator builds one prompt and requests structured JSON. It tries the listed models in order only after an eligible transient or model-specific failure, or an empty response without a policy block. A valid response ends the sequence. Authentication failures, policy blocks, invalid requests, and invalid draft content stop immediately.

Each attempt uses a 30-second transport timeout and no SDK retries. The maximum is three generation requests. The timeout is per transport request and is not a deadline for the whole workflow. Attempt diagnostics go to stderr and the draft object contains only the three platform fields.

## Development status

The prompt, local validation, and Gemini fallback have automated coverage with a mocked client. Live account access and structured-output verification remain pending for each proposed model. The CLI, reviewer, and live evidence are also pending. See `SPEC.md` for the approved plan and `AGENTS.md` for development instructions.
