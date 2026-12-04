# Track B controlled live review

This diagnostic reused the genuine warehouse drafts from [Track A](track-a-live-cli.md). Only the original X draft was replaced with the manually constructed weak fixture shown below. The actual production review, rewrite, validation, and fallback components were used with an in-memory diagnostic cap. This was a controlled component run.

## Captured diagnostics

```text
Gemini attempt 1/3: gemini-3.5-flash-lite
Gemini succeeded with gemini-3.5-flash-lite after 1 attempt(s).
x: score 7/10 (threshold 8); feedback: "The draft is relevant and fits the X platform length constraint, but the tone is too simplistic and the phrasing lacks professional polish and substance."
Rewrite X once because its initial score was below 8.
Gemini attempt 1/3: gemini-3.5-flash-lite
Gemini succeeded with gemini-3.5-flash-lite after 1 attempt(s).
Gemini attempt 1/3: gemini-3.5-flash-lite
Gemini succeeded with gemini-3.5-flash-lite after 1 attempt(s).
x: score 10/10 (threshold 8); feedback: "The draft effectively addresses the core idea of improving warehouse handoffs with a professional tone, is well within the 280-character limit for X, and remains clear and engaging."
Gemini attempt 1/3: gemini-3.5-flash-lite
Gemini succeeded with gemini-3.5-flash-lite after 1 attempt(s).
linkedin: score 10/10 (threshold 8); feedback: "The draft effectively addresses the idea with a professional tone suitable for LinkedIn. It features two clear paragraphs separated by appropriate spacing, excellent readability, and avoids any unsupported facts or organizational claims."
Gemini attempt 1/3: gemini-3.5-flash-lite
Gemini attempt 1 failed: Gemini request failed (HTTP 503).
Gemini attempt 2/3: gemini-4-hydrogen
Gemini attempt 2 failed: The Gemini request timed out.
Gemini attempt 3/3: gemini-3.1-flash-lite
Gemini succeeded with gemini-3.1-flash-lite after 3 attempt(s).
instagram: score 10/10 (threshold 8); feedback: "The draft is well-structured for Instagram with a clear call to action and relevant hashtags. To further improve, consider adding a visual hook suggestion or emoji to increase engagement, as the text is currently quite formal for the platform."
```

## Recorded results

```json
{
  "context": {
    "idea": "Improve warehouse handoffs",
    "tone": "professional",
    "platform": "x",
    "draft": "Warehouse handoffs matter. Handoffs are good. Do handoffs better."
  },
  "original_x": "Improving warehouse handoffs is key to operational efficiency. Streamlining transitions between teams reduces bottlenecks and boosts productivity. How is your organization optimizing its logistics today? #SupplyChain #Logistics #Operations",
  "fixture": "Warehouse handoffs matter. Handoffs are good. Do handoffs better.",
  "fixture_validation": "passed",
  "threshold": 8,
  "reviews": {
    "initial X review": {
      "relevance": 2,
      "tone": 1,
      "platform": 2,
      "clarity": 1,
      "quality": 1,
      "feedback": "The draft is relevant and fits the X platform length constraint, but the tone is too simplistic and the phrasing lacks professional polish and substance.",
      "total": 7
    },
    "X rescore": {
      "relevance": 2,
      "tone": 2,
      "platform": 2,
      "clarity": 2,
      "quality": 2,
      "feedback": "The draft effectively addresses the core idea of improving warehouse handoffs with a professional tone, is well within the 280-character limit for X, and remains clear and engaging.",
      "total": 10
    },
    "initial linkedin review": {
      "relevance": 2,
      "tone": 2,
      "platform": 2,
      "clarity": 2,
      "quality": 2,
      "feedback": "The draft effectively addresses the idea with a professional tone suitable for LinkedIn. It features two clear paragraphs separated by appropriate spacing, excellent readability, and avoids any unsupported facts or organizational claims.",
      "total": 10
    },
    "initial instagram review": {
      "relevance": 2,
      "tone": 2,
      "platform": 2,
      "clarity": 2,
      "quality": 2,
      "feedback": "The draft is well-structured for Instagram with a clear call to action and relevant hashtags. To further improve, consider adding a visual hook suggestion or emoji to increase engagement, as the text is currently quite formal for the platform.",
      "total": 10
    }
  },
  "decision": "Rewrite X once because its initial score was below 8.",
  "rewritten_x": "Seamless warehouse handoffs are crucial for operational efficiency. Optimizing these transitions reduces errors and keeps your supply chain moving smoothly. How does your team manage shift changes?",
  "x_characters": 197,
  "rewrite_validation": "passed",
  "outcome": "All three drafts accepted.",
  "unchanged": {
    "linkedin": true,
    "instagram": true
  },
  "logical_requests": 5,
  "model_attempts": 7,
  "events": [
    {
      "operation": "initial X review",
      "requested_model": "gemini-3.5-flash-lite",
      "served_model": "gemini-3.5-flash-lite",
      "usage": {
        "candidates_token_count": 64,
        "prompt_token_count": 346,
        "prompt_tokens_details": [
          {
            "modality": "TEXT",
            "token_count": 346
          }
        ],
        "total_token_count": 410
      },
      "seconds": 3.049
    },
    {
      "operation": "X rewrite",
      "requested_model": "gemini-3.5-flash-lite",
      "served_model": "gemini-3.5-flash-lite",
      "usage": {
        "candidates_token_count": 41,
        "prompt_token_count": 281,
        "prompt_tokens_details": [
          {
            "modality": "TEXT",
            "token_count": 281
          }
        ],
        "total_token_count": 322
      },
      "seconds": 3.889
    },
    {
      "operation": "X rescore",
      "requested_model": "gemini-3.5-flash-lite",
      "served_model": "gemini-3.5-flash-lite",
      "usage": {
        "candidates_token_count": 74,
        "prompt_token_count": 361,
        "prompt_tokens_details": [
          {
            "modality": "TEXT",
            "token_count": 361
          }
        ],
        "total_token_count": 435
      },
      "seconds": 3.456
    },
    {
      "operation": "initial linkedin review",
      "requested_model": "gemini-3.5-flash-lite",
      "served_model": "gemini-3.5-flash-lite",
      "usage": {
        "candidates_token_count": 87,
        "prompt_token_count": 393,
        "prompt_tokens_details": [
          {
            "modality": "TEXT",
            "token_count": 393
          }
        ],
        "total_token_count": 480
      },
      "seconds": 7.718
    },
    {
      "operation": "initial instagram review",
      "requested_model": "gemini-3.5-flash-lite",
      "http_status": 503,
      "seconds": 1.252
    },
    {
      "operation": "initial instagram review",
      "requested_model": "gemini-4-hydrogen",
      "seconds": 60.021
    },
    {
      "operation": "initial instagram review",
      "requested_model": "gemini-3.1-flash-lite",
      "served_model": "gemini-3.1-flash-lite",
      "usage": {
        "candidates_token_count": 82,
        "prompt_token_count": 397,
        "prompt_tokens_details": [
          {
            "modality": "TEXT",
            "token_count": 397
          }
        ],
        "total_token_count": 479
      },
      "seconds": 2.082
    }
  ],
  "seconds": 82.364
}
```

No screenshot was captured from this execution. Submission still needs a genuine terminal capture of a live rewrite showing the input or labeled fixture, initial score and feedback, rewrite decision and replacement, final score, and acceptance. The transcript preserves the observed result for reference.
