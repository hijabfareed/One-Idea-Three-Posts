# Define the draft contract and its validation rules.
from pydantic import BaseModel, ConfigDict, Field, field_validator


# Represent the three platform drafts as a single validated object.
class Drafts(BaseModel):
    # Reject type coercion and fields outside the contract.
    model_config = ConfigDict(strict=True, extra="forbid")

    # Tell schema consumers what this required field contains.
    linkedin: str = Field(description="Professional LinkedIn draft in a few short paragraphs.")
    # Describe the limit while leaving enforcement to the platform check.
    x: str = Field(description="Concise X draft under 280 characters.")
    # Describe the caption expected by downstream consumers.
    instagram: str = Field(description="Instagram caption with relevant hashtags.")

    # Apply the same blank-content check after each field passes its string type check.
    @field_validator("linkedin", "x", "instagram")
    # Let Pydantic invoke the validator on the model class during construction.
    @classmethod
    # Receive one validated string and return the content to store.
    def reject_blank_draft(cls, value: str) -> str:
        # Check a temporary trimmed copy to detect whitespace-only drafts.
        if not value.strip():
            # Give Pydantic a field-level error with a clear reason.
            raise ValueError("Draft must not be blank.")
        # Preserve spaces and paragraph breaks for the output and character count.
        return value
