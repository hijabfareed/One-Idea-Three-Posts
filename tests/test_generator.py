import json  # Build realistic response text without calling Gemini.
from types import SimpleNamespace  # Supply the SDK response's text attribute in tests.
from unittest.mock import MagicMock  # Replace the SDK client and dotenv loader before generation.

import httpx2  # Simulate the SDK transport's timeout and connection errors.
import pytest  # Isolate settings and validate success and failure cases.
from google.genai import errors  # Construct representative SDK errors without a server.
from google.genai import types  # Exercise typed prompt and candidate safety metadata.
from pydantic import ValidationError  # Assert schema failures retain their proper type.

import generator  # Patch the dependencies at the point where the generator uses them.
from schemas import Drafts  # Verify the exact response schema sent in the request.


@pytest.fixture(autouse=True)  # Guard every test in this file from network or private configuration access.
def client_mock(monkeypatch: pytest.MonkeyPatch) -> MagicMock:  # Supply a fake client constructor with an inspectable call history.
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-placeholder")  # Use a synthetic value that cannot authenticate.
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-primary")  # Use synthetic identifiers that pass local syntax checks.
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL_1", "gemini-test-first")  # Provide the first fallback for every isolated test.
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL_2", "gemini-test-second")  # Provide the final fallback without reading private settings.
    monkeypatch.delenv("GEMINI_TIMEOUT_SECONDS", raising=False)  # Isolate tests from any developer override.
    monkeypatch.setattr(generator, "load_dotenv", MagicMock())  # Prevent the loader from opening a local .env.
    client = MagicMock()  # Allow the fake SDK session to act as a context manager.
    monkeypatch.setattr(generator.genai, "Client", client)  # Intercept construction before any network-capable client exists.
    return client  # Let tests inspect calls or program simulated failures.


def _response(text: str | None) -> SimpleNamespace:  # Supply the default unblocked metadata alongside fake response text.
    return SimpleNamespace(text=text, candidates=None, prompt_feedback=None)  # Mirror the response attributes inspected by the generator.


