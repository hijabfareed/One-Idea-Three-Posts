# One Idea, Three Posts

This IEC Agentic AI Developer assignment will take an idea and tone and return three platform-specific drafts as JSON for LinkedIn, X, and Instagram.

## Phase 1 setup

Open PowerShell in this directory. Use `uv` with its managed Python 3.12 runtime. Run `uv sync --locked` to install the locked development dependencies in the local environment. Run `uv run --locked python --version` to check which Python the project uses.

`.env.example` lists the configuration variables. A local `.env` can contain those variables and is ignored by Git. Leave model and credentials blank until live integration is authorized. The Gemini model will be selected after verifying structured-output support and account access.

## Development status

The CLI, prompts, workflow tests, reviewer, and live evidence are pending. See `SPEC.md` for the approved plan and `AGENTS.md` for development instructions. Track A verification precedes the optional Track B reviewer.
