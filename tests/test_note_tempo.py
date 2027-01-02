"""Without drums, the tempo is the one whose beats the notes divide evenly."""

from __future__ import annotations

import numpy as np
import pytest

from app import score_api
from app.note_beats import beats_of_the_notes
from app.note_tempo import beats_that_notes_divide

CHORDS = ((45, 60, 64, 69), (41, 60, 65, 69), (36, 60, 64, 67), (43, 59, 62, 67))


def plucked(step: float = 0.42, bars: int = 28) -> list[tuple[float, float, int, float]]:
    """Bars of four whose low notes come every beat and a half, with a tune in eighths."""
    notes = []
    for bar in range(bars):
        bass, *chord = CHORDS[bar % 4]
        at = lambda beat: 0.5 + (4 * bar + beat) * step  # noqa: B023, E731
        notes += [(at(place), at(place + 1.4), bass, 0.9) for place in (0, 1.5, 3)]
        notes += [(at(place), at(place + 1.2), midi, 0.6) for place in (0, 1.5, 3) for midi in chord]
        notes += [(at(place), at(place + 0.45), 76 + int(2 * place + bar) % 4, 0.5) for place in (0.5, 1, 2, 2.5, 3.5)]
    return sorted(notes)


def in_six_eight(step: float = 0.66, bars: int = 40) -> list[tuple[float, float, int, float]]:
    """Two beats to the bar, each divided in three."""
    notes = []
    for bar in range(bars):
        bass, *chord = CHORDS[bar % 4]
        at = lambda part: 0.5 + (2 * bar + part / 3) * step  # noqa: B023, E731
        notes += [(at(0), at(5.5), bass, 0.9), (at(3), at(5.5), bass + 12, 0.7)]
        notes += [(at(part), at(part + 1), chord[(0, 1, 2, 1, 2, 1)[part]], 0.6) for part in range(6)]
    return sorted(notes)


def tempo(timing: dict) -> float:
    return 60.0 / float(np.median(np.diff(timing["beatsSeconds"])))


@pytest.mark.parametrize("step", [0.39, 0.42, 0.45])
def test_a_plucked_pattern_keeps_the_tempo_of_its_beats(step: float) -> None:
    notes = plucked(step)
    wrong = beats_of_the_notes(notes, 60 / step / 1.5)
    assert tempo(wrong) == pytest.approx(60 / step / 1.5, rel=0.03)
    found = beats_that_notes_divide(notes, wrong)
    assert any(tempo(found) == pytest.approx(60 / step * times, rel=0.03) for times in (1, 0.5))


def test_a_right_tempo_stays() -> None:
    notes = plucked()
    right = beats_of_the_notes(notes, 60 / 0.42)
    assert beats_that_notes_divide(notes, right) is right


def test_a_beat_divided_in_three_stays() -> None:
    notes = in_six_eight()
    dotted = beats_of_the_notes(notes, 60 / 0.66)
    assert tempo(dotted) == pytest.approx(60 / 0.66, rel=0.03)
    assert beats_that_notes_divide(notes, dotted) is dotted


def test_a_score_without_drums_gets_that_tempo(monkeypatch: pytest.MonkeyPatch) -> None:
    notes = plucked()
    wrong = beats_of_the_notes(notes, 60 / 0.42 / 1.5)
    follow = lambda notes, bpm=None: dict(wrong) if bpm is None else beats_of_the_notes(notes, bpm)  # noqa: E731
    monkeypatch.setattr(score_api, "beats_of_the_notes", follow)
    raw = {"pitchedNoteEvents": [
        {"id": f"n{i}", "startSeconds": a, "endSeconds": b, "midiNote": midi, "confidence": sure, "strength": sure, "sourceKind": "mix_chords"}
        for i, (a, b, midi, sure) in enumerate(notes)
    ]}
    found = score_api._timing_of_the_beats("job", None, {}, {}, raw)
    assert tempo(found) == pytest.approx(60 / 0.42, rel=0.03)
    chosen = score_api._timing_of_the_beats("job", None, {"score_tempo_request": 95}, {}, raw)
    assert chosen["tempoBpm"] == pytest.approx(95, rel=0.1)  # followed near the tempo asked for, not at 143
