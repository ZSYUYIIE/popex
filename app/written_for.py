"""One line of a score written for the instrument that is going to play it.

A clarinet in B flat sounds a whole tone lower than it reads, an alto saxophone
in E flat a sixth. Their players need the line in their own key, with the chord
symbols moved along. The octave follows the instrument: where the line as heard
lies outside what it plays comfortably, it is written an octave or two away and
the page says so. The score itself is never changed; this works on the copy
that is exported.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.key_changes import signature_by_bar
from app.playing_techniques import SLUR
from app.spelling import move_symbol, spelling_key


@dataclass(frozen=True)
class Instrument:
    """How an instrument reads: ``semitones`` from its sound up to its notation."""

    name: str
    semitones: int
    lowest: int  # written notes an intermediate player has under the fingers
    highest: int
    program: int  # General MIDI
    clef: str = "treble"


INSTRUMENTS: dict[str, Instrument] = {
    "flute": Instrument("Flute", 0, 60, 91, 74),
    "violin": Instrument("Violin", 0, 55, 88, 41),
    "clarinet": Instrument("Clarinet in B♭", 2, 52, 84, 72),
    "trumpet": Instrument("Trumpet in B♭", 2, 54, 81, 57),
    "soprano-saxophone": Instrument("Soprano saxophone in B♭", 2, 58, 87, 65),
    "alto-saxophone": Instrument("Alto saxophone in E♭", 9, 58, 87, 66),
    "tenor-saxophone": Instrument("Tenor saxophone in B♭", 14, 58, 87, 67),
    "baritone-saxophone": Instrument("Baritone saxophone in E♭", 21, 58, 87, 68),
    "horn": Instrument("Horn in F", 7, 55, 79, 61),
    "trombone": Instrument("Trombone", 0, 40, 67, 58, "bass"),
    "cello": Instrument("Cello", 0, 36, 69, 43, "bass"),
    "double-bass": Instrument("Double bass", 12, 40, 67, 33, "bass"),
    "bass-clarinet": Instrument("Bass clarinet in B♭", 14, 52, 84, 72),
    "tuba": Instrument("Tuba", 0, 28, 58, 59, "bass"),
}
#: The bass part, which has a TAB. Another instrument gets its notes alone.
BASS_TAB = "bass-tab"
# Lines of one voice. An accompaniment on two staves is no part for one of these.
WRITABLE_PARTS = frozenset({"lead-vocal", "melody", "bass-line", "pitched-lines", "other-lines", BASS_TAB})
_OCTAVES = (0, 1, -1, 2, -2)
_WORTH_AN_OCTAVE = 0.02
#: C0, which has no octave below it in MusicXML, and the highest note of MIDI.
_LOWEST_WRITTEN, _HIGHEST_WRITTEN = 12, 127


class WrittenForError(ValueError):
    """That line cannot be written for that instrument."""


def _signature_fifths(fifths: int, semitones: int) -> int:
    """The signature ``semitones`` higher, with at most six sharps or flats."""
    if semitones == 0:
        return fifths
    moved = (fifths + 7 * semitones) % 12
    return moved - 12 if moved > 6 or (moved == 6 and fifths < 0) else moved


def best_octave(pitches: Sequence[int], instrument: Instrument) -> int:
    """Octaves to move the written notes so that most of them can be played; 0 when none helps clearly."""
    def playable(octave: int) -> float:
        inside = sum(instrument.lowest <= pitch + instrument.semitones + 12 * octave <= instrument.highest for pitch in pitches)
        return inside / len(pitches)

    best = 0
    for octave in _OCTAVES[1:]:
        if playable(octave) > playable(best) + _WORTH_AN_OCTAVE:
            best = octave
    return best


def _without_strings(note: Mapping[str, Any]) -> dict[str, Any]:
    """The note without its place on a string. What was hammered on or pulled off there is slurred."""
    kept = {name: value for name, value in note.items() if name != "tab"}
    if note.get("tab") and note.get("technique"):
        into = note["technique"]["into"]
        kept["technique"] = {**note["technique"], "into": SLUR if into == "legato" else None}
    return kept


def _writable(pitch: int) -> int:
    """The pitch itself, or the nearest octave of it that can be written: for a stray note far from the line."""
    return pitch + 12 * (max(0, -((pitch - _LOWEST_WRITTEN) // 12)) - max(0, -((_HIGHEST_WRITTEN - pitch) // 12)))


def write_for(
    document: Mapping[str, Any], notes: Sequence[Mapping[str, Any]], instrument_id: str, *, part_id: str | None = None
) -> dict[str, Any]:
    """The export document with only ``notes``, written for an instrument.

    ``writtenFor`` in the result carries what the MusicXML part needs, and
    ``octave``: how many octaves away from the recording the line will sound.
    ``part_id`` names the part when its notes alone do not say which one it is.
    """
    instrument = INSTRUMENTS.get(instrument_id)
    if instrument is None or not notes:
        raise WrittenForError("That line cannot be written for that instrument.")
    measures = document["measures"]
    octave = best_octave([note["midiNote"] for note in notes], instrument)
    up = instrument.semitones + 12 * octave
    kept = {note["id"] for note in notes}
    key, changes = document.get("keySignature"), document.get("keyChanges")
    # Without a signature the notes and chords still lie around some key.
    signatures = signature_by_bar(len(measures), spelling_key(measures, key), changes)
    moves = [_signature_fifths(item["fifths"], instrument.semitones) - item["fifths"] for item in signatures]

    def moved(signature: Mapping[str, Any]) -> dict[str, Any]:
        return {**signature, "fifths": _signature_fifths(signature["fifths"], instrument.semitones)}

    written = []
    for measure, move in zip(measures, moves):
        written.append({
            **measure,
            "notes": [
                {**_without_strings(note), "midiNote": _writable(note["midiNote"] + up)}
                for note in measure["notes"] if note["id"] in kept
            ],
            "chordSymbol": move_symbol(measure.get("chordSymbol"), move),
            **({"chordChanges": [{**change, "symbol": move_symbol(change["symbol"], move)} for change in measure["chordChanges"]]}
               if measure.get("chordChanges") else {}),
        })
    octaves = (instrument.semitones - 7 * moves[0]) // 12
    return {
        **{name: value for name, value in document.items() if name not in ("tabTunings", "tabCapo")},
        "measures": written,
        "keySignature": moved(key) if key else key,
        **({"keyChanges": [{**change, "keySignature": moved(change["keySignature"])} for change in changes]} if changes else {}),
        "writtenFor": {
            "name": instrument.name,
            "program": instrument.program,
            "clef": instrument.clef,
            # From the written notes down to the sound of the instrument.
            "chromatic": -instrument.semitones,
            "diatonic": -(4 * moves[0] + 7 * octaves),
            "octave": octave,
            "part": part_id,
        },
    }


__all__ = ["INSTRUMENTS", "WRITABLE_PARTS", "Instrument", "WrittenForError", "best_octave", "write_for"]
