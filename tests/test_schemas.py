import pytest  # Use parameterization and exception assertions to cover the schema contract.
from pydantic import ValidationError  # Check structured field errors from Pydantic.

from schemas import Drafts  # Exercise the same model the response validator will use.


@pytest.fixture  # Give each test a fresh dictionary that it can safely modify.
def valid_drafts() -> dict[str, str]:  # Supply string keys and values matching the draft contract.
    return {  # Use realistic formatting so successful validation also exercises preservation.
        "linkedin": "  A shorter process helps teams.\n\nStart with one repeatable task.  ",  # Include two paragraphs and surrounding spaces.
        "x": " Start with one repeatable task. ",  # Include spaces that matter to character counting.
        "instagram": "  Make one small change. #Productivity\n",  # Include a hashtag and a final line break.
    }


def test_valid_drafts_preserve_whitespace_and_paragraphs(valid_drafts: dict[str, str]) -> None:  # Treat the full input as the expected output.
    drafts = Drafts.model_validate(valid_drafts)  # Check construction from the dictionary returned by the parser.
    assert drafts.model_dump() == valid_drafts  # Confirm the exact keys, values, spaces, and paragraph breaks survive.


@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])  # Remove each required field in its own test case.
def test_missing_field_is_rejected(valid_drafts: dict[str, str], field: str) -> None:  # Use the parameter to identify the missing field.
    del valid_drafts[field]  # Leave the other two drafts intact to isolate the failure.
    with pytest.raises(ValidationError) as error:  # Capture the schema error for inspection.
        Drafts.model_validate(valid_drafts)  # Verify that the model rejects an incomplete response.
    assert [(item["loc"], item["type"]) for item in error.value.errors()] == [((field,), "missing")]  # Confirm only the omitted field is reported.


def test_unexpected_field_is_rejected(valid_drafts: dict[str, str]) -> None:  # Exercise the exact three-field requirement.
    with pytest.raises(ValidationError) as error:  # Capture the extra-field error.
        Drafts.model_validate({**valid_drafts, "score": 8})  # Review metadata belongs outside the final draft object.
    assert error.value.errors()[0]["type"] == "extra_forbidden"  # Verify the model refuses extra content.


@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])  # Apply the strict string rule to every platform.
@pytest.mark.parametrize("value", [123, True, None, ["draft"], {"text": "draft"}])  # Cover JSON values that cannot serve as draft strings.
def test_non_string_field_is_rejected(valid_drafts: dict[str, str], field: str, value: object) -> None:  # Allow any invalid input type in this test.
    with pytest.raises(ValidationError) as error:  # Ensure invalid data fails at the schema.
        Drafts.model_validate({**valid_drafts, field: value})  # Replace only the field under test.
    issue = error.value.errors()[0]  # Inspect the field and the reason Pydantic rejected it.
    assert (issue["loc"], issue["type"]) == ((field,), "string_type")  # Confirm no conversion hid the wrong type.


@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])  # Verify that all three drafts must contain text.
@pytest.mark.parametrize("value", ["", " \t\r\n"])  # Exercise both empty text and mixed whitespace.
def test_blank_field_is_rejected(valid_drafts: dict[str, str], field: str, value: str) -> None:  # Test strings that pass the type check but lack content.
    with pytest.raises(ValidationError, match="Draft must not be blank") as error:  # Verify the message explains the problem.
        Drafts.model_validate({**valid_drafts, field: value})  # Send blank content through normal model construction.
    assert error.value.errors()[0]["loc"] == (field,)  # Identify the platform whose draft was blank.
