"""Musician corrections applied on top of a saved draft score.

Predictions and corrections stay separate. A saved score document is never
modified; corrections are an ordered operation log (stored in SQLite by
:mod:`app.db`) that is replayed onto a detached copy whenever the corrected
score is read or exported. Targets use stable identities (raw event IDs for
notes and hits, bar indexes for chord symbols), so a log survives a rebuild of
the score. An operation whose target no longer exists, or no longer makes
sense, is reported as not applicable; it is never dropped or redirected.

Event IDs number the events of one transcription, and bars number the bars of
one grid, so a new transcription or a moved bar line gives the same number to
something else. Each stored operation therefore also keeps an ``anchor``: what
its target was in the prediction it was made on (line, pitch and time of a
note, kind and time of a drum hit, start of a bar). When the number no longer
fits the anchor, the operation follows the anchor to its new number, or is
reported as not applicable. What was written on a beat (notes, drum hits, the
drums or one line of a bar) stays with its moment in the recording also when the
song is counted in another way, see :mod:`app.recorded_places`.

Operations that were made at one press share a ``step``, and one undo takes them
all back.

Operations (schema 3):

- ``set_pitch``: ``{noteId}`` → ``midiNote`` (12–127). A tabbed note is
  re-fingered at the playable position closest to its previous fret;
- ``delete_note``: ``{noteId}``;
- ``set_note_timing``: ``{noteId}`` → ``measureIndex``, zero-based local
  ``beat``, and ``durationBeats`` (quarter-note beats, in quarter-beat steps or
  in thirds and sixths of a beat, which write triplets);
- ``set_line``: ``{noteId}`` → ``line``, another source line of the score. The
  note keeps its pitch and time and is fingered like the notes of that line. One that PopEx
  found by the sound of a phrase (:mod:`app.tune_example`) is stored with ``found``;
- ``set_tab``: ``{noteId}`` → ``string`` and ``fret`` that must sound the
  note's current pitch on its tablature instrument;
- ``set_technique``: ``{noteId}`` → ``played`` (``staccato``, ``tenuto``,
  ``accent``, ``marcato``, ``fermata``, ``trill``, ``mordent``, ``upper_mordent`` or ``turn`` on any note, ``grace`` on one that leads to another; ``tap``, ``palm_mute``, ``muted``, ``harmonic``, ``vibrato``, ``bend_half``, ``bend_full`` or
  ``None``) and ``into`` (``legato``, ``slide`` or ``None``), how a note of a
  tablature line is played and how it goes on to the next note of its string, or
  ``slur`` to the next note of its line for a note without a tablature;
- ``confirm_note``: ``{noteId}``, a doubtful note that is right as it is;
- ``leave_out_doubtful``: no target; every note that is still doubtful at that
  point of the log is left out;
- ``set_chord``: ``{measureIndex}`` → ``symbol`` (text) or ``None`` for the
  whole bar;
- ``set_bar_chords``: ``{measureIndex}`` → ``chords``, each with the
  zero-based local ``beat`` it starts on (quarter-note beats) and its
  ``symbol``; the first starts the bar;
- ``confirm_chords``: ``{measureIndex}``, a bar whose doubtful chords are right;
- ``set_key``: ``{measureIndex}`` → ``fifths`` (-7 flats to 7 sharps), the key
  signature from that bar to the next change of it;
- ``set_bar_words``: ``{measureIndex}`` → ``words`` (one line, at most 60 characters) at the
  start of that bar, or ``None`` for none;
- ``set_bar_lyrics``: ``{measureIndex}`` → ``lyrics`` (one line, at most 200 characters), a
  syllable for each note of the melody in that bar, or ``None`` for none; see :mod:`app.lyrics`;
- ``set_drum_voice``: ``{eventId, hitIndex}`` → ``broadVoice``;
- ``set_hit_stroke``: ``{eventId, hitIndex}`` → ``stroke``, ``accent``, ``ghost`` or
  ``None`` for a plain stroke;
- ``set_hit_timing``: ``{eventId, hitIndex}`` → ``measureIndex`` and
  zero-based local ``beat`` (quarter-note beats, in quarter-beat steps, thirds or sixths);
- ``delete_hit``: ``{eventId, hitIndex}``;
- ``set_bar_drums``: ``{measureIndex}`` → ``hits`` (each a zero-based local
  ``beat`` as in ``set_hit_timing`` and a ``broadVoice``, and its ``stroke`` unless plain), all the drums of that
  bar: a hit that is already there stays, any other is left out, and a missing
  one is event ``added-<operation id>``. Hits after the end of the bar are ignored;
- ``set_bar_notes``: ``{measureIndex}`` → ``line`` and ``notes`` (each a ``beat``,
  ``durationBeats`` and ``midiNote`` as in ``add_note``, and the ``string`` and ``fret``
  it is played on, if chosen), all the notes of that line that start in that bar: one
  that is already there stays, any other is left out, and a missing one is
  ``added-<operation id>.<its place in the list>``. Notes after the end of the bar are ignored;
- ``set_section_name``: ``{startMeasure}`` → ``name`` or ``None`` to clear it;
- ``start_section``: no target → ``measureIndex``, ``name`` or ``None``, and the ``label``
  letter or ``None`` for the letter of the section that is cut there;
- ``join_section``: ``{startMeasure}``, a section that goes on from the one before;
- ``add_note``: no target → ``measureIndex``, zero-based local ``beat`` and
  ``durationBeats`` (steps as in ``set_note_timing``), ``midiNote`` and ``line`` (the source
  line; one the score lacks is opened, see ``open_lines``). The note is ``added-<operation id>``;
- ``add_hit``: no target → ``measureIndex``, zero-based local ``beat``
  (quarter-beat steps) and ``broadVoice``, also for a score in which no drums were
  heard. The hit is event ``added-<operation id>``, hit index 0;
- ``reset_all``: ignore every earlier operation (itself undoable).
"""

from __future__ import annotations

import copy
import math
import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.bar_words import WORDS_KEY, clean_bar_words
from app.grace_notes import leads_to
from app.key_changes import signature_by_bar
from app.lyrics import LYRICS_KEY, clean_bar_lyrics
from app.note_model import DOUBT_WARNING
from app.recorded_places import BAR_KEYS, FoundBar, RecordedBars
from app.playing_techniques import FOR_ANY_NOTE, GRACE, SLUR, as_it_fits, next_in_line, next_on_string, set_technique, technique_of
from app.score_construction import (
    DRUM_STROKES,
    PERCUSSION_NOTATION,
    RHYTHM_GRID_UNITS,
    UNRESOLVED_PERCUSSION_VOICE,
    is_triplet_position,
    percussion_hit_counts,
    plan_score_parts,
)
from app.short_bars import beats_between, in_half_beat, is_bar_length, measure_beats, position_after, short_bars
from app.song_sections import SectionError, clean_section_name, is_section_letter, join_section, settle_sections, start_section
from app.score_sources import request_tab_instruments, tablature_line, validate_tablature_request
from app.tablature import (
    TAB_INSTRUMENTS,
    TAB_TUNINGS,
    TablatureError,
    TabInstrument,
    positions_for,
    tab_position_is_consistent,
)

# Schema 2 adds the anchors, schema 3 the steps and schema 4 the beats of an anchored bar.
# Older logs are read as schema 4 without them.
CORRECTIONS_SCHEMA_VERSION = 4
_READABLE_SCHEMA_VERSIONS = (1, 2, 3, 4)
# The same sounded event, heard again by another detector, starts this close.
_ANCHOR_SECONDS = 0.06
# A bar is the same bar while its line moved by less than this share of it.
_ANCHOR_BAR_SHARE = 0.125
# A list this long is applied, written and read in about a tenth of a second.
MAX_OPERATIONS = 10_000
_MAX_WARNINGS = 32
_OPERATION_ID = re.compile(r"[a-f0-9]{32}")
_EVENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}")
_CHORD_TEXT = re.compile(r"[A-Za-z0-9#♯♭b/+()°øΔ△∆ ,.-]{1,32}")
_STEP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
OPERATION_KINDS = frozenset(
    {"set_pitch", "delete_note", "confirm_note", "leave_out_doubtful", "set_note_timing", "set_line", "set_tab", "set_technique", "set_chord", "set_bar_chords", "confirm_chords", "set_key", "set_bar_words", "set_bar_lyrics", "set_drum_voice", "set_hit_timing", "set_hit_stroke", "delete_hit", "set_bar_drums", "set_bar_notes", "set_section_name", "start_section", "join_section", "add_note", "add_hit", "reset_all"}
)
#: What can be done with several notes at one press, and with how many.
NOTE_CHANGES = frozenset({"set_pitch", "delete_note", "confirm_note", "set_note_timing", "set_line", "set_tab", "set_technique"})
_SECTION_CHANGES = ("set_section_name", "start_section", "join_section")
MOST_TOGETHER = 500
_MOST_BAR_NOTES = 128
_PLAIN = {"played": None, "into": None}
#: Of any instrument; whether the score's own has the string is checked when the correction is applied.
_MOST_STRINGS = max(len(strings) for tunings in TAB_TUNINGS.values() for _name, strings in tunings.values())
# Source lines a note can be added to (a line must already be in the score).
NOTE_LINES = frozenset({"vocals", "bass", "other", "full_mix", "mix_melody", "mix_bass", "mix_chords"})
_MIX_LINES = ("mix_melody", "mix_bass", "mix_chords")
_STEM_LINES = ("vocals", "bass", "other")
ADDED_PREFIX = "added-"
# What is written on beats, and so follows its moment in the recording.
_ON_BEATS = frozenset({"add_note", "set_note_timing", "add_hit", "set_hit_timing", "set_bar_notes", "set_bar_drums"})
#: What a musician types at a bar, by correction: its key in the bar, and what makes it one clean line.
_BAR_TEXTS = {"set_bar_words": (WORDS_KEY, clean_bar_words), "set_bar_lyrics": (LYRICS_KEY, clean_bar_lyrics)}
_CHORDS = frozenset({"set_chord", "set_bar_chords", "confirm_chords"})
_COUNTED_DIFFERENTLY = "The song is counted differently now, and nothing can be written at that moment."
# From this score schema on it is certain that doubtful notes were marked as such.
_SCHEMA_WITH_DOUBTS = 27
# The last place in the longest bar, a sixth before its end.
_LAST_START = 11 + 7 / 8
_NO_DRUMS_YET = "This score was drafted before drums could be written; draft it again first."
_NO_TRIPLETS = "The beats of this score already divide in three, so it takes no triplets and no thirty-seconds."
_EIGHTH_DRUMS = "This score places drums on eighths; draft it again to use sixteenths and triplets."


class CorrectionError(ValueError):
    """A correction or correction log is invalid."""


