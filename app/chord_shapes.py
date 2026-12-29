"""Chord shapes for a guitar capo the musician chose.

With a capo on fret 3 a guitarist sounds Eb by playing a C shape. This module
only renames the score's own chord symbols for that capo: it suggests no capo,
simplifies nothing and draws no diagrams, and the chord symbols themselves stay
at concert pitch. Shapes are derived from the score being shown each time, so
they follow chord corrections and are never saved.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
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
# Names such as Cadd9, D7sus4 or G6/9 say more than the strict parser reads. Their root is clear, and only the root moves.
_ROOTED = re.compile(
    r"([A-G])([#b♯♭]?)((?:maj|min|dim|aug|sus|add|omit|no|alt|[mM]|[#b♯♭+\-°øΔ(),/ ]|(?:11|13|[245679])(?!\d))*)(?:/([A-G])([#b♯♭]?))?"
)
_ALTER = {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}


def _position(step: str, alter: int) -> int:
    return _FIFTHS[step] + 7 * alter


def _name(position: int) -> str:
    while position > _HIGHEST_ROOT:
        position -= 12
    while position < _LOWEST_ROOT:
        position += 12
    accidental, natural = divmod(position + 1, 7)
    return _STEP_AT[natural - 1] + {0: "", 1: "#", -1: "b"}[accidental]


def _parts(symbol: str) -> tuple[int, str, int | None] | None:
    """Root, everything between root and bass, and bass; roots as places on the line of fifths."""
    chord = parse_chord_symbol(symbol)
    if chord is not None:
        bass = None if chord["bassStep"] is None else _position(chord["bassStep"], chord["bassAlter"])
        return _position(chord["rootStep"], chord["rootAlter"]), chord["kindText"], bass
    match = _ROOTED.fullmatch(symbol.strip())
    if match is None:
        return None
    step, accidental, kind, bass_step, bass_accidental = match.groups()
    bass = None if bass_step is None else _position(bass_step, _ALTER[bass_accidental or ""])
    return _position(step, _ALTER[accidental]), kind, bass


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
    """Map each chord symbol whose root and kind are understood to the shape that sounds it.

    Every root moves by the same interval, chosen so the shapes' own key has few
    accidentals; a song's chords therefore keep their spelling relationships.
    Without a key signature the chords' own roots stand in for the key. Text that
    is no chord name gets no shape.
    """
    parsed = {symbol: parts for symbol in symbols if (parts := _parts(symbol)) is not None}
    if not parsed:
        return {}
    if key_fifths is None:
        # A key's chords lie from one fifth below its tonic to four or five above.
        key_fifths = round(median(root for root, _kind, _bass in parsed.values())) - 1
    # Down one semitone is seven fifths down, or five up: the same pitch, spelled apart.
    shape_key = (key_fifths - 7 * semitones) % 12
    if shape_key > 6:
        shape_key -= 12
    move = shape_key - key_fifths
    shapes = {}
    for symbol, (root, kind, bass) in parsed.items():
        shapes[symbol] = _name(root + move) + kind + ("" if bass is None else "/" + _name(bass + move))
    return shapes


def _symbols(measures: Iterable[Mapping[str, Any]], *, alternatives: bool = True) -> list[str]:
    found: dict[str, None] = {}
    for measure in measures:
        whole = measure.get("chordSymbol")
        # A whole-bar symbol wins over changes inside the bar, as in the notation.
        changes = [whole] if whole is not None else [c["symbol"] for c in measure.get("chordChanges") or ()]
        # What a doubtful chord could be instead is offered with its shape too.
        doubts = measure.get("doubtfulChords") if alternatives else None
        others = [other for doubt in doubts or () for other in doubt["others"]]
        found.update((symbol, None) for symbol in (*changes, *others) if isinstance(symbol, str))
    return list(found)


def has_shape_chords(measures: Iterable[Mapping[str, Any]]) -> bool:
    """Whether at least one written chord can show a shape, even before a capo is chosen."""
    return any(_parts(symbol) is not None for symbol in _symbols(measures, alternatives=False))


def capo_shapes(
    measures: Sequence[Mapping[str, Any]],
    request: Mapping[str, Any] | None,
    *,
    key_fifths: int | None = None,
    key_changes: Iterable[Mapping[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """``{"capo", "chords": {symbol: shape}}`` for a tablature request with a guitar capo.

    Where the key changes, ``changes`` names the shapes anew from each such bar
    on, as ``{"startMeasure", "chords"}``: the same chord can be another shape's
    name there. Read them with :func:`shapes_at`.
    """
    semitones = shape_semitones(request)
    if semitones is None:
        return None
    keys = [(0, key_fifths), *((change["startMeasure"], change["keySignature"]["fifths"]) for change in key_changes or ())]
    ends = [start for start, _fifths in keys[1:]] + [len(measures)]
    named = [
        {"startMeasure": start, "chords": chord_shapes(_symbols(measures[start:end]), semitones, key_fifths=fifths)}
        for (start, fifths), end in zip(keys, ends)
    ]
    return {
        "capo": request["capo"]["guitar"],
        "chords": named[0]["chords"],
        **({"changes": named[1:]} if named[1:] else {}),
    }


def shapes_at(shapes: Mapping[str, Any], bar: int) -> Mapping[str, str]:
    """The shapes by chord symbol in one bar of what :func:`capo_shapes` returned."""
    chords = shapes["chords"]
    for change in shapes.get("changes", ()):
        if change["startMeasure"] <= bar:
            chords = change["chords"]
    return chords


__all__ = ["capo_shapes", "chord_shapes", "has_shape_chords", "shape_semitones", "shapes_at"]
