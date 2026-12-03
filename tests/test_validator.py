import json  # Serialize representative model outputs for tests of the raw response boundary.

import pytest  # Exercise error messages and groups of related inputs.
from pydantic import ValidationError  # Distinguish schema failures from platform failures.

from validator import validate_drafts  # Test the public entry point used by later workflow phases.


@pytest.fixture  # Supply a fresh valid response for each independent test.
def valid_payload() -> dict[str, str]:  # Model the shape expected after decoding a Gemini response.
    return {  # Include formatting that validators must preserve.
        "linkedin": "  Start with one repeatable task.\n\nMeasure the time saved. ",  # Preserve the paragraph break and spaces.
        "x": " Start small.\nMeasure the result! ",  # Include whitespace and punctuation.
        "instagram": "  Small steps add up. #Productivity\n",  # Include a valid hashtag and a final newline.
    }


def test_valid_complete_response_preserves_content(valid_payload: dict[str, str]) -> None:  # Exercise the entire validation path.
    drafts = validate_drafts(json.dumps(valid_payload))  # Pass the same raw JSON type the model will return.
    assert drafts.model_dump() == valid_payload  # Verify every decoded string and all three fields survive unchanged.


@pytest.mark.parametrize("response", ["", " \t\n", '{"linkedin":', '{"x": NaN}'])  # Cover blank input, broken syntax, and a nonstandard JSON value.
def test_invalid_json_is_rejected(response: str) -> None:  # Run each input through the parser.
    with pytest.raises(ValueError, match="Invalid JSON response") as error:  # Check the public error message.
        validate_drafts(response)  # Ensure the validator never attempts to repair faulty JSON.
    assert not isinstance(error.value, ValidationError)  # Confirm this failure occurs before Pydantic.


@pytest.mark.parametrize("response", ['{"x": "first", "x": "second"}', '{"nested": {"x": 1, "x": 2}}'])  # Cover repeated keys at either depth.
def test_duplicate_keys_are_rejected(response: str) -> None:  # Verify ambiguous input cannot overwrite a draft or nested value.
    with pytest.raises(ValueError, match="duplicate object key 'x'"):  # Identify the repeated key in the message.
        validate_drafts(response)  # Trigger duplicate detection while parsing.


@pytest.mark.parametrize("response", ["[]", '"draft"', "null", "25", "true"])  # Try valid JSON values that are not draft objects.
def test_incorrect_top_level_json_structure(response: str) -> None:  # Check that decoding alone cannot establish the response shape.
    with pytest.raises(ValidationError) as error:  # Expect the schema to reject the decoded data.
        validate_drafts(response)  # Pass the raw value through the normal entry point.
    assert error.value.errors()[0]["type"] == "model_type"  # Confirm the response is expected to be an object.


@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])  # Prove each key stays required through the public function.
def test_missing_required_field(valid_payload: dict[str, str], field: str) -> None:  # Identify the field omitted in this case.
    del valid_payload[field]  # Make a valid JSON object with one missing draft.
    with pytest.raises(ValidationError) as error:  # Verify the error comes from schema validation.
        validate_drafts(json.dumps(valid_payload))  # Run the incomplete response through the public function.
    assert error.value.errors()[0]["loc"] == (field,)  # Report the exact missing draft.
    assert error.value.errors()[0]["type"] == "missing"  # Distinguish a missing field from a blank draft.


@pytest.mark.parametrize("field,value,error_type", [("x", 123, "string_type"), ("score", 8, "extra_forbidden")])  # Cover wrong types and unexpected keys.
def test_invalid_fields(valid_payload: dict[str, str], field: str, value: object, error_type: str) -> None:  # Compare the structured error to the affected field and rule.
    with pytest.raises(ValidationError) as error:  # Expect Pydantic to reject the altered response.
        validate_drafts(json.dumps({**valid_payload, field: value}))  # Replace or add one field to isolate each failure.
    issue = error.value.errors()[0]  # Read the structured details from Pydantic.
    assert (issue["loc"], issue["type"]) == ((field,), error_type)  # Verify both the location and cause.


def test_schema_validation_precedes_platform_checks(valid_payload: dict[str, str]) -> None:  # Combine a schema failure with two platform failures.
    valid_payload.update(linkedin="", x="x" * 280, instagram="No tags")  # Make the blank LinkedIn field fail before either platform check.
    with pytest.raises(ValidationError, match="Draft must not be blank") as error:  # Confirm a schema error wins.
        validate_drafts(json.dumps(valid_payload))  # Exercise the public validation order.
    assert error.value.errors()[0]["loc"] == ("linkedin",)  # Confirm the first failure is the blank draft.


def test_x_accepts_279_characters(valid_payload: dict[str, str]) -> None:  # Check the largest allowed length.
    valid_payload["x"] = "a" * 276 + " \n!"  # Include a space, newline, and punctuation at the boundary.
    drafts = validate_drafts(json.dumps(valid_payload))  # Validate the response at the exact limit.
    assert len(drafts.x) == 279 and drafts.x == valid_payload["x"]  # Confirm the original 279 characters pass unchanged.


@pytest.mark.parametrize("text,count", [("a" * 280, 280), ("a" * 281, 281), ("a" * 279 + " ", 280)])  # Test the boundary and a trailing space that changes the count.
def test_x_rejects_280_or_more_characters(valid_payload: dict[str, str], text: str, count: int) -> None:  # Verify failures report the original length.
    valid_payload["x"] = text  # Preserve the test input exactly as produced.
    with pytest.raises(ValueError, match=rf"fewer than 280 characters \(received {count}\)"):  # Require the actual measured count.
        validate_drafts(json.dumps(valid_payload))  # Fail at the platform check without trimming the draft.


def test_x_check_precedes_instagram_check(valid_payload: dict[str, str]) -> None:  # Confirm the platform checks run in the approved order.
    valid_payload.update(x="x" * 280, instagram="No tags")  # Make both platform drafts fail.
    with pytest.raises(ValueError, match="X draft"):  # Expect the X error before the Instagram error.
        validate_drafts(json.dumps(valid_payload))  # Check the same entry point future callers will use.


@pytest.mark.parametrize("caption", ["Start here. #One_Step", "  ایک قدم #تعلیم\n"])  # Include ASCII and Unicode hashtags.
def test_instagram_accepts_hashtag(valid_payload: dict[str, str], caption: str) -> None:  # Check that recognizable tags work across scripts.
    valid_payload["instagram"] = caption  # Use the caption with its original formatting.
    assert validate_drafts(json.dumps(valid_payload)).instagram == caption  # Preserve the full caption on success.


@pytest.mark.parametrize("caption", ["No tags", "Bare #", "Tag #   ", "Tag #!?__", "Tag #___", "See example.org/#!"])  # Reject missing tags and markers without a letter or number.
def test_instagram_rejects_missing_or_invalid_hashtag(valid_payload: dict[str, str], caption: str) -> None:  # Keep the LinkedIn and X drafts valid.
    valid_payload["instagram"] = caption  # Change only the caption under test.
    with pytest.raises(ValueError, match="Instagram caption must contain at least one recognizable hashtag"):  # Identify the platform and its requirement.
        validate_drafts(json.dumps(valid_payload))  # Expect the independent hashtag validation to fail.
