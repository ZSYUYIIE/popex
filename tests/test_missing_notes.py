"""Notes that a chord has in the strikes around one, and that were missed in it (Cycle 464)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app import missing_notes, note_model
from app.audio_chords_pipeline import _chord_notes, _heard_notes
from app.faint_notes import SOFT_WARNING, SoftNotes
from app.note_model import DOUBT_WARNING, ECHO_WARNING, MISSED_CHANCE, PLAYED_CHANCE
from app.note_tones import TONE_COUNT

STRIKES = [float(beat) / 2 for beat in range(20)]
CHORD = [(time, time + 0.4, midi, 0.5) for time in STRIKES for midi in (55, 59, 62)]
GONE = (5.0, 5.4, 59, 0.5)
NOTES = [note for note in CHORD if note != GONE]
TIMES = np.arange(1100) / 100
SILENCE = {"onset": np.full((1100, 88), 0.1), "note": np.full((1100, 88), 0.1)}
SURE = np.ones(len(NOTES))


def _possible(notes, chances=None, lines=()):
    chances = np.ones(len(notes)) if chances is None else chances
    return missing_notes.possibly_missing(notes, chances >= 0.4, chances, lines, SILENCE, TIMES)


def test_a_note_of_the_chords_around_a_strike_may_be_missing_in_it() -> None:
    found = _possible(NOTES)
    assert found is not None
    assert list(zip(found.times, found.pitches, found.known)) == [(5.0, 59, -1)]
    assert np.isfinite(found.signs).all() and found.signs[0, 12] == 1.0  # every other strike has it


def test_a_note_that_was_heard_but_not_believed_is_found_again() -> None:
    chances = np.ones(len(CHORD))
    at = CHORD.index(GONE)
    chances[at] = 0.3
    found = _possible(CHORD, chances)
    assert found is not None and found.known.tolist() == [at] and found.signs[0, 0] == pytest.approx(0.3)


def test_notes_of_the_lines_and_of_a_strike_beside_are_not_missing() -> None:
    assert _possible(CHORD) is None
    assert _possible([*NOTES, GONE], lines=[len(NOTES)]) is None  # the tune plays it
    assert _possible([*NOTES, (5.07, 5.4, 59, 0.5)]) is None  # a little late, as a strike of its own
    assert _possible(CHORD[:6]) is None  # too little to compare


def _missed(monkeypatch: pytest.MonkeyPatch, notes, chance=0.9):
    monkeypatch.setattr(missing_notes, "probabilities", lambda _model, signs: np.full(len(signs), chance))
    return missing_notes.missing_notes(notes, len(notes), np.ones(len(notes)), [], SILENCE, TIMES)


def test_an_added_note_is_as_long_as_the_others_and_ends_where_the_next_begins(monkeypatch: pytest.MonkeyPatch) -> None:
    (note, chance), = _missed(monkeypatch, NOTES)
    assert note == pytest.approx(GONE) and chance == 0.9
    long = [(start, start + 0.7, midi, strength) for start, _end, midi, strength in NOTES]
    assert _missed(monkeypatch, long)[0][0][1] == 5.5
    assert _missed(monkeypatch, NOTES, chance=0.49) == []


def _events(monkeypatch: pytest.MonkeyPatch, notes, chances, missed):
    lines = {"mix_melody": [], "mix_bass": [], "mix_chords": notes}
    places = {(note[0], note[2]): chance for note, chance in zip(notes, chances)}
    soft = SoftNotes([], np.zeros(0), np.zeros((0, TONE_COUNT)), missed)
    monkeypatch.setattr(note_model, "_full_mix_notes", lambda *_args: (notes, places, places, lines, {}, soft, 12.0))
    monkeypatch.setattr(note_model, "is_single_line", lambda *_args: False)
    return next(line["events"] for line in note_model.transcribe_mix_lines(Path("song.wav")) if line["sourceKind"] == "mix_chords")


def test_added_notes_are_written_and_say_how_likely_they_are(monkeypatch: pytest.MonkeyPatch) -> None:
    held = [(4.5, 5.4, 59, 0.5) if note[:3] == (4.5, 4.9, 59) else note for note in NOTES]
    events = _events(monkeypatch, held, [1.0] * len(held), [(GONE, 0.6)])
    added = next(event for event in events if event["startSeconds"] == 5.0 and event["midiNote"] == 59)
    assert SOFT_WARNING in added["warnings"] and DOUBT_WARNING in added["warnings"]
    assert added["rawFeatureSummary"] == {MISSED_CHANCE: 0.6}
    before = next(event for event in events if event["startSeconds"] == 4.5 and event["midiNote"] == 59)
    assert before["endSeconds"] == 5.0  # it was not held but struck again

    # The chord symbols are told from what was heard: there the note goes on.
    raw = {"pitchedNoteEvents": [{"confidence": 0.5, **event, "sourceKind": "mix_chords"} for event in events]}
    for told in (_chord_notes(raw), _heard_notes(raw)):
        assert len(told) == len(held) and (4.5, pytest.approx(5.4), 59) in [tuple(note[:3]) for note in told]


def test_an_unlikely_note_is_no_echo_when_the_chords_around_have_it(monkeypatch: pytest.MonkeyPatch) -> None:
    chances = [0.3 if note == GONE else 1.0 for note in CHORD]
    event = next(
        event for event in _events(monkeypatch, CHORD, chances, [(GONE, 0.9)]) if event["startSeconds"] == 5.0 and event["midiNote"] == 59
    )
    assert ECHO_WARNING not in event["warnings"] and DOUBT_WARNING not in event["warnings"]
    assert event["rawFeatureSummary"] == {PLAYED_CHANCE: 0.3, MISSED_CHANCE: 0.9}
    raw = {"pitchedNoteEvents": [{"confidence": 0.5, **event, "sourceKind": "mix_chords"}]}
    assert _chord_notes(raw)[0][3] == 0.3 and _heard_notes(raw)[0].echo


def test_a_line_alone_has_no_chords_to_compare(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(note_model, "is_single_line", lambda *_args: True)
    lines = {"mix_melody": [], "mix_bass": [], "mix_chords": NOTES}
    soft = SoftNotes([], np.zeros(0), np.zeros((0, TONE_COUNT)))
    assert note_model._missed(lines, lines, NOTES, {}, soft, SILENCE, TIMES) == []


def test_the_model_matches_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    assert all(0.5 <= chance < 1 for _note, chance in missing_notes.missing_notes(NOTES, len(NOTES), SURE, [], SILENCE, TIMES))
    missing_notes._model.cache_clear()
    monkeypatch.setattr(missing_notes, "MISSING_NOTES_VERSION", "another")
    with pytest.raises(RuntimeError, match="does not match"):
        missing_notes._model()
    missing_notes._model.cache_clear()