def note_name(midi_note: int) -> str:
    return _STEP_NAMES[midi_note % 12] + str(midi_note // 12 - 1)


def _int(value: Any, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise CorrectionError(f"{label} is out of range.")
    return value


def _event_id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _EVENT_ID.fullmatch(value):
        raise CorrectionError(f"{label} is invalid.")
    return value


def _beat(value: Any, label: str, minimum: float, maximum: float) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not minimum <= value <= maximum or not math.isfinite(value)
            or value * 4 != round(value * 4)):
        raise CorrectionError(f"{label} must use quarter-beat steps within the supported range.")
    return float(value)


def _note_beat(value: Any, label: str, minimum: float, maximum: float) -> float:
    """Where a note starts or how long it lasts: quarters and eighths of a beat, or thirds and sixths of it."""
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not minimum - 1e-6 <= value <= maximum + 1e-6
            or abs(value * 24 - round(value * 24)) > 1e-6 or not (label == "durationBeats" or _is_place(value))):
        raise CorrectionError(f"{label} must use quarter-beat, thirty-second or triplet steps within the supported range.")
    return _on_steps(value)


def _is_place(beat: float) -> bool:
    """Whether a note can start or end there: on thirty-seconds, or on thirds or sixths of a beat."""
    return round(beat * 24) % 3 == 0 or round(beat * 24) % 4 == 0


def _on_steps(value: float) -> float:
    """The number a prediction has for the same place, so that equal places compare equal."""
    return round(value * 24) / 24


def _triplets_refused(operation: Mapping[str, Any], document: Mapping[str, Any]) -> str | None:
    """Why this score cannot take a note on finer places than sixteenths, if it cannot."""
    if all(round(operation[key] * 24) % 6 == 0 for key in ("beat", "durationBeats")):
        return None
    if document["schemaVersion"] < 12:
        return "This score was drafted before triplets and thirty-seconds could be written; draft it again first."
    if document["timing"].get("compound"):
        return _NO_TRIPLETS
    if not _is_place(operation["beat"] + operation["durationBeats"]):
        return "With that length the note would end between two steps of the beat; choose another length."
    return None


def _half_beat_refused(places: Sequence[float], document: Mapping[str, Any]) -> str | None:
    """The half beat that ends a bar such as one of 7/8 has no thirds: no written value would fill it."""
    meter = document["timing"]["beatsPerMeasure"]
    short = short_bars(document["measures"], meter)
    if any(is_triplet_position(place) and in_half_beat(place, meter, short) for place in places):
        return "That bar ends with half a beat, which has no room for a triplet."
    return None


def _hit_refused(beat: float, document: Mapping[str, Any]) -> str | None:
    """Why this score cannot take a drum hit at that place of a bar, if it cannot."""
    if document["schemaVersion"] < 19:
        return _EIGHTH_DRUMS if beat % 0.5 else None
    if round(beat * 24) % 6 and document["timing"].get("compound"):
        return _NO_TRIPLETS
    return None


