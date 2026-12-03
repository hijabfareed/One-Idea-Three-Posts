import os  # Read runtime configuration without requiring a particular terminal.
import re  # Check model identifier syntax and recognize model-specific availability errors.
import sys  # Keep progress diagnostics on stderr.
from pathlib import Path  # Locate the optional project .env independently of the working directory.

import httpx2  # Catch transport exceptions raised by the installed Gemini SDK.
from dotenv import load_dotenv  # Load local settings without overriding the existing environment.
from google import genai  # Use the official Gemini client.
from google.genai import errors, types  # Configure structured responses and handle provider failures.

from prompts import build_generation_prompt  # Reuse the verified platform-specific prompt.
from schemas import Drafts  # Derive the provider schema and declare the validated return type.
from validator import validate_drafts  # Apply the complete local validation pipeline to the raw response.


_ENV_PATH = Path(__file__).resolve().with_name(".env")  # Scope dotenv lookup to this project.
_DEFAULT_TIMEOUT_SECONDS = 60  # Allow a slower model more time to return its first response.
_MAX_TIMEOUT_SECONDS = 120  # Bound the time configured for each transport operation.
_MODEL_VARIABLES = ("GEMINI_MODEL", "GEMINI_FALLBACK_MODEL_1", "GEMINI_FALLBACK_MODEL_2")  # Fix the attempt order while allowing configuration.
_FALLBACK_HTTP_CODES = {408, 429, 500, 502, 503, 504}  # Limit fallback to explicitly eligible HTTP failures.
_CONTENT_BLOCK_REASONS = {  # Stop on policy-related candidate failures even if partial text exists.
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
_STATUS_MESSAGES = {  # Translate common provider statuses without echoing request URLs or response bodies.
    400: "Gemini rejected the request. Check the API key, model, and structured-output configuration.",
    401: "Gemini authentication failed. Check GEMINI_API_KEY.",
    403: "Gemini denied access. Check the key permissions and model access.",
    404: "Gemini could not find the configured model. Check GEMINI_MODEL and its availability.",
    408: "The Gemini request timed out.",
    429: "Gemini rate limit or quota exceeded.",
    504: "The Gemini request timed out at the service.",
}


class GenerationError(RuntimeError):  # Give the future CLI a single safe error type for generation failures.
    pass  # Inherit the standard exception behavior.


class _FallbackEligible(GenerationError):  # Mark only failures that allow trying the next model.
    pass  # Keep the sanitized diagnostic on the exception.


def _required_setting(name: str) -> str:  # Read one named setting without displaying its value.
    value = os.getenv(name, "").strip()  # Treat whitespace-only settings as missing.
    if not value:  # Stop before any request can be made with incomplete configuration.
        raise GenerationError(f"{name} is required.")
    return value  # Use the configured value for the request.


def _timeout_ms() -> int:  # Convert the operator-facing timeout to the SDK's millisecond units.
    setting = os.getenv("GEMINI_TIMEOUT_SECONDS", str(_DEFAULT_TIMEOUT_SECONDS)).strip()  # Use the default only when the setting is absent.
    if not re.fullmatch(r"[0-9]{1,3}", setting) or not 1 <= int(setting) <= _MAX_TIMEOUT_SECONDS:  # Reject blank, fractional, nonnumeric, zero, and out-of-range values.
        raise GenerationError(f"GEMINI_TIMEOUT_SECONDS must be a whole number from 1 to {_MAX_TIMEOUT_SECONDS}.")  # Report the allowed range without echoing the setting.
    return int(setting) * 1_000  # Pass milliseconds to HttpOptions.


def _model_unavailable(error: errors.APIError, model: str) -> bool:  # Require evidence that the status concerns this model.
    message = str(error.message or "").lower()  # Inspect the provider's message privately for classification.
    model_path = rf"\bmodels/{re.escape(model)}\b(?![.\w-])"  # Match the exact Developer API model resource.
    return (  # Keep generic 404 and project-wide 403 errors out of the fallback path.
        error.code == 404
        and error.status == "NOT_FOUND"
        and re.search(model_path, message) is not None
        and ("not found" in message or "not supported for generatecontent" in message)
    )


def _request_text(client: genai.Client, model: str, prompt: str, config: types.GenerateContentConfig) -> str:  # Run one structured generation attempt.
    try:  # Handle SDK and transport exceptions before inspecting response content.
        response = client.models.generate_content(model=model, contents=prompt, config=config)  # Send the shared prompt and schema to this model.
    except errors.APIError as error:  # Classify API failures using SDK attributes without displaying the raw error.
        message = _STATUS_MESSAGES.get(error.code, f"Gemini request failed (HTTP {error.code}).")  # Retain a safe category for diagnostics.
        if error.code in _FALLBACK_HTTP_CODES or _model_unavailable(error, model):  # Advance only for transient or clearly model-specific failures.
            raise _FallbackEligible(message) from None  # Suppress the provider payload in tracebacks.
        raise GenerationError(message) from None  # Stop immediately on permanent or unclassified API errors.
    except (httpx2.TimeoutException, TimeoutError):  # Report timeouts separately from other network issues.
        raise _FallbackEligible("The Gemini request timed out.") from None
    except httpx2.RequestError:  # Permit fallback after temporary connection or network failures.
        raise _FallbackEligible("Could not complete the network request to Gemini.") from None

    feedback = response.prompt_feedback  # Check prompt-level blocks before reading any candidate text.
    if feedback and (  # Treat an explicit block reason or a blocked safety rating as final.
        feedback.block_reason not in (None, types.BlockedReason.BLOCKED_REASON_UNSPECIFIED)
        or any(rating.blocked for rating in feedback.safety_ratings or ())
    ):
        raise GenerationError("Gemini blocked the prompt under its content policy.")
    for candidate in response.candidates or ():  # Inspect all candidates before allowing a fallback.
        if candidate.finish_reason in _CONTENT_BLOCK_REASONS or any(rating.blocked for rating in candidate.safety_ratings or ()):  # Stop on a block even if the response contains partial text.
            raise GenerationError("Gemini blocked a draft under its content policy.")

    response_text = response.text  # Use the raw JSON text to preserve duplicate-key detection.
    if not response_text or not response_text.strip():  # Advance only when text is absent and no block was reported.
        raise _FallbackEligible("Gemini returned no draft text.")
    return response_text  # Send nonempty responses to the existing local validator.


def generate_drafts(idea: str, tone: str) -> Drafts:  # Try three configured models in order until one returns valid drafts.
    try:  # Keep configuration errors separate from provider failures.
        load_dotenv(dotenv_path=_ENV_PATH, override=False, interpolate=False)  # Prefer existing variables and load literal values from this project's optional file.
    except (OSError, UnicodeError):  # Report an unreadable configuration without exposing its contents.
        raise GenerationError("Could not read the local Gemini configuration.") from None  # Suppress details from the file reader.

    api_key = _required_setting("GEMINI_API_KEY")  # Reuse one key for every allowed attempt.
    models = tuple(_required_setting(name).removeprefix("models/") for name in _MODEL_VARIABLES)  # Normalize the optional resource prefix before comparing identifiers.
    if any(not re.fullmatch(r"gemini-[a-z0-9]+(?:[.-][a-z0-9]+)*", model) for model in models):  # Reject malformed names and other model families before logging or sending them.
        raise GenerationError("All three model settings must contain valid Gemini model identifiers.")
    if len(set(models)) != len(models):  # Reject repeated models so fallback never retries the same model.
        raise GenerationError("Gemini model identifiers must be distinct.")
    timeout_ms = _timeout_ms()  # Validate the timeout before a client can send a request.

    prompt = build_generation_prompt(idea, tone)  # Keep prompt assembly separate from transport and validation.
    config = types.GenerateContentConfig(  # Ask Gemini to return JSON with the same fields as the local model.
        response_mime_type="application/json",  # Select structured JSON output.
        response_json_schema=Drafts.model_json_schema(),  # Pass the JSON Schema without weakening local checks.
    )
    http_options = types.HttpOptions(  # Set the request budget on the client.
        timeout=timeout_ms,  # Use the validated per-request transport timeout.
        retry_options=types.HttpRetryOptions(attempts=1),  # Count the first attempt and disable automatic retries.
    )
    with genai.Client(vertexai=False, api_key=api_key, http_options=http_options) as client:  # Reuse one Developer API session for the entire sequence.
        for attempt, model in enumerate(models, start=1):  # Attempt each model at most once in configuration order.
            print(f"Gemini attempt {attempt}/{len(models)}: {model}", file=sys.stderr)  # Report primary or fallback selection outside the output JSON.
            try:  # Only the private fallback signal can advance this loop.
                drafts = validate_drafts(_request_text(client, model, prompt, config))  # Apply the unchanged JSON, schema, and platform checks.
            except _FallbackEligible as error:  # Record only the safe failure category.
                print(f"Gemini attempt {attempt} failed: {error}", file=sys.stderr)
                if attempt == len(models):  # Stop after the third eligible failure and include the last safe reason.
                    message = f"Gemini fallback exhausted after {attempt} attempts. Last failure: {error}"
                    print(message, file=sys.stderr)  # Make exhaustion visible even when the caller catches the error.
                    raise GenerationError(message) from None
                continue  # The next iteration selects and reports the next fallback model.
            except (GenerationError, ValueError):  # Report the stop without logging raw validation details.
                print(f"Gemini stopped after {attempt} attempt(s).", file=sys.stderr)
                raise  # Preserve permanent API and validation failure behavior.
            print(f"Gemini succeeded with {model} after {attempt} attempt(s).", file=sys.stderr)  # Keep success diagnostics separate from the drafts.
            return drafts  # Never call another model after valid output.
