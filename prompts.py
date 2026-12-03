# Encode the idea and tone as one structured input object.
import json

# Locate and read the prompt template across operating systems.
from pathlib import Path


# Anchor template lookup to this module, regardless of the working directory.
_TEMPLATE_PATH = Path(__file__).resolve().parent / "prompts" / "generate.txt"
# Mark the single location reserved for runtime input.
_INPUT_PLACEHOLDER = "{{INPUT_DATA_JSON}}"


# Accept the idea and tone as supplied and return the rendered prompt text.
def build_generation_prompt(idea: str, tone: str) -> str:
    # Add prompt-specific context to file and decoding errors.
    try:
        # Read instructions as UTF-8 so non-ASCII text survives.
        template = _TEMPLATE_PATH.read_text(encoding="utf-8")
    # Identify a missing template separately from a read failure.
    except FileNotFoundError as error:
        # Tell the caller which file is needed.
        raise ValueError(f"Generation prompt template {_TEMPLATE_PATH.name} was not found.") from error
    # Detect a template saved in an incompatible encoding.
    except UnicodeDecodeError as error:
        # Explain how the template must be encoded.
        raise ValueError(f"Generation prompt template {_TEMPLATE_PATH.name} must be valid UTF-8.") from error
    # Handle filesystem issues such as permission errors or a directory at the template path.
    except OSError as error:
        # Report the read failure with its original cause attached.
        raise ValueError(f"Could not read generation prompt template {_TEMPLATE_PATH.name}.") from error

    # Reject missing or ambiguous insertion points before rendering.
    if template.count(_INPUT_PLACEHOLDER) != 1:
        # Name the expected token so it can be corrected.
        raise ValueError(f"Generation prompt template must contain exactly one {_INPUT_PLACEHOLDER} placeholder.")

    # Escape JSON syntax inside the values while keeping Unicode readable.
    input_data = json.dumps({"idea": idea, "tone": tone}, ensure_ascii=False)
    # Insert the JSON once so braces or placeholder text within the data stay literal.
    return template.replace(_INPUT_PLACEHOLDER, input_data, 1)
