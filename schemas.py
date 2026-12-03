from pydantic import BaseModel, ConfigDict, Field, field_validator  # Define the draft contract and its validation rules.


class Drafts(BaseModel):  # Represent the three platform drafts as a single validated object.
    model_config = ConfigDict(strict=True, extra="forbid")  # Reject type coercion and fields outside the contract.

    linkedin: str = Field(description="Professional LinkedIn draft in a few short paragraphs.")  # Tell schema consumers what this required field contains.
    x: str = Field(description="Concise X draft under 280 characters.")  # Describe the limit while leaving enforcement to the platform check.
    instagram: str = Field(description="Instagram caption with relevant hashtags.")  # Describe the caption expected by downstream consumers.

    @field_validator("linkedin", "x", "instagram")  # Apply the same blank-content check after each field passes its string type check.
    @classmethod  # Let Pydantic invoke the validator on the model class during construction.
    def reject_blank_draft(cls, value: str) -> str:  # Receive one validated string and return the content to store.
        if not value.strip():  # Check a temporary trimmed copy to detect whitespace-only drafts.
            raise ValueError("Draft must not be blank.")  # Give Pydantic a field-level error with a clear reason.
        return value  # Preserve spaces and paragraph breaks for the output and character count.
