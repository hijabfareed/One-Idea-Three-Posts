import json  # Build realistic response text without calling Gemini.
from types import SimpleNamespace  # Supply the SDK response's text attribute in tests.
from unittest.mock import MagicMock  # Replace the SDK client and dotenv loader before generation.

import httpx2  # Simulate the SDK transport's timeout and connection errors.
import pytest  # Isolate settings and validate success and failure cases.
from google.genai import errors  # Construct representative SDK errors without a server.
from pydantic import ValidationError  # Assert schema failures retain their proper type.

import generator  # Patch the dependencies at the point where the generator uses them.
from schemas import Drafts  # Verify the exact response schema sent in the request.


@pytest.fixture(autouse=True)  # Guard every test in this file from network or private configuration access.
def client_mock(monkeypatch: pytest.MonkeyPatch) -> MagicMock:  # Supply a fake client constructor with an inspectable call history.
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-placeholder")  # Use a synthetic value that cannot authenticate.
    monkeypatch.setenv("GEMINI_MODEL", "test-model")  # Verify the configured model is forwarded without selecting a live model.
    monkeypatch.setattr(generator, "load_dotenv", MagicMock())  # Prevent the loader from opening a local .env.
    client = MagicMock()  # Allow the fake SDK session to act as a context manager.
    monkeypatch.setattr(generator.genai, "Client", client)  # Intercept construction before any network-capable client exists.
    return client  # Let tests inspect calls or program simulated failures.


def test_generates_all_drafts_with_one_structured_request(client_mock: MagicMock) -> None:  # Validate the complete handoff from prompt to returned drafts.
    expected = {"linkedin": "Improve one handoff.\n\nMeasure the result.", "x": "Improve one handoff.", "instagram": "Start with one handoff. #Operations"}  # Use valid content for all platforms.
    session = client_mock.return_value.__enter__.return_value  # Access the fake session returned by the context manager.
    session.models.generate_content.return_value = SimpleNamespace(text=json.dumps(expected))  # Simulate Gemini returning JSON text.

    drafts = generator.generate_drafts("Improve handoffs", "professional")  # Exercise configuration, prompting, and validation together.

    assert drafts.model_dump() == expected  # Confirm the validator returns the original decoded drafts.
    generator.load_dotenv.assert_called_once_with(dotenv_path=generator._ENV_PATH, override=False, interpolate=False)  # Confirm configuration remains project-local and explicit settings win.
    client_mock.assert_called_once()  # Verify only one SDK client is created.
    client_options = client_mock.call_args.kwargs  # Inspect the transport settings passed to the constructor.
    assert client_options["vertexai"] is False and client_options["api_key"] == "test-key-placeholder"  # Verify the Developer API uses the designated key.
    assert client_options["http_options"].timeout == 30_000  # Enforce the requested timeout in milliseconds.
    assert client_options["http_options"].retry_options.attempts == 1  # Ensure the request has no automatic retries.
    session.models.generate_content.assert_called_once()  # Keep all three drafts in one model call.
    request = session.models.generate_content.call_args.kwargs  # Inspect the actual model request.
    assert request["model"] == "test-model"  # Confirm the model comes from configuration.
    assert '{"idea": "Improve handoffs", "tone": "professional"}' in request["contents"]  # Verify the approved prompt carries both input values.
    assert request["config"].response_mime_type == "application/json"  # Confirm the response is requested as JSON.
    assert request["config"].response_json_schema == Drafts.model_json_schema()  # Keep the provider schema aligned with local validation.
    client_mock.return_value.__exit__.assert_called_once()  # Confirm the client closes after the request.


@pytest.mark.parametrize("variable", ["GEMINI_API_KEY", "GEMINI_MODEL"])  # Cover both required settings individually.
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


@pytest.mark.parametrize(("code", "message"), [(400, "rejected"), (401, "authentication"), (403, "denied"), (404, "could not find"), (408, "timed out"), (429, "quota"), (500, "HTTP 500"), (504, "timed out")])  # Cover common API status categories and the fallback.
def test_api_error_has_safe_diagnostic(client_mock: MagicMock, code: int, message: str) -> None:  # Simulate the status returned by the SDK.
    session = client_mock.return_value.__enter__.return_value  # Configure the fake network operation.
    session.models.generate_content.side_effect = errors.APIError(code, {"error": {"message": "private provider body"}})  # Include details that must stay out of diagnostics.
    with pytest.raises(generator.GenerationError, match=message) as failure:  # Verify the application's status-specific message.
        generator.generate_drafts("idea", "tone")  # Exercise the provider error path.
    assert "private provider body" not in str(failure.value) and failure.value.__suppress_context__  # Prevent raw provider content from appearing in the public error or traceback.
    session.models.generate_content.assert_called_once()  # A provider failure must not trigger another application call.


@pytest.mark.parametrize(("failure_type", "message"), [(httpx2.ReadTimeout, "timed out"), (httpx2.ConnectError, "network request")])  # Check separate timeout and transport diagnostics.
def test_network_error_has_safe_diagnostic(client_mock: MagicMock, failure_type: type[httpx2.RequestError], message: str) -> None:  # Raise transport failures through the mocked SDK.
    session = client_mock.return_value.__enter__.return_value  # Intercept the request method.
    session.models.generate_content.side_effect = failure_type("private transport details")  # Simulate failure without a connection.
    with pytest.raises(generator.GenerationError, match=message) as failure:  # Check the public diagnostic category.
        generator.generate_drafts("idea", "tone")  # Exercise the same call a future CLI will make.
    assert "private transport details" not in str(failure.value) and failure.value.__suppress_context__  # Ensure transport details stay private.


@pytest.mark.parametrize("text", [None, "", " \n "])  # Exercise missing and blank model text.
def test_empty_response_is_reported(client_mock: MagicMock, text: str | None) -> None:  # Provide no usable draft text.
    session = client_mock.return_value.__enter__.return_value  # Set the result of the fake request.
    session.models.generate_content.return_value = SimpleNamespace(text=text)  # Simulate the SDK's text accessor.
    with pytest.raises(generator.GenerationError, match="returned no draft text"):  # Distinguish absent text from malformed JSON.
        generator.generate_drafts("idea", "tone")  # Verify empty responses fail through the public interface.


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
    session.models.generate_content.return_value = SimpleNamespace(text=text)  # Preserve malformed or invalid text for local validation.
    with pytest.raises(exception_type, match=message):  # Verify the appropriate validation error reaches the caller.
        generator.generate_drafts("idea", "tone")  # Run the complete mocked generation path.
