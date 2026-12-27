"""What a draft says about itself must never cost the draft."""

from app import score_artifacts
from app.score_pipeline import _MAX_WARNING_TEXT, _MAX_WARNINGS, _fitting_warnings, _key_change_warning


def _changes(count):
    return [{"startMeasure": 14 + 16 * item, "keySignature": {"fifths": -4 if item % 2 else 5}} for item in range(count)]


def test_a_few_key_changes_are_all_named():
    said = _key_change_warning(_changes(2))
    assert said.startswith("The key signature changes in bar 15 to 5 sharps, in bar 31 to 4 flats, because")
    assert "more time" not in _key_change_warning(_changes(8))
    assert "in bar 127 to 4 flats and 1 more time, because" in _key_change_warning(_changes(9))


def test_a_medley_with_many_key_changes_can_be_saved():
    # A recording of 29 minutes changed its key 26 times, and its finished score was refused for this sentence.
    said = _key_change_warning(_changes(400))
    assert "and 392 more times, because" in said and len(said) <= score_artifacts._MAX_TEXT
    score_artifacts._text(said, "a warning")


def test_no_warning_is_longer_than_a_saved_score_takes():
    assert (_MAX_WARNING_TEXT, _MAX_WARNINGS) == (score_artifacts._MAX_TEXT, score_artifacts._MAX_WARNINGS)
    short, long = "Check the key by ear.", "word " * 300
    kept = _fitting_warnings([short, long.strip()])
    assert kept[0] == short and kept[1].endswith("word…") and len(kept[1]) <= _MAX_WARNING_TEXT
    many = _fitting_warnings([f"Warning {item}" for item in range(50)])
    assert len(many) == _MAX_WARNINGS and many[-1].startswith("Additional warnings")
