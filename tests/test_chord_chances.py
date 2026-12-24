"""Chords from learned chances, also over a bass that is not the root (Cycle 190)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import chord_chances
from app.audio_chords import ANALYSIS_SAMPLE_RATE as RATE, recognize_chords
from app.chord_chances import SIGN_COUNT, SILENCE_COUNT, STATES, beat_signs, chord_log_chances, order_gains, silence_signs

TRIADS = {"": (0, 4, 7), "m": (0, 3, 7)}
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def chord(name: str) -> tuple[int, str, int]:
    """Root, kind and bass of ``Am/G``."""
    upper, _, low = name.partition("/")
    root = upper.rstrip("m")
    return NAMES.index(root), upper[len(root):], NAMES.index(low or root)


def beats_of(name: str, beats: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """What is heard on every beat of one chord, as sound and as notes."""
    root, kind, low = chord(name)
    heard = np.full((beats, 5, 12), 0.05)
    heard[:, 2:] = 0.0
    for step in TRIADS[kind]:
        heard[:, 0, (root + step) % 12] += 0.4
        heard[:, 2, (root + step) % 12] = 0.4
    heard[:, 1, low] += 0.7
    heard[:, 0, low] += 0.2
    heard[:, 4, low] = 0.7
    return heard, np.full(beats, 0.1)


def likeliest(name: str) -> tuple[int, int]:
    state = int(chord_log_chances(*beats_of(name))[1].argmax())
    return state // 3, state % 3


@pytest.mark.parametrize("name", ["C", "Am", "F#", "D#m", "C/E", "G/B", "Am/G", "Dm/F"])
def test_a_clear_chord_is_named_by_its_root(name: str) -> None:
    root, kind, _low = chord(name)
    assert likeliest(name) == (root, 1 if kind == "m" else 0)


def test_no_key_is_preferred() -> None:
    chances = [chord_log_chances(*beats_of(name))[1] for name in ("C", "F#")]
    assert np.allclose(np.roll(chances[0][:STATES], 6 * 3), chances[1][:STATES]) and chances[0][STATES] == pytest.approx(chances[1][STATES])


def test_chances_are_chances_and_silence_is_no_crash() -> None:
    heard, loudness = beats_of("C")
    for witnesses, level in ((heard, loudness), (np.zeros((3, 5, 12)), np.zeros(3))):
        chances = chord_log_chances(witnesses, level)
        assert chances.shape == (len(witnesses), STATES + 1) and np.allclose(np.exp(chances).sum(axis=1), 1)
    assert beat_signs(heard).shape == (4, 12, SIGN_COUNT) and silence_signs(heard, loudness).shape == (4, SILENCE_COUNT)


def test_the_usual_order_of_chords_counts() -> None:
    gains = order_gains()
    c, f, f_sharp = 0, 5 * 3, 6 * 3
    assert gains[c, f] > 0 > gains[c, f_sharp] and gains[c, c] == 0
    assert gains[c, f] == gains[7 * 3, c]  # G to C is the same step as C to F
    assert not gains[STATES].any() and not gains[:, STATES].any()


def played(names: list[str], *, seconds: float = 0.5) -> tuple[np.ndarray, list, list[float]]:
    """Sound, notes and beats of a song with one chord on every four beats."""
    notes = []
    for bar, name in enumerate(names):
        root, kind, low = chord(name)
        for beat in range(4):
            at = (4 * bar + beat) * seconds
            notes += [(at, at + seconds, 60 + (root + step) % 12, 0.6, "mix_chords") for step in TRIADS[kind]]
            notes.append((at, at + seconds, 36 + low, 0.7, "mix_bass"))
    audio = np.zeros(int((4 * len(names) + 1) * seconds * RATE), np.float32)
    for start, end, midi, strength, kind in notes:
        time = np.arange(int((end - start) * RATE)) / RATE
        wave = sum(np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * k * time) / k**2 for k in range(1, 6))
        first = int(start * RATE)
        audio[first : first + len(wave)] += (0.05 * wave * np.exp(-2 * time)).astype(np.float32)
    return audio, notes, [beat * seconds for beat in range(4 * len(names) + 1)]


def test_a_song_with_a_moving_bass_keeps_its_chords() -> None:
    names = ["C", "G/B", "Am", "C/G", "F", "C/E", "Dm", "G"] * 2
    audio, notes, beats = played(names)
    result = recognize_chords(beats, meter=4, mix=audio, notes=notes)
    per_beat = [segment["symbol"] for segment in result["segments"] for _beat in range(segment["beats"])]
    right = [
        found is not None and found.replace("7", "").replace("maj", "") == name.partition("/")[0]
        for found, name in zip(per_beat, [name for name in names for _beat in range(4)])
    ]
    assert np.mean(right) > 0.9
    assert all(segment["confidence"] is None or 0.4 <= segment["confidence"] <= 0.98 for segment in result["segments"])


def test_the_model_matches_the_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = json.loads(chord_chances._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == chord_chances.CHORD_CHANCES_VERSION and chord_chances._MODEL_PATH.stat().st_size < 1_000_000
    other = tmp_path / "old.json"
    other.write_text(json.dumps({**saved, "signs": [1, 2]}))
    monkeypatch.setattr(chord_chances, "_MODEL_PATH", other)
    chord_chances._model.cache_clear()
    with pytest.raises(RuntimeError, match="does not match"):
        chord_chances._model()
    chord_chances._model.cache_clear()
