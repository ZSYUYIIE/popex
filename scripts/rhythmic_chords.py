"""Chords struck in rhythm for the training songs: strummed guitars, hammered pianos, offbeats and stabs.

The accompaniments of POP909 are piano arrangements with every chord broken or doubled in its own way. A strummed
guitar or a hammered piano strikes the same few notes again and again, while the last ones still sound. Contributor
code, used by ``train_played_notes.py``; nothing here is part of the app.
"""

from __future__ import annotations

from pathlib import Path
import random

import numpy as np

import train_melody_line as songs

#: General MIDI programs that strike chords, the common ones more often.
CHORD_SOUNDS = (0, 0, 0, 1, 2, 4, 5, 6, 16, 18, 21, 24, 25, 25, 26, 27, 27, 28, 29, 30, 48, 50, 61, 81, 88)
SHAPES = {"maj": (0, 4, 7), "min": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "sus4": (0, 5, 7), "sus2": (0, 2, 7)}
# Place in a bar of four beats and length in beats, with how often a song uses the pattern.
PATTERNS: tuple[tuple[float, tuple[tuple[float, float], ...]], ...] = (
    (1, ((0, 4),)),
    (2, ((0, 2), (2, 2))),
    (4, tuple((beat, 1) for beat in range(4))),
    (4, tuple((step / 2, 0.5) for step in range(8))),
    (2, tuple((beat + 0.5, 0.5) for beat in range(4))),
    (2, ((1, 1), (3, 1))),
    (2, ((0, 1.5), (1.5, 1.5), (3, 1))),
    (2, ((0, 1), (1, 0.5), (1.5, 1), (2.5, 0.5), (3, 0.5), (3.5, 0.5))),
    (2, ((0, 0.75), (0.75, 0.75), (1.5, 0.5), (2, 0.75), (2.75, 0.75), (3.5, 0.5))),
    (1, tuple((step / 4, 0.25) for step in range(16))),
    (1, ((0, 0.5), (0.75, 0.25), (1.5, 0.5), (2.5, 0.5), (3, 1))),
    (1, ((0, 1), (2.5, 0.5), (3, 1))),
)


def rhythmic_chords(folder: Path, pick: random.Random) -> songs.Played:
    """The chords of the 42 seconds that :func:`train_melody_line.pop_song` plays, struck in patterns."""
    tune = sorted(songs.read_midi(folder / f"{folder.name}.mid")["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    beats = [time for row in lines("beat_midi.txt") if -4 <= (time := float(row[0]) - origin) < songs.SECONDS + 3]
    named = [(float(row[0]) - origin, float(row[1]) - origin, row[2]) for row in lines("chord_midi.txt")]
    chosen = pick.choices([bars for _often, bars in PATTERNS], weights=[often for often, _bars in PATTERNS], k=pick.choice((1, 2, 2, 3)))
    stay, lowest, voices = pick.choice((4, 8, 8)), pick.randint(47, 60), pick.choice((3, 3, 4, 4, 5))
    ring, strum = pick.choice((1.0, 1.0, 0.95, 0.85, 0.6, 0.35)), pick.choice((0.0, 0.0, 0.004, 0.012, 0.022))
    loud, accent = pick.randint(62, 96), pick.choice((0, 6, 14))
    played = []
    for first in range(0, len(beats) - 4, 4):
        for place, length in chosen[(first // 4 // stay) % len(chosen)]:
            at = lambda beat: float(np.interp(first + beat, range(len(beats)), beats))  # noqa: E731, B023
            start, end = at(place), at(min(place + length, len(beats) - 1 - first))
            name = next((chord for begin, stop, chord in named if begin <= start + 0.05 < stop), "N")
            if name == "N" or not 0.3 <= start <= songs.SECONDS - 1:
                continue
            root, _colon, quality = name.partition(":")
            tone = songs.STEPS[root[0]] + root.count("#") - root[1:].count("b")
            shape = next((steps for key, steps in SHAPES.items() if quality.startswith(key)), SHAPES["maj"])
            if "7" in quality:
                shape = (*shape, 11 if quality.startswith("maj7") else 10)
            classes = {(tone + step) % 12 for step in shape}
            pitches = [pitch for pitch in range(lowest, lowest + 30) if pitch % 12 in classes][:voices]
            late, down = pick.gauss(0, 0.007), place % 1 == 0
            for order, pitch in enumerate(pitches if down else pitches[::-1]):
                begin = max(0.05, start + late + order * strum)
                strength = int(pick.gauss(loud + (accent if place in (1, 3) else 0) - (0 if down else 5), 4))
                played.append((begin, max(begin + 0.06, start + (end - start) * ring), pitch, max(30, min(118, strength))))
    return played
