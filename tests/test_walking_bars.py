"""The chords over a walking bass tell where the bars of swing start, which cymbals do not."""

from __future__ import annotations

import pytest

from app import score_api
from app.chord_sevenths import HeardNote
from app.walking_bars import bars_by_chords, three_or_four
from app.walking_chords import KINDS
from test_walking_chords import STEP, TURNS, band


def later(beats: int, notes: list[HeardNote] | None = None) -> list[HeardNote]:
    return [note._replace(start=note.start + beats * STEP, end=note.end + beats * STEP) for note in notes or band()]


def pulses(count: int) -> list[float]:
    return [beat * STEP for beat in range(count)]


@pytest.mark.parametrize("first", range(4))
@pytest.mark.parametrize("before", range(4))
def test_the_chords_say_which_beat_starts_a_bar(first: int, before: int) -> None:
    told = bars_by_chords(later(first), pulses(64 + first), [(beat - before) % 4 for beat in range(64 + first)])
    assert told is not None and told[0] == first and told[1] > 0.9


def test_bars_that_do_not_go_on_evenly_have_to_fit_better() -> None:
    places = [(beat + 2 * (beat < 2)) % 4 for beat in range(64)]  # two beats, and then the right bars
    told = bars_by_chords(band(), pulses(64), places)
    assert told is not None and told[0] == 0


def test_a_bar_of_two_that_is_played_stays() -> None:
    notes = [note for note in band() if note.start < 30.3 * STEP]
    notes += later(30, [note for note in band() if note.start < 32 * STEP])
    places = [beat % 4 if beat < 30 else (beat - 30) % 4 for beat in range(62)]
    assert bars_by_chords(notes, pulses(62), places) is None


def test_nothing_is_said_where_the_chords_do_not_tell() -> None:
    places = [beat % 4 for beat in range(64)]
    assert bars_by_chords(band(walk=False), pulses(64), places) is None
    alone = [note for note in band() if note.source != "mix_chords"]
    wandering = [note._replace(midi=36 + 5 * number % 12) for number, note in enumerate(alone)]
    assert bars_by_chords(wandering, pulses(64), places) is None
    assert bars_by_chords(band(), pulses(1), [0]) is None


@pytest.mark.parametrize("first", [1, 2, 3])
def test_a_draft_of_swing_has_these_bars_unless_the_musician_set_them(first: int) -> None:
    beats = 64 + first
    raw = {
        "pitchedNoteEvents": [
            {"startSeconds": note.start, "endSeconds": note.end, "midiNote": note.midi, "confidence": note.confidence, "sourceKind": note.source}
            for note in later(first)
        ],
        "percussionEvents": [
            {"timeSeconds": (beat + part) * STEP, "strength": 0.9, "hits": [{"kind": "ride", "confidence": 0.9}, *([{"kind": "kick", "confidence": 0.95}] if not part else [])]}
            for beat in range(beats) for part in ((0, 2 / 3) if beat % 2 else (0,))
        ],
    }
    timing = {"beatsSeconds": pulses(beats + 2), "tempoBpm": 150.0, "writtenSpeed": True, "swings": True}
    starts = lambda grid: {round(seconds / STEP) % 4 for seconds, place in zip(*grid.real_beats()) if place == 0}  # noqa: E731
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=4)
    assert starts(grid) == {first} and grid.bar_phase_source == "drums-and-harmony" and grid.bar_phase_confidence > 0.9
    chosen = score_api.score_beat_grid({"timing": {**timing, "barLineSeconds": (first + 1) * STEP}}, raw, beats_per_measure=4)
    assert starts(chosen) == {(first + 1) % 4} and chosen.bar_phase_source == "musician"
    whole = score_api.score_beat_grid({"timing": {**timing, "shortBars": []}}, raw, beats_per_measure=4)
    assert starts(whole) == {first}


def waltz() -> list[HeardNote]:
    notes = []
    for bar in range(24):
        root, kind, chord = TURNS[bar % 4]
        notes += [HeardNote(3 * bar * STEP, (3 * bar + 2.5) * STEP, midi, 0.8, "mix_chords", False, False) for midi in chord]
        notes += [
            HeardNote((3 * bar + beat) * STEP + 0.01, (3 * bar + beat + 0.9) * STEP, 36 + root + KINDS[kind][tone], 0.9, "mix_bass", False, False)
            for beat, tone in enumerate((0, 2, 1))
        ]
    return notes


def test_the_chords_tell_three_beats_from_four() -> None:
    for notes, beats, meter in ((waltz(), 72, 3), (band(), 64, 4)):
        told = three_or_four(notes, pulses(beats))
        assert told is not None and told[0] == meter and told[1] > 0.9
    assert three_or_four(band(walk=False), pulses(64)) is None
    assert three_or_four([note for note in band() if note.source == "mix_bass"], pulses(20)) is None
    assert three_or_four(band(), pulses(1)) is None


@pytest.mark.parametrize("notes, beats, meter", [(waltz(), 72, 3), (band(), 64, 4)])
def test_a_drummer_who_accents_otherwise_does_not_change_the_metre(notes: list[HeardNote], beats: int, meter: int) -> None:
    other = 7 - meter  # a kick and a snare that go round in the other number of beats
    raw = {
        "pitchedNoteEvents": [
            {"startSeconds": note.start, "endSeconds": note.end, "midiNote": note.midi, "confidence": note.confidence, "sourceKind": note.source}
            for note in notes
        ],
        "percussionEvents": [
            {"timeSeconds": beat * STEP, "strength": 0.9, "hits": [{"kind": "snare" if beat % other else "kick", "confidence": 0.95}]} for beat in range(beats)
        ],
    }
    timing = {"beatsSeconds": pulses(beats + 2), "tempoBpm": 150.0, "writtenSpeed": True}
    assert score_api.score_meter({"timing": timing}, raw)[:2] == (meter, "notes")
    assert score_api.score_meter({"timing": timing}, raw, "3/4")[:2] == (3, "musician")
