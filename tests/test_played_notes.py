"""Which notes heard in a full mix are played, and which are overtones of others (Cycle 192)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import note_model, played_notes
from app.faint_notes import FAINT_SETTINGS, not_heard_before
from app.played_notes import (
    FIRST_COUNT, LOOKS, PLAYED_NOTES_VERSION, SECOND_COUNT, SOUNDS, first_signs, overtone_signs, partial_levels, played_chances, second_signs, signs_around,
)
from app.small_trees import load_trees
from app.struck_notes import MIN_NOTES

RATE = 22_050


def tone(midi: float, seconds: float, loud: float = 0.1, partials: tuple[float, ...] = (1.0, 0.35, 0.25, 0.12, 0.1, 0.05)) -> np.ndarray:
    time = np.arange(int(seconds * RATE)) / RATE
    wave = sum(level * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * (k + 1) * time) for k, level in enumerate(partials))
    return (loud * wave * np.minimum(1, time / 0.004) * np.exp(-1.5 * time)).astype(np.float32)


def played(*notes: tuple[float, int, float], seconds: float = 9.0) -> np.ndarray:
    audio = np.zeros(int(seconds * RATE), np.float32)
    for start, midi, loud in notes:
        sound = tone(midi, 0.9, loud)
        audio[int(start * RATE) : int(start * RATE) + len(sound)] += sound
    return audio


def test_a_played_octave_stands_out_from_the_usual_tone() -> None:
    starts = [0.5 + beat for beat in range(8)]
    # C3 eight times; on the last two a C4 is played with it. The overtone at C4 is heard every time.
    audio = played(*[(start, 48, 0.1) for start in starts], *[(start, 60, 0.08) for start in starts[6:]])
    notes = [(start, start + 0.9, midi, 0.6) for midi in (48, 60) for start in starts]
    signs = overtone_signs(partial_levels(audio, notes), notes, len(notes))
    above_usual = signs[8:, 1]
    assert min(above_usual[6:]) > max(above_usual[:6]) + 0.5


def test_partials_are_found_before_and_after_the_start() -> None:
    levels = partial_levels(played((2.0, 57, 0.1)), [(2.0, 2.9, 57, 0.6)])[0]
    at = {round(float(place), 2): column for column, place in enumerate(played_notes._PLACES)}
    before, after, held = levels
    assert after[at[1.0]] > before[at[1.0]] + 3 and held[at[1.0]] > held[at[1.5]] + 3 and held[at[2.0]] > held[at[2.5]] + 2


def test_a_long_recording_is_measured_in_pieces() -> None:
    audio = np.zeros(int(90 * RATE), np.float32)
    notes = []
    for start in (1.0, 39.9, 40.1, 85.0):
        sound = tone(60, 0.9)
        audio[int(start * RATE) : int(start * RATE) + len(sound)] += sound
        notes.append((start, start + 0.9, 60, 0.6))
    levels = partial_levels(audio, notes)
    assert np.ptp(levels[:, 2, 3]) < 0.3


def test_the_second_look_knows_the_other_notes() -> None:
    notes = [(1.0, 2.0, 48, 0.6), (1.0, 2.0, 60, 0.6), (1.02, 2.0, 61, 0.3), (5.0, 6.0, 60, 0.6)]
    around = signs_around(notes, np.array([0.9, 0.3, 0.2, 0.8]))
    assert around.shape == (4, played_notes.AROUND_COUNT)
    octave_up = around[1]
    assert octave_up[0] == 1 and octave_up[1] == pytest.approx(0.8)  # the same pitch elsewhere
    assert octave_up[6] == pytest.approx(0.9)  # what it could be an overtone of
    assert octave_up[-3] == pytest.approx(0.2)  # a semitone beside it
    assert list(around[2][:4]) == [0, -1, -1, -1]


def test_signs_of_a_real_sound_are_complete_and_judged() -> None:
    chords = [(48, 60, 64, 67), (53, 60, 65, 69), (55, 59, 62, 67), (45, 57, 60, 64)]
    audio = played(*[(0.5 + beat, midi, 0.06) for beat in range(16) for midi in chords[beat % 4]], seconds=18)
    activations, notes, struck = note_model.hear_chords(audio)
    soft = not_heard_before(note_model._decoded(activations, FAINT_SETTINGS, audio), notes)
    struck = {**struck, **note_model.struck_strengths(soft, activations)}
    times = note_model._frame_times(len(activations["onset"]))
    signs = first_signs(notes, soft, struck, activations, times, audio)
    assert [part.shape for part in signs] == [(len(notes), FIRST_COUNT), (len(soft), FIRST_COUNT)]
    again = second_signs(notes, soft, signs, (np.full(len(notes), 0.8), np.full(len(soft), 0.1)))
    assert [part.shape for part in again] == [(len(notes), SECOND_COUNT), (len(soft), SECOND_COUNT)]
    assert all(np.isfinite(part).all() for part in again)
    for sound in ("mix", "stem"):
        sure, likely = played_chances(notes, soft, struck, activations, times, audio, sound=sound)
        assert set(sure) == {(note[0], note[2]) for note in notes} and len(likely) == len(soft)
        real = [any(abs(start - 0.5 - beat) < 0.08 and midi in chords[beat % 4] for beat in range(16)) for start, midi in sure]
        chances = np.array(list(sure.values()))
        assert np.mean((chances >= played_notes.LEAST_CHANCE) == np.array(real)) > 0.8
    # The same without any soft note.
    alone, none = played_chances(notes, [], struck, activations, times, audio)
    assert len(alone) == len(notes) and len(none) == 0


def test_too_few_notes_are_not_judged() -> None:
    notes = [(0.1 * index, 0.1 * index + 0.1, 60, 0.5) for index in range(MIN_NOTES - 1)]
    sure, likely = played_chances(notes, [(1.0, 1.2, 64, 0.3)], {}, {}, np.zeros(0), np.zeros(0))
    assert sure == {} and list(likely) == [0.0]


def test_the_model_matches_the_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = json.loads(played_notes._MODEL_PATH.read_text())
    assert saved["version"] == PLAYED_NOTES_VERSION and saved["signs"] == [FIRST_COUNT, SECOND_COUNT]
    for sound in SOUNDS:
        for look, count in zip(LOOKS, (FIRST_COUNT, FIRST_COUNT, SECOND_COUNT, SECOND_COUNT)):
            assert max(int(tree[0].max()) for tree in load_trees(saved[sound][look])[1]) < count
    other = tmp_path / "old.json"
    other.write_text(json.dumps({**saved, "signs": [3, 4]}))
    monkeypatch.setattr(played_notes, "_MODEL_PATH", other)
    played_notes._model.cache_clear()
    with pytest.raises(RuntimeError, match="does not match"):
        played_notes._model()
    played_notes._model.cache_clear()