def test_generates_all_drafts_with_one_structured_request(client_mock: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:  # Validate the complete handoff and output separation.
    expected = {"linkedin": "Improve one handoff.\n\nMeasure the result.", "x": "Improve one handoff.", "instagram": "Start with one handoff. #Operations"}  # Use valid content for all platforms.
    session = client_mock.return_value.__enter__.return_value  # Access the fake session returned by the context manager.
    session.models.generate_content.return_value = _response(json.dumps(expected))  # Simulate Gemini returning JSON text.

    drafts = generator.generate_drafts("Improve handoffs", "professional")  # Exercise configuration, prompting, and validation together.

    assert drafts.model_dump() == expected  # Confirm the validator returns the original decoded drafts.
    generator.load_dotenv.assert_called_once_with(dotenv_path=generator._ENV_PATH, override=False, interpolate=False)  # Confirm configuration remains project-local and explicit settings win.
    client_mock.assert_called_once()  # Verify only one SDK client is created.
    client_options = client_mock.call_args.kwargs  # Inspect the transport settings passed to the constructor.
    assert client_options["vertexai"] is False and client_options["api_key"] == "test-key-placeholder"  # Verify the Developer API uses the designated key.
    assert client_options["http_options"].timeout == 60_000  # Verify the default is sent in milliseconds.
    assert client_options["http_options"].retry_options.attempts == 1  # Ensure the request has no automatic retries.
    session.models.generate_content.assert_called_once()  # Keep all three drafts in one model call.
    request = session.models.generate_content.call_args.kwargs  # Inspect the actual model request.
    assert request["model"] == "gemini-test-primary"  # Confirm the first model comes from configuration.
    assert '{"idea": "Improve handoffs", "tone": "professional"}' in request["contents"]  # Verify the approved prompt carries both input values.
    assert request["config"].response_mime_type == "application/json"  # Confirm the response is requested as JSON.
    assert request["config"].response_json_schema == Drafts.model_json_schema()  # Keep the provider schema aligned with local validation.
    client_mock.return_value.__exit__.assert_called_once()  # Confirm the client closes after the request.
    captured = capsys.readouterr()  # Inspect the streams after successful generation.
    assert captured.out == "" and "gemini-test-primary after 1 attempt(s)" in captured.err  # Preserve stdout for the caller's three-field JSON.


@pytest.mark.parametrize("variable", ["GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODEL_1", "GEMINI_FALLBACK_MODEL_2"])  # Cover every required setting individually.
@pytest.mark.parametrize("value", [None, " \t "])  # Test absent settings and whitespace-only settings.
def test_configuration_failure_stops_before_client_creation(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, variable: str, value: str | None) -> None:  # Model missing settings without touching the real .env.
    if value is None:  # Delete the synthetic setting to simulate an absent value.
        monkeypatch.delenv(variable)
    else:  # Supply a whitespace-only value when the variable exists but is empty for practical purposes.
        monkeypatch.setenv(variable, value)
    with pytest.raises(generator.GenerationError, match=f"{variable} is required"):  # Identify which setting the caller needs.
        generator.generate_drafts("idea", "tone")  # Verify failure at the public entry point.
    client_mock.assert_not_called()  # Ensure configuration errors never reach the SDK.


def test_unreadable_configuration_has_safe_error(client_mock: MagicMock) -> None:  # Cover dotenv failure without reading a file.
    generator.load_dotenv.side_effect = PermissionError("simulated private details")  # Simulate a file read failure.
    with pytest.raises(generator.GenerationError, match="Could not read the local Gemini configuration") as failure:  # Require a safe diagnostic.
        generator.generate_drafts("idea", "tone")  # Exercise the constructor path with the simulated failure.
    assert failure.value.__suppress_context__  # Keep the exception context out of a normal traceback.
    client_mock.assert_not_called()  # Never start a client after configuration fails.


@pytest.mark.parametrize(("code", "message"), [(400, "rejected"), (401, "authentication"), (403, "denied"), (404, "could not find"), (422, "HTTP 422")])  # Cover permanent and ambiguous errors that must never advance.
def test_api_error_has_safe_diagnostic(client_mock: MagicMock, code: int, message: str) -> None:  # Simulate the status returned by the SDK.
    session = client_mock.return_value.__enter__.return_value  # Configure the fake network operation.
    session.models.generate_content.side_effect = errors.APIError(code, {"error": {"message": "private provider body"}})  # Include details that must stay out of diagnostics.
    with pytest.raises(generator.GenerationError, match=message) as failure:  # Verify the application's status-specific message.
        generator.generate_drafts("idea", "tone")  # Exercise the provider error path.
    assert "private provider body" not in str(failure.value) and failure.value.__suppress_context__  # Prevent raw provider content from appearing in the public error or traceback.
    session.models.generate_content.assert_called_once()  # A provider failure must not trigger another application call.


@pytest.mark.parametrize(("failure", "message"), [  # Exercise every eligible API status plus transport and confirmed model errors.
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
def test_eligible_failure_uses_first_fallback(client_mock: MagicMock, capsys: pytest.CaptureFixture[str], failure: Exception, message: str) -> None:  # Verify each eligible failure advances exactly once.
    request = client_mock.return_value.__enter__.return_value.models.generate_content  # Inspect attempts on the single mocked session.
    request.side_effect = [failure, _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')]  # Succeed on the first fallback.
    assert generator.generate_drafts("idea", "tone").x == "draft"  # Confirm the validated fallback result reaches the caller.
    assert [call.kwargs["model"] for call in request.call_args_list] == ["gemini-test-primary", "gemini-test-first"]  # Confirm priority and immediate return on success.
    captured = capsys.readouterr()  # Verify the diagnostics are separate and sanitized.
    assert captured.out == "" and message in captured.err and "private transport details" not in captured.err  # Report the category without raw network details.


@pytest.mark.parametrize("text", [None, "", " \n "])  # Exercise missing and blank model text.
def test_empty_response_uses_fallback(client_mock: MagicMock, capsys: pytest.CaptureFixture[str], text: str | None) -> None:  # Provide no usable text on the primary model.
    request = client_mock.return_value.__enter__.return_value.models.generate_content  # Track every attempted model.
    request.side_effect = [_response(text), _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')]  # Return valid text from the first fallback.
    assert generator.generate_drafts("idea", "tone").x == "draft"  # Check fallback validation succeeds.
    assert request.call_count == 2 and "returned no draft text" in capsys.readouterr().err  # Confirm a single switch and a specific diagnostic.


@pytest.mark.parametrize(  # Exercise JSON, schema, and platform failures at the integration boundary.
    ("text", "exception_type", "message"),  # Verify the expected class and a useful portion of each diagnostic.
    [
        ("not JSON", ValueError, "Invalid JSON response"),
        ('{"x":"first","x":"second"}', ValueError, "duplicate object key"),
        ('{"linkedin":"draft","x":"draft"}', ValidationError, "instagram"),
        (json.dumps({"linkedin": "draft", "x": "x" * 280, "instagram": "caption #Tag"}), ValueError, "received 280"),
        ('{"linkedin":"draft","x":"draft","instagram":"caption"}', ValueError, "recognizable hashtag"),
    ],
)
def test_invalid_provider_text_is_rejected(client_mock: MagicMock, text: str, exception_type: type[ValueError], message: str) -> None:  # Prove structured output still goes through the real local validator.
    session = client_mock.return_value.__enter__.return_value  # Supply the raw result without a network call.
    session.models.generate_content.return_value = _response(text)  # Preserve malformed or invalid text for local validation.
    with pytest.raises(exception_type, match=message):  # Verify the appropriate validation error reaches the caller.
        generator.generate_drafts("idea", "tone")  # Run the complete mocked generation path.
    session.models.generate_content.assert_called_once()  # Invalid generated content must stop without fallback.


def test_second_fallback_reuses_prompt_and_schema(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:  # Verify all three attempts share one local request contract.
    build = MagicMock(wraps=generator.build_generation_prompt)  # Count renders while using the real prompt builder.
    monkeypatch.setattr(generator, "build_generation_prompt", build)
    request = client_mock.return_value.__enter__.return_value.models.generate_content  # Record model choices and request options.
    request.side_effect = [errors.APIError(503, {}), _response(None), _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')]  # Make the third attempt succeed after two eligible failures.
    assert generator.generate_drafts("idea", "tone").x == "draft"  # Return validated drafts from the last fallback.
    build.assert_called_once_with("idea", "tone")  # A fallback must never rebuild the prompt.
    calls = [call.kwargs for call in request.call_args_list]  # Compare chronological request arguments.
    assert [call["model"] for call in calls] == ["gemini-test-primary", "gemini-test-first", "gemini-test-second"]  # Check priority across the entire sequence.
    assert all(call["contents"] == calls[0]["contents"] and call["config"] is calls[0]["config"] for call in calls)  # Reuse the exact prompt and schema configuration.


def test_exhaustion_stops_after_three_attempts(client_mock: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:  # Check the hard request limit when every model fails.
    request = client_mock.return_value.__enter__.return_value.models.generate_content  # Record calls for the exhaustion check.
    request.side_effect = errors.APIError(503, {"message": "private provider body"})  # Fail every attempt with an eligible status.
    with pytest.raises(generator.GenerationError, match="exhausted after 3 attempts.*HTTP 503") as failure:  # Report the count and last safe category.
        generator.generate_drafts("idea", "tone")  # Exercise the full fallback sequence.
    assert request.call_count == 3  # Prevent a fourth call after the final fallback.
    captured = capsys.readouterr()  # Inspect the diagnostics without exposing SDK payloads.
    assert captured.out == "" and "exhausted after 3 attempts" in captured.err  # Report exhaustion on stderr.
    assert "private provider body" not in captured.err + str(failure.value) and failure.value.__suppress_context__  # Keep the original error body private.


@pytest.mark.parametrize(("feedback", "candidates"), [  # Test actual SDK metadata for prompt and candidate safety blocks.
    (types.GenerateContentResponsePromptFeedback(block_reason="SAFETY"), []),
    (None, [types.Candidate(finish_reason="SAFETY")]),
    (None, [types.Candidate(safety_ratings=[types.SafetyRating(blocked=True)])]),
])
def test_safety_block_stops_before_fallback(client_mock: MagicMock, feedback: types.GenerateContentResponsePromptFeedback | None, candidates: list[types.Candidate]) -> None:  # Never treat a policy block as an ordinary empty response.
    request = client_mock.return_value.__enter__.return_value.models.generate_content  # Intercept the first attempt.
    request.return_value = types.GenerateContentResponse(prompt_feedback=feedback, candidates=candidates)  # Simulate a genuine SDK response shape.
    with pytest.raises(generator.GenerationError, match="content policy"):  # Surface an explicit policy-block diagnostic.
        generator.generate_drafts("idea", "tone")  # Make sure validation stops immediately.
    request.assert_called_once()  # A fallback must never bypass the block.


@pytest.mark.parametrize(("model", "message"), [("models/gemini-test-primary", "distinct"), ("other-provider-model", "valid Gemini model identifiers")])  # Reject duplicates even with a resource prefix, and reject non-Gemini identifiers.
def test_invalid_model_order_never_creates_client(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, model: str, message: str) -> None:  # Check model settings before any connection or diagnostics.
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL_1", model)  # Set the invalid value in the isolated test environment.
    with pytest.raises(generator.GenerationError, match=message):  # Require a useful validation message.
        generator.generate_drafts("idea", "tone")  # Exercise settings validation at the entry point.
    client_mock.assert_not_called()  # Invalid settings must never reach Gemini.


@pytest.mark.parametrize(("seconds", "milliseconds"), [("1", 1_000), (" 45 ", 45_000), ("120", 120_000)])  # Exercise both bounds and a custom timeout.
def test_timeout_override_reaches_sdk(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, seconds: str, milliseconds: int) -> None:  # Verify the setting reaches the actual client options.
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", seconds)  # Supply the timeout without editing local configuration.
    request = client_mock.return_value.__enter__.return_value.models.generate_content  # Prepare a successful fake request.
    request.return_value = _response('{"linkedin":"draft","x":"draft","instagram":"caption #Tag"}')  # Allow the function to return validated content.
    generator.generate_drafts("idea", "tone")  # Run configuration through the public entry point.
    options = client_mock.call_args.kwargs["http_options"]  # Inspect the settings sent to the SDK.
    assert options.timeout == milliseconds and options.retry_options.attempts == 1  # Convert units without changing the retry budget.


@pytest.mark.parametrize("seconds", ["", "0", "-1", "1.5", "NaN", "121", "1000"])  # Cover invalid formats and values outside the accepted range.
def test_invalid_timeout_stops_before_client_creation(client_mock: MagicMock, monkeypatch: pytest.MonkeyPatch, seconds: str) -> None:  # Ensure invalid configuration is permanent.
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", seconds)  # Inject the invalid setting into the isolated test environment.
    with pytest.raises(generator.GenerationError, match="GEMINI_TIMEOUT_SECONDS must be a whole number from 1 to 120"):  # Require a clear configuration error.
        generator.generate_drafts("idea", "tone")  # Exercise the same entry point the CLI will use.
    client_mock.assert_not_called()  # Prevent requests with invalid timeout settings.
