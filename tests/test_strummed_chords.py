"""Chords struck again and again are played, not echoes of the last strike (Cycle 198)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app.note_model import ECHO_WARNING, transcribe_mix_lines, transcribe_notes

RATE, BEAT, BARS = 22_050, 0.5, 10
CHORDS = ((55, 59, 62, 67), (52, 55, 59, 64), (48, 55, 60, 64), (50, 57, 62, 66))


def strummed_song(others: float, strikes: int = 8) -> tuple[np.ndarray, list[tuple[float, int]]]:
    """A guitar that strums ``strikes`` times a bar and lets it ring, with bass and drums; the sound and its notes."""
    pick = np.random.default_rng(198)
    sound, played = np.zeros(int((BARS * 4 * BEAT + 3) * RATE)), []

    def add(start: float, piece: np.ndarray) -> None:
        at = int(start * RATE)
        sound[at : at + len(piece)] += piece[: len(sound) - at]

    def string(midi: int, seconds: float, loud: float) -> np.ndarray:
        time = np.arange(int(seconds * RATE)) / RATE
        frequency = 440 * 2 ** ((midi - 69) / 12)
        wave = sum(np.sin(2 * np.pi * frequency * k * time) * np.exp(-(1.5 + k) * time) / k**1.2 for k in range(1, 9) if frequency * k < 9_000)
        return loud * wave * np.minimum(1, time / 0.003) * np.minimum(1, (seconds - time) / 0.03)

    beat = strikes // 4
    for strike in range(BARS * strikes):
        start, chord = 0.5 + strike * BEAT / beat, CHORDS[strike // strikes % 4]
        for order, midi in enumerate(chord if strike % 2 == 0 else chord[::-1]):
            add(start + 0.008 * order, string(midi, 0.9, 0.1 if strike % 2 == 0 else 0.08))
            played.append((start + 0.008 * order, midi))
        if strike % (2 * beat) == 0:
            add(start, others * string(chord[0] - 12 if chord[0] > 50 else chord[0], 0.95, 0.25))
        noise = pick.standard_normal(int(0.06 * RATE)) * np.exp(-np.linspace(0, 7, int(0.06 * RATE)))
        add(start, others * (0.2 if strike % (2 * beat) == beat else 0.05) * noise)
    return (0.8 * sound / np.abs(sound).max()).astype("float32"), played


# The judge that had learned from broken and changing chords alone kept 66% of the strummed sixteenths of a stem.
@pytest.mark.parametrize(("source", "others", "strikes", "least"), [("mix", 1.0, 8, 0.85), ("other", 0.08, 8, 0.95), ("other", 0.08, 16, 0.71)])
def test_a_strummed_chord_is_written_at_every_strike(tmp_path: Path, source: str, others: float, strikes: int, least: float) -> None:
    pytest.importorskip("onnxruntime")
    sound, played = strummed_song(others, strikes)
    path = tmp_path / f"{source}.wav"
    sf.write(path, sound, RATE)
    lines = transcribe_mix_lines(path) if source == "mix" else [transcribe_notes(path, source_kind=source)]
    written = [(event["startSeconds"], event["midiNote"]) for line in lines for event in line["events"] if ECHO_WARNING not in event["warnings"]]

    def share(notes: list[tuple[float, int]], among: list[tuple[float, int]]) -> float:
        return float(np.mean([any(abs(start - other) < 0.08 and midi == same for other, same in among) for start, midi in notes]))

    assert share(played, written) > least  # what is played is written
    assert share(written, played) > 0.9  # and little else is
