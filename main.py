# Parse the two required inputs and provide command-line help.
import argparse

# Serialize validated drafts as a single JSON object.
import json

# Keep diagnostics separate from the machine-readable output.
import sys

# Recognize schema failures without printing the provider's input.
from pydantic import ValidationError

# Reuse the approved model fallback and validation pipeline.
from generator import GenerationError, generate_drafts

# Run the reviewer only when the caller explicitly requests Track B.
from reviewer import review_drafts


# Validate an argument while preserving its original formatting.
def _nonblank(value: str) -> str:
    # Treat empty and whitespace-only arguments as usage errors.
    if not value.strip():
        # Let argparse identify the failing flag.
        raise argparse.ArgumentTypeError("must contain non-whitespace text")
    # Forward the exact user input to the generator.
    return value


# Accept test arguments or read the process arguments by default.
def main(argv: list[str] | None = None) -> int:
    # Explain the workflow in --help.
    parser = argparse.ArgumentParser(description="Generate LinkedIn, X, and Instagram drafts from one idea.")
    # Validate the idea before any API call.
    parser.add_argument("--idea", required=True, type=_nonblank, help="Content idea for the three drafts.")
    # Require a nonblank tone.
    parser.add_argument("--tone", required=True, type=_nonblank, help="Writing tone to use across platforms.")
    # Keep default Track A generation independent from the optional reviewer.
    parser.add_argument("--review", action="store_true", help="Score and rewrite drafts below the Track B threshold.")
    # Use argparse's standard exit status for invalid usage.
    args = parser.parse_args(argv)

    # Translate workflow failures into clean CLI exit statuses.
    try:
        # Delegate prompting, fallback, timeout, and draft validation.
        drafts = generate_drafts(args.idea, args.tone)
        # Apply Track B only after Track A returns valid drafts.
        if args.review:
            # Return reviewed content while leaving diagnostics on stderr.
            drafts = review_drafts(args.idea, args.tone, drafts)
    # The generator's public error messages already omit raw provider details.
    except GenerationError as error:
        # Report an actionable failure without polluting stdout.
        print(f"Generation failed: {error}", file=sys.stderr)
        # Indicate that no output was produced.
        return 1
    # Pydantic's default error output can display raw provider values.
    except ValidationError:
        # Describe the failed contract without echoing draft content.
        print("Validation failed: Gemini did not return the required three-field draft schema.", file=sys.stderr)
        # Mark an invalid response as a failed run.
        return 1
    # Prompt construction and local JSON or platform validation report value errors.
    except ValueError:
        # Avoid printing raw values from parsing errors.
        print("Workflow failed: prompt construction or draft validation did not pass.", file=sys.stderr)
        # Keep failure status distinct from valid JSON output.
        return 1
    # Keep unexpected SDK and internal exceptions from exposing details in a CLI traceback.
    except Exception:
        # Report failure without echoing request details or credentials.
        print("Workflow failed unexpectedly.", file=sys.stderr)
        # Preserve a nonzero status for unanticipated failures.
        return 1

    # Surface the validated count for console evidence.
    print(f"X draft length: {len(drafts.x)} characters.", file=sys.stderr)
    # Write only the three validated fields to stdout and keep Unicode readable.
    print(json.dumps(drafts.model_dump(), ensure_ascii=False, indent=2))
    # Signal successful draft generation to the terminal or calling script.
    return 0


# Run the CLI only when this module is executed directly.
if __name__ == "__main__":
    # Preserve Unicode even when stdout is redirected on Windows.
    sys.stdout.reconfigure(encoding="utf-8")
    # Return the CLI status to the shell.
    raise SystemExit(main())
