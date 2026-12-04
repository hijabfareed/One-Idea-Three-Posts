# One Idea, Three Posts

This IEC Agentic AI Developer assignment will take an idea and tone and return three platform-specific drafts as JSON for LinkedIn, X, and Instagram.

## How it works

Track A validates the idea and tone, builds a platform-specific prompt, and asks Gemini for structured JSON. Python then parses and validates the response before checking the X length and Instagram hashtags. Track B optionally reviews each draft, rewrites weak drafts, and validates and rescores the revised content before returning it.

**Stack:** Python 3.12, uv, the official Google Gen AI SDK, Pydantic, python-dotenv, and pytest. The CLI uses Python's standard-library argparse.

| Project files | Responsibility |
|---|---|
| `main.py`, `generator.py` | CLI entry point, Gemini requests, and sequential fallback |
| `prompts.py`, `prompts/` | UTF-8 templates and runtime JSON input |
| `schemas.py`, `validator.py`, `reviewer.py` | Strict schemas, independent platform checks, and bounded Track B review |
| `tests/` | Offline schema, prompt, CLI, Gemini, and reviewer tests |
| `evidence/`, `AGENTS.md`, `SPEC.md` | Live records, operating instructions, and assignment requirements |

## Local setup

With Git and uv installed on Windows, open PowerShell and run:

