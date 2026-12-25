"""Find where a song moves to another key signature for good.

Many songs lift their last chorus by a semitone or a whole tone. Every bar
votes for the twelve key signatures by how well its notes fit each of them, and
the likeliest path through the bars keeps to one signature unless many bars in
a row fit another one clearly better. A borrowed chord or a short excursion
does not pay that price, so it keeps its accidentals, as in printed music.

A middle part in another key may be too short for its notes to pay. Its chords can say it plainly, but they also
follow every excursion of a sonata. So they only propose: where the notes alone find one signature, a change that
notes and chords find together counts when the notes gain clearly from it too.

Signatures are named by the pitch class of their major key: 0 is no sharps or
flats, 10 two flats, 7 one sharp.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import math
from typing import Any

import numpy as np

_MAJOR_STEPS = (0, 2, 4, 5, 7, 9, 11)
# The share of a bar's notes that lie outside its key signature.
_OUTSIDE = 0.08
# What another signature has to win over the bars that follow, in log odds.
_CHANGE_COST = 6.0
# The same where the chords count as much as the notes, and what the notes alone have to gain from every change then.
_CHANGE_COST_WITH_CHORDS = 9.0
_LEAST_GAIN = 4.0
_OUTSIDE_CHORDS = 0.05
# A key that holds for fewer bars is an excursion.
LEAST_KEY_BARS = 8
# A long note says no more about the key than one of this many beats, and a bar
# with this much heard counts in full.
_LONGEST_BEATS = 2.0
_FULL_BAR = 2.0


def find_key_parts(measures: Sequence[Mapping[str, Any]], chords: np.ndarray | None = None) -> list[tuple[int, int]]:
    """The parts of a song under one key signature: ``(first bar, signature)`` each, in order.

    ``chords`` says how much of each bar every pitch class belongs to the chord named there.
    """
    heard = np.zeros((len(measures), 12))
    for index, measure in enumerate(measures):
        for note in measure["notes"]:
            length = min(_LONGEST_BEATS, max(0.0, float(note["quantizedDurationBeats"])))
            heard[index, note["midiNote"] % 12] += length * max(0.0, float(note["confidence"]))
    return key_parts(heard, chords)


def key_parts(heard: np.ndarray, chords: np.ndarray | None = None) -> list[tuple[int, int]]:
    """:func:`find_key_parts` from how long every pitch class sounds in every bar, in beats."""
    if len(heard) < 2 * LEAST_KEY_BARS:
        return []
    total = heard.sum(axis=1, keepdims=True)
    votes = heard / np.maximum(total, 1e-9) * np.minimum(1.0, total / _FULL_BAR)
    fit = votes @ _fit_of_tones(_OUTSIDE)
    parts = _long_enough(_likeliest(fit, _CHANGE_COST), fit)
    if len(parts) > 1 or chords is None:
        return parts
    together = fit + chords @ _fit_of_tones(_OUTSIDE_CHORDS)
    proposed = _long_enough(_likeliest(together, _CHANGE_COST_WITH_CHORDS), together)
    ends = [first for first, _signature in proposed[1:]] + [len(fit)]
    changed = sum(fit[first:end, signature].sum() for (first, signature), end in zip(proposed, ends))
    gain = changed - fit.sum(axis=0).max()
    return proposed if len(proposed) > 1 and gain >= _LEAST_GAIN * (len(proposed) - 1) else parts


def _fit_of_tones(outside: float) -> np.ndarray:
    """What each pitch class says for each signature, when ``outside`` of the tones lie beside it."""
    inside = np.zeros((12, 12), dtype=bool)
    for signature in range(12):
        inside[signature, [(signature + step) % 12 for step in _MAJOR_STEPS]] = True
    return np.where(inside, math.log((1 - outside) / 7), math.log(outside / 5)).T


def _likeliest(fit: np.ndarray, cost: float) -> list[int]:
    """The signature of every bar on the path with the best fit, less the price of every change."""
    best, before = fit[0].copy(), []
    for bar in fit[1:]:
        leader = int(np.argmax(best))
        changed = best[leader] - cost
        before.append(np.where(best >= changed, np.arange(12), leader))
        best = np.maximum(best, changed) + bar
    path = [int(np.argmax(best))]
    for step in reversed(before):
        path.append(int(step[path[-1]]))
    return path[::-1]


def _long_enough(path: list[int], fit: np.ndarray) -> list[tuple[int, int]]:
    """The path's parts, with every excursion given to the neighbour that fits it better."""
    parts: list[list[int]] = []  # first bar, end, signature
    for bar, signature in enumerate(path):
        if parts and parts[-1][2] == signature:
            parts[-1][1] = bar + 1
        else:
            parts.append([bar, bar + 1, signature])
    while len(parts) > 1:
        short = min(range(len(parts)), key=lambda index: parts[index][1] - parts[index][0])
        start, end, _signature = parts[short]
        if end - start >= LEAST_KEY_BARS:
            break
        beside = [index for index in (short - 1, short + 1) if 0 <= index < len(parts)]
        parts[short][2] = parts[max(beside, key=lambda index: fit[start:end, parts[index][2]].sum())][2]
        joined: list[list[int]] = []
        for part in parts:
            if joined and joined[-1][2] == part[2]:
                joined[-1][1] = part[1]
            else:
                joined.append(part)
        parts = joined
    return [(start, signature) for start, _end, signature in parts]


def signature_words(fifths: int) -> str:
    """A key signature in words, such as "2 flats"."""
    if fifths == 0:
        return "no sharps or flats"
    sign = "sharp" if fifths > 0 else "flat"
    return f"{abs(fifths)} {sign}{'' if abs(fifths) == 1 else 's'}"


_MAJORS = ("Cb", "Gb", "Db", "Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#")
_MINORS = ("Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#", "G#", "D#", "A#")


def signature_keys(fifths: int) -> str:
    """The two usual keys of a key signature, such as "B major or G# minor"."""
    return f"{_MAJORS[fifths + 7]} major or {_MINORS[fifths + 7]} minor"


def signature_by_bar(
    count: int, first: Mapping[str, Any] | None, changes: Sequence[Mapping[str, Any]] | None
) -> list[Mapping[str, Any] | None]:
    """The key signature in force in each of ``count`` bars."""
    bars: list[Mapping[str, Any] | None] = [first] * count
    for change in changes or ():
        for bar in range(change["startMeasure"], count):
            bars[bar] = change["keySignature"]
    return bars


__all__ = ["LEAST_KEY_BARS", "find_key_parts", "key_parts", "signature_by_bar", "signature_keys", "signature_words"]
