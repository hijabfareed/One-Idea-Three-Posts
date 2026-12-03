# One Idea, Three Posts

## Workflow purpose

Assignment 03 will transform an idea and tone into structured LinkedIn, X, and Instagram drafts. Read `SPEC.md` for the approved architecture, requirements, and tests.

## Model and prompt

- Model pending account-backed Gemini integration verification. Keep `GEMINI_MODEL` configurable and use the official `google-genai` SDK.
- The complete generation prompt is pending Track A. Add its exact text here when it is implemented.

## Setup and run instructions

Use uv-managed Python 3.12. From this directory, `uv sync --locked` creates or synchronizes the development environment from the lockfile.

Application run and test commands are pending implementation. Verify them before updating this section for submission.

## Development rules

- Obtain explicit approval before starting the next major phase, committing, or pushing.
- Use clear inline comments on each substantive Python statement wherever syntax permits. Explain what each file and function contributes to the workflow.
- Parse JSON and validate strict types and fields before applying independent X length and Instagram hashtag checks. Preserve the original X text during validation.
- Keep final stdout limited to the three-field JSON object on successful runs. Send diagnostics to stderr.
- Keep keys in local environment configuration. Never print credentials or include them in Git, examples, screenshots, or reports.
- Verify Track A before implementing the reviewer. Capture evidence from real executions and clearly label controlled tests.

## Incremental Git commits

- After approval, make one commit per logical change and include the tests that verify that change.
- Run the relevant tests, stage only the intended paths, and inspect the staged diff before each commit. Keep credentials, virtual environments, and generated caches out of Git.
- Use descriptive commit messages that reflect the work actually completed. Preserve existing history and record commits at their actual creation time.
