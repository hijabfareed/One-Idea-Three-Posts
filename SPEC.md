# Assignment 03 — One Idea, Three Posts

## Scope and authority

This is the first third of Portfolio Project 1 for IEC Agentic AI Developer, Phase 1, Week 3. The official two-page assignment governs grading and submission. The Week 3 lectures guide the spec-first process and the fixed workflow design. The approved project brief adds Python implementation, tests, teaching, and approval checkpoints.

Track A is mandatory. Complete it and verify it live before implementing the optional Track B stretch goal selected for this project. Image generation, brand learning, human approvals, publishing, scheduling, databases, authentication, web and mobile interfaces, RAG, MCP, multi-agent orchestration, and fine-tuning are outside scope.

The official deadline is Friday, 4 December 2026 at 11:59 PM. The PDF gives a 48-hour grace period with a 10% deduction, followed by zero points.

## Track A contract

- Accept one idea and one tone through required `--idea` and `--tone` CLI flags. Reject missing or whitespace-only inputs before the API request. Provide useful `--help`.
- Use Role, Task, and Format in the generation prompt. Identify the writing role and deliverables and present the idea and tone as data. Require platform fit, avoid unsupported claims, and request JSON without surrounding prose or fences. Maintain the requested tone within platform constraints.
- Generate all three drafts in one Gemini request where practical. Load credentials from the environment, including local `.env` values. Keep the model configurable through `GEMINI_MODEL`. Confirm actual account access, structured-output support, and SDK compatibility during integration before choosing a default or documenting an actual model.
- Return a JSON object containing exactly `linkedin`, `x`, and `instagram`. Require strict, nonblank strings and reject unexpected fields.
- LinkedIn requires a professional draft in a few short paragraphs. X requires a concise draft under 280 characters. Instagram requires a caption with relevant hashtags. LinkedIn length and Instagram hashtag count are left open by the assignment.
- The generation prompt asks for two to three short LinkedIn paragraphs separated by two escaped newlines within the JSON string. Review paragraph quality during live verification using the exact template documented in `AGENTS.md`.
- Independently check X length with Python `len()` on the original, unmodified string. Accept 279 and fail loudly at 280 or more. Python counts Unicode code points for this assignment. Independently check for hashtag presence on Instagram. Assess tone, relevance, and platform fit during live verification.
- Keep successful stdout machine-readable. Write counts, review details, and errors to stderr. Invalid output or unsuccessful execution returns a nonzero exit status.

## Architecture

```text
Idea and tone
  → CLI input validation
  → Prompt construction and input data
  → Gemini structured generation with sequential model fallback
  → JSON parsing
  → Strict Pydantic schema validation
  → Independent platform validation
  → Optional Track B review
  → Score-based conditional rewriting
  → Revalidation and reevaluation
  → Final output validation
  → Structured JSON output
```

The CLI controls the fixed sequence. Gemini handles writing and qualitative assessment. Python handles argument validation, schema enforcement, counting, threshold decisions, and retry limits. The strict schema establishes the required fields and types before platform checks run. Any provider-side schema adaptation must be documented and retain the full local validation. Recheck the final result before serialization.

Use clear errors for missing credentials, authentication failure, unsupported models, timeouts, connectivity problems, rate limits, empty responses, invalid JSON, invalid fields, platform failures, and exhausted rewrite attempts. Keep any transient retries bounded. Never silently truncate or alter X text to make it pass. Keep functions readable and follow the preceding-comment convention in AGENTS.md.

## Gemini fallback policy

Require one `GEMINI_API_KEY` and three distinct Gemini model identifiers configured in `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL_1`, and `GEMINI_FALLBACK_MODEL_2`. The approved order is `gemini-3.5-flash-lite`, `gemini-4-hydrogen`, and `gemini-3.1-flash-lite`. The lightweight primary passed a direct structured generation check. Hydrogen previously passed a warehouse CLI run. Generation success with Gemini 3.1 Flash-Lite remains unverified. See the README for measured results and remaining CLI verification.

Build one prompt and one response schema. Start with the primary model. Advance only after HTTP 408, 429, 500, 502, 503, or 504, a transport timeout or network failure, a confirmed model-specific availability error, or an empty response without a policy block. Authentication failures, ambiguous authorization failures, invalid requests, policy blocks, and invalid generated JSON, schema, or platform content stop immediately. If all three attempts encounter eligible failures, report exhaustion with the last safe failure category.

Use one attempt per model with SDK retries disabled. The transport timeout defaults to 60 seconds and accepts whole seconds from 1 to 120 through the optional `GEMINI_TIMEOUT_SECONDS` setting. Convert seconds to milliseconds for the SDK. Fallback changes models. A retry repeats the same model. Three requests are the maximum, and the transport timeout is not an end-to-end deadline. Report attempt numbers, model selection, and safe outcome categories on stderr. Successful assignment JSON remains limited to the three drafts.

## Track B contract

Enable Track B only with `--review`. The request ceiling is one generation, three original reviews, six rewrites and six rescoring requests, for 16 logical requests or at most 48 model attempts with fallback. Invalid replacement content consumes one rewrite attempt, leaves the last valid text and feedback intact, and skips rescoring. Invalid review responses and terminal provider failures stop the workflow.

