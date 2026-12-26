"""A repeated note of a full mix's tune is written as often as it is sung or played (Cycle 255)."""

from __future__ import annotations

import json
import re

import numpy as np
import pytest
import soundfile as sf

from app import note_model, tune_strikes
from app.bass_strikes import FIRST_COUNT, SECOND_COUNT
from app.tune_strikes import first_signs, struck_tune
from test_bass_strikes import RATE, kick, string

BARS = 8


def flute(midi: int, length: float) -> np.ndarray:
    """A blown note that begins in 30 ms, wavers a little and stops in 30 ms."""
    time = np.arange(int(length * RATE)) / RATE
    phase = 2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * (time + 0.0006 * np.sin(2 * np.pi * 5.5 * time) / 5.5)
    wave = np.sin(phase) + 0.45 * np.sin(2 * phase) + 0.25 * np.sin(3 * phase) + 0.12 * np.sin(4 * phase)
    return wave * (1 + 0.1 * np.sin(2 * np.pi * 5.5 * time)) * np.minimum(1, time / 0.03) * np.minimum(1, (time[-1] - time) / 0.03)


def song(step: float) -> tuple[np.ndarray, list[tuple[float, int]]]:
    """Two-second bars: a flute that plays one pitch a bar every ``step`` seconds, over a bass, chords and drums."""
    audio, tune = np.zeros(int((2 * BARS + 1) * RATE)), []

    def add(sound: np.ndarray, at: float, level: float) -> None:
        first = int(at * RATE)
        audio[first : first + len(sound)] += level * sound

    for bar in range(BARS):
        root, pitch = (40, 36, 43, 38)[bar % 4], (76, 79, 74, 77)[bar % 4]
        for index in range(int(round(2 / step))):
            add(flute(pitch, step * 0.98), bar * 2 + index * step, 0.16)
            tune.append((bar * 2 + index * step, pitch))
        for beat in range(4):
            add(kick(), bar * 2 + beat / 2, 0.3)
            for tone in (root + 16, root + 19, root + 24):
                add(string(tone, 0.45, 2.0), bar * 2 + beat / 2, 0.04)
        add(string(root, 1.9, 0.3), bar * 2, 0.15)
    return (audio / np.abs(audio).max() * 0.7).astype(np.float32), tune


def heard(step: float):
    """The flute's line as one long note for every bar, however the note model reported it, and what it plays."""
    audio, tune = song(step)
    activations, notes, struck = note_model.hear_chords(audio)
    line = [note for note in notes if 74 <= note[2] <= 79]
    times = note_model._frame_times(len(activations["onset"]))
    return struck_tune(line, notes, activations, times, audio), tune, line, struck


def test_a_repeated_note_of_the_tune_is_written_again() -> None:
    struck, tune, line, surely = heard(0.5)
    assert [note[2] for note in struck] == [pitch for _start, pitch in tune]
    assert all(abs(note[0] - start) < 0.05 for note, (start, _pitch) in zip(struck, tune))
    # The fixed limit from before joined some of them.
    assert len(note_model.join_held_notes(line, surely, note_model.MIX_STRUCK_AGAIN["mix_melody"])) < len(tune)


def test_drums_do_not_break_a_held_note_of_the_tune() -> None:
    struck, tune, _line, _surely = heard(2.0)
    assert [note[2] for note in struck] == [pitch for _start, pitch in tune]


def test_the_melody_of_a_full_mix_has_the_repeats(tmp_path) -> None:
    audio, tune = song(0.5)
    path = tmp_path / "mix.wav"
    sf.write(path, audio, RATE, subtype="PCM_16")
    events = next(item for item in note_model.transcribe_mix_lines(path) if item["sourceKind"] == "mix_melody")["events"]
    # Of the notes that are taken for the tune none is longer than what is played.
    assert len(events) >= 8 and all(event["endSeconds"] - event["startSeconds"] < 0.6 for event in events)


def test_a_rest_before_a_repeated_note_stays(monkeypatch: pytest.MonkeyPatch) -> None:
    line = [(0.0, 0.5, 70, 0.7), (0.6, 1.0, 70, 0.6), (1.0, 2.0, 70, 0.7), (2.0, 3.0, 72, 0.7)]
    monkeypatch.setattr(tune_strikes, "first_signs", lambda *_heard: ([(0, 0.61), (0, 1.0), (0, 1.5)], np.zeros((3, 1))))
    monkeypatch.setattr(tune_strikes, "second_signs", lambda *_heard: np.zeros((3, 1)))
    expected = {
        (0.9, 0.1, 0.1): [(0.0, 0.5), (0.61, 2.0)],
        (0.1, 0.9, 0.1): [(0.0, 1.0), (1.0, 2.0)],
        (0.1, 0.1, 0.9): [(0.0, 1.5), (1.5, 2.0)],
        (0.1, 0.1, 0.1): [(0.0, 2.0)],
    }
    for chances, notes in expected.items():
        monkeypatch.setattr(tune_strikes, "probabilities", lambda _trees, _rows, chances=chances: np.array(chances))
        assert [note[:2] for note in struck_tune(line, line, {}, np.zeros(1), np.zeros(1))] == [*notes, (2.0, 3.0)]


def test_the_signs_have_the_shape_the_model_expects() -> None:
    audio, _tune = song(0.5)
    activations, notes, _struck = note_model.hear_chords(audio)
    held = tune_strikes.held_notes(note_model.split_mix_lines(notes)["mix_melody"])
    moments, signs = first_signs(held, notes, activations, note_model._frame_times(len(activations["onset"])), audio)
    assert moments and signs.shape == (len(moments), FIRST_COUNT) and np.isfinite(signs).all()
    assert all(held[number][0] < time < held[number][1] for number, time in moments)


def test_nothing_to_weigh_changes_nothing() -> None:
    frames = {"onset": np.zeros((90, 88), np.float32), "note": np.zeros((90, 88), np.float32)}
    times, audio = note_model._frame_times(90), np.zeros(RATE, np.float32)
    assert struck_tune([], [], frames, times, audio) == []
    assert struck_tune([(0.1, 0.8, 70, 0.5)], [(0.1, 0.8, 70, 0.5)], frames, times, audio) == [(0.1, 0.8, 70, 0.5)]


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    raw = tune_strikes._MODEL_PATH.read_text(encoding="utf-8")
    saved = json.loads(raw)
    assert saved["version"] == tune_strikes.TUNE_STRIKES_VERSION and saved["features"] == [FIRST_COUNT, SECOND_COUNT]
    assert len(raw) < 1_000_000 and not re.search(r"NaN|Infinity", raw)
