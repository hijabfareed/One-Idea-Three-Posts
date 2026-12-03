import os  # Read runtime configuration without requiring a particular terminal.
from pathlib import Path  # Locate the optional project .env independently of the working directory.

import httpx2  # Catch transport exceptions raised by the installed Gemini SDK.
from dotenv import load_dotenv  # Load local settings without overriding the existing environment.
from google import genai  # Use the official Gemini client.
from google.genai import errors, types  # Configure structured responses and handle provider failures.

from prompts import build_generation_prompt  # Reuse the verified platform-specific prompt.
from schemas import Drafts  # Derive the provider schema and declare the validated return type.
from validator import validate_drafts  # Apply the complete local validation pipeline to the raw response.


_ENV_PATH = Path(__file__).resolve().with_name(".env")  # Scope dotenv lookup to this project.
_TIMEOUT_MS = 30_000  # Give one request 30 seconds before the transport times out.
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


def generate_drafts(idea: str, tone: str) -> Drafts:  # Generate and locally validate all three drafts in one request.
    try:  # Keep configuration errors separate from provider failures.
        load_dotenv(dotenv_path=_ENV_PATH, override=False, interpolate=False)  # Prefer existing variables and load literal values from this project's optional file.
    except (OSError, UnicodeError):  # Report an unreadable configuration without exposing its contents.
        raise GenerationError("Could not read the local Gemini configuration.") from None  # Suppress details from the file reader.

    api_key = os.getenv("GEMINI_API_KEY", "").strip()  # Read only the app's designated credential variable.
    model = os.getenv("GEMINI_MODEL", "").strip()  # Require a configured model so the app never selects one silently.
    if not api_key:  # Stop before creating a client if the key is missing or blank.
        raise GenerationError("GEMINI_API_KEY is required.")
    if not model:  # Stop before creating a client if the model is missing or blank.
        raise GenerationError("GEMINI_MODEL is required.")

    prompt = build_generation_prompt(idea, tone)  # Keep prompt assembly separate from transport and validation.
    config = types.GenerateContentConfig(  # Ask Gemini to return JSON with the same fields as the local model.
        response_mime_type="application/json",  # Select structured JSON output.
        response_json_schema=Drafts.model_json_schema(),  # Pass the JSON Schema without weakening local checks.
    )
    http_options = types.HttpOptions(  # Set the request budget on the client.
        timeout=_TIMEOUT_MS,  # The SDK expects milliseconds.
        retry_options=types.HttpRetryOptions(attempts=1),  # Count the first attempt and disable automatic retries.
    )
    try:  # Bound the provider interaction and translate external failures.
        with genai.Client(vertexai=False, api_key=api_key, http_options=http_options) as client:  # Use the Gemini Developer API and close the client at the end.
            response = client.models.generate_content(model=model, contents=prompt, config=config)  # Request all three drafts in one response.
    except errors.APIError as error:  # Use only the numeric status because the full error may carry sensitive data.
        message = _STATUS_MESSAGES.get(error.code, f"Gemini request failed (HTTP {error.code}).")  # Give the caller a useful, sanitized diagnostic.
        raise GenerationError(message) from None  # Prevent a traceback from displaying raw provider details.
    except (httpx2.TimeoutException, TimeoutError):  # Distinguish transport timeouts from other connection failures.
        raise GenerationError("The Gemini request timed out.") from None  # Avoid exposing the transport's request details.
    except httpx2.RequestError:  # Catch connection and other transport failures from the SDK.
        raise GenerationError("Could not complete the network request to Gemini.") from None  # Report the cause category without sensitive details.

    response_text = response.text  # Use raw text so the local parser can detect duplicate keys and other violations.
    if not response_text or not response_text.strip():  # Handle blocked or empty responses before parsing.
        raise GenerationError("Gemini returned no draft text.")
    return validate_drafts(response_text)  # Parse JSON, validate the strict schema, then apply the independent platform checks.
