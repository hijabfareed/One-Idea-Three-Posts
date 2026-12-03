import json  # Decode stdout to verify the CLI's machine-readable contract.
import subprocess  # Exercise the actual script entry point without invoking generation.
import sys  # Run the help smoke test with the current project interpreter.
from pathlib import Path  # Locate the script independently of pytest's working directory.
from unittest.mock import Mock  # Replace the generator before calling the CLI.

import pytest  # Parameterize inputs and capture streams and exit statuses.

import main  # Call the CLI entry point with controlled arguments.
from generator import GenerationError  # Simulate the generator's safe public errors.
from validator import validate_drafts  # Supply actual validated drafts and genuine validation errors.


@pytest.fixture  # Intercept generation for every in-process CLI test.
def generator_mock(monkeypatch: pytest.MonkeyPatch) -> Mock:  # Return the mock so tests can verify calls.
    generate = Mock(side_effect=AssertionError("Generation was not expected."))  # Fail any unstubbed invocation without touching the SDK.
    monkeypatch.setattr(main, "generate_drafts", generate)  # Patch the name used by the CLI.
    return generate  # Let each test set the appropriate response or failure.


def test_success_preserves_unicode_input_and_writes_only_json(generator_mock: Mock, capsys: pytest.CaptureFixture[str]) -> None:  # Check the workflow handoff and stream separation.
    idea, tone = "  گودام کی کارروائی\nبہتر بنائیں  ", " professional "  # Keep whitespace and Unicode in the supplied arguments.
    expected = {"linkedin": "بہتر رابطہ۔\n\nیہاں سے شروع کریں۔", "x": "آسان آغاز 🚚", "instagram": "بہتر رابطہ #گودام"}  # Use valid drafts with non-ASCII text.
    generator_mock.side_effect = None  # Enable the successful mock path.
    generator_mock.return_value = validate_drafts(json.dumps(expected))  # Pass the same validated object the real generator returns.

    assert main.main(["--idea", idea, "--tone", tone]) == 0  # Return success only after writing the reference result.
    generator_mock.assert_called_once_with(idea, tone)  # Pass original inputs to the generator unchanged.
    streams = capsys.readouterr()  # Capture JSON and diagnostics independently.
    assert json.loads(streams.out) == expected and "🚚" in streams.out  # Require one exact JSON object with readable Unicode.
    assert f"X draft length: {len(expected['x'])} characters." in streams.err  # Keep the count out of stdout.


@pytest.mark.parametrize(  # Try every missing, empty, and whitespace-only argument combination of interest.
    ("argv", "flag"),  # Identify the flag that should appear in the usage error.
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
def test_invalid_input_exits_before_generation(generator_mock: Mock, capsys: pytest.CaptureFixture[str], argv: list[str], flag: str) -> None:  # Verify bad inputs cannot start a model request.
    with pytest.raises(SystemExit) as failure:  # Capture argparse's normal usage exit.
        main.main(argv)  # Exercise the real argument parser.
    assert failure.value.code == 2  # Use the standard usage-error code.
    generator_mock.assert_not_called()  # Confirm invalid inputs never reach generation.
    streams = capsys.readouterr()  # Check both streams after argument rejection.
    assert streams.out == "" and flag in streams.err  # Display the usage issue only on stderr.


def test_generation_error_returns_failure_without_json(generator_mock: Mock, capsys: pytest.CaptureFixture[str]) -> None:  # Verify safe provider diagnostics reach the user.
    generator_mock.side_effect = GenerationError("Gemini rate limit or quota exceeded.")  # Simulate generator failure without calling Gemini.
    assert main.main(["--idea", "warehouse", "--tone", "professional"]) == 1  # Report a workflow failure to the shell.
    streams = capsys.readouterr()  # Separate the safe diagnostic from normal output.
    assert streams.out == "" and "quota exceeded" in streams.err  # Never emit successful-looking JSON on failure.


@pytest.mark.parametrize(  # Create genuine failures from the approved local validation pipeline.
    ("response", "message"),  # Pair raw provider text with the expected safe diagnostic.
    [
        ('{"linkedin":"private response text","x":12,"instagram":"caption #Example"}', "draft schema"),
        ('{"private response text":', "draft validation"),
        (json.dumps({"linkedin": "draft", "x": "x" * 280, "instagram": "caption #Example"}), "draft validation"),
        ('{"linkedin":"draft","x":"draft","instagram":"private response text"}', "draft validation"),
    ],
)
def test_validation_failure_withholds_response_content(generator_mock: Mock, capsys: pytest.CaptureFixture[str], response: str, message: str) -> None:  # Give the CLI genuine validator errors without a provider request.
    generator_mock.side_effect = lambda *_: validate_drafts(response)  # Deliver malformed, invalid, or platform-incompatible JSON.
    assert main.main(["--idea", "warehouse", "--tone", "professional"]) == 1  # Reject the response instead of printing drafts.
    streams = capsys.readouterr()  # Inspect the user-facing error after the CLI catches it.
    assert streams.out == "" and message in streams.err and "private response text" not in streams.err  # Avoid leaking raw rejected values.


def test_unexpected_error_omits_raw_exception(generator_mock: Mock, capsys: pytest.CaptureFixture[str]) -> None:  # Protect against an unexpected SDK exception carrying private data.
    generator_mock.side_effect = RuntimeError("private provider details")  # Simulate an unclassified error without networking.
    assert main.main(["--idea", "warehouse", "--tone", "professional"]) == 1  # Return a failure status.
    streams = capsys.readouterr()  # Inspect the actual diagnostic.
    assert streams.out == "" and "failed unexpectedly" in streams.err and "private provider details" not in streams.err  # Report the failure without the exception payload.


def test_script_help_exits_successfully_without_generation() -> None:  # Smoke-test the real Python script entry point.
    script = Path(main.__file__).resolve()  # Locate main.py from its imported module.
    result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, encoding="utf-8", timeout=20, check=False)  # Run only argparse help, which exits before model generation.
    assert result.returncode == 0 and result.stderr == ""  # Confirm help exits cleanly.
    assert "--idea" in result.stdout and "--tone" in result.stdout  # Show the required flags to the user.
