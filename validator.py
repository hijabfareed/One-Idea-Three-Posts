import json  # Decode the model's response using Python's JSON parser.
import re  # Recognize hashtag tokens without changing the caption.

from schemas import Drafts  # Check the response structure before applying platform rules.


X_CHARACTER_LIMIT = 280  # The assignment requires a count strictly below this boundary.
HASHTAG_PATTERN = re.compile(r"(?<![\w#])#(?=\w*[^\W_])\w+")  # Find a standalone # token containing a Unicode letter or number, with underscores allowed.


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:  # Receive each JSON object's key-value pairs before any keys can be overwritten.
    result: dict[str, object] = {}  # Accumulate values after confirming their keys are unique.
    for key, value in pairs:  # Inspect each key in the order it appeared in the response.
        if key in result:  # A repeated key would otherwise hide one of its values.
            raise ValueError(f"Invalid JSON response: duplicate object key {key!r}.")  # Identify the ambiguous key.
        result[key] = value  # Keep the original value once its key is known to be unique.
    return result  # Give the parser the checked object.


def _reject_nonstandard_constant(token: str) -> None:  # Receive numeric tokens the standard library tolerates outside the JSON standard.
    raise ValueError(f"Invalid JSON response: {token} is not a JSON value.")  # Reject NaN and infinities during parsing.


def validate_drafts(response_text: str) -> Drafts:  # Validate the raw model response and return the three unchanged drafts.
    try:  # Give JSON syntax errors context before they reach the caller.
        payload = json.loads(  # Decode the response before asking Pydantic to inspect its fields.
            response_text,  # Read the complete raw response so surrounding prose and malformed syntax fail.
            object_pairs_hook=_unique_object,  # Reject repeated keys in every JSON object, including nested ones.
            parse_constant=_reject_nonstandard_constant,  # Enforce standard JSON numeric syntax.
        )
    except json.JSONDecodeError as error:  # Keep syntax errors distinct from schema and platform failures.
        raise ValueError(f"Invalid JSON response at line {error.lineno}, column {error.colno}: {error.msg}.") from error  # Point to where parsing stopped without echoing the response.

    drafts = Drafts.model_validate(payload)  # Reject the wrong top-level shape, missing keys, and invalid values before counting characters.
    x_length = len(drafts.x)  # Count the original string, including spaces, line breaks, and punctuation.
    if x_length >= X_CHARACTER_LIMIT:  # Reject the boundary itself and all longer drafts.
        raise ValueError(f"X draft must contain fewer than {X_CHARACTER_LIMIT} characters (received {x_length}).")  # Report the measured length for debugging.
    if not HASHTAG_PATTERN.search(drafts.instagram):  # Look for at least one recognizable hashtag anywhere in the caption.
        raise ValueError("Instagram caption must contain at least one recognizable hashtag.")  # Make the failed platform rule explicit.
    return drafts  # Return the validated content exactly as it appeared in the decoded JSON.
