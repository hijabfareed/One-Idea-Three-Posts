import argparse  # Parse the two required inputs and provide command-line help.
import json  # Serialize validated drafts as a single JSON object.
import sys  # Keep diagnostics separate from the machine-readable output.

from pydantic import ValidationError  # Recognize schema failures without printing the provider's input.

from generator import GenerationError, generate_drafts  # Reuse the approved model fallback and validation pipeline.


def _nonblank(value: str) -> str:  # Validate an argument while preserving its original formatting.
    if not value.strip():  # Treat empty and whitespace-only arguments as usage errors.
        raise argparse.ArgumentTypeError("must contain non-whitespace text")  # Let argparse identify the failing flag.
    return value  # Forward the exact user input to the generator.


def main(argv: list[str] | None = None) -> int:  # Accept test arguments or read the process arguments by default.
    parser = argparse.ArgumentParser(description="Generate LinkedIn, X, and Instagram drafts from one idea.")  # Explain the workflow in --help.
    parser.add_argument("--idea", required=True, type=_nonblank, help="Content idea for the three drafts.")  # Validate the idea before any API call.
    parser.add_argument("--tone", required=True, type=_nonblank, help="Writing tone to use across platforms.")  # Require a nonblank tone.
    args = parser.parse_args(argv)  # Use argparse's standard exit status for invalid usage.

    try:  # Translate workflow failures into clean CLI exit statuses.
        drafts = generate_drafts(args.idea, args.tone)  # Delegate prompting, fallback, timeout, and draft validation.
    except GenerationError as error:  # The generator's public error messages already omit raw provider details.
        print(f"Generation failed: {error}", file=sys.stderr)  # Report an actionable failure without polluting stdout.
        return 1  # Indicate that no output was produced.
    except ValidationError:  # Pydantic's default error output can display raw provider values.
        print("Validation failed: Gemini did not return the required three-field draft schema.", file=sys.stderr)  # Describe the failed contract without echoing draft content.
        return 1  # Mark an invalid response as a failed run.
    except ValueError:  # Prompt construction and local JSON or platform validation report value errors.
        print("Workflow failed: prompt construction or draft validation did not pass.", file=sys.stderr)  # Avoid printing raw values from parsing errors.
        return 1  # Keep failure status distinct from valid JSON output.
    except Exception:  # Keep unexpected SDK and internal exceptions from exposing details in a CLI traceback.
        print("Workflow failed unexpectedly.", file=sys.stderr)  # Report failure without echoing request details or credentials.
        return 1  # Preserve a nonzero status for unanticipated failures.

    print(f"X draft length: {len(drafts.x)} characters.", file=sys.stderr)  # Surface the validated count for console evidence.
    print(json.dumps(drafts.model_dump(), ensure_ascii=False, indent=2))  # Write only the three validated fields to stdout and keep Unicode readable.
    return 0  # Signal successful draft generation to the terminal or calling script.


if __name__ == "__main__":  # Run the CLI only when this module is executed directly.
    sys.stdout.reconfigure(encoding="utf-8")  # Preserve Unicode even when stdout is redirected on Windows.
    raise SystemExit(main())  # Return the CLI status to the shell.
