# Use parameterization and exception assertions to cover the schema contract.
import pytest

# Check structured field errors from Pydantic.
from pydantic import ValidationError

# Exercise the same model the response validator will use.
from schemas import Drafts


# Give each test a fresh dictionary that it can safely modify.
@pytest.fixture
# Supply string keys and values matching the draft contract.
def valid_drafts() -> dict[str, str]:
    # Use realistic formatting so successful validation also exercises preservation.
    return {
        # Include two paragraphs and surrounding spaces.
        "linkedin": "  A shorter process helps teams.\n\nStart with one repeatable task.  ",
        # Include spaces that matter to character counting.
        "x": " Start with one repeatable task. ",
        # Include a hashtag and a final line break.
        "instagram": "  Make one small change. #Productivity\n",
    }


# Treat the full input as the expected output.
def test_valid_drafts_preserve_whitespace_and_paragraphs(valid_drafts: dict[str, str]) -> None:
    # Check construction from the dictionary returned by the parser.
    drafts = Drafts.model_validate(valid_drafts)
    # Confirm the exact keys, values, spaces, and paragraph breaks survive.
    assert drafts.model_dump() == valid_drafts


# Remove each required field in its own test case.
@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])
# Use the parameter to identify the missing field.
def test_missing_field_is_rejected(valid_drafts: dict[str, str], field: str) -> None:
    # Leave the other two drafts intact to isolate the failure.
    del valid_drafts[field]
    # Capture the schema error for inspection.
    with pytest.raises(ValidationError) as error:
        # Verify that the model rejects an incomplete response.
        Drafts.model_validate(valid_drafts)
    # Confirm only the omitted field is reported.
    assert [(item["loc"], item["type"]) for item in error.value.errors()] == [((field,), "missing")]


# Exercise the exact three-field requirement.
def test_unexpected_field_is_rejected(valid_drafts: dict[str, str]) -> None:
    # Capture the extra-field error.
    with pytest.raises(ValidationError) as error:
        # Review metadata belongs outside the final draft object.
        Drafts.model_validate({**valid_drafts, "score": 8})
    # Verify the model refuses extra content.
    assert error.value.errors()[0]["type"] == "extra_forbidden"


# Apply the strict string rule to every platform.
@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])
# Cover JSON values that cannot serve as draft strings.
@pytest.mark.parametrize("value", [123, True, None, ["draft"], {"text": "draft"}])
# Allow any invalid input type in this test.
def test_non_string_field_is_rejected(valid_drafts: dict[str, str], field: str, value: object) -> None:
    # Ensure invalid data fails at the schema.
    with pytest.raises(ValidationError) as error:
        # Replace only the field under test.
        Drafts.model_validate({**valid_drafts, field: value})
    # Inspect the field and the reason Pydantic rejected it.
    issue = error.value.errors()[0]
    # Confirm no conversion hid the wrong type.
    assert (issue["loc"], issue["type"]) == ((field,), "string_type")


# Verify that all three drafts must contain text.
@pytest.mark.parametrize("field", ["linkedin", "x", "instagram"])
# Exercise both empty text and mixed whitespace.
@pytest.mark.parametrize("value", ["", " \t\r\n"])
# Test strings that pass the type check but lack content.
def test_blank_field_is_rejected(valid_drafts: dict[str, str], field: str, value: str) -> None:
    # Verify the message explains the problem.
    with pytest.raises(ValidationError, match="Draft must not be blank") as error:
        # Send blank content through normal model construction.
        Drafts.model_validate({**valid_drafts, field: value})
    # Identify the platform whose draft was blank.
    assert error.value.errors()[0]["loc"] == (field,)