def _target(value: Any, keys: frozenset[str]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != set(keys):
        raise CorrectionError("The correction target is invalid.")
    return value


def _chord(value: Any) -> str:
    if not isinstance(value, str) or not _CHORD_TEXT.fullmatch(value) or value != value.strip():
        raise CorrectionError("Chord symbols use letters, numbers and common chord marks only.")
    # Everything that moves or compares chords knows the signs of a keyboard, as the drafted names have them.
    return value.replace("♭", "b").replace("♯", "#")


def _bar_chords(value: Any) -> list[dict[str, Any]]:
    """The chords of one bar in order; a chord that is written twice in a row goes on."""
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        raise CorrectionError("Write between one and twelve chords in a bar.")
    chords: list[dict[str, Any]] = []
    last = -1.0
    for item in value:
        if not isinstance(item, Mapping) or set(item) != {"beat", "symbol"}:
            raise CorrectionError("Each chord needs its beat and its symbol.")
        beat, symbol = _beat(item["beat"], "beat", 0, 11.5), _chord(item["symbol"])
        if beat <= last or (last < 0 and beat):
            raise CorrectionError("The first chord starts the bar and the others follow in order.")
        last = beat
        if not chords or symbol != chords[-1]["symbol"]:
            chords.append({"beat": beat, "symbol": symbol})
    return chords


def _bar_drums(value: Any) -> list[dict[str, Any]]:
    """The drums of one bar: each voice at most once at a beat, in order."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or not 1 <= len(value) <= 64:
        raise CorrectionError("A bar takes between 1 and 64 drum hits.")
    slots: dict[tuple[float, str], str | None] = {}
    for item in value:
        keys = {"beat", "broadVoice"} | ({"stroke"} if isinstance(item, Mapping) and "stroke" in item else set())
        hit = _target(item, frozenset(keys))
        if not isinstance(hit["broadVoice"], str) or hit["broadVoice"] not in PERCUSSION_NOTATION:
            raise CorrectionError("The drum voice is not supported.")
        slots[(_note_beat(hit["beat"], "beat", 0, _LAST_START), hit["broadVoice"])] = _stroke(hit["stroke"]) if "stroke" in hit else None
    if len(slots) != len(value):
        raise CorrectionError("Write each drum once at a beat.")
    return [
        {"beat": beat, "broadVoice": voice, **({"stroke": slots[beat, voice]} if slots[beat, voice] else {})}
        for beat, voice in sorted(slots)
    ]


def _stroke(value: Any) -> str | None:
    if value is not None and (not isinstance(value, str) or value not in DRUM_STROKES):
        raise CorrectionError("A drum hit is plain, accented or a ghost note.")
    return value


def _technique(value: Mapping[str, Any]) -> dict[str, str | None]:
    try:
        return technique_of(value)
    except ValueError as exc:
        raise CorrectionError(str(exc)) from None


def _bar_notes(value: Any) -> list[dict[str, Any]]:
    """The notes of one line in one bar, or none: each pitch at most once at a beat, in order."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) > _MOST_BAR_NOTES:
        raise CorrectionError(f"A bar takes at most {_MOST_BAR_NOTES} notes of a line.")
    notes: dict[tuple[float, int], dict[str, Any]] = {}
    for item in value:
        if not isinstance(item, Mapping) or set(item) - {"string", "fret", "technique"} != {"beat", "durationBeats", "midiNote"} \
                or ("string" in item) != ("fret" in item):
            raise CorrectionError("Each note needs its beat, its length and its pitch.")
        note = {
            "beat": _note_beat(item["beat"], "beat", 0, _LAST_START),
            "durationBeats": _note_beat(item["durationBeats"], "durationBeats", 1 / 8, 64),
            "midiNote": _int(item["midiNote"], "midiNote", 12, 127),
        }
        if "string" in item:
            note.update(string=_int(item["string"], "string", 1, _MOST_STRINGS), fret=_int(item["fret"], "fret", 0, 24))
        if "technique" in item:
            note["technique"] = _technique(item["technique"])
        notes[(note["beat"], note["midiNote"])] = note
    if len(notes) != len(value):
        raise CorrectionError("Write each pitch once at a beat.")
    return [notes[key] for key in sorted(notes)]


def chord_text(measure: Mapping[str, Any]) -> str | None:
    """The chords of a bar as they are read out: ``C then Am``."""
    if measure.get("chordSymbol") is not None:
        return measure["chordSymbol"]
    return " then ".join(change["symbol"] for change in measure.get("chordChanges") or ()) or None


def validate_operation(value: Any) -> dict[str, Any]:
    """Return the normalized content of one operation (without id/createdAt)."""
    if not isinstance(value, Mapping):
        raise CorrectionError("A correction must be an object.")
    kind = value.get("op")
    if not isinstance(kind, str) or kind not in OPERATION_KINDS:
        raise CorrectionError("The correction type is not supported.")
    allowed = {
        "set_pitch": {"op", "target", "midiNote"},
        "delete_note": {"op", "target"},
        "confirm_note": {"op", "target"},
        "leave_out_doubtful": {"op"},
        "set_note_timing": {"op", "target", "measureIndex", "beat", "durationBeats"},
        "set_line": {"op", "target", "line"},
        "set_tab": {"op", "target", "string", "fret"},
        "set_technique": {"op", "target", "played", "into"},
        "set_chord": {"op", "target", "symbol"},
        "set_bar_chords": {"op", "target", "chords"},
        "confirm_chords": {"op", "target"},
        "set_key": {"op", "target", "fifths"},
        "set_bar_words": {"op", "target", "words"},
        "set_bar_lyrics": {"op", "target", "lyrics"},
        "set_drum_voice": {"op", "target", "broadVoice"},
        "set_hit_timing": {"op", "target", "measureIndex", "beat"},
        "set_hit_stroke": {"op", "target", "stroke"},
        "delete_hit": {"op", "target"},
        "set_bar_drums": {"op", "target", "hits"},
        "set_bar_notes": {"op", "target", "line", "notes"},
        "set_section_name": {"op", "target", "name"},
        "start_section": {"op", "measureIndex", "name", "label"},
        "join_section": {"op", "target"},
        "add_note": {"op", "measureIndex", "beat", "durationBeats", "midiNote", "line"},
        "add_hit": {"op", "measureIndex", "beat", "broadVoice"},
        "reset_all": {"op"},
    }[kind]
    if set(value) != allowed:
        raise CorrectionError("The correction has missing or unsupported fields.")
    operation: dict[str, Any] = {"op": kind}
    if kind in {"set_pitch", "delete_note", "confirm_note", "set_tab", "set_technique", "set_note_timing", "set_line"}:
        target = _target(value["target"], frozenset({"noteId"}))
        operation["target"] = {"noteId": _event_id(target["noteId"], "noteId")}
    elif kind in {"set_drum_voice", "delete_hit", "set_hit_timing", "set_hit_stroke"}:
        target = _target(value["target"], frozenset({"eventId", "hitIndex"}))
        operation["target"] = {
            "eventId": _event_id(target["eventId"], "eventId"),
            "hitIndex": _int(target["hitIndex"], "hitIndex", 0, 63),
        }
    elif kind in {"set_chord", "set_bar_chords", "confirm_chords", "set_key", "set_bar_words", "set_bar_lyrics", "set_bar_drums", "set_bar_notes"}:
        target = _target(value["target"], frozenset({"measureIndex"}))
        operation["target"] = {"measureIndex": _int(target["measureIndex"], "measureIndex", 0, 2047)}
    elif kind in {"set_section_name", "join_section"}:
        target = _target(value["target"], frozenset({"startMeasure"}))
        # Nothing comes before the first section.
        operation["target"] = {"startMeasure": _int(target["startMeasure"], "startMeasure", int(kind == "join_section"), 2047)}
    if kind == "start_section":
        operation["measureIndex"] = _int(value["measureIndex"], "measureIndex", 0, 2047)
        if value["label"] is not None and not is_section_letter(value["label"]):
            raise CorrectionError("A section letter is A to Z.")
        operation["label"] = value["label"]
    if kind in {"set_section_name", "start_section"}:
        try:
            name = clean_section_name(value["name"])
        except SectionError as exc:
            raise CorrectionError(str(exc)) from None
        if value["name"] is not None and name != value["name"]:
            raise CorrectionError("Send the section name without extra spaces.")
        operation["name"] = name
    if kind == "set_pitch":
        operation["midiNote"] = _int(value["midiNote"], "midiNote", 12, 127)
    elif kind == "set_note_timing":
        operation["measureIndex"] = _int(value["measureIndex"], "measureIndex", 0, 2047)
        operation["beat"] = _note_beat(value["beat"], "beat", 0, _LAST_START)
        operation["durationBeats"] = _note_beat(value["durationBeats"], "durationBeats", 1 / 8, 4096)
    elif kind == "set_hit_timing":
        operation["measureIndex"] = _int(value["measureIndex"], "measureIndex", 0, 2047)
        beat = _note_beat(value["beat"], "beat", 0, _LAST_START)
        operation["beat"] = beat
    elif kind == "add_note":
        operation["measureIndex"] = _int(value["measureIndex"], "measureIndex", 0, 2047)
        operation["beat"] = _note_beat(value["beat"], "beat", 0, _LAST_START)
        operation["durationBeats"] = _note_beat(value["durationBeats"], "durationBeats", 1 / 8, 64)
        operation["midiNote"] = _int(value["midiNote"], "midiNote", 12, 127)
        if not isinstance(value["line"], str) or value["line"] not in NOTE_LINES:
            raise CorrectionError("The score line is not supported.")
        operation["line"] = value["line"]
    elif kind == "set_line":
        if not isinstance(value["line"], str) or value["line"] not in NOTE_LINES:
            raise CorrectionError("The score line is not supported.")
        operation["line"] = value["line"]
    elif kind == "add_hit":
        operation["measureIndex"] = _int(value["measureIndex"], "measureIndex", 0, 2047)
        beat = _note_beat(value["beat"], "beat", 0, _LAST_START)
        operation["beat"] = beat
        if not isinstance(value["broadVoice"], str) or value["broadVoice"] not in PERCUSSION_NOTATION:
            raise CorrectionError("The drum voice is not supported.")
        operation["broadVoice"] = value["broadVoice"]
    elif kind == "set_tab":
        operation["string"] = _int(value["string"], "string", 1, _MOST_STRINGS)
        operation["fret"] = _int(value["fret"], "fret", 0, 24)
    elif kind == "set_technique":
        operation.update(_technique({"played": value["played"], "into": value["into"]}))
    elif kind == "set_chord":
        operation["symbol"] = None if value["symbol"] is None else _chord(value["symbol"])
    elif kind == "set_bar_chords":
        operation["chords"] = _bar_chords(value["chords"])
    elif kind == "set_hit_stroke":
        operation["stroke"] = _stroke(value["stroke"])
    elif kind == "set_bar_drums":
        operation["hits"] = _bar_drums(value["hits"])
    elif kind == "set_bar_notes":
        if not isinstance(value["line"], str) or value["line"] not in NOTE_LINES:
            raise CorrectionError("The score line is not supported.")
        operation["line"] = value["line"]
        operation["notes"] = _bar_notes(value["notes"])
    elif kind == "set_key":
        operation["fifths"] = _int(value["fifths"], "fifths", -7, 7)
    elif kind in _BAR_TEXTS:
        key, clean = _BAR_TEXTS[kind]
        try:
            operation[key] = clean(value[key])
        except ValueError as exc:
            raise CorrectionError(str(exc)) from None
        if value[key] != operation[key]:
            raise CorrectionError("Send the words without extra spaces.")
    elif kind == "set_drum_voice":
        if not isinstance(value["broadVoice"], str) or value["broadVoice"] not in PERCUSSION_NOTATION:
            raise CorrectionError("The drum voice is not supported.")
        operation["broadVoice"] = value["broadVoice"]
    return operation


def new_operation(value: Any, *, now: str | None = None) -> dict[str, Any]:
    operation = validate_operation(value)
    operation["id"] = uuid4().hex
    operation["createdAt"] = now or datetime.now(timezone.utc).isoformat()
    return operation


def new_step(values: Iterable[Any], *, found: Iterable[Any] = ()) -> list[dict[str, Any]]:
    """Operations that are made, undone and redone together; those ``found`` are PopEx's, not the musician's."""
    step, now = uuid4().hex, datetime.now(timezone.utc).isoformat()
    return [
        *({**new_operation(value, now=now), "step": step} for value in values),
        *({**new_operation(value, now=now), "step": step, "found": True} for value in found),
    ]


def lines_by_hand(document: Mapping[str, Any], operations: Sequence[Mapping[str, Any]]) -> dict[str, tuple[str, bool]]:
    """The line each moved note of the draft was last put in, and whether PopEx found it there."""
    prediction, moved = _Prediction(document), {}
    for stored in active_operations(operations):
        if stored["op"] == "set_line":
            operation, lost = prediction.follow(stored)
            if lost is None:
                moved[operation["target"]["noteId"]] = operation["line"], "found" in stored
    return moved


def correction_step(values: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One press for several notes, for one voice of several drum hits, or for the drums, one line or the lyrics of several bars."""
    whole = next((item["op"] for item in values if item.get("op") in ("set_bar_drums", "set_bar_notes", "set_bar_lyrics")), None)
    if whole:
        if len(values) > MOST_TOGETHER:
            raise CorrectionError(f"Choose at most {MOST_TOGETHER} bars.")
        if any(item.get("op") != whole or item.get("line") != values[0].get("line") for item in values):
            raise CorrectionError("Only the drums, only one line, or only the lyrics of several bars can be written together.")
        operations = new_step(values)
        if len({item["target"]["measureIndex"] for item in operations}) != len(operations):
            raise CorrectionError("Write each bar once.")
        return operations
    if any(item.get("op") in _SECTION_CHANGES for item in values):
        if len(values) > MOST_TOGETHER or any(item.get("op") not in _SECTION_CHANGES for item in values):
            raise CorrectionError("Only the sections of a song can be written together.")
        return new_step(values)
    if not any(item.get("op") == "set_drum_voice" for item in values):
        return note_step(values)
    if len(values) > MOST_TOGETHER:
        raise CorrectionError(f"Choose at most {MOST_TOGETHER} drum hits.")
    if any(item.get("op") != "set_drum_voice" for item in values):
        raise CorrectionError("Only drum voices can be changed in this group.")
    operations = new_step(values)
    if len({item["broadVoice"] for item in operations}) != 1:
        raise CorrectionError("Choose one drum voice for the selected hits.")
    targets = [item["target"] for item in operations]
    if len({(target["eventId"], target["hitIndex"]) for target in targets}) != len(targets):
        raise CorrectionError("Change each hit once.")
    return operations


def note_step(values: Sequence[Any]) -> list[dict[str, Any]]:
    """One change for each of several notes, made, undone and redone together."""
    operations = new_step(values)
    if not 1 <= len(operations) <= MOST_TOGETHER:
        raise CorrectionError(f"Choose between 1 and {MOST_TOGETHER} notes.")
    if any(operation["op"] not in NOTE_CHANGES for operation in operations):
        raise CorrectionError("Only notes can be changed together.")
    if len({operation["target"]["noteId"] for operation in operations}) != len(operations):
        raise CorrectionError("Change each note once.")
    return operations


def copied_chords(measure: Mapping[str, Any], bar: int) -> dict[str, Any]:
    """The operation that writes the chords of ``measure`` in another bar."""
    target = {"measureIndex": bar}
    if measure.get("chordSymbol") is None and measure.get("chordChanges"):
        return {"op": "set_bar_chords", "target": target, "chords": copy.deepcopy(measure["chordChanges"])}
    return {"op": "set_chord", "target": target, "symbol": measure.get("chordSymbol")}


def steps(operations: Sequence[Mapping[str, Any]]) -> list[int]:
    """How many operations each press made, in order."""
    counts: list[int] = []
    last = None
    for operation in operations:
        step = operation.get("step")
        if step is not None and step == last:
            counts[-1] += 1
        else:
            counts.append(1)
        last = step
    return counts


def _stored_operation(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise CorrectionError("A stored correction is invalid.")
    content = {key: item for key, item in value.items() if key not in {"id", "createdAt", "anchor", "step", "found"}}
    operation = validate_operation(content)
    if not isinstance(value.get("id"), str) or not _OPERATION_ID.fullmatch(value["id"]):
        raise CorrectionError("A stored correction ID is invalid.")
    created = value.get("createdAt")
    if not isinstance(created, str) or not 0 < len(created) <= 64:
        raise CorrectionError("A stored correction time is invalid.")
    operation["id"] = value["id"]
    operation["createdAt"] = created
    if "anchor" in value:
        operation["anchor"] = _stored_anchor(value["anchor"])
    if "step" in value:
        if not isinstance(value["step"], str) or not _OPERATION_ID.fullmatch(value["step"]):
            raise CorrectionError("A stored correction step is invalid.")
        operation["step"] = value["step"]
    if "found" in value:
        if value["found"] is not True or operation["op"] != "set_line":
            raise CorrectionError("A stored correction is invalid.")
        operation["found"] = True
    return operation


def _stored_anchor(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping) or not value or not set(value) <= {"note", "hit", "barSeconds", *BAR_KEYS}:
        raise CorrectionError("A stored correction anchor is invalid.")
    anchor: dict[str, Any] = {}
    if "note" in value:
        note = value["note"]
        if not isinstance(note, Mapping) or set(note) != {"line", "midiNote", "seconds"}:
            raise CorrectionError("A stored correction anchor is invalid.")
        anchor["note"] = {
            "line": _token(note["line"]),
            "midiNote": _int(note["midiNote"], "midiNote", 0, 127),
            "seconds": _seconds(note["seconds"]),
        }
    if "hit" in value:
        hit = value["hit"]
        if not isinstance(hit, Mapping) or set(hit) != {"kind", "seconds"}:
            raise CorrectionError("A stored correction anchor is invalid.")
        anchor["hit"] = {"kind": _token(hit["kind"]), "seconds": _seconds(hit["seconds"])}
    if "barSeconds" in value:
        anchor["barSeconds"] = _seconds(value["barSeconds"])
    if given := [key for key in BAR_KEYS if key in value]:
        if len(given) != len(BAR_KEYS) or "barSeconds" not in value:
            raise CorrectionError("A stored correction anchor is invalid.")
        beats = value["barBeats"]
        if not is_bar_length(beats) or beats > 12 or not 0 < _seconds(value["beatSeconds"]) <= 60:
            raise CorrectionError("A stored correction anchor is invalid.")
        anchor.update(barEndSeconds=_seconds(value["barEndSeconds"]), beatSeconds=float(value["beatSeconds"]), barBeats=beats)
    return anchor


def _token(value: Any) -> str:
    if not isinstance(value, str) or not 0 < len(value) <= 128 or not value.isprintable():
        raise CorrectionError("A stored correction anchor is invalid.")
    return value


def _seconds(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 36_000:
        raise CorrectionError("A stored correction anchor is invalid.")
    return float(value)


def _in_time(events: Mapping[Any, Mapping[str, Any]]) -> tuple[list[float], list[Any]]:
    keys = sorted(events, key=lambda key: events[key]["seconds"])
    return [events[key]["seconds"] for key in keys], keys


class _Prediction:
    """Finds what operations point at in one saved score, by number or by anchor."""

    def __init__(self, document: Mapping[str, Any]) -> None:
        self.notes: dict[str, dict[str, Any]] = {}
        self.hits: dict[tuple[str, int], dict[str, Any]] = {}
        self.bars = [
            (float(measure["startSeconds"]), float(measure["endSeconds"])) for measure in document["measures"]
        ]
        self.recorded = RecordedBars(document)
        for measure in document["measures"]:
            for note in measure["notes"]:
                self.notes[note["id"]] = {
                    "line": note.get("sourceKind") or "unassigned",
                    "midiNote": note["midiNote"],
                    "seconds": round(float(note["startSeconds"]), 4),
                }
            for hit in measure.get("percussionHits", ()):
                self.hits[(hit["eventId"], hit["hitIndex"])] = {
                    "kind": hit["rawKind"],
                    "seconds": round(float(hit["rawTimeSeconds"]), 4),
                }
        self._notes_in_time, self._hits_in_time = _in_time(self.notes), _in_time(self.hits)

    def anchor(self, operation: Mapping[str, Any]) -> dict[str, Any] | None:
        """Describe the operation's targets, or ``None`` when it has none here."""
        target = operation.get("target", {})
        anchor: dict[str, Any] = {}
        if target.get("noteId") in self.notes:
            anchor["note"] = dict(self.notes[target["noteId"]])
        if (target.get("eventId"), target.get("hitIndex")) in self.hits:
            anchor["hit"] = dict(self.hits[(target["eventId"], target["hitIndex"])])
        bar = _bar_of(operation)
        if bar is not None and bar < len(self.bars):
            anchor["barSeconds"] = round(max(0.0, self.bars[bar][0]), 4)
            anchor.update(self.recorded.describe(bar))
        return anchor or None

    def with_beats(self, operation: Mapping[str, Any]) -> Mapping[str, Any]:
        """An older anchor that still fits its bar, with the beats of that bar."""
        anchor, bar = operation["anchor"], _bar_of(operation)
        if "barSeconds" not in anchor or "barBeats" in anchor or not 0 <= bar < len(self.bars):
            return anchor
        if abs(max(0.0, self.bars[bar][0]) - anchor["barSeconds"]) > 0.001:
            return anchor
        return {**anchor, **self.recorded.describe(bar)}

    def follow(self, operation: Mapping[str, Any]) -> tuple[Mapping[str, Any], str | None]:
        """Return the operation with today's numbers, or the reason it has none."""
        anchor = operation.get("anchor")
        if not anchor:
            return operation, None
        moved = {**operation, "target": dict(operation["target"])} if "target" in operation else dict(operation)
        if "note" in anchor:
            found = self._nearest(self.notes, self._notes_in_time, operation["target"]["noteId"], anchor["note"])
            if found is None:
                return operation, "The note is not in this score."
            moved["target"]["noteId"] = found
        if "hit" in anchor:
            target = operation["target"]
            found = self._nearest(self.hits, self._hits_in_time, (target["eventId"], target["hitIndex"]), anchor["hit"])
            if found is None:
                return operation, "The drum hit is not in this score."
            moved["target"].update(eventId=found[0], hitIndex=found[1])
        if "barBeats" in anchor and operation["op"] in _ON_BEATS:
            found_bar = self.recorded.find(anchor)
            if found_bar is None or not _write_again(moved, found_bar, self.recorded.meter):
                return operation, _COUNTED_DIFFERENTLY
        elif "barBeats" in anchor and operation["op"] in _CHORDS:
            found_bar = self.recorded.find(anchor)
            if found_bar is None or not _chords_again(moved, found_bar, self.recorded):
                return operation, _COUNTED_DIFFERENTLY
        elif "barSeconds" in anchor:
            bar = self.recorded.nearest(anchor) if "barBeats" in anchor else self._bar_at(_bar_of(operation), anchor["barSeconds"])
            if bar is None:
                return operation, "The bar lines moved, so that bar is not in this score."
            if "startMeasure" in moved.get("target", {}):
                moved["target"]["startMeasure"] = bar
            elif "measureIndex" in moved.get("target", {}):
                moved["target"]["measureIndex"] = bar
            else:
                moved["measureIndex"] = bar
        return moved, None

    @staticmethod
    def _nearest(
        events: Mapping[Any, Mapping[str, Any]], in_time: tuple[list[float], list[Any]], own: Any, anchor: Mapping[str, Any]
    ) -> Any:
        def distance(key: Any) -> float:
            return abs(events[key]["seconds"] - anchor["seconds"])

        # Only the events around the anchored moment are looked at: a long song has thousands.
        times, keys = in_time
        first = bisect_left(times, anchor["seconds"] - 2 * _ANCHOR_SECONDS)
        last = bisect_right(times, anchor["seconds"] + 2 * _ANCHOR_SECONDS)
        matches = [
            key
            for key in keys[first:last]
            if distance(key) <= _ANCHOR_SECONDS
            and all(events[key][name] == value for name, value in anchor.items() if name != "seconds")
        ]
        return min(matches, key=lambda key: (distance(key), key != own, key), default=None)

    def _bar_at(self, own: int | None, seconds: float) -> int | None:
        def distance(bar: int) -> float:
            return abs(max(0.0, self.bars[bar][0]) - seconds)

        matches = [
            bar
            for bar, (start, end) in enumerate(self.bars)
            if distance(bar) <= _ANCHOR_BAR_SHARE * (end - start)
        ]
        return min(matches, key=lambda bar: (distance(bar), bar != own), default=None)


def _write_again(operation: dict[str, Any], found: FoundBar, meter: int) -> bool:
    """Put what was written on beats of an older bar on the beats of this score; ``False`` if one of them is none."""
    kind = operation["op"]
    if kind not in ("set_bar_notes", "set_bar_drums"):
        place = found.place(operation["beat"])
        if place is None:
            return False
        operation["measureIndex"], operation["beat"] = place
        if "durationBeats" in operation:
            operation["durationBeats"] = found.length(place[1], operation["durationBeats"])
        return True
    if found.same is not None:
        operation["target"]["measureIndex"] = found.same
        return True
    first, last = found.place(0.0), found.place(found.beats)
    if first is None or last is None and not found.ends_the_song:
        return False
    written = []
    key = "notes" if kind == "set_bar_notes" else "hits"
    for number, item in enumerate(operation[key]):
        if item["beat"] >= found.beats:
            continue
        place = found.place(item["beat"])
        if place is None:
            return False
        moved = {**item, "beat": place[1]}
        if "durationBeats" in item:
            moved["durationBeats"] = found.length(place[1], item["durationBeats"])
        written.append((number, place[0], moved))
    operation["target"]["measureIndex"] = first[0]
    # Until the bar that the last beat was followed by, or the end of the song.
    operation["written"] = {
        "from": first[0] * meter + first[1],
        "to": last[0] * meter + last[1] if last else math.inf,
        key: written,
    }
    return True


def _chords_again(operation: dict[str, Any], found: FoundBar, recorded: RecordedBars) -> bool:
    """Put the chords of an older bar on the bars that now hold its moment; ``False`` if one starts on no place."""
    if found.same is not None:
        operation["target"]["measureIndex"] = found.same
        return True
    meter = recorded.meter
    chords = operation.get("chords") or [{"beat": 0.0, "symbol": operation.get("symbol")}]
    places = [found.place(chord["beat"]) for chord in chords if chord["beat"] < found.beats]
    last = found.place(found.beats)
    if None in places or last is None and not found.ends_the_song:
        return False
    starts = [bar * meter + beat for bar, beat in places]
    end = last[0] * meter + last[1] if last else float(len(recorded.lengths) * meter)
    pieces: dict[int, list[tuple[float, float, str | None]]] = {}
    for start, until, chord in zip(starts, [*starts[1:], end], chords):
        for bar in range(int(start // meter), math.ceil(until / meter)):
            first, stop = max(start - bar * meter, 0.0), min(until - bar * meter, float(recorded.lengths[bar]))
            if first < stop:
                pieces.setdefault(bar, []).append((first, stop, chord["symbol"]))
    if operation["op"] == "confirm_chords":
        # Only a bar that was heard as a whole has been checked.
        bars = [bar for bar, parts in pieces.items() if parts[0][0] == 0 and parts[-1][1] == recorded.lengths[bar]]
        if not bars:
            return False
        operation["bars"] = bars
    else:
        operation["pieces"] = pieces
    operation["target"]["measureIndex"] = int(starts[0] // meter)
    return True


def _with_pieces(measure: Mapping[str, Any], beats: float, pieces: Sequence[tuple[float, float, str | None]]) -> list[dict[str, Any]]:
    """The chords of a bar after a part of it was written: the rest keeps what it had."""
    had = measure.get("chordChanges") or [{"beat": 0.0, "symbol": measure.get("chordSymbol")}]
    first, stop = pieces[0][0], pieces[-1][1]
    parts = [(chord["beat"], chord["symbol"]) for chord in had if chord["beat"] < first]
    parts += [(start, symbol) for start, _until, symbol in pieces]
    if stop < beats:
        parts.append((stop, next(chord["symbol"] for chord in reversed(had) if chord["beat"] <= stop)))
        parts += [(chord["beat"], chord["symbol"]) for chord in had if chord["beat"] > stop]
    lengths = [until - start for (start, _), until in zip(parts, [*(start for start, _ in parts[1:]), beats])]
    empty = sum(length for length, (_, symbol) in zip(lengths, parts) if symbol is None)
    if empty * 2 > beats and not any(symbol for _start, _until, symbol in pieces):
        return [{"beat": 0.0, "symbol": None}]
    # A bar cannot say that a part of it has no chord, so the one beside it goes on there.
    chords: list[dict[str, Any]] = []
    for start, symbol in parts:
        if symbol is not None and (not chords or symbol != chords[-1]["symbol"]):
            chords.append({"beat": float(start) if chords else 0.0, "symbol": symbol})
    return chords or [{"beat": 0.0, "symbol": None}]


def _written_in(operation: Mapping[str, Any], key: str, measures: Sequence[Mapping[str, Any]], meter: int) -> tuple[
    float, float, list[tuple[int, int, Mapping[str, Any]]]
]:
    """The stretch of the score that a whole bar was written for, and each item of it with its number and bar."""
    if "written" in operation:
        written = operation["written"]
        return written["from"], written["to"], written[key]
    index = operation["target"]["measureIndex"]
    here = [(number, index, item) for number, item in enumerate(operation[key]) if item["beat"] < measure_beats(measures[index], meter)]
    return index * meter, (index + 1) * meter, here


def _bars_between(measures: Sequence[dict[str, Any]], meter: int, start: float, end: float) -> Sequence[dict[str, Any]]:
    return measures[int(start // meter): math.ceil(min(end, len(measures) * meter) / meter)]


def _bar_of(operation: Mapping[str, Any]) -> int | None:
    target = operation.get("target", {})
    for value in (target.get("measureIndex"), target.get("startMeasure"), operation.get("measureIndex")):
        if value is not None:
            return value
    return None


def anchor_operations(
    document: Mapping[str, Any],
    operations: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Give operations without an anchor, or without the beats of its bar, one from the score they were made on."""
    prediction = _Prediction(document)
    result = []
    for operation in operations:
        anchored = dict(operation)
        if "anchor" not in anchored and (anchor := prediction.anchor(anchored)) is not None:
            anchored["anchor"] = anchor
        elif "anchor" in anchored:
            anchored["anchor"] = prediction.with_beats(anchored)
        result.append(anchored)
    return result


def is_anchored(operation: Mapping[str, Any]) -> bool:
    """Whether an operation says all about its target that :func:`anchor_operations` could."""
    anchor = operation.get("anchor", {})
    return operation["op"] == "reset_all" or bool(anchor) and ("barSeconds" not in anchor or "barBeats" in anchor)


def empty_log() -> dict[str, Any]:
    return {"schemaVersion": CORRECTIONS_SCHEMA_VERSION, "revision": 0, "operations": [], "redo": []}


def validate_log(value: Any) -> dict[str, Any]:
    """Validate a stored correction log and return a detached copy."""
    if not isinstance(value, Mapping) or set(value) != {"schemaVersion", "revision", "operations", "redo"}:
        raise CorrectionError("The correction log is malformed.")
    if value["schemaVersion"] not in _READABLE_SCHEMA_VERSIONS or type(value["schemaVersion"]) is not int:
        raise CorrectionError("The correction log schema is unsupported.")
    revision = _int(value["revision"], "revision", 0, 10**9)
    for key in ("operations", "redo"):
        if not isinstance(value[key], list) or len(value[key]) > MAX_OPERATIONS + 1:  # one more for a reset
            raise CorrectionError("The correction log is too long.")
    operations = [_stored_operation(item) for item in value["operations"]]
    redo = [_stored_operation(item) for item in value["redo"]]
    ids = [item["id"] for item in operations + redo]
    if len(ids) != len(set(ids)):
        raise CorrectionError("The correction log repeats an operation.")
    return {"schemaVersion": CORRECTIONS_SCHEMA_VERSION, "revision": revision, "operations": operations, "redo": redo}


def active_operations(operations: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Return operations after the most recent ``reset_all``."""
    start = 0
    for index, operation in enumerate(operations):
        if operation["op"] == "reset_all":
            start = index + 1
    return list(operations[start:])


def with_room(operations: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]] | None:
    """The corrections as they can be kept, or ``None`` when they are too many.

    A reset always fits. What came before a reset is kept to undo it, and is
    only let go when a later correction needs the room.
    """
    if len(operations) <= MAX_OPERATIONS or (
        len(operations) == MAX_OPERATIONS + 1 and operations[-1]["op"] == "reset_all"
    ):
        return list(operations)
    active = active_operations(operations)
    return active if len(active) <= MAX_OPERATIONS else None


def _tab_counts_template() -> dict[str, int]:
    return {"noteCount": 0, "assignedCount": 0, "outOfRangeCount": 0, "unplayableCount": 0}


def _document_tab_instruments(document: Mapping[str, Any]) -> dict[str, TabInstrument]:
    """The score's fretted instruments in the tunings its tablature was fingered in."""
    tablature = document.get("tablature")
    request = tablature.get("request") if isinstance(tablature, Mapping) else None
    try:
        return request_tab_instruments(validate_tablature_request(request)) if request else dict(TAB_INSTRUMENTS)
    except (ValueError, TablatureError):
        return dict(TAB_INSTRUMENTS)


def _refinger(
    note: dict[str, Any],
    measure_notes: Sequence[Mapping[str, Any]],
    instruments: Mapping[str, TabInstrument] | None = None,
) -> None:
    tab = note.get("tab")
    if not tab:
        return
    instrument = (instruments or TAB_INSTRUMENTS)[tab["instrument"]]
    busy = {
        other["tab"]["string"]
        for other in measure_notes
        if other is not note
        and other.get("tab")
        and other["tab"]["instrument"] == tab["instrument"]
        and other["tab"]["status"] == "assigned"
        and other["quantizedBeat"] == note["quantizedBeat"]
    }
    options = [option for option in positions_for(note["midiNote"], instrument) if option[0] not in busy]
    if not options:
        note["tab"] = {"instrument": tab["instrument"], "status": "out_of_range"
                       if not positions_for(note["midiNote"], instrument) else "unplayable",
                       "string": None, "fret": None}
        return
    previous = tab["fret"] if tab["status"] == "assigned" else 0
    string, fret = min(options, key=lambda item: (abs(item[1] - previous), item[1], item[0]))
    note["tab"] = {"instrument": tab["instrument"], "status": "assigned", "string": string, "fret": fret}


def _set_key(tonality: dict[str, Any], count: int, index: int, fifths: int) -> bool:
    """Write one key signature from bar ``index`` to the next change; ``False`` without one before it.

    The musician says how many sharps or flats there are, not which note is home.
    """
    if index and tonality["keySignature"] is None:
        return False
    changes = tonality["keyChanges"]
    bars = signature_by_bar(count, tonality["keySignature"], changes)
    names = {change["startMeasure"]: change for change in changes}
    end = min((start for start in names if start > index), default=count)
    chosen = {"fifths": fifths, "mode": "none"}
    # The same signature as before keeps the mode it was heard in.
    bars[index:end] = [old if old is not None and old["fifths"] == fifths else chosen for old in bars[index:end]]
    tonality["keySignature"], tonality["chosenKey"] = bars[0], True
    written = []
    for start in range(1, count):
        if bars[start]["fifths"] == bars[start - 1]["fifths"]:
            bars[start] = bars[start - 1]
            continue
        heard = names.get(start)
        kept = heard is not None and heard["keySignature"] == bars[start]
        written.append(heard if kept else {"startMeasure": start, "keySignature": bars[start], "displayName": None})
    tonality["keyChanges"] = written
    return True


def apply_corrections(
    document: Mapping[str, Any],
    operations: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Replay ``operations`` onto a detached copy of a saved score document.

    Returns ``(corrected document, review report)``. The input is not changed.
    """
    corrected = copy.deepcopy(dict(document))
    measures = corrected["measures"]
    tab_instruments = _document_tab_instruments(corrected)
    schema = corrected["schemaVersion"]
    notes: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    hits: dict[tuple[str, int], tuple[dict[str, Any], dict[str, Any]]] = {}
    for measure in measures:
        for note in measure["notes"]:
            notes[note["id"]] = (measure, note)
        for hit in measure.get("percussionHits", ()):
            hits[(hit["eventId"], hit["hitIndex"])] = (measure, hit)

    report: dict[str, Any] = {
        "applied": [],
        "notApplicable": [],
        "notes": {},
        "checkedNotes": [],
        "checkedBars": [],
        "chords": {},
        "hits": {},
        "hitTiming": {},
        "deletedNotes": [],
        "deletedHits": [],
        "sections": {},
        "sectionStarts": {"added": [], "leftOut": []},
        "keys": [],
        "addedNotes": [],
        "addedHits": [],
    }
    edited_hits: set[tuple[str, int]] = set()
    sections = corrected.get("sections")

    def skip(operation: Mapping[str, Any], reason: str) -> None:
        report["notApplicable"].append({"id": operation["id"], "op": operation["op"], "reason": reason})

    def remember_note(note: dict[str, Any]) -> None:
        # Whoever changes a note has checked it.
        note["sourceWarnings"] = [text for text in note.get("sourceWarnings", ()) if text != DOUBT_WARNING]
        report["notes"].setdefault(
            note["id"],
            {"midiNote": note["midiNote"], "noteName": note["noteName"], "tab": copy.deepcopy(note.get("tab")),
             "quantizedBeat": note["quantizedBeat"],
             "quantizedDurationBeats": note["quantizedDurationBeats"],
             "line": note.get("sourceKind"), **({"technique": dict(note["technique"])} if "technique" in note else {})},
        )

    def leave_out(measure: dict[str, Any], note: dict[str, Any]) -> None:
        remember_note(note)
        measure["notes"].remove(note)
        del notes[note["id"]]
        report["deletedNotes"].append(
            {
                "id": note["id"],
                "measureIndex": measure["measureIndex"],
                "noteName": report["notes"][note["id"]]["noteName"],
                "quantizedBeat": note["quantizedBeat"],
            }
        )

    def leave_out_hit(measure: dict[str, Any], hit: dict[str, Any]) -> None:
        key = (hit["eventId"], hit["hitIndex"])
        report["hits"].setdefault(f"{key[0]}#{key[1]}", hit["broadVoice"])
        measure["percussionHits"].remove(hit)
        del hits[key]
        report["deletedHits"].append(
            {
                "eventId": key[0],
                "hitIndex": key[1],
                "measureIndex": measure["measureIndex"],
                "broadVoice": report["hits"][f"{key[0]}#{key[1]}"],
                "quantizedBeat": hit["quantizedBeat"],
            }
        )

    def set_stroke(hit: dict[str, Any], stroke: str | None) -> None:
        if stroke is None:
            hit.pop("stroke", None)
        else:
            hit["stroke"] = stroke

    def add_hit(operation: Mapping[str, Any], place: int, index: int, local_beat: float, voice: str, stroke: str | None = None) -> None:
        meter = corrected["timing"]["beatsPerMeasure"]
        beat = _on_steps(index * meter + local_beat)
        key = (ADDED_PREFIX + operation["id"], place)
        hit = {
            "eventId": key[0],
            "hitIndex": place,
            "sourceKind": "musician",
            "rawKind": "added",
            "broadVoice": voice,
            "resolved": voice != UNRESOLVED_PERCUSSION_VOICE,
            "rawTimeSeconds": max(0.0, _seconds_at(measures, meter, beat)),
            "rawBeat": beat,
            "quantizedBeat": beat,
            "quantizationShiftSeconds": 0.0,
            "strength": 1.0,
            "confidence": 1.0,
            "interpretationPlacement": None,
            "notation": "notated",
        }
        set_stroke(hit, stroke)
        measures[index]["percussionHits"].append(hit)
        hits[key] = (measures[index], hit)
        edited_hits.add(key)
        report["addedHits"].append(f"{key[0]}#{place}")

    prediction = _Prediction(document)
    followed = [(stored, *prediction.follow(stored)) for stored in active_operations(operations)]
    rewritten: dict[tuple[Any, str], list[tuple[float, float]]] = {}
    for stored, operation, lost in followed:
        if lost is None and operation["op"] == "set_bar_notes" and "step" in operation \
                and operation["target"]["measureIndex"] < len(measures):
            stretch = _written_in(operation, "notes", measures, corrected["timing"]["beatsPerMeasure"])[:2]
            rewritten.setdefault((operation["step"], operation["line"]), []).append(stretch)
    for stored, operation, lost in followed:
        if lost is not None:
            skip(stored, lost)
            continue
        kind = operation["op"]
        target = operation.get("target", {})
        if kind == "leave_out_doubtful":
            doubtful = [(measure, note) for measure, note in notes.values() if DOUBT_WARNING in note.get("sourceWarnings", ())]
            if not doubtful and schema < _SCHEMA_WITH_DOUBTS:
                skip(operation, "This score was drafted before its doubtful notes were known; draft it again first.")
                continue
            for measure, note in doubtful:
                leave_out(measure, note)
            report["applied"].append(operation["id"])
            continue
        if kind in {"set_pitch", "delete_note", "confirm_note", "set_tab", "set_technique", "set_note_timing", "set_line"}:
            located = notes.get(target["noteId"])
            if located is None:
                skip(operation, "The note is not in this score.")
                continue
            measure, note = located
            if kind == "confirm_note":
                note["sourceWarnings"] = [text for text in note.get("sourceWarnings", ()) if text != DOUBT_WARNING]
                if note["id"] not in report["checkedNotes"]:
                    report["checkedNotes"].append(note["id"])
            elif kind == "delete_note":
                leave_out(measure, note)
            elif kind == "set_pitch":
                remember_note(note)
                note["midiNote"] = operation["midiNote"]
                note["noteName"] = note_name(operation["midiNote"])
                _refinger(note, measure["notes"], tab_instruments)
            elif kind == "set_line":
                line = operation["line"]
                if line not in _score_lines(corrected) and not _open_line(corrected, line):
                    skip(operation, "That line is not in this score.")
                    continue
                remember_note(note)
                _join_line(note, line, [other for _bar, other in notes.values() if other is not note], tab_instruments, corrected)
            elif kind == "set_note_timing":
                refused = _triplets_refused(operation, corrected)
                if refused:
                    skip(operation, refused)
                    continue
                meter = corrected["timing"]["beatsPerMeasure"]
                index = operation["measureIndex"]
                start = _on_steps(index * meter + operation["beat"])
                end = _on_steps(position_after(start, operation["durationBeats"], meter, short_bars(measures, meter)))
                if (
                    index >= len(measures)
                    or operation["beat"] >= measure_beats(measures[index], meter)
                    or end > len(measures) * meter
                ):
                    skip(operation, "The timing is outside the saved score's bars.")
                    continue
                if refused := _half_beat_refused((start, end), corrected):
                    skip(operation, refused)
                    continue
                # Never turn a correction into an impossible same-string hold.
                # Do not silently re-finger other musician choices to fit it.
                tab = note.get("tab")
                if tab and tab["status"] == "assigned" and any(
                    other is not note and other.get("tab")
                    and other["tab"]["status"] == "assigned"
                    and (other["tab"]["instrument"], other["tab"]["string"]) == (tab["instrument"], tab["string"])
                    and start < other["quantizedEndBeat"] and end > other["quantizedBeat"]
                    for _other_measure, other in notes.values()
                ):
                    skip(operation, "That timing overlaps another note on the same tablature string.")
                    continue
                remember_note(note)
                measure["notes"].remove(note)
                destination = measures[index]
                destination["notes"].append(note)
                notes[note["id"]] = (destination, note)
                note.update(quantizedBeat=start, quantizedEndBeat=end,
                            quantizedDurationBeats=operation["durationBeats"], lengthSet=True)
                before = report["notes"][note["id"]]
                if (start, operation["durationBeats"]) == (before["quantizedBeat"], before["quantizedDurationBeats"]):
                    del note["lengthSet"]  # back to the prediction
                # Raw seconds/beats and original quantization evidence stay
                # unchanged; the operation and report explain the new placement.
            elif kind == "set_technique":
                others = [other for _bar, other in notes.values()] if operation["into"] or operation["played"] == GRACE else []
                asked, technique = {name: operation[name] for name in _PLAIN}, as_it_fits(operation, note)
                if technique["into"] not in (None, asked["into"]) and (next_on_string if note.get("tab") else next_in_line)(note, others) is None:
                    technique["into"] = None  # written for other strings, or for none: what still fits is kept
                if asked != technique == _PLAIN:
                    skip(operation, "That slur has no hammer-on or pull-off on these strings." if note.get("tab") else "The note is not on a tablature line.")
                    continue
                if operation["played"] == GRACE and leads_to(note, others) is None:
                    skip(operation, "No other note of its line starts within half a beat of this note.")
                    continue
                if technique["into"] == SLUR:
                    if next_in_line(note, others) is None:
                        skip(operation, "No other note of its line follows soon after this note.")
                        continue
                elif technique["into"] and next_on_string(note, others) is None:
                    skip(operation, "No other fret follows soon after on the string of this note.")
                    continue
                remember_note(note)
                set_technique(note, **technique)
            else:
                tab = note.get("tab")
                if not tab:
                    skip(operation, "The note is not on a tablature line.")
                    continue
                if not tab_position_is_consistent(
                    note["midiNote"], tab["instrument"], operation["string"], operation["fret"], tab_instruments
                ):
                    skip(operation, "That string and fret do not sound the note's pitch.")
                    continue
                remember_note(note)
                note["tab"] = {
                    "instrument": tab["instrument"],
                    "status": "assigned",
                    "string": operation["string"],
                    "fret": operation["fret"],
                }
        elif kind == "add_note":
            refused = _triplets_refused(operation, corrected)
            if refused:
                skip(operation, refused)
                continue
            meter = corrected["timing"]["beatsPerMeasure"]
            index = operation["measureIndex"]
            start = _on_steps(index * meter + operation["beat"])
            end = _on_steps(position_after(start, operation["durationBeats"], meter, short_bars(measures, meter)))
            if (
                index >= len(measures)
                or operation["beat"] >= measure_beats(measures[index], meter)
                or end > len(measures) * meter
            ):
                skip(operation, "The note is outside the saved score's bars.")
                continue
            if refused := _half_beat_refused((start, end), corrected):
                skip(operation, refused)
                continue
            line = operation["line"]
            if line not in _score_lines(corrected) and not _open_line(corrected, line):
                skip(operation, "That line is not in this score.")
                continue
            note = _added_note(operation, corrected, start, end, notes)
            measure = measures[index]
            if note.get("tab"):
                _refinger(note, measure["notes"], tab_instruments)
                tab = note["tab"]
                if tab["status"] == "assigned" and any(
                    other.get("tab") and other["tab"]["status"] == "assigned"
                    and (other["tab"]["instrument"], other["tab"]["string"]) == (tab["instrument"], tab["string"])
                    and start < other["quantizedEndBeat"] and end > other["quantizedBeat"]
                    for _other_measure, other in notes.values()
                ):
                    skip(operation, "That note overlaps another note on the same tablature string.")
                    continue
            measure["notes"].append(note)
            notes[note["id"]] = (measure, note)
            report["addedNotes"].append(note["id"])
        elif kind == "add_hit":
            if schema < 2:
                skip(operation, _NO_DRUMS_YET)
                continue
            meter = corrected["timing"]["beatsPerMeasure"]
            index = operation["measureIndex"]
            if index >= len(measures) or operation["beat"] >= measure_beats(measures[index], meter):
                skip(operation, "The drum hit is outside the saved score's bars.")
                continue
            if refused := _hit_refused(operation["beat"], corrected) or _half_beat_refused([index * meter + operation["beat"]], corrected):
                skip(operation, refused)
                continue
            add_hit(operation, 0, index, operation["beat"], operation["broadVoice"])
        elif kind == "set_bar_drums":
            index = target["measureIndex"]
            meter = corrected["timing"]["beatsPerMeasure"]
            if schema < 2:
                skip(operation, _NO_DRUMS_YET)
                continue
            if index >= len(measures):
                skip(operation, "The bar is not in this score.")
                continue
            start, end, here = _written_in(operation, "hits", measures, meter)
            refused = next(filter(None, (_hit_refused(hit["beat"], corrected) for _number, _bar, hit in here)), None
            ) or _half_beat_refused([bar * meter + hit["beat"] for _number, bar, hit in here], corrected)
            if refused:
                skip(operation, refused)
                continue
            wanted = {
                (_on_steps(bar * meter + hit["beat"]), hit["broadVoice"]): (place, bar, hit.get("stroke"))
                for place, bar, hit in here
            }
            stretch = _bars_between(measures, meter, start, end)
            there = {(hit["quantizedBeat"], hit["broadVoice"]) for measure in stretch for hit in measure["percussionHits"]}
            for measure in stretch:
                for hit in list(measure["percussionHits"]):
                    if not start <= hit["quantizedBeat"] < end:
                        continue
                    key = (hit["quantizedBeat"], hit["broadVoice"])
                    if key not in wanted:
                        leave_out_hit(measure, hit)
                    else:
                        set_stroke(hit, wanted[key][2])
            for (beat, voice), (place, bar, stroke) in wanted.items():
                if (beat, voice) not in there:
                    add_hit(operation, place, bar, _on_steps(beat - bar * meter), voice, stroke)
        elif kind == "set_bar_notes":
            index, line = target["measureIndex"], operation["line"]
            meter = corrected["timing"]["beatsPerMeasure"]
            if index >= len(measures):
                skip(operation, "The bar is not in this score.")
                continue
            first, last, here = _written_in(operation, "notes", measures, meter)
            refused = next(filter(None, (_triplets_refused(note, corrected) for _number, _bar, note in here)), None) or _half_beat_refused(
                [place for _number, bar, note in here for start in (bar * meter + note["beat"],)
                 for place in (start, position_after(start, note["durationBeats"], meter, short_bars(measures, meter)))],
                corrected,
            )
            if refused:
                skip(operation, refused)
                continue
            if here and line not in _score_lines(corrected) and not _open_line(corrected, line):
                skip(operation, "That line is not in this score.")
                continue
            short = short_bars(measures, meter)
            wanted: dict[tuple[float, float, int], tuple[int, Mapping[str, Any]]] = {}
            for place, bar, item in here:
                start = _on_steps(bar * meter + item["beat"])
                end = _on_steps(position_after(start, item["durationBeats"], meter, short))
                wanted[(start, min(end, float(len(measures) * meter)), item["midiNote"])] = (place, item)
            stays: list[tuple[dict[str, Any], Mapping[str, Any]]] = []
            for measure, note in [
                (measure, note) for measure in _bars_between(measures, meter, first, last) for note in measure["notes"]
                if note.get("sourceKind") == line and first <= note["quantizedBeat"] < last
            ]:
                # A prediction can hold the same note twice; one of them is enough.
                found = wanted.pop((note["quantizedBeat"], note["quantizedEndBeat"], note["midiNote"]), None)
                if found is None:
                    leave_out(measure, note)
                    continue
                if DOUBT_WARNING in note.get("sourceWarnings", ()):
                    note["sourceWarnings"] = [text for text in note["sourceWarnings"] if text != DOUBT_WARNING]
                    report["checkedNotes"].append(note["id"])
                stays.append((note, found[1]))
            # Notes that the same press still replaces in later bars hold no string.
            going = {id(note) for later, until in rewritten.get((operation.get("step"), line), ()) if first < later
                     for measure in _bars_between(measures, meter, later, until) for note in measure["notes"]
                     if note.get("sourceKind") == line and later <= note["quantizedBeat"] < until}
            for note, item in stays:
                tab = note.get("tab")
                if tab and "string" in item and (tab["string"], tab["fret"]) != (item["string"], item["fret"]):
                    remember_note(note)
                    others = [other for _bar, other in notes.values() if other is not note and id(other) not in going]
                    _find_string(note, tab["instrument"], others, tab_instruments, (tab["instrument"], item["string"], item["fret"]))
                technique = as_it_fits(item.get("technique") or _PLAIN, note)
                if (note.get("technique") or _PLAIN) != technique:
                    remember_note(note)
                    set_technique(note, **technique)
            for (start, end, midi), (place, item) in wanted.items():
                added = {**operation, "id": f"{operation['id']}.{place}", "midiNote": midi,
                         "durationBeats": _on_steps(beats_between(start, end, meter, short))}
                note = _added_note(added, corrected, start, end, notes)
                others = [other for _bar, other in notes.values() if id(other) not in going]
                if note.get("tab"):
                    chosen = (note["tab"]["instrument"], item["string"], item["fret"]) if "string" in item else None
                    _find_string(note, note["tab"]["instrument"], others, tab_instruments, chosen)
                if "technique" in item:
                    set_technique(note, **as_it_fits(item["technique"], note))
                measure = measures[int(start // meter)]
                measure["notes"].append(note)
                notes[note["id"]] = (measure, note)
                report["addedNotes"].append(note["id"])
        elif kind == "set_section_name":
            item = next((item for item in (sections or {}).get("sections", ()) if item["startMeasure"] == target["startMeasure"]), None)
            if item is None:
                skip(operation, "No section starts at that bar in this score.")
                continue
            if operation["name"] is None:
                item.pop("name", None)
            else:
                item["name"] = operation["name"]
        elif kind in {"start_section", "join_section"}:
            if not sections:
                skip(operation, "This score was drafted before it had sections; draft it again first.")
                continue
            try:
                if kind == "join_section":
                    join_section(sections, target["startMeasure"])
                else:
                    start_section(sections, len(measures), operation["measureIndex"], operation["name"], operation["label"])
            except SectionError as exc:
                skip(operation, str(exc))
                continue
        elif kind in {"set_chord", "set_bar_chords"}:
            index = target["measureIndex"]
            if index >= len(measures):
                skip(operation, "The bar is not in this score.")
                continue
            timing = corrected["timing"]
            if "pieces" in operation:
                changed = {
                    bar: _with_pieces(measures[bar], measure_beats(measures[bar], timing["beatsPerMeasure"]), pieces)
                    for bar, pieces in operation["pieces"].items()
                }
            else:
                changed = {index: operation.get("chords") or [{"beat": 0.0, "symbol": operation.get("symbol")}]}
            step = 1.5 if timing.get("compound") else 1.0
            several = {bar: chords for bar, chords in changed.items() if len(chords) > 1}
            if any("chordChanges" not in measures[bar] for bar in several):
                skip(operation, "This score was drafted before a bar could hold two chords; draft it again first.")
                continue
            if any(
                chord["beat"] % step or chord["beat"] >= measure_beats(measures[bar], timing["beatsPerMeasure"])
                for bar, chords in several.items() for chord in chords
            ):
                skip(operation, "The beats of this bar are counted differently now; write its chords again.")
                continue
            for bar, chords in changed.items():
                measure = measures[bar]
                report["chords"].setdefault(str(bar), chord_text(measure))
                measure["chordSymbol"] = chords[0]["symbol"] if len(chords) == 1 else None
                if "chordChanges" in measure:
                    measure["chordChanges"] = copy.deepcopy(chords) if len(chords) > 1 else []
        elif kind == "confirm_chords":
            if target["measureIndex"] >= len(measures):
                skip(operation, "The bar is not in this score.")
                continue
            report["checkedBars"] += [
                bar for bar in operation.get("bars", [target["measureIndex"]]) if bar not in report["checkedBars"]
            ]
        elif kind == "set_key":
            index = target["measureIndex"]
            if schema < 24:
                skip(operation, "This score was drafted before its key could be set; draft it again first.")
                continue
            if index >= len(measures):
                skip(operation, "The bar is not in this score.")
                continue
            if not _set_key(corrected["tonality"], len(measures), index, operation["fifths"]):
                skip(operation, "The bars before that one have no key signature; set it from bar 1 first.")
                continue
            report["keys"] = [index for index in report["keys"] if index != target["measureIndex"]] + [index]
        elif kind in _BAR_TEXTS:
            index, key = target["measureIndex"], _BAR_TEXTS[kind][0]
            if index >= len(measures):
                skip(operation, "The bar is not in this score.")
                continue
            if operation[key] is None:
                measures[index].pop(key, None)
            else:
                measures[index][key] = operation[key]
        elif kind in {"set_drum_voice", "delete_hit", "set_hit_timing", "set_hit_stroke"}:
            key = (target["eventId"], target["hitIndex"])
            located = hits.get(key)
            if located is None:
                skip(operation, "The drum hit is not in this score.")
                continue
            measure, hit = located
            report_key = f"{key[0]}#{key[1]}"
            if kind == "set_hit_timing":
                index = operation["measureIndex"]
                meter = corrected["timing"]["beatsPerMeasure"]
                if index >= len(measures) or operation["beat"] >= measure_beats(measures[index], meter):
                    skip(operation, "The timing is outside the saved score's bars.")
                    continue
                if refused := _hit_refused(operation["beat"], corrected) or _half_beat_refused([index * meter + operation["beat"]], corrected):
                    skip(operation, refused)
                    continue
                report["hitTiming"].setdefault(report_key, hit["quantizedBeat"])
                measure["percussionHits"].remove(hit)
                destination = measures[index]
                destination["percussionHits"].append(hit)
                hits[key] = (destination, hit)
                hit["quantizedBeat"] = _on_steps(index * meter + operation["beat"])
                # Raw placement and original quantization warnings stay intact.
            elif kind == "delete_hit":
                leave_out_hit(measure, hit)
            elif kind == "set_hit_stroke":
                set_stroke(hit, operation["stroke"])
                if operation["stroke"]:
                    edited_hits.add(key)
            else:
                report["hits"].setdefault(report_key, hit["broadVoice"])
                hit["broadVoice"] = operation["broadVoice"]
                hit["resolved"] = operation["broadVoice"] != UNRESOLVED_PERCUSSION_VOICE
                edited_hits.add(key)
        report["applied"].append(operation["id"])

    for key, original in list(report["hitTiming"].items()):
        event_id, hit_index = key.rsplit("#", 1)
        identity = (event_id, int(hit_index))
        located = hits.get(identity)
        if located is not None:
            if located[1]["quantizedBeat"] == original:
                del report["hitTiming"][key]  # edited back, including slot priority
            else:
                edited_hits.add(identity)
    _recompute(corrected, edited_hits, schema, bool(report["applied"]))
    for note_id in list(report["notes"]):
        if note_id in notes:
            _measure, note = notes[note_id]
            original = report["notes"][note_id]
            if (original["midiNote"] == note["midiNote"] and original["tab"] == note.get("tab")
                    and original["quantizedBeat"] == note["quantizedBeat"]
                    and original["quantizedDurationBeats"] == note["quantizedDurationBeats"]
                    and original["line"] == note.get("sourceKind")
                    and original.get("technique") == note.get("technique")):
                del report["notes"][note_id]  # edited back to the prediction
    for index in list(report["chords"]):
        measure, before = measures[int(index)], document["measures"][int(index)]
        if all(measure.get(key) == before.get(key) for key in ("chordSymbol", "chordChanges")):
            del report["chords"][index]
    if sections:
        report["sectionStarts"] = settle_sections(sections, document["sections"])
        predicted = {item["startMeasure"]: item.get("name") for item in document["sections"]["sections"]}
        for item in sections["sections"]:
            original = predicted.get(item["startMeasure"])
            if item.get("name") != original:
                report["sections"][str(item["startMeasure"])] = original
    for key, original in list(report["hits"].items()):
        event_id, hit_index = key.rsplit("#", 1)
        located = hits.get((event_id, int(hit_index)))
        if located is not None and located[1]["broadVoice"] == original:
            del report["hits"][key]
    return corrected, report


def _score_lines(document: Mapping[str, Any]) -> set[str]:
    """Source lines the score already has (each has its own rhythm grid)."""
    grids = document.get("rhythmGrids")
    if isinstance(grids, list):
        return {str(grid["sourceKind"]) for grid in grids}
    return {str(note.get("sourceKind")) for measure in document["measures"] for note in measure["notes"]}


def _seconds_at(measures: Sequence[Mapping[str, Any]], meter: int, beat: float) -> float:
    """Recording time of a score beat, from the saved bar start and end times."""
    index = min(int(beat // meter), len(measures) - 1)
    measure = measures[index]
    within = min(1.0, (beat - index * meter) / measure_beats(measure, meter))
    return float(measure["startSeconds"]) + within * (float(measure["endSeconds"]) - float(measure["startSeconds"]))


def open_lines(document: Mapping[str, Any]) -> list[str]:
    """Lines the score lacks but its kind of draft can have; a first note opens one.

    One voice alone is the tune itself, so no melody is offered beside it.
    """
    if not isinstance(document.get("rhythmGrids"), list):
        return []
    present = _score_lines(document)
    kinds = _STEM_LINES if present & set(_STEM_LINES) else _MIX_LINES
    return [kind for kind in kinds if kind not in present and not (kind == "mix_melody" and "full_mix" in present)]


def takes_triplets(document: Mapping[str, Any]) -> bool:
    """Whether notes of this score can be put on thirds and sixths of a beat."""
    return document.get("schemaVersion", 0) >= 12 and not document["timing"].get("compound")


def _open_line(document: dict[str, Any], line: str) -> bool:
    """Give the score a line that was not heard, in the feel of the others."""
    if line not in open_lines(document):
        return False
    schema = document["schemaVersion"]
    swung = schema >= 11 and document["timing"]["swing"] is not None
    document["rhythmGrids"].append(
        {
            "sourceKind": line,
            "unit": "eighth",
            "unitBeats": RHYTHM_GRID_UNITS["eighth"],
            "reason": "swing" if swung else "insufficient-evidence",
            "confidentOnsets": 0,
            "offEighthOnsets": 0,
            **({"tripletBeats": 0} if schema >= 12 else {}),
            **({"strayOnsets": 0} if schema >= 22 else {}),
        }
    )
    # Tablature asked for on the bass stem fingers the mix's bass line, as when a score is drafted.
    tablature = document["tablature"]
    for item in tablature["instruments"]:
        if not item["noteCount"]:
            item["sourceKind"] = tablature_line(item["instrument"], tablature["request"], _score_lines(document))
    return True


def _line_habits(
    line: str, others: Iterable[Mapping[str, Any]], document: Mapping[str, Any]
) -> tuple[str | None, str | None]:
    """The part label and the fretted instrument that the notes of a line share, if any."""
    siblings = [note for note in others if note.get("sourceKind") == line]
    parts = {note.get("partId") for note in siblings}
    tabs = {note["tab"]["instrument"] for note in siblings if note.get("tab")}
    if not siblings:  # a line without notes is fingered as the recording's tablature says
        chosen = (document.get("tablature") or {}).get("instruments") or ()
        tabs = {item["instrument"] for item in chosen if item["sourceKind"] == line}
    return parts.pop() if len(parts) == 1 else None, tabs.pop() if len(tabs) == 1 else None


def _count_written_triplets(document: Mapping[str, Any]) -> None:
    """Say of each line how many more beats have notes on thirds than were heard.

    ``tripletBeats`` stays what the recording showed; these are the musician's.
    """
    beats: dict[str, set[int]] = {}
    for measure in document["measures"]:
        for note in measure["notes"]:
            places = [note[key] for key in ("quantizedBeat", "quantizedEndBeat") if is_triplet_position(note[key])]
            beats.setdefault(str(note.get("sourceKind")), set()).update(math.floor(place) for place in places)
    for grid in document.get("rhythmGrids") or ():
        more = len(beats.get(grid["sourceKind"], ())) - grid.get("tripletBeats", 0)
        if more > 0:
            grid["writtenTripletBeats"] = more


def _join_line(
    note: dict[str, Any],
    line: str,
    others: Sequence[Mapping[str, Any]],
    instruments: Mapping[str, TabInstrument] | None,
    document: Mapping[str, Any],
) -> None:
    """Move a note to another line; its pitch and time stay."""
    part, instrument = _line_habits(line, others, document)
    note["sourceKind"], note["partId"] = line, part
    if "tab" not in note:
        return
    if instrument is None:
        note["tab"] = None
        if "technique" in note:  # only what every note can have goes along
            played = note["technique"]["played"]
            set_technique(note, played if played in FOR_ANY_NOTE else None, SLUR if note["technique"]["into"] == SLUR else None)
        return
    if "technique" in note and note["technique"]["into"] == SLUR:  # strings are joined by hammer-ons and slides
        set_technique(note, note["technique"]["played"], None)
    _find_string(note, instrument, others, instruments)


def _find_string(
    note: dict[str, Any],
    instrument: str,
    others: Iterable[Mapping[str, Any]],
    instruments: Mapping[str, TabInstrument] | None,
    chosen: tuple[str, int, int] | None = None,
) -> None:
    """Finger a note on a string that no other note holds: as ``chosen`` if that is free, or else at the lowest fret."""
    playable = positions_for(note["midiNote"], (instruments or TAB_INSTRUMENTS)[instrument])
    held = {
        other["tab"]["string"]
        for other in others
        if other.get("tab")
        and other["tab"]["instrument"] == instrument
        and other["tab"]["status"] == "assigned"
        and other["quantizedBeat"] < note["quantizedEndBeat"]
        and other["quantizedEndBeat"] > note["quantizedBeat"]
    }
    free = [position for position in playable if position[0] not in held]
    string, fret = min(free, key=lambda item: ((instrument, *item) != chosen, item[1], item[0])) if free else (None, None)
    status = "assigned" if free else "unplayable" if playable else "out_of_range"
    note["tab"] = {"instrument": instrument, "status": status, "string": string, "fret": fret}


def _added_note(
    operation: Mapping[str, Any],
    document: Mapping[str, Any],
    start: float,
    end: float,
    notes: Mapping[str, tuple[Mapping[str, Any], Mapping[str, Any]]],
) -> dict[str, Any]:
    """A musician-added note on an existing line, fingered like its line's notes."""
    line = operation["line"]
    meter = document["timing"]["beatsPerMeasure"]
    part, instrument = _line_habits(line, (note for _measure, note in notes.values()), document)
    note: dict[str, Any] = {
        "id": ADDED_PREFIX + operation["id"],
        "added": True,
        "midiNote": operation["midiNote"],
        "noteName": note_name(operation["midiNote"]),
        "rawMidiPitch": float(operation["midiNote"]),
        "confidence": 1.0,
        "partId": part,
        "sourceKind": line,
        "sourceWarnings": [],
        "startSeconds": round(_seconds_at(document["measures"], meter, start), 4),
        "endSeconds": round(_seconds_at(document["measures"], meter, end), 4),
        "startBeat": start,
        "endBeat": end,
        "quantizedBeat": start,
        "quantizedEndBeat": end,
        "quantizedDurationBeats": operation["durationBeats"],
        "quantizationShiftSeconds": 0.0,
    }
    if document["schemaVersion"] >= 3:
        note["tab"] = (
            {"instrument": instrument, "status": "unplayable", "string": None, "fret": None}
            if instrument is not None
            else None
        )
    return note


def _recompute(document: dict[str, Any], edited_hits: set[tuple[str, int]], schema: int, changed: bool) -> None:
    measures = document["measures"]
    for measure in measures:
        measure["notes"].sort(key=lambda note: (note["quantizedBeat"], note["quantizedEndBeat"], note["id"]))
    _count_written_triplets(document)
    counts = document["counts"]
    all_notes = [note for measure in measures for note in measure["notes"]]
    counts["notes"] = len(all_notes)
    counts["chordSymbols"] = sum(1 for measure in measures if measure["chordSymbol"] is not None)
    counts["notesWithPart"] = sum(1 for note in all_notes if note.get("partId") is not None)
    part_counts: dict[str, int] = {}
    for note in all_notes:
        if note.get("partId") is not None:
            part_counts[note["partId"]] = part_counts.get(note["partId"], 0) + 1
    for part in document["parts"]:
        part["noteCount"] = part_counts.get(part["id"], 0)
    if any(chord_text(measure) for measure in measures) and document["layers"]["chordSymbols"]["status"] == "omitted":
        document["layers"]["chordSymbols"] = {
            "status": "included",
            "note": "Chord symbols were entered by the musician.",
        }

    if schema >= 2:
        for measure in measures:
            measure["percussionHits"].sort(key=lambda hit: (
                hit["quantizedBeat"], hit["rawTimeSeconds"], hit["eventId"], hit["hitIndex"]))
        hits = [hit for measure in measures for hit in measure["percussionHits"]]
        slots: dict[tuple[str, float], list[dict[str, Any]]] = {}
        for hit in hits:
            slots.setdefault((hit["broadVoice"], hit["quantizedBeat"]), []).append(hit)
        for slot in slots.values():
            slot.sort(
                key=lambda item: (
                    (item["eventId"], item["hitIndex"]) not in edited_hits,
                    -item["confidence"],
                    item["quantizationShiftSeconds"],
                    item["eventId"],
                    item["hitIndex"],
                )
            )
            for position, hit in enumerate(slot):
                hit["notation"] = "notated" if position == 0 else "collapsed"
        summary = percussion_hit_counts(hits)
        counts.update(
            percussionHits=summary["hits"],
            notatedPercussionHits=summary["notated"],
            collapsedPercussionHits=summary["collapsed"],
            unresolvedPercussionHits=summary["unresolved"],
            offGridPercussionHits=summary["offGrid"],
            unplacedPercussionHits=summary["unplaced"],
        )
        percussion = document["percussion"]
        percussion["voices"] = [
            {
                "broadVoice": voice,
                "label": PERCUSSION_NOTATION[voice][4],
                "displayStep": PERCUSSION_NOTATION[voice][0],
                "displayOctave": PERCUSSION_NOTATION[voice][1],
                "notehead": PERCUSSION_NOTATION[voice][2],
                "gmNote": PERCUSSION_NOTATION[voice][3],
                "hitCount": summary["byVoice"][voice],
            }
            for voice in PERCUSSION_NOTATION
            if voice in summary["byVoice"]
        ]
        if hits and percussion["voiceSource"] == "none":
            percussion["voiceSource"] = "musician"
            document["layers"]["percussion"] = {
                "status": "included",
                "note": "No drums were heard; the drum part was written by the musician.",
            }
        if not hits:
            percussion["voiceSource"] = "none"
            if document["layers"]["percussion"]["status"] == "included":
                document["layers"]["percussion"] = {
                    "status": "omitted",
                    "note": "Every drum hit was removed by corrections.",
                }

    if schema >= 3:
        per_instrument: dict[str, dict[str, int]] = {}
        for note in all_notes:
            tab = note.get("tab")
            if not tab:
                continue
            item = per_instrument.setdefault(tab["instrument"], _tab_counts_template())
            item["noteCount"] += 1
            item[{"assigned": "assignedCount", "out_of_range": "outOfRangeCount",
                  "unplayable": "unplayableCount"}[tab["status"]]] += 1
        for instrument in document["tablature"]["instruments"]:
            instrument.update(per_instrument.get(instrument["instrument"], _tab_counts_template()))
        counts["tabNotes"] = sum(item["noteCount"] for item in per_instrument.values())
        counts["fingeredTabNotes"] = sum(item["assignedCount"] for item in per_instrument.values())
        layer = document["layers"]["tablature"]
        if counts["fingeredTabNotes"] and layer["status"] == "omitted":
            document["layers"]["tablature"] = {"status": "included", "note": "Positions follow musician corrections."}
        elif not counts["fingeredTabNotes"] and layer["status"] == "included":
            document["layers"]["tablature"] = {
                "status": "omitted",
                "note": "No tablature position remains after corrections.",
            }

    if schema >= 5:
        document["scoreParts"] = plan_score_parts(
            [note for note in all_notes if note.get("tab") is None]
        )

    if changed:
        warnings = ["Musician corrections are applied; the original prediction is kept and can be downloaded."]
        warnings += [item for item in document["warnings"] if item != warnings[0]]
        document["warnings"] = warnings[:_MAX_WARNINGS]


__all__ = [
    "CORRECTIONS_SCHEMA_VERSION",
    "CorrectionError",
    "MAX_OPERATIONS",
    "OPERATION_KINDS",
    "active_operations",
    "anchor_operations",
    "apply_corrections",
    "empty_log",
    "is_anchored",
    "lines_by_hand",
    "new_operation",
    "new_step",
    "note_name",
    "open_lines",
    "takes_triplets",
    "validate_log",
    "validate_operation",
    "with_room",
]
