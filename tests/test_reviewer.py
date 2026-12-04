# Encode realistic responses and inspect the JSON input in rendered prompts.
import json
# Mock the SDK session before any live requests are possible.
from unittest.mock import MagicMock

# Exercise real SDK response and error types with a fake request method.
import httpx2
from google.genai import errors, types
# Parameterize score and workflow boundaries.
import pytest
# Verify that invalid response contracts fail locally.
from pydantic import ValidationError

# Exercise the production CLI and reviewer with the same fake SDK.
import generator
import main
from reviewer import review_drafts
from schemas import Drafts, ReviewResult

# Use known valid drafts so test failures isolate reviewer behavior.
DRAFTS = Drafts(linkedin="Clear handoffs help teams.", x="Make handoffs clear.", instagram="Improve handoffs #Logistics")


# Build reviewer JSON with a known total from the five individual criteria.
def score(*values: int) -> dict:
    # Attach independently supplied scores and actionable feedback.
    return dict(zip(("relevance", "tone", "platform", "clarity", "quality"), values, strict=True), feedback="Clarify the next step.")


# Verify both endpoints of the score scale and the acceptance boundary.
@pytest.mark.parametrize(("values", "total"), [((0, 0, 0, 0, 0), 0), ((2, 2, 1, 1, 1), 7), ((2, 2, 2, 1, 1), 8), ((2, 2, 2, 2, 1), 9), ((2, 2, 2, 2, 2), 10)])
def test_score_total(values, total):
    # Validate the score object and calculate its total in Python.
    assert ReviewResult.model_validate(score(*values)).total == total


# Refuse coercion and out-of-range values for scores.
@pytest.mark.parametrize("value", [True, "2", 2.0, -1, 3])
def test_invalid_score(value):
    # Reject malformed data rather than treating it as a weak score.
    with pytest.raises(ValidationError):
        # Replace one criterion with the invalid value.
        ReviewResult.model_validate({**score(2, 2, 2, 2, 2), "tone": value})


# Reject incomplete reviews and extra model-provided metadata.
@pytest.mark.parametrize("problem", ["missing", "missing_feedback", "blank", "total"])
def test_invalid_review_shape(problem):
    # Start from a complete review and introduce one defect.
    data = score(2, 2, 2, 2, 2)
    # Remove or replace just the selected field.
    if problem == "missing":
        # Omit one required criterion.
        del data["quality"]
    elif problem == "missing_feedback":
        # Feedback is required even for a passing score.
        del data["feedback"]
    elif problem == "blank":
        # Whitespace does not describe actionable feedback.
        data["feedback"] = " \n "
    else:
        # A supplied total could disagree with the computed value.
        data["total"] = 10
    # Expect the strict local schema to catch the defect.
    with pytest.raises(ValidationError):
        # Validate the modified response.
        ReviewResult.model_validate(data)


# Intercept requests for all tests that exercise Gemini integration.
@pytest.fixture
def request_mock(monkeypatch):
    # Keep the local file and actual credential entirely out of these tests.
    monkeypatch.setattr(generator, "load_dotenv", MagicMock())
    # Configure synthetic values for the fake SDK session.
    monkeypatch.setenv("GEMINI_API_KEY", "mock-only")
    # Configure three distinct models so fallback order can be exercised.
    for name, model in zip(generator._MODEL_VARIABLES, ("gemini-primary", "gemini-first", "gemini-second"), strict=True):
        # Supply each model at the normal application configuration boundary.
        monkeypatch.setenv(name, model)
    # Isolate the fixture from any local timeout override.
    monkeypatch.delenv("GEMINI_TIMEOUT_SECONDS", raising=False)
    # Capture calls inside the SDK client context manager.
    client = MagicMock()
    # Replace the real client before invocation.
    monkeypatch.setattr(generator.genai, "Client", client)
    # Yield the same fake request method across logical operations.
    return client.return_value.__enter__.return_value.models.generate_content


# Wrap raw response text or JSON objects in the actual SDK response shape.
def response(payload):
    # Use raw strings to preserve deliberately malformed JSON.
    text = payload if isinstance(payload, str) else json.dumps(payload)
    # Place the text in the response's first candidate.
    return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(parts=[types.Part(text=text)]))])


