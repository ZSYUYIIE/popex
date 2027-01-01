"""The bass of a full mix is the likeliest line of low notes (Cycle 188)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import bass_line, note_model
from app.bass_line import bass_candidates, likeliest_bass
from app.note_tones import TONE_COUNT

RATE = note_model.SAMPLE_RATE
LINE = (40, 40, 43, 45, 36, 36, 38, 43) * 3


def tone(midi: int, seconds: float, loud: float, fall: float) -> np.ndarray:
    time = np.arange(int(seconds * RATE)) / RATE
    wave = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * k * time) / k**1.3 for k in range(1, 9))
    return (loud * wave * np.minimum(1, time / 0.004) * np.exp(-fall * time)).astype(np.float32)


@pytest.fixture(scope="module")
def heard() -> dict:
    """A bass in half seconds under chords two octaves above it."""
    audio = np.zeros(int(13.5 * RATE), np.float32)
    for beat, midi in enumerate(LINE):
        at = int((0.5 + beat / 2) * RATE)
        for pitch, loud, fall in ((midi, 0.14, 2.0), (midi + 24, 0.05, 3.0), (midi + 31, 0.05, 3.0)):
            sound = tone(pitch, 0.48, loud, fall)
            audio[at : at + len(sound)] += sound
    _activations, notes, struck = note_model.hear_chords(audio)
    return {"notes": notes, "struck": struck, "tones": note_model.note_tones(audio, notes)}


def test_the_bass_is_found(heard: dict) -> None:
    line = [heard["notes"][index] for index in likeliest_bass(heard["notes"], heard["struck"], heard["tones"])]
    played = [(0.5 + beat / 2, midi) for beat, midi in enumerate(LINE)]
    right = [any(abs(note[0] - start) < 0.08 and note[2] == midi for note in line) for start, midi in played]
    assert np.mean(right) > 0.8 and len(line) <= len(played) + 3
    assert all(later[0] - earlier[0] >= 0.06 for earlier, later in zip(line, line[1:]))
    split = note_model.split_mix_lines(heard["notes"], struck=heard["struck"], tones=heard["tones"])
    assert [note[0] for note in split["mix_bass"]] == [note[0] for note in line]
    assert sum(len(part) for part in split.values()) == len(heard["notes"])  # nothing heard is lost


def test_what_is_surely_played_counts(heard: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    notes, count = heard["notes"], len(bass_candidates(heard["notes"]))
    picked = [notes[index] for index in likeliest_bass(notes, heard["struck"], heard["tones"])]
    places = {(note[0], note[2]) for note in notes}
    monkeypatch.setattr(bass_line, "probabilities", lambda _trees, _signs: np.full(count, 0.15))  # unsure of every note
    assert likeliest_bass(notes, heard["struck"], heard["tones"]) == []
    sure = {place: 0.97 if place in {(note[0], note[2]) for note in picked} else 0.02 for place in places}
    line = likeliest_bass(notes, heard["struck"], heard["tones"], sure)
    assert [notes[index] for index in line] == picked


def test_an_echo_is_not_the_bass(heard: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    notes, count = heard["notes"], len(bass_candidates(heard["notes"]))
    monkeypatch.setattr(bass_line, "probabilities", lambda _trees, _signs: np.full(count, 0.6))
    assert likeliest_bass(notes, heard["struck"], heard["tones"])
    echoes = {(note[0], note[2]): 0.01 for note in notes}
    assert likeliest_bass(notes, heard["struck"], heard["tones"], echoes) == []


def test_a_held_bass_is_not_interrupted(monkeypatch: pytest.MonkeyPatch) -> None:
    """The left hand of a piano is surely played too, but the bass holds its note."""
    held = [(2.0 * bar, 2.0 * bar + 1.9, 36 + bar % 3, 0.6) for bar in range(16)]
    hand = [(2.0 * bar + 1.0, 2.0 * bar + 1.4, 48, 0.5) for bar in range(16)]
    notes, nothing = held + hand, np.zeros((32, TONE_COUNT))
    sure = {(note[0], note[2]): 0.99 for note in notes}
    monkeypatch.setattr(bass_line, "probabilities", lambda _trees, _signs: np.repeat([0.95, 0.3], 16))
    assert sorted(likeliest_bass(notes, {}, nothing, sure)) == list(range(16))
    # A bass that is not surely held lets them in.
    monkeypatch.setattr(bass_line, "probabilities", lambda _trees, _signs: np.repeat([0.6, 0.3], 16))
    assert set(likeliest_bass(notes, {}, nothing, sure)) > set(range(16))


def test_which_notes_may_be_the_bass() -> None:
    notes = [(0.0, 1.0, 40, 0.5), (0.0, 1.0, 52, 0.5), (0.0, 1.0, 53, 0.5), (0.0, 0.05, 40, 0.5), (0.0, 0.07, 30, 0.5)]
    assert bass_candidates(notes) == [0, 1, 4]


def test_a_handful_of_notes_keeps_the_lowest() -> None:
    notes = [(beat * 0.5, beat * 0.5 + 0.45, midi, 0.5) for beat in range(4) for midi in (36, 43, 48)]
    nothing = np.zeros((len(notes), TONE_COUNT))
    assert likeliest_bass(notes, {}, nothing) is None
    assert [note[2] for note in note_model.split_mix_lines(notes, struck={}, tones=nothing)["mix_bass"]] == [36] * 4


def test_the_model_matches_the_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = json.loads(bass_line._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == bass_line.BASS_LINE_VERSION and bass_line._MODEL_PATH.stat().st_size < 2_000_000
    other = tmp_path / "old.json"
    other.write_text(json.dumps({**saved, "features": [1, 2]}))
    monkeypatch.setattr(bass_line, "_MODEL_PATH", other)
    bass_line._model.cache_clear()
    with pytest.raises(RuntimeError, match="does not match"):
        bass_line._model()
    bass_line._model.cache_clear()
