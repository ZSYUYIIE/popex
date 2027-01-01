"""Music for one quick line above a bass: what plays there is the tune, whatever a model of pop songs says."""

from __future__ import annotations

import pytest

from app import note_model
from app.single_line import line_over_a_bass

STEP = 0.11
COUNT = 200
LINE = [(number * STEP, (number + 0.9) * STEP, 60 + (0, 4, 7, 11, 9, 5)[number % 6], 0.6) for number in range(COUNT)]
BASS = [(number * 8 * STEP, (number * 8 + 6) * STEP, 36 + number % 5, 0.8) for number in range(COUNT // 8)]


def sure(notes: list[tuple[float, float, int, float]], chance: float = 0.95) -> dict[tuple[float, int], float]:
    return {(note[0], note[2]): chance for note in notes}


def test_a_quick_line_alone_above_a_bass() -> None:
    notes = sorted([*LINE, *BASS])
    assert line_over_a_bass(notes, sure(notes), BASS)
    echoes = [(start, end, midi + 12, 0.2) for start, end, midi, _strength in LINE[::2]]
    assert line_over_a_bass(sorted([*notes, *echoes]), sure(notes) | sure(echoes, 0.1), BASS)


def test_other_music_is_not() -> None:
    chords = [(start, end, midi + above, 0.5) for start, end, midi, _strength in LINE[::4] for above in (3, 8)]
    assert not line_over_a_bass(sorted([*LINE, *chords]), sure([*LINE, *chords]), [])
    second = [(start, end, midi - 5, 0.5) for start, end, midi, _strength in LINE[::4]]
    assert not line_over_a_bass(sorted([*LINE, *second]), sure([*LINE, *second]), [])
    slow = [(5 * start, 5 * end, midi, strength) for start, end, midi, strength in LINE]
    assert not line_over_a_bass(slow, sure(slow), [])  # a tune over broken chords may look so
    assert not line_over_a_bass(LINE[:30], sure(LINE[:30]), []) and not line_over_a_bass([], {}, [])


def test_the_line_becomes_the_melody(monkeypatch: pytest.MonkeyPatch) -> None:
    import numpy as np

    from app.note_tones import TONE_COUNT

    notes = sorted([*LINE, *BASS])
    monkeypatch.setattr(note_model, "likeliest_bass", lambda *_args: [index for index, note in enumerate(notes) if note[2] < 50])
    monkeypatch.setattr(note_model, "tune_chances", lambda *_args: pytest.fail("the model of pop songs was asked"))
    lines = note_model.split_mix_lines(notes, struck=sure(notes), tones=np.zeros((len(notes), TONE_COUNT)), played=sure(notes))
    assert [(note[0], note[2]) for note in lines["mix_melody"]] == [(note[0], note[2]) for note in LINE]
    assert lines["mix_chords"] == [] and len(lines["mix_bass"]) == len(BASS)