# Define reusable passing and weak scores at the workflow boundary.
PASS = score(2, 2, 2, 1, 1)
# Score the draft just below the acceptance threshold.
WEAK = score(2, 2, 1, 1, 1)


# Extract the runtime JSON from the actual rendered request.
def context(call):
    # Separate fixed instructions from the exact input sent to Gemini.
    return json.loads(call.kwargs["contents"].split("\n## Context", 1)[1].splitlines()[3])


# Test the optional CLI path end to end with exact-threshold and above-threshold scores.
def test_all_pass_cli(request_mock, capsys):
    # Queue generation followed by three independent passing reviews.
    request_mock.side_effect = [response(item) for item in (DRAFTS.model_dump(), PASS, score(2, 2, 2, 2, 1), PASS)]
    # Enable the reviewer explicitly on the normal CLI entry point.
    assert main.main(["--idea", "handoffs", "--tone", "professional", "--review"]) == 0
    # Keep JSON and review diagnostics on separate streams.
    streams = capsys.readouterr()
    # Preserve every accepted draft and exclude all scoring metadata.
    assert json.loads(streams.out) == DRAFTS.model_dump()
    # Confirm issue-free acceptance without spending rewrite requests.
    assert request_mock.call_count == 4 and "score 8/10" in streams.err and "rewrite" not in streams.err
    # Verify the rendered review inputs and order across platforms.
    assert [context(call)["platform"] for call in request_mock.call_args_list[1:]] == ["linkedin", "x", "instagram"]


# Exercise one or two weak platforms and successful first or second rewrites.
@pytest.mark.parametrize("multiple", [False, True])
def test_rewrites_only_weak_drafts(request_mock, multiple):
    # Arrange one weak X draft and optionally a weak Instagram draft.
    items = [PASS, WEAK, {"draft": "Clarify the handoff."}, PASS]
    # Make the first Instagram rewrite valid but still below threshold.
    items.extend([WEAK, {"draft": "Start here #Logistics"}, WEAK, {"draft": "Clarify the handoff #Logistics"}, PASS] if multiple else [PASS])
    # Convert the planned exchanges into mocked Gemini responses.
    request_mock.side_effect = [response(item) for item in items]
    # Run the reviewer with the original validated drafts.
    result = review_drafts("handoffs", "professional", DRAFTS)
    # Preserve the passing LinkedIn draft and apply only accepted changes.
    assert result.linkedin == DRAFTS.linkedin and result.x == "Clarify the handoff."
    # Confirm second-attempt acceptance or preservation for Instagram.
    assert result.instagram == ("Clarify the handoff #Logistics" if multiple else DRAFTS.instagram)
    # Verify feedback was passed as data and the valid rewrite was rescored.
    assert context(request_mock.call_args_list[2])["feedback"] == WEAK["feedback"]
    # Verify rescoring used the replacement text.
    assert context(request_mock.call_args_list[3])["draft"] == result.x
    # Ensure the reviewer used no extra calls beyond its planned exchanges.
    assert request_mock.call_count == len(items)


# Cover malformed JSON and both independent platform constraints.
@pytest.mark.parametrize(("platform", "invalid", "valid"), [("x", "{", "Clear handoff."), ("x", {"draft": "x" * 280}, "Clear handoff."), ("instagram", {"draft": "No hashtags"}, "Clear handoff #Logistics")])
def test_invalid_rewrite_consumes_attempt_without_rescore(request_mock, platform, invalid, valid):
    # Queue passing reviews for platforms before the weak target.
    before = [PASS] if platform == "x" else [PASS, PASS]
    # Keep the remaining Instagram review when X was the target.
    after = [PASS] if platform == "x" else []
    # Use one invalid rewrite followed by a valid second attempt.
    request_mock.side_effect = [response(item) for item in [*before, WEAK, invalid, {"draft": valid}, PASS, *after]]
    # Require the second attempt to return the accepted text.
    assert getattr(review_drafts("handoffs", "professional", DRAFTS), platform) == valid
    # Both attempts must use the last valid draft rather than the invalid response.
    assert context(request_mock.call_args_list[len(before) + 2])["draft"] == getattr(DRAFTS, platform)
    # Invalid content must not trigger its own scoring request.
    assert request_mock.call_count == len(before) + len(after) + 4


