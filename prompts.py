import json  # Encode the idea and tone as one structured input object.
from pathlib import Path  # Locate and read the prompt template across operating systems.


_TEMPLATE_PATH = Path(__file__).resolve().parent / "prompts" / "generate.txt"  # Anchor template lookup to this module, regardless of the working directory.
_INPUT_PLACEHOLDER = "{{INPUT_DATA_JSON}}"  # Mark the single location reserved for runtime input.


def build_generation_prompt(idea: str, tone: str) -> str:  # Accept the idea and tone as supplied and return the rendered prompt text.
    try:  # Add prompt-specific context to file and decoding errors.
        template = _TEMPLATE_PATH.read_text(encoding="utf-8")  # Read instructions as UTF-8 so non-ASCII text survives.
    except FileNotFoundError as error:  # Identify a missing template separately from a read failure.
        raise ValueError(f"Generation prompt template {_TEMPLATE_PATH.name} was not found.") from error  # Tell the caller which file is needed.
    except UnicodeDecodeError as error:  # Detect a template saved in an incompatible encoding.
        raise ValueError(f"Generation prompt template {_TEMPLATE_PATH.name} must be valid UTF-8.") from error  # Explain how the template must be encoded.
    except OSError as error:  # Handle filesystem issues such as permission errors or a directory at the template path.
        raise ValueError(f"Could not read generation prompt template {_TEMPLATE_PATH.name}.") from error  # Report the read failure with its original cause attached.

    if template.count(_INPUT_PLACEHOLDER) != 1:  # Reject missing or ambiguous insertion points before rendering.
        raise ValueError(f"Generation prompt template must contain exactly one {_INPUT_PLACEHOLDER} placeholder.")  # Name the expected token so it can be corrected.

    input_data = json.dumps({"idea": idea, "tone": tone}, ensure_ascii=False)  # Escape JSON syntax inside the values while keeping Unicode readable.
    return template.replace(_INPUT_PLACEHOLDER, input_data, 1)  # Insert the JSON once so braces or placeholder text within the data stay literal.
