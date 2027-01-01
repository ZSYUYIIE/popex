"""Under loud guitars and in swing the tune is also chosen by what is surely played (Cycles 384 and 385)."""

from __future__ import annotations

import numpy as np
import pytest

from app import note_model, tune_repeats
from app.note_tones import TONE_COUNT
from app.tune_repeats import also_played

LEAD = [(beat * 0.5, beat * 0.5 + 0.45, 72 + beat * 5 % 7, 0.4) for beat in range(40)]
RHYTHM = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.8) for beat in range(40) for midi in (45, 52)]
BASS = [(beat * 0.5, beat * 0.5 + 0.45, 33, 0.8) for beat in range(40)]


def test_both_chances_count() -> None:
    looks, played = np.array([0.3, 0.3, 0.9, 0.0]), np.array([0.9, 0.1, 0.5, 0.99])
    both = also_played(looks, played)
    assert both[0] > 0.5 > looks[0] and both[1] < looks[1]
    assert both[2] == pytest.approx(0.9) and both[3] == 0.0  # what was ruled out stays out


def test_a_smaller_weight_moves_a_chance_less() -> None:
    looks, played = np.array([0.3, 0.0]), np.array([0.9, 0.9])
    assert also_played(looks, played, 0.0)[0] == pytest.approx(0.3)
    assert 0.3 < also_played(looks, played, 0.45)[0] < also_played(looks, played)[0]
    assert also_played(looks, played, 0.45)[1] == 0.0


@pytest.mark.parametrize("walking", [True, False])
def test_what_is_surely_played_counts_over_a_walking_bass(monkeypatch: pytest.MonkeyPatch, walking: bool) -> None:
    weights = []
    monkeypatch.setattr(note_model, "is_walking", lambda _bass: walking)
    monkeypatch.setattr(tune_repeats, "also_played", lambda looks, _played, weight=1.0: weights.append(weight) or looks)
    _lines(monkeypatch, False)
    assert weights == ([tune_repeats.SWING_PLAYED_WEIGHT] if walking else [])


def _lines(monkeypatch: pytest.MonkeyPatch, covered: bool) -> dict:
    monkeypatch.setattr(note_model, "likeliest_bass", lambda notes, *_signs: [i for i, note in enumerate(notes) if note[2] < 40])
    monkeypatch.setattr(note_model, "tune_chances", lambda notes, candidates, *_signs: np.full(len(candidates), 0.25))
    monkeypatch.setattr(tune_repeats, "chances_with_repeats", lambda _notes, _candidates, chances: chances)
    notes = sorted([*LEAD, *RHYTHM, *BASS])
    played = {(note[0], note[2]): 0.95 if note[2] >= 72 else 0.3 for note in notes}
    return note_model.split_mix_lines(notes, struck={}, tones=np.zeros((len(notes), TONE_COUNT)), played=played, covered=covered)


def test_a_covered_lead_is_written(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = _lines(monkeypatch, True)
    assert [note[2] for note in lines["mix_melody"]] == [note[2] for note in LEAD]
    assert {note[2] for note in lines["mix_chords"]} == {45, 52} and len(lines["mix_bass"]) == 40


def test_other_music_is_chosen_as_before(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = _lines(monkeypatch, False)
    assert {(note[0], note[2]) for note in lines["mix_melody"]} != {(note[0], note[2]) for note in LEAD}


@pytest.mark.parametrize("hidden", [True, False])
def test_the_lines_are_chosen_again_only_where_guitars_hide_the_bass(monkeypatch: pytest.MonkeyPatch, hidden: bool) -> None:
    rate = note_model.SAMPLE_RATE
    time = np.arange(3 * rate) / rate
    audio = (0.2 * np.sin(2 * np.pi * 220 * time) * np.exp(-2 * (time % 0.5))).astype(np.float32)
    guitar, asked, split = (1.0, 1.4, 45, 0.5), [], note_model.split_mix_lines

    def spy(*args, covered: bool = False, **more):
        asked.append(covered)
        return split(*args, **more)

    monkeypatch.setattr(note_model, "split_mix_lines", spy)
    monkeypatch.setattr(note_model, "with_hidden_notes", lambda line, _notes, _audio: ([(1.0, 1.4, 33, 0.5)], [guitar]) if hidden else (line, []))
    lines = note_model._heard_in(audio, "mix")[3]
    assert asked == ([False, True] if hidden else [False])
    assert (guitar in lines["mix_chords"]) == hidden and ((1.0, 1.4, 33, 0.5) in lines["mix_bass"]) == hidden
