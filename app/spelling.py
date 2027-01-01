"""Name chords and notes the way musicians write them in a key.

A pitch has several names: A sharp and B flat sound the same. Which one is
right depends on the key and on the chord that sounds. Names are places on the
line of fifths (... E flat, B flat, F, C, G, D, A ...), where the names that
belong together lie side by side:

* a note of the key keeps the name its key signature gives it;
* a chord outside the key takes the nearest name around the key, so C major
  borrows B flat, E flat and A flat, and not A sharp;
* a note of the sounding chord follows the chord's root, so A7 has a C sharp and
  F minor an A flat;
* any other note takes the nearest name around the key.

Only names change here. Pitches, and the names a musician typed, stay.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import re
from typing import Any

from app.key_changes import signature_by_bar

# Position of each natural on the line of fifths; a sharp adds 7, a flat takes 7.
_FIFTHS = {"F": -1, "C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5}
_STEP_AT = {position: step for step, position in _FIFTHS.items()}
_ALTER = {"": 0, "#": 1, "b": -1}
_SIGN = {0: "", 1: "#", -1: "b"}
# F flat to B sharp: every name with at most one accidental. Roots leave out
# E#, B#, Cb and Fb, which players do not read as chords.
_LOWEST, _HIGHEST = -8, 12
_LOWEST_ROOT, _HIGHEST_ROOT = -6, 10
_MINOR_MODES = frozenset({"minor", "aeolian", "dorian", "phrygian", "locrian"})
# How far names reach to the flat side of the signature's major key: major keys
# borrow flat chords (on the lowered 3rd, 6th and 7th), minor keys raise their 6th
# and 7th. Chosen where names agree best with 184,000 printed notes outside the
# key in public-domain songs (docs/engraving.md).
_ROOT_REACH = {"major": 4, "minor": 2, "none": 4}
_NOTE_REACH = {"major": 3, "minor": 2, "none": 3}
# Semitones above a chord's root -> steps along the line of fifths.
_CHORD_STEPS = {0: 0, 2: 2, 3: -3, 4: 4, 5: -1, 7: 1, 9: 3, 10: -2, 11: 5}
_SYMBOL = re.compile(r"([A-G])([#b]?)((?:[^/]|/9)*)(?:/([A-G])([#b]?))?\Z")

Spelling = tuple[str, int]  # step and alteration, such as ("B", -1)


def _pitch_class(position: int) -> int:
    return position * 7 % 12


def _spelling(position: int) -> Spelling:
    accidental, natural = divmod(position + 1, 7)
    return _STEP_AT[natural - 1], accidental


def _nearest(pitch_class: int, lowest: int) -> int:
    """The position of ``pitch_class`` among the twelve from ``lowest`` up."""
    return next(position for position in range(lowest, lowest + 12) if _pitch_class(position) == pitch_class)


def _fold(position: int, lowest: int, highest: int) -> int:
    while position > highest:
        position -= 12
    while position < lowest:
        position += 12
    return position


def _key(signature: Mapping[str, Any] | None) -> tuple[int, str]:
    fifths, mode = (signature or {}).get("fifths", 0), (signature or {}).get("mode", "none")
    return fifths, "minor" if mode in _MINOR_MODES else "none" if mode == "none" else "major"


def root_position(pitch_class: int, signature: Mapping[str, Any] | None) -> int:
    """Where a chord root lies on the line of fifths in this key."""
    fifths, kind = _key(signature)
    return _fold(_nearest(pitch_class, fifths - _ROOT_REACH[kind]), _LOWEST_ROOT, _HIGHEST_ROOT)


def note_spelling(
    midi_note: int, signature: Mapping[str, Any] | None, chord: tuple[int, str] | None = None
) -> Spelling:
    """The step and alteration of a note. ``chord`` is the sounding chord's root position and quality."""
    fifths, kind = _key(signature)
    pitch_class = midi_note % 12
    own = _nearest(pitch_class, fifths - 1)
    if own <= fifths + 5:
        return _spelling(_fold(own, _LOWEST, _HIGHEST))  # a note of the key
    if chord is not None:
        root, quality = chord
        above = (pitch_class - _pitch_class(root)) % 12
        steps = _CHORD_STEPS.get(above)
        if above == 6 and ("dim" in quality or "b5" in quality):
            steps = -6
        elif above == 8 and ("aug" in quality or "+" in quality or "#5" in quality):
            steps = 8
        elif above == 9 and "dim7" in quality:
            steps = -9
        if steps is not None and _LOWEST <= root + steps <= _HIGHEST:
            return _spelling(root + steps)
    # E sharp, B sharp, C flat and F flat are only written where the key or a chord asks for them.
    return _spelling(_fold(_nearest(pitch_class, fifths - _NOTE_REACH[kind]), _LOWEST_ROOT, _HIGHEST_ROOT))


def note_name(midi_note: int, spelling: Spelling) -> str:
    step, alter = spelling
    return f"{step}{_SIGN[alter]}{written_octave(midi_note, alter)}"


def written_octave(midi_note: int, alter: int) -> int:
    """The octave of the written step: B sharp 3 sounds as C 4."""
    return (midi_note - alter) // 12 - 1


