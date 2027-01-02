"""More made-up styles for :mod:`measure_styles`, all in 4/4. Contributor data, used by ``scripts/train_bass_again.py``.

Each is one of the styles there with another tempo, other chords and another groove. What is played is rules and chance,
not music anyone wrote.
"""

from __future__ import annotations

from typing import Any

from measure_styles import CLOSED, KICK, OPEN, PEDAL, RIDE, SNARE, STYLES

BRUSH, SIDE_STICK, CLAP = 40, 37, 39


def _steps(every: float, length: float, tones: tuple[int, ...] = (0,)) -> tuple[tuple[float, float, int], ...]:
    """A bar of even bass notes: start, length, and semitones above the root."""
    return tuple((number * every, length, tones[number % len(tones)]) for number in range(round(4 / every)))


def _steps_of(every: float) -> tuple[tuple[float, float], ...]:
    """A bar of even chords or tune notes: start and length."""
    return tuple((number * every, 0.9 * every) for number in range(round(4 / every)))


def _hits(drum: int, *beats: float) -> tuple[tuple[float, int], ...]:
    return tuple((beat, drum) for beat in beats)


def _even(drum: int, every: float, first: float = 0.0) -> tuple[tuple[float, int], ...]:
    return _hits(drum, *(first + number * every for number in range(round(4 / every))))


_BACKBEAT, _FOUR = _hits(SNARE, 1, 3), _even(KICK, 1)
_EIGHTHS, _SIXTEENTHS = _even(CLOSED, 0.5), _even(CLOSED, 0.25)
_OFFBEATS = ((0.5, 0.4), (1.5, 0.4), (2.5, 0.4), (3.5, 0.4))
_ROOT_AND_FIFTH = ((0, 1.4, 0), (1.5, 0.4, 7), (2, 1.4, 7), (3.5, 0.4, 0))
_WALK = ((0, 0.9, 0), (1, 0.9, 4), (2, 0.9, 7), (3, 0.9, 9))

