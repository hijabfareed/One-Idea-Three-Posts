# Decode stdout to verify the CLI's machine-readable contract.
import json

# Exercise the actual script entry point without invoking generation.
import subprocess

# Run the help smoke test with the current project interpreter.
import sys

# Locate the script independently of pytest's working directory.
from pathlib import Path

# Replace the generator before calling the CLI.
from unittest.mock import Mock

# Parameterize inputs and capture streams and exit statuses.
import pytest

# Call the CLI entry point with controlled arguments.
import main

# Simulate the generator's safe public errors.
from generator import GenerationError

# Supply actual validated drafts and genuine validation errors.
from validator import validate_drafts


# Intercept generation for every in-process CLI test.
@pytest.fixture
# Return the mock so tests can verify calls.
def generator_mock(monkeypatch: pytest.MonkeyPatch) -> Mock:
    # Fail any unstubbed invocation without touching the SDK.
    generate = Mock(side_effect=AssertionError("Generation was not expected."))
    # Patch the name used by the CLI.
    monkeypatch.setattr(main, "generate_drafts", generate)
    # Let each test set the appropriate response or failure.
    return generate


# Check the workflow handoff and stream separation.
def test_success_preserves_unicode_input_and_writes_only_json(generator_mock: Mock, capsys: pytest.CaptureFixture[str]) -> None:
    # Keep whitespace and Unicode in the supplied arguments.
    idea, tone = "  گودام کی کارروائی\nبہتر بنائیں  ", " professional "
    # Use valid drafts with non-ASCII text.
    expected = {"linkedin": "بہتر رابطہ۔\n\nیہاں سے شروع کریں۔", "x": "آسان آغاز 🚚", "instagram": "بہتر رابطہ #گودام"}
    # Enable the successful mock path.
    generator_mock.side_effect = None
    # Pass the same validated object the real generator returns.
    generator_mock.return_value = validate_drafts(json.dumps(expected))

    # Return success only after writing the reference result.
    assert main.main(["--idea", idea, "--tone", tone]) == 0
    # Pass original inputs to the generator unchanged.
    generator_mock.assert_called_once_with(idea, tone)
    # Capture JSON and diagnostics independently.
    streams = capsys.readouterr()
    # Require one exact JSON object with readable Unicode.
    assert json.loads(streams.out) == expected and "🚚" in streams.out
    # Keep the count out of stdout.
    assert f"X draft length: {len(expected['x'])} characters." in streams.err


# Try every missing, empty, and whitespace-only argument combination of interest.
@pytest.mark.parametrize(
    # Identify the flag that should appear in the usage error.
    ("argv", "flag"),
    [
        ([], "--idea"),
        (["--tone", "professional"], "--idea"),
        (["--idea", "warehouse"], "--tone"),
        (["--idea", "", "--tone", "professional"], "--idea"),
        (["--idea", " \t\n ", "--tone", "professional"], "--idea"),
        (["--idea", "warehouse", "--tone", ""], "--tone"),
        (["--idea", "warehouse", "--tone", " \t\n "], "--tone"),
    ],
)
# Verify bad inputs cannot start a model request.
def test_invalid_input_exits_before_generation(generator_mock: Mock, capsys: pytest.CaptureFixture[str], argv: list[str], flag: str) -> None:
    # Capture argparse's normal usage exit.
    with pytest.raises(SystemExit) as failure:
        # Exercise the real argument parser.
        main.main(argv)
    # Use the standard usage-error code.
    assert failure.value.code == 2
    # Confirm invalid inputs never reach generation.
    generator_mock.assert_not_called()
    # Check both streams after argument rejection.
    streams = capsys.readouterr()
    # Display the usage issue only on stderr.
    assert streams.out == "" and flag in streams.err


# Verify safe provider diagnostics reach the user.
def test_generation_error_returns_failure_without_json(generator_mock: Mock, capsys: pytest.CaptureFixture[str]) -> None:
    # Simulate generator failure without calling Gemini.
    generator_mock.side_effect = GenerationError("Gemini rate limit or quota exceeded.")
    # Report a workflow failure to the shell.
    assert main.main(["--idea", "warehouse", "--tone", "professional"]) == 1
    # Separate the safe diagnostic from normal output.
    streams = capsys.readouterr()
    # Never emit successful-looking JSON on failure.
    assert streams.out == "" and "quota exceeded" in streams.err


# Create genuine failures from the approved local validation pipeline.
@pytest.mark.parametrize(
    # Pair raw provider text with the expected safe diagnostic.
    ("response", "message"),
    [
        ('{"linkedin":"private response text","x":12,"instagram":"caption #Example"}', "draft schema"),
        ('{"private response text":', "draft validation"),
        (json.dumps({"linkedin": "draft", "x": "x" * 280, "instagram": "caption #Example"}), "draft validation"),
        ('{"linkedin":"draft","x":"draft","instagram":"private response text"}', "draft validation"),
    ],
)
# Give the CLI genuine validator errors without a provider request.
def test_validation_failure_withholds_response_content(generator_mock: Mock, capsys: pytest.CaptureFixture[str], response: str, message: str) -> None:
    # Deliver malformed, invalid, or platform-incompatible JSON.
    generator_mock.side_effect = lambda *_: validate_drafts(response)
    # Reject the response instead of printing drafts.
    assert main.main(["--idea", "warehouse", "--tone", "professional"]) == 1
    # Inspect the user-facing error after the CLI catches it.
    streams = capsys.readouterr()
    # Avoid leaking raw rejected values.
    assert streams.out == "" and message in streams.err and "private response text" not in streams.err


# Protect against an unexpected SDK exception carrying private data.
def test_unexpected_error_omits_raw_exception(generator_mock: Mock, capsys: pytest.CaptureFixture[str]) -> None:
    # Simulate an unclassified error without networking.
    generator_mock.side_effect = RuntimeError("private provider details")
    # Return a failure status.
    assert main.main(["--idea", "warehouse", "--tone", "professional"]) == 1
    # Inspect the actual diagnostic.
    streams = capsys.readouterr()
    # Report the failure without the exception payload.
    assert streams.out == "" and "failed unexpectedly" in streams.err and "private provider details" not in streams.err


# Smoke-test the real Python script entry point.
def test_script_help_exits_successfully_without_generation() -> None:
    # Locate main.py from its imported module.
    script = Path(main.__file__).resolve()
    # Run only argparse help, which exits before model generation.
    result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, encoding="utf-8", timeout=20, check=False)
    # Confirm help exits cleanly.
    assert result.returncode == 0 and result.stderr == ""
    # Show the required flags to the user.
    assert "--idea" in result.stdout and "--tone" in result.stdout
