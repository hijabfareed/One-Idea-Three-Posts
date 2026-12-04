# One Idea, Three Posts

## Project overview

This Python CLI turns one content idea and a writing tone into three social media drafts for LinkedIn, X, and Instagram. It was built for IEC Week 3 Assignment 03.

## Key features

- **Track A** generates three platform-specific drafts in one JSON object.
- **Track B** optionally reviews each draft and rewrites drafts that score below the acceptance threshold.
- **Gemini fallback** tries up to three configured models in order when an eligible request fails.
- **Local validation** checks the response before any draft JSON is printed.

## Technology stack

Python 3.12, uv, the official Google Gen AI SDK, Pydantic, python-dotenv, and pytest. The CLI uses Python's standard-library `argparse`.

## Project architecture and workflow

```text
Idea and tone → platform prompt → Gemini structured response
  → strict JSON and schema checks → local platform checks
  → optional review, rewrite, and rescore → final three-field JSON
```

[AGENTS.md](AGENTS.md) documents the exact generation, review, and rewrite prompts. [SPEC.md](SPEC.md) records the assignment requirements and workflow rules.

## Project structure and file responsibilities

| Files | Responsibility |
|---|---|
| `main.py`, `generator.py` | CLI arguments, Gemini requests, and model fallback |
| `prompts.py`, `prompts/` | Load templates and insert idea, tone, and review inputs as JSON data |
| `schemas.py`, `validator.py` | Strict response schemas, JSON parsing, and independent platform checks |
| `reviewer.py` | Score drafts and manage bounded rewrites |
| `demonstrate_rewrite.py` | Run a controlled X-only rewrite demonstration |
| `tests/` | Offline tests for the CLI, prompts, validation, fallback, and reviewer |
| `evidence/`, `output-screenshots/` | Live transcripts and genuine terminal screenshots |

## Installation and configuration with Windows PowerShell

With Git and uv installed, open PowerShell and run:

```powershell
git clone https://github.com/hijabfareed/One-Idea-Three-Posts.git
Set-Location One-Idea-Three-Posts
uv python install 3.12
uv sync --locked
uv run --locked python --version
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

From an existing checkout, start at the uv commands. Open the local `.env` in your editor and set `GEMINI_API_KEY` to your Gemini Developer API key. The [public configuration example](.env.example) supplies the model order and timeout. Existing shell values take precedence over the file.

## Track A — Content generation

Track A is the default. Both arguments are required and must contain non-whitespace text. These examples use distinct ideas and tones:

```powershell
uv run main.py --help
uv run main.py --idea "Improve warehouse handoffs" --tone "professional"
uv run main.py --idea "AI-powered personalized learning for students" --tone "educational"
uv run main.py --idea "Digital transformation for small businesses" --tone "friendly"
```

Successful runs write only UTF-8 JSON to stdout. Model attempts, the X character count, and errors go to stderr. Exit status is 0 for success, 1 for a workflow failure, and 2 for invalid arguments.

## Structured JSON output example

An illustration of the output shape:

```json
{
  "linkedin": "Clear shift handoffs help warehouse teams coordinate.\n\nUse a shared checklist to record open tasks and ownership.",
  "x": "Start each warehouse shift with a clear handoff checklist. #Logistics",
  "instagram": "Keep your warehouse shifts aligned with a shared handoff checklist. #WarehouseOperations #Logistics"
}
```

## Platform-specific validation

Python parses the response and uses strict Pydantic validation to require exactly `linkedin`, `x`, and `instagram`, each a nonblank string. It then checks the X length and Instagram hashtag independently.

| Platform | Draft requirements |
|---|---|
| LinkedIn | The prompt asks for professional writing in two to three short paragraphs. Paragraph structure and tone are reviewed as content quality. |
| X | Python counts characters in the original text, including whitespace and punctuation. The draft must be strictly under 280 characters. |
| Instagram | Python checks that a recognizable hashtag is present. Hashtag relevance is a content-quality criterion. |

## Track B — Reviewer and rewrite mechanism

```powershell
uv run main.py --idea "Improve warehouse handoffs" --tone "professional" --review
```

Gemini scores five criteria: relevance, tone, platform suitability, clarity and readability, and content quality and factual integrity. Each score is a strict integer from 0 to 2. Python adds them and keeps drafts scoring **8/10 or higher** unchanged.

A weaker draft gets up to **two rewrite attempts** in the production workflow. A valid replacement is rescored. An invalid replacement uses an attempt and is discarded before rescoring. An invalid review, terminal provider failure, or exhausted rewrite budget ends the run with an error and empty stdout. Reviewer diagnostics go to stderr. Track B can use up to 16 logical requests, or 48 model attempts with fallback.

To reproduce the separate X-only diagnostic using a deliberately weak fixture and saved Track A drafts:

```powershell
uv run --locked python -u demonstrate_rewrite.py --live
```

This command makes live requests. It allows one review, one conditional rewrite, and one rescore, with at most nine model attempts. A passing fixture ends the diagnostic without rewriting.

## Gemini model fallback mechanism

| Order | Environment variable | Model |
|---:|---|---|
| 1 | `GEMINI_MODEL` | `gemini-3.5-flash-lite` |
| 2 | `GEMINI_FALLBACK_MODEL_1` | `gemini-4-hydrogen` |
| 3 | `GEMINI_FALLBACK_MODEL_2` | `gemini-3.1-flash-lite` |

The CLI switches to the next model on eligible failures, such as HTTP 503 or a transport timeout. Authentication errors, safety blocks, and invalid nonempty payloads do not trigger fallback. SDK retries are disabled. The default transport timeout is 60 seconds per attempt. Set `GEMINI_TIMEOUT_SECONDS` to a whole number from 1 to 120 to override it.

## Automated testing

```powershell
uv run pytest -v
uv run --locked python -m pytest -v
```

Both commands passed **167 tests with zero failures**. The tests run offline and mock Gemini where needed. The regression screenshots below show an earlier genuine run of **162 tests**.

## Verified live execution results

All three samples in the [Track A transcript](evidence/track-a-live-cli.md) succeeded with Gemini 3.5 Flash-Lite. Each had two LinkedIn paragraphs and an Instagram caption with relevant hashtags.

| Idea | Tone | X characters |
|---|---|---:|
| Improve warehouse handoffs | Professional | 239 |
| AI-powered personalized learning for students | Educational | 251 |
| Digital transformation for small businesses | Friendly | 204 |

The [normal Track B CLI run](evidence/track-b-live-cli.md) accepted all three initial drafts at 10/10. Hydrogen completed the Instagram review after the primary returned HTTP 503. In the [separate controlled diagnostic](evidence/track-b-live-review.md), a weak X draft improved from **7/10 to 10/10** after one rewrite, and Gemini 3.1 Flash-Lite recovered the Instagram review after the first two models failed.

## Output screenshots

These separate manual runs have their own results.

| Capture | Observed result |
|---|---|
| [Warehouse handoffs, professional](output-screenshots/01-track-A-warehouse-professional.png) | Gemini 3.5 Flash-Lite, 200 X characters |
| [Personalized learning, educational](output-screenshots/02-track-A-education-educational.png) | Gemini 3.5 Flash-Lite, 272 X characters |
| [Small businesses, friendly](output-screenshots/03-track-A-business-friendly.png) | Gemini 4 Hydrogen recovered from a primary HTTP 503 on attempt 2, 269 X characters |
| [Agentic AI automation, informative](output-screenshots/04-track-A-agentic-ai-informative.png) | Gemini 3.5 Flash-Lite, 211 X characters |
| [Cybersecurity awareness, persuasive](output-screenshots/05-track-B-cybersecurity-persuasive.png) | All drafts accepted at 10/10, 275 X characters |
| [Supply-chain agents, professional](output-screenshots/06-track-B-supply-chain-professional.png) | All drafts accepted at 10/10, 261 X characters |
| [Regression command](output-screenshots/07-final-regression-testing-ss%2301.png) and [summary](output-screenshots/07-final-regression-testing-ss%2302.png) | 162 passed in 2.31 seconds |
| [Controlled warehouse X rewrite](output-screenshots/08-track-B-live-rewrite-demonstration.png) | Gemini 3.5 Flash-Lite scored the fixture 7/10, rewrote it once, and accepted the validated 192-character replacement at 10/10 |

The controlled rewrite screenshot shows a **7/10 → 10/10** improvement and a **192-character** replacement. The cybersecurity and supply-chain captures show reviewer acceptance without a rewrite.

## Security and API key management

Keep the real key in the ignored local `.env` or your shell environment. The public `.env.example` has a blank key placeholder. Keep credentials out of source code, Git, command arguments, logs, and screenshots. Review generated drafts for factual accuracy and organizational voice before posting.
