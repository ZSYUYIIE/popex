"""The notes beside the tune and the bass are judged once more when these are known (Cycle 462)."""

from __future__ import annotations

import numpy as np
import pytest

from app import note_model, played_again
from app.faint_notes import SoftNotes
from app.note_tones import TONE_COUNT
from app.played_again import signs_beside_the_lines

BEATS = range(40)
TUNE = [(beat * 0.5, beat * 0.5 + 0.45, 72 + beat * 5 % 7, 0.7) for beat in BEATS]
CHORD = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.5) for beat in BEATS for midi in (55, 59)]
BASS = [(beat * 0.5, beat * 0.5 + 0.45, 40, 0.8) for beat in BEATS]
NOTES = [*TUNE, *CHORD, *BASS]
TONES = np.zeros((len(NOTES), TONE_COUNT))
OF_TUNE, OF_BASS = list(range(40)), list(range(120, 160))


def test_a_note_is_seen_beside_the_lines() -> None:
    octave = (5.0, 5.3, 52, 0.2)  # an octave above the bass note struck with it
    later = (5.2, 5.4, 76, 0.2)  # while the tune and the bass hold theirs
    notes = [*NOTES, octave, later]
    signs = signs_beside_the_lines(notes, len(NOTES), np.full(len(notes), 0.5), OF_TUNE, OF_BASS)
    assert signs.shape == (len(notes), played_again.OWN_COUNT) and np.isfinite(signs).all()
    assert signs[0, 0] == 1 and signs[40, 0] == 0 and signs[120, 0] == 2
    assert signs[-2, 2] == signs[-1, 2] == 1 and not signs[:-2, 2].any()
    assert signs[-2, 9:11].tolist() == [0.0, 12.0] and signs[-2, 16] == pytest.approx(0.9)
    assert signs[-1, 8] == 76 - TUNE[10][2] and signs[-1, 11] == 36
    assert signs[-1, 7] == signs[-1, 10] == 99


def test_without_lines_there_is_nothing_beside() -> None:
    signs = signs_beside_the_lines(CHORD, len(CHORD), np.ones(len(CHORD)), [], [])
    assert (signs[:, [7, 8, 10, 11]] == 99).all()


def _judged(monkeypatch: pytest.MonkeyPatch, chance: float, soft: SoftNotes | None = None) -> tuple[dict, SoftNotes]:
    monkeypatch.setattr(played_again, "probabilities", lambda _model, signs: np.full(len(signs), chance))
    monkeypatch.setattr(played_again, "_model", lambda: None)
    soft = soft or SoftNotes([], np.zeros(0), np.zeros((0, TONE_COUNT)))
    chances = {(note[0], note[2]): 0.6 for note in NOTES}
    return note_model._judged_beside({"mix_melody": TUNE, "mix_bass": BASS}, NOTES, {}, TONES, chances, soft)


def test_only_the_notes_beside_the_lines_change(monkeypatch: pytest.MonkeyPatch) -> None:
    soft = SoftNotes([(1.0, 1.2, 64, 0.1)], np.array([0.3]), np.zeros((1, TONE_COUNT)))
    chances, soft = _judged(monkeypatch, 0.9, soft)
    assert {chances[note[0], note[2]] for note in (*TUNE, *BASS)} == {0.6}
    assert all(0.6 < chances[note[0], note[2]] < 0.9 for note in CHORD) and 0.3 < soft.chances[0] < 0.9


def test_an_accompaniment_does_not_vanish_altogether(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(note_model, "is_single_line", lambda _notes, chances: min(chances.values()) < 0.1)
    chances, _soft = _judged(monkeypatch, 0.001)
    assert set(chances.values()) == {0.6}


def test_the_model_matches_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    after = played_again.played_again(NOTES, len(NOTES), np.full(len(NOTES), 0.6), OF_TUNE, OF_BASS, range(120), {}, TONES, 43)
    assert np.all((after > 0) & (after < 1)) and (after[OF_TUNE] == 0.6).all()
    played_again._model.cache_clear()
    monkeypatch.setattr(played_again, "PLAYED_AGAIN_VERSION", "another")
    with pytest.raises(RuntimeError, match="does not match"):
        played_again._model()
    played_again._model.cache_clear()
