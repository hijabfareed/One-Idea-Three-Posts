# Read runtime configuration without requiring a particular terminal.
import os

# Check model identifier syntax and recognize model-specific availability errors.
import re

# Keep progress diagnostics on stderr.
import sys

# Describe the prompt builder and response validator passed to the shared request.
from collections.abc import Callable

# Accept any approved Pydantic response contract.
from pydantic import BaseModel

# Locate the optional project .env independently of the working directory.
from pathlib import Path

# Catch transport exceptions raised by the installed Gemini SDK.
import httpx2

# Load local settings without overriding the existing environment.
from dotenv import load_dotenv

# Use the official Gemini client.
from google import genai

# Configure structured responses and handle provider failures.
from google.genai import errors, types

# Reuse the verified platform-specific prompt.
from prompts import build_generation_prompt

# Derive the provider schema and declare the validated return type.
from schemas import Drafts

# Apply the complete local validation pipeline to the raw response.
from validator import validate_drafts


# Scope dotenv lookup to this project.
_ENV_PATH = Path(__file__).resolve().with_name(".env")
# Allow a slower model more time to return its first response.
_DEFAULT_TIMEOUT_SECONDS = 60
# Bound the time configured for each transport operation.
_MAX_TIMEOUT_SECONDS = 120
# Fix the attempt order while allowing configuration.
_MODEL_VARIABLES = ("GEMINI_MODEL", "GEMINI_FALLBACK_MODEL_1", "GEMINI_FALLBACK_MODEL_2")
# Limit fallback to explicitly eligible HTTP failures.
_FALLBACK_HTTP_CODES = {408, 429, 500, 502, 503, 504}
# Stop on policy-related candidate failures even if partial text exists.
_CONTENT_BLOCK_REASONS = {
    types.FinishReason.SAFETY,
    types.FinishReason.RECITATION,
    types.FinishReason.BLOCKLIST,
    types.FinishReason.PROHIBITED_CONTENT,
    types.FinishReason.SPII,
    types.FinishReason.IMAGE_SAFETY,
    types.FinishReason.IMAGE_PROHIBITED_CONTENT,
    types.FinishReason.IMAGE_RECITATION,
    types.FinishReason.ESCALATION,
    types.FinishReason.PUP_LIMITED_DISABLED,
    types.FinishReason.MODEL_ARMOR,
}
# Translate common provider statuses without echoing request URLs or response bodies.
_STATUS_MESSAGES = {
    400: "Gemini rejected the request. Check the API key, model, and structured-output configuration.",
    401: "Gemini authentication failed. Check GEMINI_API_KEY.",
    403: "Gemini denied access. Check the key permissions and model access.",
    404: "Gemini could not find the configured model. Check GEMINI_MODEL and its availability.",
    408: "The Gemini request timed out.",
    429: "Gemini rate limit or quota exceeded.",
    504: "The Gemini request timed out at the service.",
}


# Give the CLI a single safe error type for generation failures.
class GenerationError(RuntimeError):
    # Inherit the standard exception behavior.
    pass


# Mark only failures that allow trying the next model.
class _FallbackEligible(GenerationError):
    # Keep the sanitized diagnostic on the exception.
    pass


# Read one named setting without displaying its value.
def _required_setting(name: str) -> str:
    # Treat whitespace-only settings as missing.
    value = os.getenv(name, "").strip()
    # Stop before any request can be made with incomplete configuration.
    if not value:
        # Identify the missing variable so the user can configure it locally.
        raise GenerationError(f"{name} is required.")
    # Use the configured value for the request.
    return value