# Verify the reviewer never prints rejected content or runs a third rewrite.
def test_cli_exhaustion(request_mock, capsys):
    # Generate valid originals and supply two valid but still weak rewrites.
    request_mock.side_effect = [response(item) for item in (DRAFTS.model_dump(), WEAK, {"draft": "First rewrite."}, WEAK, {"draft": "Second rewrite."}, WEAK)]
    # Require a terminal failure at the CLI.
    assert main.main(["--idea", "handoffs", "--tone", "professional", "--review"]) == 1
    # Keep the error on stderr and the data stream empty.
    streams = capsys.readouterr()
    # Report the exact bounded exhaustion.
    assert streams.out == "" and "after 2 rewrite attempts" in streams.err and request_mock.call_count == 6


# Verify that default Track A still makes only its original request.
def test_default_cli_skips_reviewer(request_mock, capsys):
    # Return one valid response and arrange no reviewer responses.
    request_mock.return_value = response(DRAFTS.model_dump())
    # Run without the optional flag.
    assert main.main(["--idea", "handoffs", "--tone", "professional"]) == 0
    # Confirm one logical request and the unchanged stdout contract.
    assert request_mock.call_count == 1 and json.loads(capsys.readouterr().out) == DRAFTS.model_dump()


# Test fallback for both transport and eligible provider failures.
@pytest.mark.parametrize("failure", [httpx2.ReadTimeout("private details"), errors.APIError(503, {})])
def test_reviewer_uses_shared_fallback(request_mock, failure):
    # Fail twice, then allow the next model to review the first draft.
    request_mock.side_effect = [failure, failure, response(PASS), response(PASS), response(PASS)]
    # Accept the original outputs once all three reviews pass.
    assert review_drafts("handoffs", "professional", DRAFTS) == DRAFTS
    # Enforce the same order and bound as the generator.
    assert [call.kwargs["model"] for call in request_mock.call_args_list[:3]] == ["gemini-primary", "gemini-first", "gemini-second"]
    # Count the two remaining reviews without hidden retries.
    assert request_mock.call_count == 5


# Stop on malformed reviews and permanent provider failures.
@pytest.mark.parametrize(("failure", "error_type"), [(response({"tone": 2}), ValidationError), (errors.APIError(401, {}), generator.GenerationError)])
def test_reviewer_stops_on_terminal_failure(request_mock, failure, error_type):
    # Queue only the first unsuccessful review.
    request_mock.side_effect = [failure]
    # Preserve the original failure category.
    with pytest.raises(error_type):
        # Run the actual review workflow.
        review_drafts("handoffs", "professional", DRAFTS)
    # Never rewrite on an unavailable score.
    assert request_mock.call_count == 1


# Exercise the maximum budget with two transient errors per logical request.
def test_maximum_track_b_budget(request_mock, capsys):
    # Start with generation, then spend two rewrites and three scores per platform.
    items = [DRAFTS.model_dump()]
    # Use valid replacements for all platforms, including Instagram's hashtag.
    for draft in DRAFTS.model_dump().values():
        # Accept only the second rewrite to reach the logical request limit.
        items.extend([WEAK, {"draft": draft}, WEAK, {"draft": draft}, PASS])
    # Put two retryable model failures before every successful response.
    request_mock.side_effect = [attempt for item in items for attempt in (errors.APIError(503, {}), errors.APIError(503, {}), response(item))]
    # Run the entire pipeline through the normal CLI.
    assert main.main(["--idea", "handoffs", "--tone", "professional", "--review"]) == 0
    # Confirm the documented cap and unchanged output schema.
    assert len(items) == 16 and request_mock.call_count == 48
    # Verify diagnostics do not enter the output object even at maximum budget.
    assert json.loads(capsys.readouterr().out) == DRAFTS.model_dump()
