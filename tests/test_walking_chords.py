"""A walking bass gives the roots that a jazz pianist leaves out."""

from __future__ import annotations

import numpy as np
import pytest

from app.audio_chords import _SYMBOL_RE, ANALYSIS_SAMPLE_RATE, recognize_chords
from app.chord_sevenths import HeardNote
from app.walking_chords import KINDS, STATES, walking_chords

BEATS, STEP = 64, 0.4
EDGES = [(beat * STEP, (beat + 1) * STEP) for beat in range(BEATS)]
POSITION = [beat % 4 for beat in range(BEATS)]
#: Root, kind, and what the pianist plays: thirds and sevenths with a ninth or a fifth, and no root.
TURNS = ((2, "m7", (65, 69, 72, 76)), (7, "7", (65, 69, 71, 76)), (0, "maj7", (64, 67, 71, 74)), (9, "7", (61, 64, 67, 71)))


def band(walk: bool = True) -> list[HeardNote]:
    notes = []
    for bar in range(BEATS // 4):
        root, kind, chord = TURNS[bar % 4]
        for place, length in ((0, 1.4), (1.5, 2)):
            notes += [HeardNote((4 * bar + place) * STEP, (4 * bar + place + length) * STEP, midi, 0.8, "mix_chords", False, False) for midi in chord]
        for beat in range(4):
            tone = KINDS[kind][(0, 2, 3, 1)[beat]] if walk else 0
            notes.append(HeardNote((4 * bar + beat) * STEP + 0.01, (4 * bar + beat + 0.9) * STEP, 36 + root + tone, 0.9, "mix_bass", False, False))
    return notes


def test_the_root_comes_from_the_bass() -> None:
    path, chances = walking_chords(band(), EDGES, POSITION, 4)
    assert [STATES[state] for state in path] == [TURNS[beat // 4 % 4][:2] for beat in range(BEATS)]
    assert chances.shape == (BEATS, len(STATES)) and chances.sum(axis=1) == pytest.approx(1)
    assert np.mean([chances[beat, state] for beat, state in enumerate(path)]) > 0.75


def test_only_a_walking_bass_is_read_so() -> None:
    assert walking_chords(band(walk=False), EDGES, POSITION, 4) is None  # the same note again and again
    assert walking_chords([note for note in band() if note.source != "mix_bass"], EDGES, POSITION, 4) is None
    assert walking_chords(band(), EDGES[:20], POSITION[:20], 4) is None  # too short to tell
    between = [note._replace(start=note.start + STEP / 2, end=note.end + STEP / 2) for note in band() if note.source == "mix_bass"]
    assert walking_chords(band() + between, EDGES, POSITION, 4) is None  # a busy line of eighths


def test_the_listener_writes_them() -> None:
    times = [beat * STEP for beat in range(BEATS + 1)]
    clock = np.arange(int(times[-1] * ANALYSIS_SAMPLE_RATE)) / ANALYSIS_SAMPLE_RATE
    sound = np.zeros_like(clock)
    for note in band():
        sounding = (clock >= note.start) & (clock < note.end)
        sound[sounding] += 0.04 * np.sin(2 * np.pi * 440 * 2 ** ((note.midi - 69) / 12) * clock[sounding])
    notes = [(note.start, note.end, note.midi, note.confidence, note.source) for note in band()]
    found = recognize_chords(times, meter=4, mix=sound.astype(np.float32), notes=notes, every_note=band())
    named = [segment for segment in found["segments"] if segment["symbol"]]
    assert [segment["symbol"] for segment in named[:4]] == ["Dm7", "G7", "Cmaj7", "A7"]
    assert all(segment["beats"] == 4 and 0.4 <= segment["confidence"] <= 0.98 and len(segment["others"]) == 3 for segment in named)
    assert all(segment["symbol"] not in {other["symbol"] for other in segment["others"]} for segment in named)


def test_half_diminished_chords_can_be_saved() -> None:
    assert _SYMBOL_RE.fullmatch("F#m7b5") and not _SYMBOL_RE.fullmatch("F#m7b")
