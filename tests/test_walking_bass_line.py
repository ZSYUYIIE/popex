"""Swing is known by its bass, which leaves its tune more notes."""

from __future__ import annotations

from app import tune_repeats
from app.bass_line import is_walking

BEAT = 0.4


def walk(beats: int = 64, moving: bool = True) -> list[tuple[float, float, int, float]]:
    return [(beat * BEAT, (beat + 0.9) * BEAT, 36 + (beat * 5 % 12 if moving else beat // 8 % 3), 0.8) for beat in range(beats)]


def test_a_bass_that_walks() -> None:
    assert is_walking(walk())
    assert is_walking([note for number, note in enumerate(walk(100)) if number % 7])  # some notes were not heard


def test_a_walking_bass_with_notes_between_its_beats() -> None:
    def between(every: int) -> list[tuple[float, float, int, float]]:
        line = walk(120)
        return sorted([*line, *((start + 0.4 * BEAT, end, midi + 2, loud) for start, end, midi, loud in line[::every])])

    assert is_walking(between(3))  # half of the steps are a beat long, as heard in a loud master
    assert not is_walking(between(2))  # a third of them, as the busy bass of fusion has


def test_a_bass_that_does_not() -> None:
    assert not is_walking(walk(moving=False))  # eight times the same note
    assert not is_walking(walk(20))  # too short to tell
    pop = [(1.5 * start, 1.5 * end, midi, loud) for number, (start, end, midi, loud) in enumerate(walk(100)) if number % 4]
    assert not is_walking(pop)  # a pop song whose bass moves, 1.25 notes a second
    assert not is_walking(walk(200)[::3])  # a note now and then
    funk = [(4 * bar * BEAT + place * BEAT, 4 * bar * BEAT + (place + 0.2) * BEAT, 36 + number * 5 % 12, 0.8)
            for bar in range(16) for number, place in enumerate((0, 0.75, 1.5, 1.75, 2.25, 3, 3.5, 3.75))]
    assert not is_walking(funk)
    assert not is_walking([])


def test_swing_gets_more_of_its_tune() -> None:
    assert tune_repeats.SWING_LENIENCE > tune_repeats.LENIENCE > 0
