# Assignment 03 submission checklist

## Rubric and requirement audit

| Category | Status | Verification |
|---|---|---|
| End-to-end workflow (25) | Verified | The default CLI ran three distinct idea and tone combinations successfully. The [Track A transcript](track-a-live-cli.md) preserves the input commands, model diagnostics, exit codes, and outputs. Offline tests cover required nonblank inputs, prompt construction, request configuration, fallback, and CLI errors. |
| Structured JSON (25) | Verified | The recorded runs contain exactly three nonblank string fields. Tests cover malformed JSON, duplicate and unexpected keys, strict types, and diagnostics on stderr. |
| Platform-specific content (20) | Verified | Each saved run has two LinkedIn paragraphs and an X draft below 280 characters (239, 251, and 204). Instagram captions contain recognizable and relevant hashtags. A friendly LinkedIn line assumes an unspecified business voice and should be reviewed before posting. |
| AGENTS.md documentation (15) | Verified | Purpose, configured model order, run commands, exact generation template, reviewer and rewrite templates, validation rules, and development policy are documented. |
| Screenshot evidence (15) | Verified | Four genuine Track A captures in [the screenshot inventory](../README.md#final-vs-code-screenshots) show the commands, model diagnostics, character counts, and draft JSON. |
| Optional Track B reviewer and rewrite | Partially verified | The [normal live CLI run](track-b-live-cli.md) and two manual captures show acceptance without rewriting. The [controlled live diagnostic](track-b-live-review.md) records a genuine 7/10 to 10/10 rewrite. A graphical capture of a genuine rewrite remains pending. |
| n8n workflow export | Not applicable | The approved submission uses Python and a GitHub repository. |
| Final publication and submission | Partially verified | Phase 10 published the implementation and eight screenshots. The Phase 11 diagnostic is a separate local milestone. Classroom turn-in remains pending. |

## Screenshot inventory

Use [the eight original captures in the README inventory](../README.md#final-vs-code-screenshots). The warehouse image is one complete Track A run, the friendly image shows successful live generation fallback, and the final two images show the regression command and its 162-pass result. The supply-chain image shows reviewer results and the three draft fields, with the closing JSON brace outside the visible capture.

For a future Track B rewrite capture, show the weak draft, score and threshold, feedback, rewrite, final score, and acceptance. Keep private configuration and credentials out of view.

## Classroom handoff

1. Open Assignment 3 in Google Classroom and attach the [published GitHub repository](https://github.com/hijabfareed/One-Idea-Three-Posts) and [AGENTS.md](../AGENTS.md).
2. Attach the required complete-run [warehouse screenshot](../output-screenshots/01-track-A-warehouse-professional.png.png). Add the [educational](../output-screenshots/02-track-A-education-educational.png) and [friendly](../output-screenshots/03-track-A-business-friendly.png) captures as supporting evidence of three distinct runs.
3. Optionally attach the [Track B reviewer capture](../output-screenshots/05-track-B-cybersecurity-persuasive.png), the [controlled live rewrite transcript](track-b-live-review.md), and the genuine rewrite screenshot if captured. Add the regression [command](../output-screenshots/07-final-regression-testing-ss%2301.png) and [passing summary](../output-screenshots/07-final-regression-testing-ss%2302.png) as supplementary evidence.
4. Open each attachment to verify readability and keep credentials out. Select **Turn in** and confirm the status in Classroom.

Suggested submission description:

> One Idea, Three Posts is a Python CLI that generates validated LinkedIn, X, and Instagram drafts from one idea and tone. It includes three-model Gemini fallback and an optional Track B reviewer with bounded rewrites. The repository includes successful Track A and Track B evidence and automated regression tests.

## Optional Track B rewrite capture

After approval for the live request budget, run this from the repository root in the VS Code PowerShell terminal:

```powershell
uv run --locked python -u demonstrate_rewrite.py --live
```

This X-only diagnostic uses the saved warehouse draft set and labels its weak replacement as a fixture. It allows at most three logical requests and nine model attempts. A passing fixture ends the run without a rewrite. An invalid rewrite or a rescore below 8 ends the run without another rewrite. If a replacement is accepted, capture the command, fixture, initial score and feedback, actual replacement, character count, final score, and validation status. Save the original image as `output-screenshots/08-track-B-live-rewrite-demonstration.png`.
