# Decode the model's response using Python's JSON parser.
import json

# Recognize hashtag tokens without changing the caption.
import re

# Check the response structure before applying platform rules.
from schemas import Drafts


# The assignment requires a count strictly below this boundary.
X_CHARACTER_LIMIT = 280
# Find a standalone # token containing a Unicode letter or number, with underscores allowed.
HASHTAG_PATTERN = re.compile(r"(?<![\w#])#(?=\w*[^\W_])\w+")


# Receive each JSON object's key-value pairs before any keys can be overwritten.
def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    # Accumulate values after confirming their keys are unique.
    result: dict[str, object] = {}
    # Inspect each key in the order it appeared in the response.
    for key, value in pairs:
        # A repeated key would otherwise hide one of its values.
        if key in result:
            # Identify the ambiguous key.
            raise ValueError(f"Invalid JSON response: duplicate object key {key!r}.")
        # Keep the original value once its key is known to be unique.
        result[key] = value
    # Give the parser the checked object.
    return result


# Receive numeric tokens the standard library tolerates outside the JSON standard.
def _reject_nonstandard_constant(token: str) -> None:
    # Reject NaN and infinities during parsing.
    raise ValueError(f"Invalid JSON response: {token} is not a JSON value.")


# Parse model JSON with the same strict syntax rules for every response type.
def parse_response_json(response_text: str) -> object:
    # Give JSON syntax errors context before they reach the caller.
    try:
        # Decode the response before asking Pydantic to inspect its fields.
        payload = json.loads(
            # Read the complete raw response so surrounding prose and malformed syntax fail.
            response_text,
            # Reject repeated keys in every JSON object, including nested ones.
            object_pairs_hook=_unique_object,
            # Enforce standard JSON numeric syntax.
            parse_constant=_reject_nonstandard_constant,
        )
    # Keep syntax errors distinct from schema and platform failures.
    except json.JSONDecodeError as error:
        # Point to where parsing stopped without echoing the response.
        raise ValueError(f"Invalid JSON response at line {error.lineno}, column {error.colno}: {error.msg}.") from error

    # Let the caller validate the decoded object against its own schema.
    return payload

# Validate the raw generation response without changing the text of any draft.
def validate_drafts(response_text: str) -> Drafts:
    # Reject the wrong top-level shape, missing keys, and invalid values before counting characters.
    drafts = Drafts.model_validate(parse_response_json(response_text))
    # Reuse the platform rules when checking an individual rewrite in context.
    return validate_platforms(drafts)


# Check platform requirements on content that already passed the draft schema.
def validate_platforms(drafts: Drafts) -> Drafts:
    # Count the original string, including spaces, line breaks, and punctuation.
    x_length = len(drafts.x)
    # Reject the boundary itself and all longer drafts.
    if x_length >= X_CHARACTER_LIMIT:
        # Report the measured length for debugging.
        raise ValueError(f"X draft must contain fewer than {X_CHARACTER_LIMIT} characters (received {x_length}).")
    # Look for at least one recognizable hashtag anywhere in the caption.
    if not HASHTAG_PATTERN.search(drafts.instagram):
        # Make the failed platform rule explicit.
        raise ValueError("Instagram caption must contain at least one recognizable hashtag.")
    # Return the validated content exactly as it appeared in the decoded JSON.
    return drafts
