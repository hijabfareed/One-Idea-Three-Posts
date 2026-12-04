# Quote reviewer feedback on one diagnostic line.
import json
# Recognize credentials that must never appear in diagnostics.
import re
# Keep progress and scores separate from the assignment JSON.
import sys
# Find the reviewer templates alongside the project code.
from pathlib import Path

# Reuse the same Gemini client policy for both reviewer operations.
from generator import GenerationError, request_structured
# Insert idea, tone, draft and feedback as JSON data.
from prompts import render_prompt
# Keep review metadata and one-platform rewrites out of the draft contract.
from schemas import Drafts, ReviewResult, RewriteResult
# Apply strict JSON handling and existing platform checks.
from validator import parse_response_json, validate_platforms

# Find the fixed review and rewrite prompt files regardless of the working directory.
_PROMPTS = Path(__file__).resolve().parent / "prompts"
# Accept a score of eight or better and bound rewriting independently for each platform.
_THRESHOLD = 8
# Prevent repeated requests when a draft fails to improve.
_MAX_REWRITES = 2
# Redact Gemini key-shaped strings from model-provided feedback.
_KEY_PATTERN = re.compile(r"AIza[\w-]{30,}")


# Request and validate a review of exactly one platform draft.
def _score(context: dict[str, str]) -> ReviewResult:
    # Use the approved fallback policy and compute the score only after local validation.
    return request_structured(
        lambda: render_prompt(_PROMPTS / "review.txt", context),
        ReviewResult,
        lambda raw: ReviewResult.model_validate(parse_response_json(raw)),
    )


# Request one rewrite and validate the proposed replacement against the whole draft object.
def _rewrite(context: dict[str, str], feedback: str, drafts: Drafts) -> Drafts:
    # Add feedback as input data rather than as new prompt instructions.
    data = {**context, "feedback": feedback}

    # Validate a single response before allowing its text to become a candidate.
    def validate(raw: str) -> Drafts:
        # Reject malformed responses and attempts to rewrite other fields.
        replacement = RewriteResult.model_validate(parse_response_json(raw))
        # Replace only the selected field and rerun the strict three-field schema.
        candidate = Drafts.model_validate({**drafts.model_dump(), context["platform"]: replacement.draft})
        # Enforce X length and Instagram hashtags without editing the returned text.
        return validate_platforms(candidate)

    # Use the existing client and error policy for one logical rewrite.
    return request_structured(lambda: render_prompt(_PROMPTS / "rewrite.txt", data), RewriteResult, validate)


# Keep safe review feedback with its score on stderr for submission evidence.
def _report(platform: str, result: ReviewResult) -> None:
    # Redact possible credentials and escape control characters before displaying feedback.
    feedback = json.dumps(_KEY_PATTERN.sub("[redacted]", result.feedback))
    # Report only the independently calculated score and quoted feedback.
    print(f"{platform}: score {result.total}/10 (threshold {_THRESHOLD}); feedback: {feedback}", file=sys.stderr)


# Review each validated Track A draft and return only a fully accepted set.
def review_drafts(idea: str, tone: str, drafts: Drafts) -> Drafts:
    # Check platforms in the same order as the final JSON contract.
    for platform, text in drafts.model_dump().items():
        # Preserve the idea and tone across scoring and any rewrites.
        context = {"idea": idea, "tone": tone, "platform": platform, "draft": text}
        # Score the original before spending any requests on this platform.
        result = _score(context)
        # Show the original score and feedback.
        _report(platform, result)
        # Enter the rewrite budget only while the current score is below threshold.
        for attempt in range(1, _MAX_REWRITES + 1):
            # Leave passing content exactly as it was received.
            if result.total >= _THRESHOLD:
                # Stop this platform's loop before sending a rewrite.
                break
            # Identify each rewrite without putting diagnostic fields in stdout.
            print(f"{platform}: rewrite {attempt}/{_MAX_REWRITES}", file=sys.stderr)
            # Treat only invalid rewrite content as a consumed attempt that can be repeated.
            try:
                # Keep the candidate separate from the accepted drafts.
                candidate = _rewrite(context, result.feedback, drafts)
            # Provider failures use GenerationError and still stop the workflow.
            except ValueError:
                # Report the failure without displaying untrusted invalid content.
                print(f"{platform}: invalid rewrite discarded", file=sys.stderr)
                # Preserve the last valid text and feedback when trying again.
                continue
            # Rescore the valid candidate using the original idea and tone.
            context["draft"] = getattr(candidate, platform)
            # Refuse to continue on a malformed review or provider failure.
            result = _score(context)
            # Record the rewritten draft's new score.
            _report(platform, result)
            # Accept only a valid candidate meeting the threshold.
            if result.total >= _THRESHOLD:
                # Carry the accepted replacement forward to later platforms.
                drafts = candidate
        # Stop with a nonzero CLI status if a platform never met the threshold.
        if result.total < _THRESHOLD:
            # Explain which platform exhausted its budget without returning rejected drafts.
            raise GenerationError(f"{platform} did not reach {_THRESHOLD}/10 after {_MAX_REWRITES} rewrite attempts.")
        # Document which platform passed while preserving the JSON output contract.
        print(f"{platform}: accepted", file=sys.stderr)
    # Recheck platform constraints before returning the complete accepted result.
    return validate_platforms(drafts)
