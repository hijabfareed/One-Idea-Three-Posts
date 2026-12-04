# Assignment 03 submission checklist

## Rubric and requirement audit

| Category | Status | Verification |
|---|---|---|
| End-to-end workflow (25) | Verified | The default CLI ran three distinct idea and tone combinations successfully. The [Track A transcript](track-a-live-cli.md) preserves the input commands, model diagnostics, exit codes, and outputs. Offline tests cover required nonblank inputs, prompt construction, request configuration, fallback, and CLI errors. |
| Structured JSON (25) | Verified | The recorded runs contain exactly three nonblank string fields. Tests cover malformed JSON, duplicate and unexpected keys, strict types, and diagnostics on stderr. |
| Platform-specific content (20) | Verified | Each saved run has two LinkedIn paragraphs and an X draft below 280 characters (239, 251, and 204). Instagram captions contain recognizable and relevant hashtags. A friendly LinkedIn line assumes an unspecified business voice and should be reviewed before posting. |
| AGENTS.md documentation (15) | Verified | Purpose, configured model order, run commands, exact generation template, reviewer and rewrite templates, validation rules, and development policy are documented. |
| Screenshot evidence (15) | Pending | No genuine screenshot files were available in the workspace during this audit. The transcripts supplement the required screenshot. |
| Optional Track B reviewer and rewrite | Partially verified | Mocked tests cover normal CLI integration, scoring, rewrite limits, validation, and output separation. The [controlled live diagnostic](track-b-live-review.md) records a genuine 7/10 to 10/10 rewrite, unchanged passing drafts, and 3.1 Flash-Lite fallback recovery for Instagram review. A live normal CLI run and a genuine rewrite screenshot remain pending. |
| n8n workflow export | Not applicable | The approved submission uses Python and a GitHub repository. |
| Final publication and submission | Pending | Publish the final reviewed commits with authorization, verify repository access, and attach the link, AGENTS.md, and genuine screenshots in Google Classroom Assignment 3. |

## Screenshot inventory

Use the original terminal screenshots. Multiple images may be needed for one complete run.

| Suggested path | Content and priority |
|---|---|
| `screenshots/01-track-a-professional.png` | Required as one option for the complete Track A capture. Show the command, successful model, X count, and all three JSON drafts. |
| `screenshots/02-track-a-educational.png` | Optional additional complete sample. Show the educational input, success, count, and output if an original capture is available. |
| `screenshots/03-track-a-friendly.png` | Optional additional complete sample. Show the friendly input, success, count, and output if an original capture is available. |
| `screenshots/04-track-b-review-and-rewrite.png` | Track B stretch evidence. Show the labeled fixture or original draft, score and threshold, feedback, rewrite decision, replacement, final score, and acceptance. |
| `screenshots/05-final-test-results.png` | Optional supplementary capture of the actual passing test summary. |

For the Track A screenshot requirement, any one complete sample can serve. Keep private configuration, credentials, and unrelated personal information outside every capture. The workspace contains the two original text transcripts and no screenshot substitutes.

## Classroom handoff

1. Verify that the final reviewed GitHub branch is published and accessible to the TA.
2. Open Assignment 3 in Google Classroom. Add the repository URL, AGENTS.md, and the genuine screenshot files.
3. Check that the attachments open and that the successful output is legible. Turn in the assignment and confirm the submission status.
