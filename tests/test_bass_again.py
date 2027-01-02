"""The bass is also known by its pattern and may take softly heard notes (Cycle 459)."""

from __future__ import annotations

import numpy as np
import pytest

from app import bass_again, bass_line, note_model
from app.bass_again import bass_chances, pattern_seconds, pattern_signs
from app.faint_notes import SoftNotes
from app.melody_line import FEATURE_COUNT
from app.note_tones import TONE_COUNT

#: A bar of two seconds with four bass notes, played ten times.
BAR = [(0.0, 36), (0.75, 43), (1.0, 36), (1.5, 40)]
BASS = [(bar * 2 + at, bar * 2 + at + 0.2, midi, 0.8) for bar in range(10) for at, midi in BAR]
STRAY = (7.3, 7.5, 50, 0.3)


def test_the_pattern_is_found_from_the_bass() -> None:
    starts = np.array([note[0] for note in BASS])
    again = pattern_seconds(starts, np.ones(len(starts)))
    assert min(abs(again - 2.0), abs(again - 4.0)) < 0.05  # one bar or two
    assert pattern_seconds(starts[:4], np.ones(4)) > 0  # too short to compare is no error


def test_a_note_of_the_pattern_comes_again_and_a_stray_one_does_not() -> None:
    notes = [*BASS, STRAY]
    signs = pattern_signs(notes, range(len(notes)), np.ones(len(notes)))
    middle = signs[18]  # in the fifth bar, with four bars on both sides
    assert middle[:8] == pytest.approx(1.0) and middle[-1] == pytest.approx(1.0)
    assert signs[-1] == pytest.approx(0.0)
    assert signs[0][:2] == pytest.approx(0.0) and signs[0][2:4] == pytest.approx(1.0)  # nothing is before the first bar


def test_many_notes_are_compared_in_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    chances = np.linspace(0.2, 0.9, len(BASS))
    whole = pattern_signs(BASS, range(len(BASS)), chances)
    monkeypatch.setattr(bass_again, "_BLOCK", 5)
    assert np.array_equal(pattern_signs(BASS, range(len(BASS)), chances), whole)


def test_the_model_matches_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    count = len(BASS)
    chances = bass_chances(
        BASS, range(count), np.zeros((count, FEATURE_COUNT)), np.full(count, 0.8), np.ones(count), np.zeros(count, dtype=bool)
    )
    assert chances.shape == (count,) and np.all((chances > 0) & (chances < 1))
    bass_again._model.cache_clear()
    monkeypatch.setattr(bass_again, "ALONE_COUNT", 3)
    with pytest.raises(RuntimeError, match="does not match"):
        bass_again._model()
    bass_again._model.cache_clear()


def test_the_third_look_decides_only_where_soft_notes_are_told_apart(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []

    def third(_notes, candidates, _first, _before, played, soft):
        asked.append((played.tolist(), soft.tolist()))
        return np.where(soft, 0.9, 0.1)

    monkeypatch.setattr(bass_line, "bass_chances", third)
    tones = np.zeros((len(BASS), TONE_COUNT))
    played = {(BASS[-1][0], BASS[-1][2]): 0.3}
    assert bass_line.likeliest_bass(BASS, {}, tones, played, len(BASS) - 1) == [len(BASS) - 1]
    assert asked == [([1.0] * (len(BASS) - 1) + [0.3], [False] * (len(BASS) - 1) + [True])]
    bass_line.likeliest_bass(BASS, {}, tones, played)
    bass_line.likeliest_bass(BASS, {}, tones)
    assert len(asked) == 1


def test_a_soft_note_can_be_in_the_bass_and_in_no_other_line(monkeypatch: pytest.MonkeyPatch) -> None:
    notes = [*BASS, *[(start, end, midi + 36, 0.8) for start, end, midi, _ in BASS]]
    soft = SoftNotes([(20.0, 20.2, 36, 0.2), (20.5, 20.7, 38, 0.2)], np.array([0.6, 0.6]), np.zeros((2, TONE_COUNT)))
    monkeypatch.setattr(
        note_model, "likeliest_bass", lambda heard, *_known: [i for i, note in enumerate(heard) if note[2] < 46 and note[2] != 38]
    )
    lines = note_model.split_mix_lines(
        notes, struck={}, tones=np.zeros((len(notes), TONE_COUNT)), played={(n[0], n[2]): 0.9 for n in notes}, soft=soft
    )
    assert [note[2] for note in lines["mix_bass"]] == [*[note[2] for note in BASS], 36]
    assert all(note[0] < 20 for kind in ("mix_melody", "mix_chords") for note in lines[kind])
