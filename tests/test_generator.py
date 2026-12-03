# Build realistic response text without calling Gemini.
import json

# Supply the SDK response's text attribute in tests.
from types import SimpleNamespace

# Replace the SDK client and dotenv loader before generation.
from unittest.mock import MagicMock

# Simulate the SDK transport's timeout and connection errors.
import httpx2

# Isolate settings and validate success and failure cases.
import pytest

# Construct representative SDK errors without a server.
from google.genai import errors

# Exercise typed prompt and candidate safety metadata.
from google.genai import types

# Assert schema failures retain their proper type.
from pydantic import ValidationError

# Patch the dependencies at the point where the generator uses them.
import generator

# Verify the exact response schema sent in the request.
from schemas import Drafts


# Guard every test in this file from network or private configuration access.
@pytest.fixture(autouse=True)
# Supply a fake client constructor with an inspectable call history.
def client_mock(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    # Use a synthetic value that cannot authenticate.
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-placeholder")
    # Use synthetic identifiers that pass local syntax checks.
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-primary")
    # Provide the first fallback for every isolated test.
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL_1", "gemini-test-first")
    # Provide the final fallback without reading private settings.
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL_2", "gemini-test-second")
    # Isolate tests from any developer override.
    monkeypatch.delenv("GEMINI_TIMEOUT_SECONDS", raising=False)
    # Prevent the loader from opening a local .env.
    monkeypatch.setattr(generator, "load_dotenv", MagicMock())
    # Allow the fake SDK session to act as a context manager.
    client = MagicMock()
    # Intercept construction before any network-capable client exists.
    monkeypatch.setattr(generator.genai, "Client", client)
    # Let tests inspect calls or program simulated failures.
    return client


# Supply the default unblocked metadata alongside fake response text.
def _response(text: str | None) -> SimpleNamespace:
    # Mirror the response attributes inspected by the generator.
    return SimpleNamespace(text=text, candidates=None, prompt_feedback=None)


# Validate the complete handoff and output separation.
def test_generates_all_drafts_with_one_structured_request(client_mock: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:
    # Use valid content for all platforms.
    expected = {"linkedin": "Improve one handoff.\n\nMeasure the result.", "x": "Improve one handoff.", "instagram": "Start with one handoff. #Operations"}
    # Access the fake session returned by the context manager.
    session = client_mock.return_value.__enter__.return_value
    # Simulate Gemini returning JSON text.
    session.models.generate_content.return_value = _response(json.dumps(expected))

    # Exercise configuration, prompting, and validation together.
    drafts = generator.generate_drafts("Improve handoffs", "professional")

    # Confirm the validator returns the original decoded drafts.
    assert drafts.model_dump() == expected
    # Confirm configuration remains project-local and explicit settings win.
    generator.load_dotenv.assert_called_once_with(dotenv_path=generator._ENV_PATH, override=False, interpolate=False)
    # Verify only one SDK client is created.
    client_mock.assert_called_once()
    # Inspect the transport settings passed to the constructor.
    client_options = client_mock.call_args.kwargs
    # Verify the Developer API uses the designated key.
    assert client_options["vertexai"] is False and client_options["api_key"] == "test-key-placeholder"
    # Verify the default is sent in milliseconds.
    assert client_options["http_options"].timeout == 60_000
    # Ensure the request has no automatic retries.
    assert client_options["http_options"].retry_options.attempts == 1
    # Keep all three drafts in one model call.
    session.models.generate_content.assert_called_once()
    # Inspect the actual model request.
    request = session.models.generate_content.call_args.kwargs
    # Confirm the first model comes from configuration.
    assert request["model"] == "gemini-test-primary"
    # Verify the approved prompt carries both input values.
    assert '{"idea": "Improve handoffs", "tone": "professional"}' in request["contents"]
    # Confirm the response is requested as JSON.
    assert request["config"].response_mime_type == "application/json"
    # Keep the provider schema aligned with local validation.
    assert request["config"].response_json_schema == Drafts.model_json_schema()
    # Confirm the client closes after the request.
    client_mock.return_value.__exit__.assert_called_once()
    # Inspect the streams after successful generation.
    captured = capsys.readouterr()
    # Preserve stdout for the caller's three-field JSON.
    assert captured.out == "" and "gemini-test-primary after 1 attempt(s)" in captured.err


# Cover every required setting individually.
@pytest.mark.parametrize("variable", ["GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODEL_1", "GEMINI_FALLBACK_MODEL_2"])
# Test absent settings and whitespace-only settings.
@pytest.mark.parametrize("value", [None, " \t "])
# Model missing settings without touching the real .env.
def test_configuration_failure_stops_before_client_creation(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, variable: str, value: str | None) -> None:
    # Delete the synthetic setting to simulate an absent value.
    if value is None:
        # Remove the variable to exercise a genuinely absent setting.
        monkeypatch.delenv(variable)
    # Supply a whitespace-only value when the variable exists but is empty for practical purposes.
    else:
        # Put the supplied blank value into the isolated environment.
        monkeypatch.setenv(variable, value)
    # Identify which setting the caller needs.
    with pytest.raises(generator.GenerationError, match=f"{variable} is required"):
        # Verify failure at the public entry point.
        generator.generate_drafts("idea", "tone")
    # Ensure configuration errors never reach the SDK.
    client_mock.assert_not_called()


# Cover dotenv failure without reading a file.
def test_unreadable_configuration_has_safe_error(client_mock: MagicMock) -> None:
    # Simulate a file read failure.
    generator.load_dotenv.side_effect = PermissionError("simulated private details")
    # Require a safe diagnostic.
    with pytest.raises(generator.GenerationError, match="Could not read the local Gemini configuration") as failure:
        # Exercise the constructor path with the simulated failure.
        generator.generate_drafts("idea", "tone")
    # Keep the exception context out of a normal traceback.
    assert failure.value.__suppress_context__
    # Never start a client after configuration fails.
    client_mock.assert_not_called()


# Cover permanent and ambiguous errors that must never advance.
@pytest.mark.parametrize(("code", "message"), [(400, "rejected"), (401, "authentication"), (403, "denied"), (404, "could not find"), (422, "HTTP 422")])
# Simulate the status returned by the SDK.
def test_api_error_has_safe_diagnostic(client_mock: MagicMock, code: int, message: str) -> None:
    # Configure the fake network operation.
    session = client_mock.return_value.__enter__.return_value
    # Include details that must stay out of diagnostics.
    session.models.generate_content.side_effect = errors.APIError(code, {"error": {"message": "private provider body"}})
    # Verify the application's status-specific message.
    with pytest.raises(generator.GenerationError, match=message) as failure:
        # Exercise the provider error path.
        generator.generate_drafts("idea", "tone")
    # Prevent raw provider content from appearing in the public error or traceback.
    assert "private provider body" not in str(failure.value) and failure.value.__suppress_context__
    # A provider failure must not trigger another application call.
    session.models.generate_content.assert_called_once()


# Exercise every eligible API status plus transport and confirmed model errors.
@pytest.mark.parametrize(("failure", "message"), [
    (errors.APIError(408, {}), "timed out"),
    (errors.APIError(429, {}), "quota"),
    (errors.APIError(500, {}), "HTTP 500"),
    (errors.APIError(502, {}), "HTTP 502"),
    (errors.APIError(503, {}), "HTTP 503"),
    (errors.APIError(504, {}), "timed out"),
    (errors.APIError(404, {"status": "NOT_FOUND", "message": "models/gemini-test-primary is not found for API version v1beta"}), "could not find"),
    (httpx2.ReadTimeout("private transport details"), "timed out"),
    (httpx2.ConnectError("private transport details"), "network request"),
])
# Verify each eligible failure advances exactly once.
def test_eligible_failure_uses_first_fallback(client_mock: MagicMock, capsys: pytest.CaptureFixture[str], failure: Exception, message: str) -> None:
    # Inspect attempts on the single mocked session.
    request = client_mock.return_value.__enter__.return_value.models.generate_content
    # Succeed on the first fallback.
    request.side_effect = [failure, _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')]
    # Confirm the validated fallback result reaches the caller.
    assert generator.generate_drafts("idea", "tone").x == "draft"
    # Confirm priority and immediate return on success.
    assert [call.kwargs["model"] for call in request.call_args_list] == ["gemini-test-primary", "gemini-test-first"]
    # Verify the diagnostics are separate and sanitized.
    captured = capsys.readouterr()
    # Report the category without raw network details.
    assert captured.out == "" and message in captured.err and "private transport details" not in captured.err


# Exercise missing and blank model text.
@pytest.mark.parametrize("text", [None, "", " \n "])
# Provide no usable text on the primary model.
def test_empty_response_uses_fallback(client_mock: MagicMock, capsys: pytest.CaptureFixture[str], text: str | None) -> None:
    # Track every attempted model.
    request = client_mock.return_value.__enter__.return_value.models.generate_content
    # Return valid text from the first fallback.
    request.side_effect = [_response(text), _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')]
    # Check fallback validation succeeds.
    assert generator.generate_drafts("idea", "tone").x == "draft"
    # Confirm a single switch and a specific diagnostic.
    assert request.call_count == 2 and "returned no draft text" in capsys.readouterr().err


# Exercise JSON, schema, and platform failures at the integration boundary.
@pytest.mark.parametrize(
    # Verify the expected class and a useful portion of each diagnostic.
    ("text", "exception_type", "message"),
    [
        ("not JSON", ValueError, "Invalid JSON response"),
        ('{"x":"first","x":"second"}', ValueError, "duplicate object key"),
        ('{"linkedin":"draft","x":"draft"}', ValidationError, "instagram"),
        (json.dumps({"linkedin": "draft", "x": "x" * 280, "instagram": "caption #Tag"}), ValueError, "received 280"),
        ('{"linkedin":"draft","x":"draft","instagram":"caption"}', ValueError, "recognizable hashtag"),
    ],
)
# Prove structured output still goes through the real local validator.
def test_invalid_provider_text_is_rejected(client_mock: MagicMock, text: str, exception_type: type[ValueError], message: str) -> None:
    # Supply the raw result without a network call.
    session = client_mock.return_value.__enter__.return_value
    # Preserve malformed or invalid text for local validation.
    session.models.generate_content.return_value = _response(text)
    # Verify the appropriate validation error reaches the caller.
    with pytest.raises(exception_type, match=message):
        # Run the complete mocked generation path.
        generator.generate_drafts("idea", "tone")
    # Invalid generated content must stop without fallback.
    session.models.generate_content.assert_called_once()


# Verify all three attempts share one local request contract.
def test_second_fallback_reuses_prompt_and_schema(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    # Count renders while using the real prompt builder.
    build = MagicMock(wraps=generator.build_generation_prompt)
    # Install the counting wrapper so the test can verify prompt reuse.
    monkeypatch.setattr(generator, "build_generation_prompt", build)
    # Record model choices and request options.
    request = client_mock.return_value.__enter__.return_value.models.generate_content
    # Make the third attempt succeed after two eligible failures.
    request.side_effect = [errors.APIError(503, {}), _response(None), _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')]
    # Return validated drafts from the last fallback.
    assert generator.generate_drafts("idea", "tone").x == "draft"
    # A fallback must never rebuild the prompt.
    build.assert_called_once_with("idea", "tone")
    # Compare chronological request arguments.
    calls = [call.kwargs for call in request.call_args_list]
    # Check priority across the entire sequence.
    assert [call["model"] for call in calls] == ["gemini-test-primary", "gemini-test-first", "gemini-test-second"]
    # Reuse the exact prompt and schema configuration.
    assert all(call["contents"] == calls[0]["contents"] and call["config"] is calls[0]["config"] for call in calls)


# Check the hard request limit when every model fails.
def test_exhaustion_stops_after_three_attempts(client_mock: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:
    # Record calls for the exhaustion check.
    request = client_mock.return_value.__enter__.return_value.models.generate_content
    # Fail every attempt with an eligible status.
    request.side_effect = errors.APIError(503, {"message": "private provider body"})
    # Report the count and last safe category.
    with pytest.raises(generator.GenerationError, match="exhausted after 3 attempts.*HTTP 503") as failure:
        # Exercise the full fallback sequence.
        generator.generate_drafts("idea", "tone")
    # Prevent a fourth call after the final fallback.
    assert request.call_count == 3
    # Inspect the diagnostics without exposing SDK payloads.
    captured = capsys.readouterr()
    # Report exhaustion on stderr.
    assert captured.out == "" and "exhausted after 3 attempts" in captured.err
    # Keep the original error body private.
    assert "private provider body" not in captured.err + str(failure.value) and failure.value.__suppress_context__


# Test actual SDK metadata for prompt and candidate safety blocks.
@pytest.mark.parametrize(("feedback", "candidates"), [
    (types.GenerateContentResponsePromptFeedback(block_reason="SAFETY"), []),
    (None, [types.Candidate(finish_reason="SAFETY")]),
    (None, [types.Candidate(safety_ratings=[types.SafetyRating(blocked=True)])]),
])
# Never treat a policy block as an ordinary empty response.
def test_safety_block_stops_before_fallback(client_mock: MagicMock, feedback: types.GenerateContentResponsePromptFeedback | None, candidates: list[types.Candidate]) -> None:
    # Intercept the first attempt.
    request = client_mock.return_value.__enter__.return_value.models.generate_content
    # Simulate a genuine SDK response shape.
    request.return_value = types.GenerateContentResponse(prompt_feedback=feedback, candidates=candidates)
    # Surface an explicit policy-block diagnostic.
    with pytest.raises(generator.GenerationError, match="content policy"):
        # Make sure validation stops immediately.
        generator.generate_drafts("idea", "tone")
    # A fallback must never bypass the block.
    request.assert_called_once()


# Reject duplicates even with a resource prefix, and reject non-Gemini identifiers.
@pytest.mark.parametrize(("model", "message"), [("models/gemini-test-primary", "distinct"), ("other-provider-model", "valid Gemini model identifiers")])
# Check model settings before any connection or diagnostics.
def test_invalid_model_order_never_creates_client(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, model: str, message: str) -> None:
    # Set the invalid value in the isolated test environment.
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL_1", model)
    # Require a useful validation message.
    with pytest.raises(generator.GenerationError, match=message):
        # Exercise settings validation at the entry point.
        generator.generate_drafts("idea", "tone")
    # Invalid settings must never reach Gemini.
    client_mock.assert_not_called()


# Exercise both bounds and a custom timeout.
@pytest.mark.parametrize(("seconds", "milliseconds"), [("1", 1_000), (" 45 ", 45_000), ("120", 120_000)])
# Verify the setting reaches the actual client options.
def test_timeout_override_reaches_sdk(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, seconds: str, milliseconds: int) -> None:
    # Supply the timeout without editing local configuration.
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", seconds)
    # Prepare a successful fake request.
    request = client_mock.return_value.__enter__.return_value.models.generate_content
    # Allow the function to return validated content.
    request.return_value = _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')
    # Run configuration through the public entry point.
    generator.generate_drafts("idea", "tone")
    # Inspect the settings sent to the SDK.
    options = client_mock.call_args.kwargs["http_options"]
    # Convert units without changing the retry budget.
    assert options.timeout == milliseconds and options.retry_options.attempts == 1


# Cover invalid formats and values outside the accepted range.
@pytest.mark.parametrize("seconds", ["", "0", "-1", "1.5", "NaN", "121", "1000"])
# Ensure invalid configuration is permanent.
def test_invalid_timeout_stops_before_client_creation(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, seconds: str) -> None:
    # Inject the invalid setting into the isolated test environment.
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", seconds)
    # Require a clear configuration error.
    with pytest.raises(generator.GenerationError, match="GEMINI_TIMEOUT_SECONDS must be a whole number from 1 to 120"):
        # Exercise the same entry point the CLI will use.
        generator.generate_drafts("idea", "tone")
    # Prevent requests with invalid timeout settings.
    client_mock.assert_not_called()
