"""What the tune was in one verse helps to find it in the next (Cycle 313)."""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app import note_model, tune_repeats
from app.tune_repeats import MOST_REPEATS, SIGN_COUNT, chances_with_repeats, find_places, repeat_signs

TUNE = (67, 69, 72, 71, 74, 72, 69, 67, 64, 65, 69, 67, 72, 76, 74, 71)
CHORDS = ((60, 64), (57, 60), (65, 69), (67, 71), (62, 65), (64, 67), (60, 65), (59, 62))
BEAT = 0.5


def verses(count: int = 3, seed: int = 0, loose: float = 0.0, between: float = 4.0):
    """``count`` times the same 8 seconds of tune and chords, other music between them, and how sure each note seems."""
    pick, notes, chances, tune = random.Random(seed), [], [], []

    def add(start: float, length: float, midi: int, chance: float, of_tune: bool) -> None:
        notes.append((max(0.0, start + pick.gauss(0, loose)), start + length, midi, 0.5))
        chances.append(chance)
        tune.append(of_tune)

    at = 0.0
    for _verse in range(count):
        for beat, midi in enumerate(TUNE):
            add(at + beat * BEAT, 0.45, midi, 0.9, True)
            add(at + beat * BEAT, 0.45, CHORDS[beat // 2][beat % 2], 0.1, False)
        at += len(TUNE) * BEAT
        for beat in range(round(between / BEAT)):
            add(at + beat * BEAT, 0.45, pick.randrange(55, 80), 0.3, False)
        at += between
    return notes, list(range(len(notes))), np.array(chances), np.array(tune)


def tune_notes(notes, tune, verse: int, between: float = 4.0) -> list[int]:
    length = len(TUNE) * BEAT + between
    return [index for index, note in enumerate(notes) if tune[index] and verse * length - 0.2 <= note[0] < (verse + 1) * length - 0.2]


def test_the_places_of_the_same_music_are_found() -> None:
    notes, _all, chances, _tune = verses()
    starts, ends, pitches, _strength = np.array(notes).T
    lags, likeness = find_places(starts, ends, pitches, chances)
    # From the middle of the second verse one lies 12 seconds before and one 12 seconds after.
    assert sorted(lags[160, :2]) == [-120, 120] and (likeness[160, :2] > 0.95).all() and (likeness[160, 2:] < 0.8).all()
    assert lags.shape == likeness.shape == (len(lags), MOST_REPEATS)


def test_music_that_never_comes_again_has_no_places() -> None:
    pick = random.Random(1)
    notes = [(index * 0.25, index * 0.25 + 0.2, 48 + index // 4 + pick.randrange(0, 2), 0.5) for index in range(120)]
    starts, ends, pitches, _strength = np.array(notes).T
    assert (find_places(starts, ends, pitches, np.full(len(notes), 0.5))[1] == 0).mean() > 0.9


def test_a_note_covered_in_one_verse_is_known_from_the_others() -> None:
    notes, every, chances, tune = verses(loose=0.02)
    covered = tune_notes(notes, tune, 1)[5]
    chances[covered] = 0.2
    signs = repeat_signs(notes, every, chances)
    assert signs.shape == (len(notes), SIGN_COUNT) and np.isfinite(signs).all()
    assert signs[covered, 6] > 0.85  # the same pitch at the same place there
    after = chances_with_repeats(notes, every, chances)
    assert after[covered] > 0.5 and after[covered] > 2 * chances[covered]


def test_a_note_that_is_accompaniment_elsewhere_is_not_the_tune_here() -> None:
    notes, every, chances, tune = verses(loose=0.02)
    chord = next(index for index, note in enumerate(notes) if not tune[index] and 14 < note[0] < 16)
    chances[chord] = 0.55
    assert chances_with_repeats(notes, every, chances)[chord] < 0.4


def test_a_song_without_repeats_keeps_what_is_sure() -> None:
    notes, every, chances, tune = verses(count=1, between=0.0)
    after = chances_with_repeats(notes, every, chances)
    assert (repeat_signs(notes, every, chances)[:, 14] == 0).all()
    assert (after[tune] > 0.7).all() and (after[~tune] < 0.45).all()


def test_the_order_of_the_notes_makes_no_difference() -> None:
    notes, every, chances, _tune = verses(loose=0.01)
    order = random.Random(2).sample(every, len(every))
    mixed = repeat_signs([notes[index] for index in order], every, chances[order])
    assert np.allclose(mixed, repeat_signs(notes, every, chances)[order])


def test_a_full_mix_asks_the_repeats(monkeypatch: pytest.MonkeyPatch) -> None:
    from test_melody_line import played, song

    notes, struck, _tune = song()
    asked = []
    monkeypatch.setattr(tune_repeats, "chances_with_repeats", lambda *given: asked.append(given) or given[2])
    note_model.split_mix_lines(notes, struck=struck, tones=note_model.note_tones(played(notes, struck), notes))
    (everything, candidates, chances), = asked
    assert len(candidates) == len(chances) and everything[candidates[0]][2] >= note_model.MIX_MELODY_MIN_MIDI


def test_the_model_belongs_to_this_version() -> None:
    saved = json.loads(tune_repeats._MODEL_PATH.read_text(encoding="utf-8"))
    assert (saved["version"], saved["features"]) == (tune_repeats.TUNE_REPEATS_VERSION, SIGN_COUNT)
    assert tune_repeats._MODEL_PATH.stat().st_size < 1_000_000


def test_a_loosened_song_is_the_same_song_played_by_people() -> None:
    from train_tune_repeats import loosened

    line = [(index * 0.5, index * 0.5 + 0.4, 60 + index % 12, 90) for index in range(400)]
    song = {"melody": line, "accompaniment": line, "bass": line[:20], "drums": [(note[0], 38, 90) for note in line], "end": 200.0}
    other = loosened(song, random.Random(4))
    assert len(line) * 0.9 <= len(other["melody"]) <= len(line) and len(other["accompaniment"]) == len(line)
    aside = np.array([a[0] - b[0] for a, b in zip(other["accompaniment"], line)])
    assert 0.001 < np.abs(np.diff(aside)).mean() < 0.05 and np.abs(aside).max() < 0.5  # it drifts and does not jump
    assert [note[2] for note in other["accompaniment"]] == [note[2] for note in line]
    assert all(end > start >= 0 and 25 <= velocity <= 124 for start, end, _pitch, velocity in other["melody"])
    assert loosened(song, random.Random(4)) == other
