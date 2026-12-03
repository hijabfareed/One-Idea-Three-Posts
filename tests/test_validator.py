# Serialize representative model outputs for tests of the raw response boundary.
import json

# Exercise error messages and groups of related inputs.
import pytest

# Distinguish schema failures from platform failures.
from pydantic import ValidationError

# Test the public entry point used by later workflow phases.
from validator import validate_drafts


# Supply a fresh valid response for each independent test.
@pytest.fixture
# Model the shape expected after decoding a Gemini response.
def valid_payload() -> dict[str, str]:
    # Include formatting that validators must preserve.
    return {
        # Preserve the paragraph break and spaces.
        "linkedin": "  Start with one repeatable task.\n\nMeasure the time saved. ",
        # Include whitespace and punctuation.
        "x": " Start small.\nMeasure the result! ",
        # Include a valid hashtag and a final newline.
        "instagram": "  Small steps add up. #Productivity\n",
    }


# Exercise the entire validation path.
def test_valid_complete_response_preserves_content(valid_payload: dict[str, str]) -> None:
    # Pass the same raw JSON type the model will return.
    drafts = validate_drafts(json.dumps(valid_payload))
    # Verify every decoded string and all three fields survive unchanged.
    assert drafts.model_dump() == valid_payload


# Cover blank input, broken syntax, and a nonstandard JSON value.
@pytest.mark.parametrize("response", ["", " \t\n", '{"linkedin":', '{"x": NaN}'])
# Run each input through the parser.
def test_invalid_json_is_rejected(response: str) -> None:
    # Check the public error message.
    with pytest.raises(ValueError, match="Invalid JSON response") as error:
        # Ensure the validator never attempts to repair faulty JSON.
        validate_drafts(response)
    # Confirm this failure occurs before Pydantic.
    assert not isinstance(error.value, ValidationError)


# Cover repeated keys at either depth.
@pytest.mark.parametrize("response", ['{"x": "first", "x": "second"}', '{"nested": {"x": 1, "x": 2}}'])
# Verify ambiguous input cannot overwrite a draft or nested value.
def test_duplicate_keys_are_rejected(response: str) -> None:
    # Identify the repeated key in the message.
    with pytest.raises(ValueError, match="duplicate object key 'x'"):
        # Trigger duplicate detection while parsing.
        validate_drafts(response)


# Try valid JSON values that are not draft objects.
@pytest.mark.parametrize("response", ["[]", '"draft"', "null", "25", "true"])
# Check that decoding alone cannot establish the response shape.
def test_incorrect_top_level_json_structure(response: str) -> None:
    # Expect the schema to reject the decoded data.
    with pytest.raises(ValidationError) as error:
        # Pass the raw value through the normal entry point.
        validate_drafts(response)
    # Confirm the response is expected to be an object.
    assert error.value.errors()[0]["type"] == "model_type"


# Prove each key stays required through the public function.
@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])
# Identify the field omitted in this case.
def test_missing_required_field(valid_payload: dict[str, str], field: str) -> None:
    # Make a valid JSON object with one missing draft.
    del valid_payload[field]
    # Verify the error comes from schema validation.
    with pytest.raises(ValidationError) as error:
        # Run the incomplete response through the public function.
        validate_drafts(json.dumps(valid_payload))
    # Report the exact missing draft.
    assert error.value.errors()[0]["loc"] == (field,)
    # Distinguish a missing field from a blank draft.
    assert error.value.errors()[0]["type"] == "missing"


# Cover wrong types and unexpected keys.
@pytest.mark.parametrize("field,value,error_type", [("x", 123, "string_type"), ("score", 8, "extra_forbidden")])
# Compare the structured error to the affected field and rule.
def test_invalid_fields(valid_payload: dict[str, str], field: str, value: object, error_type: str) -> None:
    # Expect Pydantic to reject the altered response.
    with pytest.raises(ValidationError) as error:
        # Replace or add one field to isolate each failure.
        validate_drafts(json.dumps({**valid_payload, field: value}))
    # Read the structured details from Pydantic.
    issue = error.value.errors()[0]
    # Verify both the location and cause.
    assert (issue["loc"], issue["type"]) == ((field,), error_type)


# Combine a schema failure with two platform failures.
def test_schema_validation_precedes_platform_checks(valid_payload: dict[str, str]) -> None:
    # Make the blank LinkedIn field fail before either platform check.
    valid_payload.update(linkedin="", x="x" * 280, instagram="No tags")
    # Confirm a schema error wins.
    with pytest.raises(ValidationError, match="Draft must not be blank") as error:
        # Exercise the public validation order.
        validate_drafts(json.dumps(valid_payload))
    # Confirm the first failure is the blank draft.
    assert error.value.errors()[0]["loc"] == ("linkedin",)


# Check the largest allowed length.
def test_x_accepts_279_characters(valid_payload: dict[str, str]) -> None:
    # Include a space, newline, and punctuation at the boundary.
    valid_payload["x"] = "a" * 276 + " \n!"
    # Validate the response at the exact limit.
    drafts = validate_drafts(json.dumps(valid_payload))
    # Confirm the original 279 characters pass unchanged.
    assert len(drafts.x) == 279 and drafts.x == valid_payload["x"]


# Test the boundary and a trailing space that changes the count.
@pytest.mark.parametrize("text,count", [("a" * 280, 280), ("a" * 281, 281), ("a" * 279 + " ", 280)])
# Verify failures report the original length.
def test_x_rejects_280_or_more_characters(valid_payload: dict[str, str], text: str, count: int) -> None:
    # Preserve the test input exactly as produced.
    valid_payload["x"] = text
    # Require the actual measured count.
    with pytest.raises(ValueError, match=rf"fewer than 280 characters \(received {count}\)"):
        # Fail at the platform check without trimming the draft.
        validate_drafts(json.dumps(valid_payload))


# Confirm the platform checks run in the approved order.
def test_x_check_precedes_instagram_check(valid_payload: dict[str, str]) -> None:
    # Make both platform drafts fail.
    valid_payload.update(x="x" * 280, instagram="No tags")
    # Expect the X error before the Instagram error.
    with pytest.raises(ValueError, match="X draft"):
        # Check the same entry point future callers will use.
        validate_drafts(json.dumps(valid_payload))


# Include ASCII and Unicode hashtags.
@pytest.mark.parametrize("caption", ["Start here. #One_Step", "  ایک قدم #تعلیم\n"])
# Check that recognizable tags work across scripts.
def test_instagram_accepts_hashtag(valid_payload: dict[str, str], caption: str) -> None:
    # Use the caption with its original formatting.
    valid_payload["instagram"] = caption
    # Preserve the full caption on success.
    assert validate_drafts(json.dumps(valid_payload)).instagram == caption


# Reject missing tags and markers without a letter or number.
@pytest.mark.parametrize("caption", ["No tags", "Bare #", "Tag #   ", "Tag #!?__", "Tag #___", "See example.org/#!"])
# Keep the LinkedIn and X drafts valid.
def test_instagram_rejects_missing_or_invalid_hashtag(valid_payload: dict[str, str], caption: str) -> None:
    # Change only the caption under test.
    valid_payload["instagram"] = caption
    # Identify the platform and its requirement.
    with pytest.raises(ValueError, match="Instagram caption must contain at least one recognizable hashtag"):
        # Expect the independent hashtag validation to fail.
        validate_drafts(json.dumps(valid_payload))
