# Patch the reviewer before any network-capable call can start.
from unittest.mock import Mock
# Parameterize the diagnostic's bounded outcomes.
import pytest

# Exercise the real diagnostic entry point with mocked responses.
import demonstrate_rewrite as diagnostic
# Use the actual strict score contract for mocked reviews.
from schemas import ReviewResult
# Build an actual validated rewrite candidate.
from validator import validate_drafts


# Cover early acceptance, acceptance after one rewrite, and both rejection paths.
@pytest.mark.parametrize(("outcome", "expected", "reviews", "rewrites"), [
    ("initial pass", 0, 1, 0), ("accepted", 0, 2, 1),
    ("low score", 1, 2, 1), ("invalid", 1, 1, 1),
])
def test_diagnostic_budget(monkeypatch, capsys, outcome, expected, reviews, rewrites):
    # Assign totals of eight and five using independent criterion scores.
    passing = ReviewResult(relevance=2, tone=2, platform=2, clarity=1, quality=1, feedback="Clear and relevant.")
    # Use a genuinely weak mock score below the production threshold.
    weak = ReviewResult(relevance=1, tone=1, platform=1, clarity=1, quality=1, feedback="Add a concrete action.")
    # Provide only the reviews that should occur for this outcome.
    score = Mock(side_effect=[passing] if outcome == "initial pass" else [weak, weak if outcome == "low score" else passing])
    # Simulate one valid or rejected production rewrite response.
    rewrite = Mock(
        return_value=validate_drafts('{"linkedin":"Help teams.", "x":"Use a shift checklist.", "instagram":"Plan handoffs #Logistics"}'),
        side_effect=ValueError("private response details") if outcome == "invalid" else None,
    )
    # Intercept both network-capable functions.
    monkeypatch.setattr(diagnostic.reviewer, "_score", score)
    # Install the controlled rewrite result.
    monkeypatch.setattr(diagnostic.reviewer, "_rewrite", rewrite)
    # Run the same argument path used in PowerShell.
    assert diagnostic.main(["--live"]) == expected
    # Enforce the call budget and early stops.
    assert (score.call_count, rewrite.call_count) == (reviews, rewrites)
    # Check that the capture identifies the fixture and avoids exposing exception details.
    streams = capsys.readouterr()
    # Verify the terminal output contains real diagnostics from the reporting helper.
    assert "manually constructed" in streams.out and "threshold 8" in streams.err
    # Only valid rewrites can appear as replacement text.
    assert ("Use a shift checklist." in streams.out) == (outcome in ("accepted", "low score"))
    # Raw validation exceptions may contain response text and must stay hidden.
    assert "private response details" not in streams.err
    # Confirm the rescore uses the actual replacement.
    if reviews == 2:
        # Read the last context sent to the mock reviewer.
        assert score.call_args.args[0]["draft"] == "Use a shift checklist."


# Verify the command cannot make requests without the explicit live flag.
def test_requires_live_flag(monkeypatch):
    # Make any call to the diagnostic visible to the test.
    run = Mock()
    # Replace the network-capable entry point before parsing arguments.
    monkeypatch.setattr(diagnostic, "demonstrate", run)
    # Argparse should reject the missing flag.
    with pytest.raises(SystemExit) as error:
        # Invoke the command without network opt-in.
        diagnostic.main([])
    # Require the standard CLI usage exit.
    assert error.value.code == 2
    # Prove that no diagnostic work started.
    run.assert_not_called()