# Convert the operator-facing timeout to the SDK's millisecond units.
def _timeout_ms() -> int:
    # Use the default only when the setting is absent.
    setting = os.getenv("GEMINI_TIMEOUT_SECONDS", str(_DEFAULT_TIMEOUT_SECONDS)).strip()
    # Reject blank, fractional, nonnumeric, zero, and out-of-range values.
    if not re.fullmatch(r"[0-9]{1,3}", setting) or not 1 <= int(setting) <= _MAX_TIMEOUT_SECONDS:
        # Report the allowed range without echoing the setting.
        raise GenerationError(f"GEMINI_TIMEOUT_SECONDS must be a whole number from 1 to {_MAX_TIMEOUT_SECONDS}.")
    # Pass milliseconds to HttpOptions.
    return int(setting) * 1_000


# Require evidence that the status concerns this model.
def _model_unavailable(error: errors.APIError, model: str) -> bool:
    # Inspect the provider's message privately for classification.
    message = str(error.message or "").lower()
    # Match the exact Developer API model resource.
    model_path = rf"\bmodels/{re.escape(model)}\b(?![.\w-])"
    # Keep generic 404 and project-wide 403 errors out of the fallback path.
    return (
        error.code == 404
        and error.status == "NOT_FOUND"
        and re.search(model_path, message) is not None
        and ("not found" in message or "not supported for generatecontent" in message)
    )


# Run one structured generation attempt.
def _request_text(client: genai.Client, model: str, prompt: str, config: types.GenerateContentConfig) -> str:
    # Handle SDK and transport exceptions before inspecting response content.
    try:
        # Send the shared prompt and schema to this model.
        response = client.models.generate_content(model=model, contents=prompt, config=config)
    # Classify API failures using SDK attributes without displaying the raw error.
    except errors.APIError as error:
        # Retain a safe category for diagnostics.
        message = _STATUS_MESSAGES.get(error.code, f"Gemini request failed (HTTP {error.code}).")
        # Advance only for transient or clearly model-specific failures.
        if error.code in _FALLBACK_HTTP_CODES or _model_unavailable(error, model):
            # Suppress the provider payload in tracebacks.
            raise _FallbackEligible(message) from None
        # Stop immediately on permanent or unclassified API errors.
        raise GenerationError(message) from None
    # Report timeouts separately from other network issues.
    except (httpx2.TimeoutException, TimeoutError):
        # Tell the next attempt why this request ended while withholding transport details.
        raise _FallbackEligible("The Gemini request timed out.") from None
    # Permit fallback after temporary connection or network failures.
    except httpx2.RequestError:
        # Report a network failure without exposing the underlying request.
        raise _FallbackEligible("Could not complete the network request to Gemini.") from None

    # Check prompt-level blocks before reading any candidate text.
    feedback = response.prompt_feedback
    # Treat an explicit block reason or a blocked safety rating as final.
    if feedback and (
        feedback.block_reason not in (None, types.BlockedReason.BLOCKED_REASON_UNSPECIFIED)
        or any(rating.blocked for rating in feedback.safety_ratings or ())
    ):
        # End the sequence before any other model sees a blocked prompt.
        raise GenerationError("Gemini blocked the prompt under its content policy.")
    # Inspect all candidates before allowing a fallback.
    for candidate in response.candidates or ():
        # Stop on a block even if the response contains partial text.
        if candidate.finish_reason in _CONTENT_BLOCK_REASONS or any(rating.blocked for rating in candidate.safety_ratings or ()):
            # Prevent partial text or a candidate-level block from triggering another attempt.
            raise GenerationError("Gemini blocked a draft under its content policy.")

    # Use the raw JSON text to preserve duplicate-key detection.
    response_text = response.text
    # Advance only when text is absent and no block was reported.
    if not response_text or not response_text.strip():
        # Treat a missing draft as eligible for the next configured model.
        raise _FallbackEligible("Gemini returned no draft text.")
    # Send nonempty responses to the existing local validator.
    return response_text