Review each validated draft in the context of the original idea and tone. Validate structured reviewer scores and feedback. Score relevance, requested tone, platform suitability, clarity and readability, and overall content quality from 0 to 2 each. Python sums the scores. A total of 8 or more passes.

Preserve passing drafts. Rewrite only drafts below 8, using their feedback, with at most two rewrite attempts per draft. Apply hard validation to each candidate before reevaluating it. Report unresolved failures explicitly. Keep all reviewer details separate from the final three-field JSON. Capture a genuine rewrite showing the original, score, threshold, feedback, decision, rewritten draft, new score, and final validation. A clearly labeled controlled weak input may be used with the real reviewer.

## Repository plan

| Path | Responsibility |
|---|---|
| `main.py` | CLI arguments, orchestration, exit status, and output |
| `generator.py` | Gemini configuration, client requests, and provider errors |
| `schemas.py` | Strict drafts and later reviewer schemas |
| `prompts.py` | Load prompt templates and supply idea, tone, and other workflow data |
| `validator.py` | JSON parsing, local schema checks, and independent platform rules |
| `reviewer.py` | Track B scoring and bounded rewrite loop |
| `prompts/generate.txt`, `prompts/review.txt`, `prompts/rewrite.txt` | Templates added during their respective phases |
| `tests/test_schemas.py`, `tests/test_validator.py`, `tests/test_workflow.py`, `tests/test_reviewer.py` | Deterministic contract, workflow, and reviewer tests |
| `screenshots/` | Actual evidence from verified runs |
| `SPEC.md`, `AGENTS.md`, `README.md` | Approved specification, agent and submission instructions, and reproducible setup |
| `.env`, `.env.example`, `.gitignore` | Ignored local configuration, public placeholders, and Git exclusions |
| `.python-version`, `pyproject.toml`, `uv.lock` | Python version, project dependencies, and lockfile |

## Traceability and acceptance

| Official source | Acceptance and planned evidence |
|---|---|
| §§1–3, idea and tone | CLI accepts valid inputs and rejects missing or blank ones before generation. T01–T03 and CLI help/missing-argument checks. |
| §§1–3, 5, generation and JSON | Three successful live runs and structured three-field output. T04 valid JSON, T05–T07 missing keys, T08 wrong type, T09 malformed JSON, T10 extra key, and T14 blank draft. |
| §§2–3, 5, 7, platform fit | Professional LinkedIn paragraphs, concise X text, and relevant Instagram caption and hashtags checked live. T11–T13 verify lengths 279, 280, and 281. T15 rejects missing hashtags. |
| §3, prompt | Inspect the actual Role–Task–Format prompt and platform rules in the request and compare with `AGENTS.md`. |
| §§2–3, 5, runs and screenshots | Test logistics/professional, education/educational, and small business/friendly. Record actual results and capture at least one complete run from input to all drafts, including the X check. |
| §§2–5, documentation | `AGENTS.md` states the workflow purpose, actual model, verified run instructions, and exact generation prompt. `README.md` explains setup, testing, validation, and actual evidence. |
| §§4–5, 7, credentials | T16 verifies a clear missing-key error. Review config, staged and tracked content, screenshots, and Git history without displaying keys. An exposed key in Git history or a workflow export earns zero points. If a key is ever committed, revoke or rotate it before reviewing history cleanup. |
| §6, reviewer | T17 above threshold, T18 equal threshold, T19 below threshold, T20 invalid X rewrite, T21 exhausted rewrites, T22 preservation of passing drafts. Capture a genuine live rewrite. |
| §4, Python submission | Push to GitHub with public access or confirmed access for the TA. Attach the link, `AGENTS.md`, and screenshots in Google Classroom Assignment 3. Verify attachments and have the student confirm turn-in. |
| §§5, 7, review | Prepare a walkthrough, live validation demonstration, TA spot-check answers, and two pod peer reviews. The student can explain each submitted line. |

Mocked tests verify predictable behavior without a live API. They do not replace three live runs or genuine execution screenshots.

## Grading

| Criterion | Points |
|---|---:|
| End-to-end execution and all three drafts | 25 |
| Structured output with the three exact fields | 25 |
| Platform fit and X length | 20 |
| AGENTS.md documentation | 15 |
| Screenshots of one complete run | 15 |
| Total | 100 |

## Development phases

1. Initialize the existing directory, independent Git repository, uv-managed Python 3.12, isolated environment, dependencies, ignore rules, and foundation documentation.
2. On approval, implement Track A in small, commented steps with deterministic tests.
3. Verify Track A live, capture evidence, document the actual model and prompt, and audit credentials.
4. On approval, implement and verify Track B, including evidence of a genuine rewrite.
5. Review requirements and grading evidence, prepare the walkthrough, and obtain approval before publishing to GitHub. Guide Classroom submission and verify acceptance with the student.

At each major checkpoint explain what changed, why it matters, how to verify it, the expected result, and what follows. Obtain approval before starting the next major phase. Within an approved phase, perform routine work and make incremental local commits under the policy in `AGENTS.md`.
