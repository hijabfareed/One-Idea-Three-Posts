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
| Final publication and submission | Pending | Publish the final reviewed commits with authorization, verify repository access, and attach the link, AGENTS.md, and genuine screenshots in Google Classroom Assignment 3. |

## Screenshot inventory

Use [the eight original captures in the README inventory](../README.md#final-vs-code-screenshots). The warehouse image is one complete Track A run, the friendly image shows successful live generation fallback, and the final two images show the regression command and its 162-pass result. The supply-chain image shows reviewer results and the three draft fields, with the closing JSON brace outside the visible capture.

For a future Track B rewrite capture, show the weak draft, score and threshold, feedback, rewrite, final score, and acceptance. Keep private configuration and credentials out of view.

## Classroom handoff

1. Verify that the final reviewed GitHub branch is published and accessible to the TA.
2. Open Assignment 3 in Google Classroom. Add the repository URL, AGENTS.md, and the genuine screenshot files.
3. Check that the attachments open and that the successful output is legible. Turn in the assignment and confirm the submission status.