# Try three configured models in order until one returns valid drafts.
def request_structured[T](build_prompt: Callable[[], str], schema: type[BaseModel], validate: Callable[[str], T]) -> T:
    # Keep configuration errors separate from provider failures.
    try:
        # Prefer existing variables and load literal values from this project's optional file.
        load_dotenv(dotenv_path=_ENV_PATH, override=False, interpolate=False)
    # Report an unreadable configuration without exposing its contents.
    except (OSError, UnicodeError):
        # Suppress details from the file reader.
        raise GenerationError("Could not read the local Gemini configuration.") from None

    # Reuse one key for every allowed attempt.
    api_key = _required_setting("GEMINI_API_KEY")
    # Normalize the optional resource prefix before comparing identifiers.
    models = tuple(_required_setting(name).removeprefix("models/") for name in _MODEL_VARIABLES)
    # Reject malformed names and other model families before logging or sending them.
    if any(not re.fullmatch(r"gemini-[a-z0-9]+(?:[.-][a-z0-9]+)*", model) for model in models):
        # Explain the configuration requirement without repeating invalid input.
        raise GenerationError("All three model settings must contain valid Gemini model identifiers.")
    # Reject repeated models so fallback never retries the same model.
    if len(set(models)) != len(models):
        # Require the operator to configure a different model in each position.
        raise GenerationError("Gemini model identifiers must be distinct.")
    # Validate the timeout before a client can send a request.
    timeout_ms = _timeout_ms()

    # Keep prompt assembly separate from transport and validation.
    prompt = build_prompt()
    # Ask Gemini to return JSON with the same fields as the local model.
    config = types.GenerateContentConfig(
        # Select structured JSON output.
        response_mime_type="application/json",
        # Pass the JSON Schema without weakening local checks.
        response_json_schema=schema.model_json_schema(),
    )
    # Set the request budget on the client.
    http_options = types.HttpOptions(
        # Use the validated per-request transport timeout.
        timeout=timeout_ms,
        # Count the first attempt and disable automatic retries.
        retry_options=types.HttpRetryOptions(attempts=1),
    )
    # Reuse one Developer API session for the entire sequence.
    with genai.Client(vertexai=False, api_key=api_key, http_options=http_options) as client:
        # Attempt each model at most once in configuration order.
        for attempt, model in enumerate(models, start=1):
            # Report primary or fallback selection outside the output JSON.
            print(f"Gemini attempt {attempt}/{len(models)}: {model}", file=sys.stderr)
            # Only the private fallback signal can advance this loop.
            try:
                # Apply the unchanged JSON, schema, and platform checks.
                drafts = validate(_request_text(client, model, prompt, config))
            # Record only the safe failure category.
            except _FallbackEligible as error:
                # Send the safe failure reason to stderr before the loop advances.
                print(f"Gemini attempt {attempt} failed: {error}", file=sys.stderr)
                # Stop after the third eligible failure and include the last safe reason.
                if attempt == len(models):
                    # Summarize the bounded sequence for the final error.
                    message = f"Gemini fallback exhausted after {attempt} attempts. Last failure: {error}"
                    # Make exhaustion visible even when the caller catches the error.
                    print(message, file=sys.stderr)
                    # Return a terminal generator error without chaining the prior failure.
                    raise GenerationError(message) from None
                # The next iteration selects and reports the next fallback model.
                continue
            # Report the stop without logging raw validation details.
            except (GenerationError, ValueError):
                # Show where the sequence stopped while leaving the raw validation details out.
                print(f"Gemini stopped after {attempt} attempt(s).", file=sys.stderr)
                # Preserve permanent API and validation failure behavior.
                raise
            # Keep success diagnostics separate from the drafts.
            print(f"Gemini succeeded with {model} after {attempt} attempt(s).", file=sys.stderr)
            # Never call another model after valid output.
            return drafts


# Keep the default generation path and its existing validation unchanged.
def generate_drafts(idea: str, tone: str) -> Drafts:
    # Defer prompt construction until after the shared client configuration is checked.
    return request_structured(lambda: build_generation_prompt(idea, tone), Drafts, validate_drafts)
