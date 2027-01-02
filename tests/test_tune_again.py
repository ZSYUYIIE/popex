"""The tune is also chosen by trees that know more music than pop (Cycle 461)."""

from __future__ import annotations

import numpy as np
import pytest

from app import note_model, tune_again, tune_repeats
from app.faint_notes import SoftNotes
from app.note_tones import TONE_COUNT
from app.tune_again import signs_alone, tune_chances_again

LEAD = [(beat * 0.5, beat * 0.5 + 0.45, 72 + beat * 5 % 7, 0.7) for beat in range(40)]
CHORDS = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.5) for beat in range(40) for midi in (55, 59)]
BASS = [(beat * 0.5, beat * 0.5 + 0.45, 33 + beat // 8 % 3, 0.8) for beat in range(40)]
NOTES = [*LEAD, *CHORDS, *BASS]
TONES = np.zeros((len(NOTES), TONE_COUNT))
SURE = np.ones(len(NOTES))
NO_SOFT = SoftNotes([], np.zeros(0), np.zeros((0, TONE_COUNT)))


def chances_of(candidates: range) -> np.ndarray:
    return tune_chances_again(NOTES, candidates, {}, TONES, 43, SURE, len(NOTES), [])


def test_the_model_matches_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    chances = chances_of(range(120))
    assert chances.shape == (120,) and np.all((chances > 0) & (chances < 1))
    assert chances[:40].mean() > chances[40:].mean()
    tune_again._model.cache_clear()
    monkeypatch.setattr(tune_again, "TUNE_AGAIN_VERSION", "another")
    with pytest.raises(RuntimeError, match="does not match"):
        tune_again._model()
    tune_again._model.cache_clear()


def test_both_opinions_count(monkeypatch: pytest.MonkeyPatch) -> None:
    alone = np.zeros((2, 3))
    monkeypatch.setattr(tune_again, "signs_alone", lambda *_given: (alone, np.array([0.9, 0.1])))
    monkeypatch.setattr(tune_again, "signs_together", lambda *_given: alone)
    monkeypatch.setattr(tune_again, "probabilities", lambda *_given: np.array([0.5, 0.5]))
    both = tune_chances_again([], [0, 1], {}, TONES, 43, SURE, 2, [])
    assert 0.5 < both[0] < 0.9 and 0.1 < both[1] < 0.5


def test_it_is_told_what_the_bass_has() -> None:
    signs, _before = signs_alone(NOTES, range(100, 160), {}, TONES, 43, SURE, len(NOTES), {120, 121})
    assert signs[:, -1].tolist() == [0.0] * 20 + [1.0, 1.0] + [0.0] * 38


@pytest.mark.parametrize(("walking", "lenience"), [(False, tune_again.LENIENCE), (True, tune_again.SWING_LENIENCE)])
def test_it_is_asked_only_where_it_is_known_what_is_played(
    monkeypatch: pytest.MonkeyPatch, walking: bool, lenience: float
) -> None:
    asked, given = [], []
    line = note_model.full_enough_line
    monkeypatch.setattr(note_model, "likeliest_bass", lambda notes, *_known: [i for i, note in enumerate(notes) if note[2] < 40])
    monkeypatch.setattr(note_model, "is_walking", lambda _bass: walking)
    monkeypatch.setattr(note_model, "tune_chances_again", lambda _n, candidates, *known: asked.append(known) or np.full(len(candidates), 0.6))
    monkeypatch.setattr(note_model, "full_enough_line", lambda *known, **how: given.append(how["lenience"]) or line(*known, **how))
    played = {(note[0], note[2]): 0.9 for note in NOTES}
    lines = note_model.split_mix_lines(NOTES, struck={}, tones=TONES, played=played, soft=NO_SOFT)
    assert len(asked) == 1 and given == [lenience] and lines["mix_melody"]
    note_model.split_mix_lines(NOTES, struck={}, tones=TONES)
    assert len(asked) == 1 and given[1] == (tune_repeats.SWING_LENIENCE if walking else tune_repeats.LENIENCE)
