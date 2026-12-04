# Define the draft contract and its validation rules.
from pydantic import BaseModel, ConfigDict, Field, field_validator

# Attach score bounds to an integer type without allowing coercion.
from typing import Annotated

# Define the shared scale used by all five reviewer criteria.
Score = Annotated[int, Field(ge=0, le=2)]


# Validate the reviewer's five scores and feedback as a closed contract.
class ReviewResult(BaseModel):
    # Reject unexpected metadata and values such as booleans or numeric strings.
    model_config = ConfigDict(strict=True, extra="forbid")
    # Measure alignment with the original idea.
    relevance: Score
    # Measure consistency with the requested voice.
    tone: Score
    # Measure fit for the target social platform.
    platform: Score
    # Measure clarity and readability.
    clarity: Score
    # Measure quality and factual integrity.
    quality: Score
    # Require a string describing weaknesses or what to preserve.
    feedback: str

    # Check the feedback after the strict string check succeeds.
    @field_validator("feedback")
    @classmethod
    # Reject feedback consisting only of whitespace.
    def require_feedback(cls, value: str) -> str:
        # Check the content without discarding formatting.
        if not value.strip():
            # Give the caller a clear reason to reject the review.
            raise ValueError("Reviewer feedback must not be blank.")
        # Preserve the original feedback for a potential rewrite.
        return value

    # Compute the score locally from the validated criterion values.
    @property
    # Return an integer on the ten-point scale.
    def total(self) -> int:
        # Sum only the five independent scores.
        return self.relevance + self.tone + self.platform + self.clarity + self.quality


# Accept a replacement for only the currently reviewed platform.
class RewriteResult(BaseModel):
    # Refuse extra fields, including drafts for other platforms.
    model_config = ConfigDict(strict=True, extra="forbid")
    # Require text and let the full draft validator reject blanks and platform violations.
    draft: str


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
