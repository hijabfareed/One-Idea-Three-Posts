# Require an explicit live flag so inspecting this helper never sends a request.
import argparse
# Find the saved genuine Track A transcript beside this script.
from pathlib import Path
# Extract just the recorded JSON blocks from the transcript.
import re
# Keep failure diagnostics separate from the demonstration text.
import sys

# Reuse the production scoring, rewrite, threshold, and safe feedback display.
import reviewer
# Recognize sanitized provider errors without displaying raw exceptions.
from generator import GenerationError
# Validate the controlled fixture and its saved source.
from validator import validate_drafts, validate_platforms


# Run an X-only diagnostic with one initial review, one rewrite, and one rescore at most.
def demonstrate() -> int:
    # Reuse the original warehouse result rather than spending a generation request.
    source = Path(__file__).resolve().parent / "evidence" / "track-a-live-cli.md"
    # Select the first recorded stdout block and validate it with production rules.
    raw, *_ = re.findall(r"```json\n(.*?)\n```", source.read_text(encoding="utf-8"), re.S)
    # Preserve the original LinkedIn and Instagram content.
    original = validate_drafts(raw)
    # Clearly identify the manually constructed weak text as a diagnostic fixture.
    fixture = "Warehouse handoffs matter. Handoffs are good. Do handoffs better."
    # Validate the fixture before it can reach Gemini.
    drafts = validate_platforms(type(original).model_validate({**original.model_dump(), "x": fixture}))
    # Keep idea, tone, and platform fixed during review and rewriting.
    context = {"idea": "Improve warehouse handoffs", "tone": "professional", "platform": "x", "draft": fixture}
    # Show the original input and the exact fixture in the terminal capture.
    print(f"Controlled Track B diagnostic\nIdea: {context['idea']}\nTone: {context['tone']}\nWeak X fixture (manually constructed): {fixture}", flush=True)
    # Score the fixture using the real reviewer.
    initial = reviewer._score(context)
    # Display the actual score, threshold, and safe feedback.
    reviewer._report("Initial X", initial)
    # Respect a passing initial score without forcing a rewrite.
    if initial.total >= reviewer._THRESHOLD:
        # Explain why there is no rewrite to capture.
        print("Fixture accepted without rewriting. No further requests.", flush=True)
        # Return success for a valid diagnostic outcome.
        return 0
    # Spend the single diagnostic rewrite attempt only after a below-threshold score.
    print("Decision: rewrite X once.", flush=True)
    # The production rewrite component rejects malformed and platform-invalid replacements.
    corrected = reviewer._rewrite(context, initial.feedback, drafts)
    # Display the actual validated replacement with credential-like text redacted.
    print(f"Rewritten X: {reviewer._KEY_PATTERN.sub('[redacted]', corrected.x)!r}", flush=True)
    # Record the independent count alongside the hard-validation result.
    print(f"X length: {len(corrected.x)} characters. Hard validation: passed.", flush=True)
    # Rescore the actual replacement without altering its content.
    final = reviewer._score({**context, "draft": corrected.x})
    # Display the new score and feedback using the same reporting policy.
    reviewer._report("Final X", final)
    # Apply the same acceptance threshold as the production reviewer.
    if final.total < reviewer._THRESHOLD:
        # Stop without spending a second rewrite request.
        print("Final status: rejected below threshold. No further requests.", flush=True)
        # Distinguish rejection from acceptance at the shell.
        return 1
    # Identify that acceptance applies to X in this bounded diagnostic.
    print("Final status: rewritten X accepted. LinkedIn and Instagram were not changed.", flush=True)
    # Report successful completion.
    return 0


# Make explicit live use the only path into the network-capable demonstration.
def main(argv: list[str] | None = None) -> int:
    # Describe the maximum request scope in CLI help.
    parser = argparse.ArgumentParser(description="Controlled X rewrite: at most three logical requests and nine model attempts.")
    # Require deliberate opt-in before opening any client.
    parser.add_argument("--live", action="store_true", required=True, help="Authorize this invocation to contact Gemini.")
    # Parse help or validate explicit opt-in before running.
    parser.parse_args(argv)
    # Keep raw invalid responses and request data out of the terminal.
    try:
        # Run the bounded diagnostic exactly once.
        return demonstrate()
    except GenerationError as error:
        # Report only the application's sanitized provider diagnosis.
        print(f"Final status: stopped. {error}", file=sys.stderr)
    except (OSError, ValueError):
        # Avoid printing saved or returned payloads when a validation step fails.
        print("Final status: rejected because evidence or response validation failed.", file=sys.stderr)
    except Exception:
        # Suppress unexpected provider and transport details that could be sensitive.
        print("Final status: stopped after an unexpected error.", file=sys.stderr)
    # Propagate a failure exit code without sending additional requests.
    return 1


# Expose the diagnostic as a PowerShell-friendly script.
if __name__ == "__main__":
    # Return its result to the calling shell.
    raise SystemExit(main())