#: Name: the style it starts from, and what differs.
_MADE: dict[str, tuple[str, dict[str, Any]]] = {
    "ballad": ("swing", {"tempo": (55, 72), "chords": (0,), "line": ((0, 1.9, 0), (2, 1.9, 7)),
                         "drums": (*_even(BRUSH, 1), *_hits(PEDAL, 1, 3), *_hits(BRUSH, 1.5, 3.5))}),
    "blues": ("rock", {"tempo": (58, 78), "swing": 2 / 3, "line": _WALK, "drums": (*_EIGHTHS, *_hits(KICK, 0, 2), *_BACKBEAT)}),
    "boombap": ("fusion", {"tempo": (82, 98), "line": ((0, 0.7, 0), (0.84, 0.3, 0), (2.5, 0.9, 7)),
                           "drums": (*_EIGHTHS, *_hits(KICK, 0, 0.84, 2.5), *_BACKBEAT, *_hits(SNARE, 1.84))}),
    "bossa": ("swing", {"tempo": (110, 160), "swing": 0.5, "chords": (24, 26), "line": _ROOT_AND_FIFTH,
                        "comp": (((0, 0.4), (1, 0.4), (1.5, 0.4), (2.5, 0.4), (3.5, 0.4)), ((0.5, 0.4), (1.5, 0.4), (2, 0.4), (3, 0.9))),
                        "drums": (*_EIGHTHS, *_hits(KICK, 0, 1.5, 2, 3.5), *_hits(SIDE_STICK, 0, 1.5, 3))}),
    "disco": ("fusion", {"tempo": (108, 130), "line": _steps(0.5, 0.4, (0, 12)),
                         "drums": (*_FOUR, *_even(OPEN, 1, 0.5), *_even(CLOSED, 1), *_BACKBEAT)}),
    "drum and bass": ("fusion", {"tempo": (168, 176), "line": ((0, 1.4, 0), (2.5, 1.4, 0)),
                                 "drums": (*_EIGHTHS, *_hits(KICK, 0, 2.5), *_BACKBEAT, *_hits(SNARE, 1.75, 2.25))}),
    "funk": ("fusion", {"tempo": (90, 115), "drums": (*_SIXTEENTHS, *_hits(KICK, 0, 0.5, 1.75, 2.5), *_BACKBEAT, *_hits(SNARE, 2.25, 3.75))}),
    "house": ("fusion", {"tempo": (118, 130), "line": tuple((beat + 0.5, 0.4, 0) for beat in range(4)),
                         "comp": (_OFFBEATS, ((0, 0.7), (0.75, 0.7), (1.5, 0.4), (2.5, 0.9))),
                         "drums": (*_FOUR, *_even(OPEN, 1, 0.5), *_SIXTEENTHS, *_hits(CLAP, 1, 3))}),
    "metal in twelve": ("metal", {
        "tempo": (100, 140), "tune": (_steps_of(1 / 3), ((0, 1), (1, 1), (2, 2))),
        "comp": (tuple((beat + part, 0.28) for beat in range(4) for part in (0, 2 / 3)), _steps_of(1 / 3)),
        "line": tuple((beat + part, 0.3, 0) for beat in range(4) for part in (0, 2 / 3)),
        "drums": (*_even(OPEN, 1), *_even(KICK, 1 / 3), *_BACKBEAT)}),
    "motown": ("rock", {"tempo": (115, 140), "chords": (0, 27), "line": ((0, 0.9, 0), (1.5, 0.4, 0), (2, 0.4, 7), (2.5, 0.4, 0), (3.5, 0.4, 7)),
                        "drums": (*_EIGHTHS, *_even(SNARE, 1), *_hits(KICK, 0, 1.5, 2, 2.5))}),
    "punk": ("rock", {"tempo": (165, 210), "chords": (30,), "comp": (tuple((beat / 2, 0.45) for beat in range(8)),), "line": _steps(0.5, 0.45),
                      "drums": (*_even(OPEN, 0.5), *_hits(KICK, 0, 1.5, 2, 2.5), *_BACKBEAT)}),
    "reggae": ("rock", {"tempo": (65, 90), "chords": (27,), "line": ((0, 0.45, 0), (0.75, 0.2, 7), (1.5, 0.45, 0), (2.5, 0.45, 7), (3, 0.9, 0)),
                        "comp": (((0.5, 0.2), (1.5, 0.2), (2.5, 0.2), (3.5, 0.2)), ((1, 0.2), (3, 0.2))),
                        "drums": (*_EIGHTHS, *_hits(KICK, 2), *_hits(SNARE, 2))}),
    "samba": ("swing", {"tempo": (180, 220), "swing": 0.5, "chords": (24,), "line": _ROOT_AND_FIFTH,
                        "comp": (((0, 0.4), (1, 0.4), (2.5, 0.4), (3.5, 0.4)), ((0.5, 0.4), (1.5, 0.4), (3, 0.4))),
                        "drums": (*_EIGHTHS, *_hits(KICK, 0, 1.5, 2, 3.5), *_hits(PEDAL, 1, 3), *_hits(SIDE_STICK, 0, 1, 2.5, 3.5))}),
    "shuffle": ("rock", {"tempo": (95, 140), "swing": 2 / 3, "drums": (*_EIGHTHS, *_hits(KICK, 0, 2, 2.5), *_BACKBEAT)}),
    "ska": ("rock", {"tempo": (140, 170), "chords": (27,), "comp": (_OFFBEATS,), "line": ((0, 0.9, 0), (1, 0.9, 4), (2, 0.9, 7), (3, 0.9, 4)),
                     "drums": (*_even(CLOSED, 1, 0.5), *_hits(KICK, 0, 2), *_BACKBEAT)}),
    "slow ride": ("swing", {"tempo": (58, 78), "chords": (26, 0), "line": ((0, 1.9, 0), (2, 1.4, 7), (3 + 2 / 3, 0.3, 0)),
                            "drums": (*_even(RIDE, 1), *_hits(RIDE, 1 + 2 / 3, 3 + 2 / 3), *_hits(PEDAL, 1, 3), *_hits(KICK, 0))}),
    "slow twelve": ("rock", {
        "tempo": (48, 75), "lead": (65, 26, 30), "chords": (4, 27, 16),
        "tune": (((0, 1), (1, 1 / 3), (4 / 3, 1 / 3), (5 / 3, 1 / 3), (2, 2)), ((0, 2 / 3), (2 / 3, 1 / 3), (1, 2 / 3), (5 / 3, 1 / 3), (2, 5 / 3))),
        "comp": (_steps_of(1 / 3), ((0, 1), (1, 1), (2, 1), (3, 1))),
        "line": ((0, 0.9, 0), (1, 0.6, 0), (5 / 3, 0.3, 7), (2, 0.9, 0), (3, 0.6, 7), (11 / 3, 0.3, 0)),
        "drums": (*_even(CLOSED, 1 / 3), *_hits(KICK, 0, 5 / 3, 2), *_BACKBEAT)}),
    "soul": ("fusion", {"tempo": (96, 110), "drums": (*_EIGHTHS, *_hits(KICK, 0, 1.5, 2, 2.5), *_even(SNARE, 1))}),
    "tango": ("rock", {"tempo": (112, 132), "chords": (0,), "lead": (40, 21), "line": ((0, 0.9, 0), (1.5, 0.4, 7), (2, 0.9, 0), (3, 0.9, 7)),
                       "comp": (((0, 0.4), (1, 0.4), (2, 0.4), (3, 0.4)), ((0, 1.4), (1.5, 0.4), (2, 0.9), (3, 0.9))),
                       "drums": (*_hits(KICK, 0, 2), *_hits(SNARE, 1.5, 3, 3.5))}),
    "techno": ("fusion", {"tempo": (122, 134), "line": tuple((beat + part, 0.2, 0) for beat in range(4) for part in (0.25, 0.5, 0.75)),
                          "drums": (*_FOUR, *_even(OPEN, 1, 0.5))}),
    "train": ("rock", {"tempo": (100, 120), "chords": (25,), "line": _steps(1, 0.9, (0, 7)),
                       "drums": (*_even(SNARE, 0.25), *_FOUR, *_even(PEDAL, 1, 0.5))}),
}
MORE_STYLES = {name: {**STYLES[base], **changes} for name, (base, changes) in _MADE.items()}


def add_styles() -> None:
    """Let :func:`measure_styles.composed` compose in these styles too."""
    STYLES.update(MORE_STYLES)


__all__ = ["MORE_STYLES", "add_styles"]