def respell_symbol(symbol: str, signature: Mapping[str, Any] | None) -> str:
    """A chord symbol with the root and bass a musician writes in this key."""
    match = _SYMBOL.match(symbol)
    if match is None:
        return symbol
    step, sign, quality, bass_step, bass_sign = match.groups()
    root = root_position(_pitch_class(_FIFTHS[step] + 7 * _ALTER[sign]), signature)
    name, alter = _spelling(root)
    text = f"{name}{_SIGN[alter]}{quality}"
    if bass_step is None:
        return text
    bass = _pitch_class(_FIFTHS[bass_step] + 7 * _ALTER[bass_sign])
    name, alter = note_spelling(bass, signature, (root, quality))
    return f"{text}/{name}{_SIGN[alter]}"


def move_symbol(symbol: Any, fifths: int) -> Any:
    """A chord symbol moved along the line of fifths; words without a root stay."""
    match = _SYMBOL.match(symbol) if isinstance(symbol, str) else None
    if match is None or fifths == 0:
        return symbol
    step, sign, quality, bass_step, bass_sign = match.groups()
    names = [
        _spelling(_fold(_FIFTHS[one] + 7 * _ALTER[mark] + fifths, _LOWEST_ROOT, _HIGHEST_ROOT))
        for one, mark in ((step, sign), (bass_step, bass_sign)) if one is not None
    ]
    root, *bass = [f"{name}{_SIGN[alter]}" for name, alter in names]
    return "/".join([root + quality, *bass])


def _chord(symbol: Any) -> tuple[int, str] | None:
    match = _SYMBOL.match(symbol) if isinstance(symbol, str) else None
    if match is None:
        return None
    return _FIFTHS[match[1]] + 7 * _ALTER[match[2]], match[3]


def _bar_chords(measure: Mapping[str, Any]) -> list[tuple[float, tuple[int, str] | None]]:
    """The chords of a bar with the beat they start on; the whole-bar symbol wins, as in the notation."""
    if measure.get("chordSymbol") is not None:
        return [(0.0, _chord(measure["chordSymbol"]))]
    return sorted(
        ((float(change["beat"]), _chord(change["symbol"])) for change in measure.get("chordChanges") or ()),
        key=lambda item: item[0],
    )


def spelling_key(measures: Iterable[Mapping[str, Any]], signature: Mapping[str, Any] | None) -> Mapping[str, Any]:
    """The key names are taken from: the written signature, or without one the signature most notes fit."""
    if signature is not None:
        return signature
    counts = [0] * 12
    for measure in measures:
        for note in measure.get("notes") or ():
            counts[note["midiNote"] % 12] += 1
    fit = {
        fifths: sum(counts[_pitch_class(position)] for position in range(fifths - 1, fifths + 6)) for fifths in range(-6, 7)
    }
    return {"fifths": max(fit, key=lambda fifths: (fit[fifths], -abs(fifths))), "mode": "none"}


def note_spellings(
    measures: Sequence[Mapping[str, Any]],
    signature: Mapping[str, Any] | None,
    meter: int,
    *,
    changes: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Spelling]:
    """Every note's spelling by its ID, from the key and the chord it starts under.

    ``changes`` are the score's ``keyChanges``.
    """
    signatures = signature_by_bar(len(measures), spelling_key(measures, signature), changes)
    spelled: dict[str, Spelling] = {}
    for index, measure in enumerate(measures):
        chords = _bar_chords(measure)
        for note in measure.get("notes") or ():
            beat = note["quantizedBeat"] - index * meter
            chord = next((item for start, item in reversed(chords) if start <= beat + 1e-6), None)
            spelled[note["id"]] = note_spelling(note["midiNote"], signatures[index], chord)
    return spelled


def spell_document(document: Mapping[str, Any], *, typed_chords: Sequence[int] | frozenset[int] = ()) -> dict[str, Any]:
    """A copy of a score document with chords and note names spelled for its key.

    ``typed_chords`` are the bars whose chord a musician wrote; those keep their spelling.
    """
    tonality = document.get("tonality") or {}
    first, changes = tonality.get("keySignature"), tonality.get("keyChanges")
    signatures = signature_by_bar(len(document["measures"]), spelling_key(document["measures"], first), changes)
    measures = []
    for measure, signature in zip(document["measures"], signatures):
        measure = dict(measure)
        if measure["measureIndex"] not in typed_chords:
            if isinstance(measure.get("chordSymbol"), str):
                measure["chordSymbol"] = respell_symbol(measure["chordSymbol"], signature)
            if measure.get("chordChanges"):
                measure["chordChanges"] = [
                    {**change, "symbol": respell_symbol(change["symbol"], signature)} for change in measure["chordChanges"]
                ]
        measures.append(measure)
    spelled = note_spellings(measures, first, document["timing"]["beatsPerMeasure"], changes=changes)
    for measure, signature in zip(measures, signatures):
        measure["notes"] = [
            {**note, "noteName": note_name(note["midiNote"], spelled[note["id"]])} for note in measure["notes"]
        ]
        if measure.get("harmony"):
            measure["harmony"] = [
                {
                    **item,
                    "symbol": respell_symbol(item["symbol"], signature),
                    **({"others": [respell_symbol(other, signature) for other in item["others"]]} if item.get("others") else {}),
                } if isinstance(item.get("symbol"), str) else item
                for item in measure["harmony"]
            ]
    return {**document, "measures": measures}


__all__ = [
    "move_symbol",
    "note_name",
    "note_spelling",
    "note_spellings",
    "respell_symbol",
    "root_position",
    "spell_document",
    "spelling_key",
    "written_octave",
]
