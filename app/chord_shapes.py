"""Chord shapes for a guitar capo the musician chose.

With a capo on fret 3 a guitarist sounds Eb by playing a C shape. This module
only renames the score's own chord symbols for that capo: it suggests no capo,
simplifies nothing and draws no diagrams, and the chord symbols themselves stay
at concert pitch. Shapes are derived from the score being shown each time, so
they follow chord corrections and are never saved.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from statistics import median
from typing import Any

from app.score_construction import parse_chord_symbol

# A guitar tuned down as a whole keeps its shapes, which then sound lower, also when
# its lowest string is dropped once more. Other tunings keep the pitch that
# chord names are read from, so they do not shift.
_TUNING_SEMITONES = {"half_step_down": -1, "drop_c_sharp": -1, "whole_step_down": -2, "drop_c": -2}

# Position of each natural on the line of fifths; a sharp adds 7, a flat takes 7.
_FIFTHS = {"F": -1, "C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5}
_STEP_AT = {position: step for step, position in _FIFTHS.items()}
# Gb to A#: the roots players read, without E#, B#, Cb, Fb or double accidentals.
_LOWEST_ROOT, _HIGHEST_ROOT = -6, 10


def _position(step: str, alter: int) -> int:
    return _FIFTHS[step] + 7 * alter


def _name(position: int) -> str:
    while position > _HIGHEST_ROOT:
        position -= 12
    while position < _LOWEST_ROOT:
        position += 12
    accidental, natural = divmod(position + 1, 7)
    return _STEP_AT[natural - 1] + {0: "", 1: "#", -1: "b"}[accidental]


def shape_semitones(request: Mapping[str, Any] | None) -> int | None:
    """Semitones from a shape's name up to its sound, or ``None`` without a capo."""
    capo = (request or {}).get("capo")
    fret = capo.get("guitar") if isinstance(capo, Mapping) else None
    if type(fret) is not int or fret < 1:
        return None
    tunings = (request or {}).get("tunings")
    tuning = tunings.get("guitar") if isinstance(tunings, Mapping) else None
    return fret + _TUNING_SEMITONES.get(tuning, 0)


def chord_shapes(symbols: Iterable[str], semitones: int, *, key_fifths: int | None = None) -> dict[str, str]:
    """Map each chord symbol that is fully understood to the shape that sounds it.

    Every root moves by the same interval, chosen so the shapes' own key has few
    accidentals; a song's chords therefore keep their spelling relationships.
    Without a key signature the chords' own roots stand in for the key. Text the
    strict chord parser does not understand gets no shape.
    """
    parsed = {}
    for symbol in symbols:
        chord = parse_chord_symbol(symbol)
        if chord is not None:
            parsed[symbol] = chord
    if not parsed:
        return {}
    if key_fifths is None:
        # A key's chords lie from one fifth below its tonic to four or five above.
        key_fifths = round(median(_position(c["rootStep"], c["rootAlter"]) for c in parsed.values())) - 1
    # Down one semitone is seven fifths down, or five up: the same pitch, spelled apart.
    shape_key = (key_fifths - 7 * semitones) % 12
    if shape_key > 6:
        shape_key -= 12
    move = shape_key - key_fifths
    shapes = {}
    for symbol, chord in parsed.items():
        shape = _name(_position(chord["rootStep"], chord["rootAlter"]) + move) + chord["kindText"]
        if chord["bassStep"] is not None:
            shape += "/" + _name(_position(chord["bassStep"], chord["bassAlter"]) + move)
        shapes[symbol] = shape
    return shapes


def _symbols(measures: Iterable[Mapping[str, Any]]) -> list[str]:
    found: dict[str, None] = {}
    for measure in measures:
        whole = measure.get("chordSymbol")
        # A whole-bar symbol wins over changes inside the bar, as in the notation.
        changes = [whole] if whole is not None else [c["symbol"] for c in measure.get("chordChanges") or ()]
        found.update((symbol, None) for symbol in changes if isinstance(symbol, str))
    return list(found)


def capo_shapes(
    measures: Iterable[Mapping[str, Any]],
    request: Mapping[str, Any] | None,
    *,
    key_fifths: int | None = None,
) -> dict[str, Any] | None:
    """``{"capo", "chords": {symbol: shape}}`` for a tablature request with a guitar capo."""
    semitones = shape_semitones(request)
    if semitones is None:
        return None
    return {
        "capo": request["capo"]["guitar"],
        "chords": chord_shapes(_symbols(measures), semitones, key_fifths=key_fifths),
    }


__all__ = ["capo_shapes", "chord_shapes", "shape_semitones"]