```powershell
git clone https://github.com/hijabfareed/One-Idea-Three-Posts.git
Set-Location One-Idea-Three-Posts
uv python install 3.12
uv sync --locked
uv run --locked python --version
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

From an existing checkout, start at the uv commands. Add your existing Gemini Developer API key to the local `.env` in your editor. Keep it out of Git, command arguments, terminal captures, and the public example.

`.env.example` lists the approved order `gemini-3.5-flash-lite`, `gemini-4-hydrogen`, and `gemini-3.1-flash-lite`. The public timeout example is 60 seconds. Update the model settings in your ignored `.env` while keeping your existing `GEMINI_API_KEY` private. One key serves all three models. Existing shell values take precedence over the file.

## Run the CLI

```powershell
uv run main.py --help
uv run main.py --idea "Improve warehouse handoffs" --tone "professional"
uv run main.py --idea "AI-powered personalized learning for students" --tone "educational"
uv run main.py --idea "Digital transformation for small businesses" --tone "friendly"
```

Both arguments are required and must contain non-whitespace text. A successful run writes UTF-8 JSON with exactly `linkedin`, `x`, and `instagram` on stdout. Model attempts, the X character count, and errors go to stderr. Exit status is 0 for success, 1 for a workflow failure, and 2 for invalid arguments.

## Optional Track B review

```powershell
uv run main.py --idea "Improve warehouse handoffs" --tone "professional" --review
```

Track A remains the default. With `--review`, Gemini scores each draft on relevance, tone, platform suitability, clarity and readability, and content quality and factual integrity. Each score must be a strict integer from 0 to 2. Python calculates the total. A draft scoring at least 8/10 is accepted unchanged.

A weaker draft receives up to two rewrite attempts. Each candidate must pass strict JSON and platform validation before rescoring. An invalid candidate spends one attempt, stays out of the output, and receives no score. The next rewrite uses the last valid text and feedback. An invalid review, terminal provider failure, or exhausted acceptance budget ends the command with a nonzero status and empty stdout.

The worst case is 16 logical requests: one generation, three original reviews, six rewrites, and six rescoring requests. With up to three model attempts per logical request, the ceiling is 48 transport attempts. Scores, feedback, and progress go to stderr. Success emits the usual three-field JSON on stdout.

### Track B verification

Mocked tests cover the normal CLI, request budget, and failure paths. In the [controlled live diagnostic](evidence/track-b-live-review.md), a manually seeded weak warehouse X draft scored 7/10. Gemini 3.5 Flash-Lite rewrote it to 197 characters, the local validator passed it, and the rescore was 10/10. The original LinkedIn and Instagram drafts also scored 10/10 and stayed unchanged.

The controlled run used five logical requests and seven model attempts. The Instagram review succeeded on Gemini 3.1 Flash-Lite after a 503 from Gemini 3.5 Flash-Lite and a timeout from Hydrogen.

The [normal live Track B CLI run](evidence/track-b-live-cli.md) separately succeeded in 58.303 seconds with exit code 0. All initial drafts scored 10/10 and were accepted without rewriting. The final X draft had 200 characters. The run spent four logical requests and five model attempts, with Hydrogen recovering the Instagram review after a primary-model HTTP 503. Separate manual captures are listed below.

## Gemini fallback

The generator builds one prompt and requests structured JSON. It tries the listed models in order only after an eligible transient or model-specific failure, or an empty response without a policy block. A valid response ends the sequence. Authentication failures, policy blocks, invalid requests, and invalid draft content stop immediately.

Each attempt uses a 60-second transport timeout by default and no SDK retries. Optionally set `GEMINI_TIMEOUT_SECONDS` in your local `.env` or shell to a whole number from 1 to 120. The SDK receives milliseconds. The maximum is three generation requests. The timeout is per transport request and is not a deadline for the whole workflow. Attempt diagnostics go to stderr and the draft object contains only the three platform fields.

## Development status

The CLI, prompts, validation, fallback, and optional reviewer have automated coverage. The earlier publication audit passed both regression commands with 162 tests and zero failures, and the offline lockfile check passed. The exact prompts are recorded in `AGENTS.md`. The final screenshot inventory includes a genuine controlled Track B rewrite.

## Independent live verification

On 3 December 2026, the Free-tier check used `google-genai` 3.7.0, the idea “Improve warehouse handoffs,” and the tone “professional.” Each model received the same prompt and response configuration with `application/json` and the JSON Schema from `Drafts.model_json_schema()`. Each model was attempted once in the order shown, without cross-model fallback. That baseline used the previous 30-second transport timeout.

| Model | Transport result | Elapsed time |
|---|---|---:|
| `gemini-4-hydrogen` | Client-side timeout | 31.219 s |
| `gemini-3.8-flash` | HTTP 503 | 1.431 s |
| `gemini-3.6-flash` | HTTP 504 gateway timeout | 29.384 s |

None of the attempts returned draft JSON, a served model version, or token usage. Local draft validation did not run, so live structured-output compatibility, platform fit, and successful model access remain unverified. The mocked tests separately verify model switching and the three-attempt limit.

### Phase 4.1 diagnostics

The Gemini endpoint responded over HTTPS with certificate verification. The authenticated SDK model listing returned 28 entries in 1.751 seconds and showed all three configured models support `generateContent` for the project. Using a 60-second transport timeout, the single Hydrogen request for “Reply with the single word OK.” returned HTTP 503 in 8.304 seconds. This request had no response schema attached. The diagnostic stopped without sending the conditional structured request. No reply text, served model version, or token usage was available. Successful account-backed generation remains unverified.

### Phase 6 end-to-end CLI attempt

The live CLI ran with “Improve warehouse handoffs” and “professional.” Hydrogen and Gemini 3.8 Flash returned HTTP 503. Gemini 3.6 Flash returned a service-side timeout. The CLI exhausted its three configured attempts, exited with status 1 after 88.238 seconds, and wrote diagnostics to stderr. Stdout was empty. The two additional samples were skipped because the first sample failed. The three successful runs and screenshots required for Track A remain pending.

The user later ran the warehouse CLI successfully with `gemini-4-hydrogen` on attempt 1, producing three validated drafts and a 239-character X draft. Manual attempts for the educational and friendly samples later exhausted all three models in the previous configuration.

### Phase 6.1 Flash-Lite verification

Both requests used `gemini-3.5-flash-lite` with a 60-second transport timeout, no retries, and no cross-model fallback.

| Direct request | Result | Elapsed | Input / output / total tokens |
|---|---|---:|---:|
| Minimal plain-text check | Returned exactly `OK` | 4.857 s | 8 / 1 / 9 |
| AI-powered personalized learning for students, educational tone | Valid three-field JSON, 260-character X draft, and relevant Instagram hashtags | 6.093 s | 360 / 182 / 542 |

The educational check ran through the generation and validation components directly. It did not run through the CLI. The lightweight model became the approved primary after passing both checks. Neither fallback was called during this verification, and successful generation with `gemini-3.1-flash-lite` remains unverified.

### Phase 6.2 prompt and remaining evidence

The earlier warehouse and educational drafts each contained a single LinkedIn paragraph. The current prompt asks for two to three short, professional, informative paragraphs separated by two newline escapes (`\n\n`) in the JSON string. Keep paragraph formatting as a live quality check.

### Successful Track A CLI verification

The [autonomous CLI transcript](evidence/track-a-live-cli.md) records the original commands, stdout, stderr, timings, and exit codes. All three runs succeeded on the first attempt with `gemini-3.5-flash-lite` and exited with code 0.

| Idea | Tone | X characters | LinkedIn paragraphs | Elapsed |
|---|---|---:|---:|---:|
| Improve warehouse handoffs | Professional | 239 | 2 | 10.254 s |
| AI-powered personalized learning for students | Educational | 251 | 2 | 9.882 s |
| Digital transformation for small businesses | Friendly | 204 | 2 | 12.958 s |

The saved JSON for all three runs passed strict validation. The captions contain relevant hashtags, and each result addresses its original idea and requested tone. The friendly LinkedIn draft says “We love helping local businesses,” which assumes a business voice the prompt did not specify. The transcript preserves the original wording.

### Separate manual VS Code verification

The student reported three independent successful runs, each on attempt 1 with `gemini-3.5-flash-lite`. Each output contained all three required fields, relevant Instagram hashtags, and blank-line-separated LinkedIn paragraphs.

| Idea | Tone | Reported X characters | Reported LinkedIn paragraphs |
|---|---|---:|---:|
| Improve warehouse handoffs | Professional | 222 | 2 |
| AI-powered personalized learning for students | Educational | 250 | 2 |
| Digital transformation for small businesses | Friendly | 199 | 2 |

The final screenshot set below records a later series of manual executions with its own character counts.

## Final VS Code screenshots

These are separate manual executions. Their character counts and timings belong only to the captures below.

| Capture | Observed result |
|---|---|
| [Warehouse handoffs, professional](output-screenshots/01-track-A-warehouse-professional.png.png) | Gemini 3.5 Flash-Lite, 200 X characters |
| [Personalized learning, educational](output-screenshots/02-track-A-education-educational.png) | Gemini 3.5 Flash-Lite, 272 X characters |
| [Small businesses, friendly](output-screenshots/03-track-A-business-friendly.png) | Gemini 4 Hydrogen recovered from a primary HTTP 503 on attempt 2, 269 X characters |
| [Agentic AI automation, informative](output-screenshots/04-track-A-agentic-ai-informative.png) | Gemini 3.5 Flash-Lite, 211 X characters |
| [Cybersecurity awareness, persuasive](output-screenshots/05-track-B-cybersecurity-persuasive.png) | All drafts accepted at 10/10, 275 X characters |
| [Supply-chain agents, professional](output-screenshots/06-track-B-supply-chain-professional.png) | All drafts accepted at 10/10, 261 X characters |
| [Regression command](output-screenshots/07-final-regression-testing-ss%2301.png) and [summary](output-screenshots/07-final-regression-testing-ss%2302.png) | 162 passed in 2.31 seconds |
| [Controlled warehouse X rewrite](output-screenshots/08-track-B-live-rewrite-demonstration.png) | Gemini 3.5 Flash-Lite scored the fixture 7/10, rewrote it once, and accepted the validated 192-character replacement at 10/10 |

The cybersecurity and supply-chain captures show acceptance without rewriting. In the separate manual warehouse diagnostic, the reviewer found the weak fixture overly simplistic and lacking professional depth. It recommended slightly expanding the draft while keeping it under 280 characters. The replacement passed hard validation, and LinkedIn and Instagram were unchanged. The [earlier controlled live transcript](evidence/track-b-live-review.md) records a different run.

### Optional Track B rewrite capture

After approval for the live request budget, run this from the repository root in the VS Code PowerShell terminal:

```powershell
uv run --locked python -u demonstrate_rewrite.py --live
```

This X-only diagnostic uses the saved warehouse draft set and labels its weak replacement as a fixture. It allows at most three logical requests and nine model attempts. A passing fixture ends the run without a rewrite. An invalid rewrite or a rescore below 8 ends the run without another rewrite. If a replacement is accepted, capture the command, fixture, initial score and feedback, actual replacement, character count, final score, and validation status. Save the original image as `output-screenshots/08-track-B-live-rewrite-demonstration.png`.
