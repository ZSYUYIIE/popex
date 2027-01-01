"""Minimal stdlib-only score construction from existing transcription evidence.

This is the first narrow vertical slice of canonical step 4 (measure, rhythm,
MIDI, and MusicXML score construction). It builds a versioned, honest draft
score document plus MIDI (SMF type 1, one track per part) and MusicXML (partwise) bytes
from already-validated pitched-note evidence, tempo, and meter.

Scope limits (deliberate):
- read-only pure functions; no database, filesystem, or network access;
- stdlib only (``struct``, ``xml.etree``); no music21/pretty_midi dependency;
- pitched notes plus an optional, separate percussion layer of broad drum
  voices; tabs and instrument-specific parts follow later;
- quantization is explicit and warnings are preserved, never fabricated.

Percussion notation tables (documented, fixed):

=======================  ==============  ========  ===============  ==========
Broad voice              Display step    Notehead  GM drum note     MIDI name
=======================  ==============  ========  ===============  ==========
low_drum                 F4              normal    36               Bass Drum 1
mid_drum                 C5              normal    38               Acoustic Snare
tom_like                 D5              normal    45               Low Tom
closed_high_frequency    G5              x         42               Closed Hi-Hat
open_high_frequency      G5              circle-x  46               Open Hi-Hat
cymbal_like              A5              x         49               Crash Cymbal 1
unresolved_percussion    B4              triangle  76               Hi Wood Block
=======================  ==============  ========  ===============  ==========

Broad voices stay broad: a ``tom_like`` hit is not claimed to be a particular
tom, and ``unresolved_percussion`` hits use a deliberately neutral, non-kit
lane (middle line, triangle notehead, wood-block sound) so they are visible as
unresolved rather than silently assigned to a drum. Percussion is written to
General MIDI channel 10 only; pitched notes never use that channel.

``WRITTEN_PERCUSSION`` holds the drums and percussion that PopEx does not tell
apart but that a musician can write in a correction. No draft has them.
"""

from __future__ import annotations

from bisect import bisect_left
import copy
import itertools
import math
import re
import struct
import xml.etree.ElementTree as ET
from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any, NamedTuple

from app.bar_words import WORDS_KEY, is_bar_words, write_bar_words
from app.beat_rhythm import beat_seconds, divide_beats, in_time
from app.chord_names import read_kind
from app.engraving import engrave_accidentals, engrave_rhythm
from app.playing_techniques import ARTICULATIONS, NOTE_MARK, technique_of, write_articulations, write_slurs, write_techniques, written_slurs, written_techniques
from app.grace_notes import take_graces, write_graces
from app.octave_lines import write_octave_lines
from app.key_changes import signature_by_bar
from app.lyrics import LYRICS_KEY, is_bar_lyrics, sung_moments, write_lyrics
from app.note_model import DOUBT_WARNING
from app.one_voice import ONE_VOICE_KINDS, write_one_voice
from app.review_notes import counted
from app.score_limits import MAX_DRUM_HITS, MAX_MUSICXML_CHARACTERS, MAX_SCORE_NOTES
from app.short_bars import (
    SHORT_BAR_KEY,
    bar_times,
    beats_between,
    in_half_beat,
    measure_beats,
    position_after,
    settled,
    short_bars,
    signature_of,
)
from app.spelling import note_spellings, written_octave
from app.tablature import (
    TAB_INSTRUMENT_ORDER,
    TAB_INSTRUMENTS,
    TAB_STATUSES,
    TAB_TUNINGS,
    TablatureError,
    TabInstrument,
    tab_position_is_consistent,
    tuned_instrument,
)
from app.two_hands import right_hand

SCORE_SCHEMA_VERSION = 1
SCORE_BUILDER_VERSION = "score-construction-v12"
# Fixed MusicXML part identities: combined pitched part, drums, then one part
# per fretted instrument (standard staff plus a synchronized TAB staff).
_TAB_PART_IDS = {"bass": "P3", "guitar": "P4"}
_TAB_PART_NAMES = {"bass": "Bass", "guitar": "Guitar"}
_DRUM_PART_NAME = "Drum kit"
# Said once in the file, where notation programs show it, instead of in every name.
_DRAFT_NOTE = "Draft, to be checked against the recording"
_MIDI_VELOCITY = 80
_TAB_CLEFS = {"bass": ("F", "4"), "guitar": ("G", "2")}
_TAB_GM_PROGRAMS = {"bass": 34, "guitar": 26}  # MusicXML 1-based: fingered bass, steel guitar

# Instrument parts come only from the source line a note was transcribed
# from, the one reliable instrument evidence. Unknown source kinds share a
# generic part rather than being assigned to an invented instrument.
# part id -> (name, source kinds, GM program 1-based)
SCORE_PARTS: dict[str, tuple[str, tuple[str, ...], int]] = {
    "lead-vocal": ("Lead vocal (draft)", ("vocals",), 54),
    "pitched-lines": ("Pitched lines (full mix, draft)", ("full_mix",), 1),
    "melody": ("Melody (from the full mix, draft)", ("mix_melody",), 1),
    "accompaniment": ("Accompaniment reduction", ("other", "mix_chords"), 1),
    "bass-line": ("Bass line (draft)", ("bass", "mix_bass"), 34),
    "other-lines": ("Other pitched lines (draft)", (), 1),
}
# The names above are stored in saved scores. These are written and shown.
_PLAIN_PART_NAMES = {
    "lead-vocal": "Lead vocal",
    "pitched-lines": "Pitched lines",
    "melody": "Melody",
    "accompaniment": "Accompaniment reduction",
    "bass-line": "Bass line",
    "other-lines": "Other pitched lines",
}
SCORE_PART_CLEFS = frozenset({"treble", "treble-8vb", "bass", "bass-8vb", "grand"})
ACCOMPANIMENT_SOURCE_KINDS = SCORE_PARTS["accompaniment"][1]
_PART_FOR_SOURCE = {
    source: part_id for part_id, (_name, sources, _program) in SCORE_PARTS.items() for source in sources
}
_GRAND_SPLIT = 60  # middle C: a part on both sides of it gets two staves
_CLEF_SPECS = {
    "treble": ("G", "2", 0),
    "treble-8vb": ("G", "2", -1),
    "bass": ("F", "4", 0),
    "bass-8vb": ("F", "4", -1),
}

# broad voice -> (display step, display octave, notehead, GM drum note, label)
HEARD_PERCUSSION: dict[str, tuple[str, int, str, int, str]] = {
    "low_drum": ("F", 4, "normal", 36, "Low drum"),
    "mid_drum": ("C", 5, "normal", 38, "Mid drum"),
    "tom_like": ("D", 5, "normal", 45, "Tom-like voice"),
    "closed_high_frequency": ("G", 5, "x", 42, "Closed high-frequency voice"),
    "open_high_frequency": ("G", 5, "circle-x", 46, "Open high-frequency voice"),
    "cymbal_like": ("A", 5, "x", 49, "Cymbal-like voice"),
    "unresolved_percussion": ("B", 4, "triangle", 76, "Unresolved percussion"),
}
# Sounds with a place of their own on the staff, for what a musician hears and PopEx cannot name.
WRITTEN_PERCUSSION: dict[str, tuple[str, int, str, int, str]] = {
    "high_tom": ("E", 5, "normal", 50, "High tom"),
    "floor_tom": ("A", 4, "normal", 41, "Floor tom"),
    "side_stick": ("C", 5, "x", 37, "Side stick"),
    "foot_hi_hat": ("D", 4, "x", 44, "Hi-hat with the foot"),
    "ride_cymbal": ("F", 5, "x", 51, "Ride cymbal"),
    "hand_clap": ("D", 5, "x", 39, "Hand clap"),
    "tambourine": ("B", 5, "triangle", 54, "Tambourine"),
    "shaker": ("B", 5, "x", 70, "Shaker"),
    "cowbell": ("E", 5, "triangle", 56, "Cowbell"),
}
#: How a musician can say a hit was struck. PopEx claims neither.
DRUM_STROKES = ("accent", "ghost")
PERCUSSION_NOTATION = {**HEARD_PERCUSSION, **WRITTEN_PERCUSSION}
# What a musician reads in a notation program. The labels above are saved with every score.
_DRUM_SOUND_NAMES = {
    "low_drum": "Kick or low drum",
    "mid_drum": "Snare or middle drum",
    "tom_like": "Tom or similar",
    "closed_high_frequency": "Closed hi-hat or similar",
    "open_high_frequency": "Open hi-hat or similar",
    "cymbal_like": "Cymbal or similar",
    "unresolved_percussion": "Unclear drum",
    **{voice: notation[4] for voice, notation in WRITTEN_PERCUSSION.items()},
}
UNRESOLVED_PERCUSSION_VOICE = "unresolved_percussion"
PERCUSSION_MIDI_CHANNEL = 9  # zero-based; General MIDI channel 10
_PERCUSSION_FOOT_VOICES = frozenset({"low_drum", "foot_hi_hat"})
_PERCUSSION_MIDI_TICKS = 120  # a sixteenth: hits are points, not sustains
_PERCUSSION_PLACEMENTS = frozenset({"placed", "unassigned"})
_PERCUSSION_NOTATION_STATES = frozenset({"notated", "collapsed"})
_OFF_GRID_SECONDS = 0.050

_MAX_NOTES = MAX_SCORE_NOTES
_MAX_PERCUSSION_HITS = MAX_DRUM_HITS
_MAX_MEASURES = 2048
_MAX_MUSICXML_FRAGMENTS = 3 * MAX_SCORE_NOTES  # a note is tied over a bar line or two
_MAX_TEXT = 500
_MAX_EVENT_WARNINGS = 128
_DIVISIONS = 480  # ticks per quarter note for MIDI + MusicXML divisions

_STEP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_SHARP_ORDER = ("F", "C", "G", "D", "A", "E", "B")
_KEY_MODES = frozenset(
    {"major", "minor", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "ionian", "locrian", "none"}
)
_MIDI_MINOR_MODES = frozenset({"minor", "aeolian"})
# String tunings are named with sharps in every key.
_STEP_BASE = ("C", "C", "D", "D", "E", "F", "F", "G", "G", "A", "A", "B")
_STEP_ALTER = (0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0)
_SAFE_SOURCE_KIND = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")


class ScoreConstructionError(RuntimeError):
    """A score document could not be built from the supplied evidence."""


def _number(value: Any, label: str, *, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScoreConstructionError(f"{label} must be a number.")
    result = float(value)
    if not math.isfinite(result) or not minimum <= result <= maximum:
        raise ScoreConstructionError(f"{label} is out of range.")
    return result


def _integer(value: Any, label: str, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ScoreConstructionError(f"{label} must be an integer.")
    if not minimum <= value <= maximum:
        raise ScoreConstructionError(f"{label} is out of range.")
    return value


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise ScoreConstructionError(f"{label} must be text.")
    if len(value) > _MAX_TEXT or any(ord(c) < 0x20 and c not in ("\t",) for c in value):
        raise ScoreConstructionError(f"{label} is unsafe or too long.")
    if "<" in value or ">" in value:
        raise ScoreConstructionError(f"{label} must not contain markup.")
    return value


def _event_warning_text(value: Any, label: str) -> str:
    """Validate bounded warning text while retaining canonical line breaks."""
    if not isinstance(value, str) or len(value) > _MAX_TEXT or value != value.strip():
        raise ScoreConstructionError(f"{label} must be bounded warning text.")
    if any(ord(character) < 32 and character not in "\t\n\r" for character in value):
        raise ScoreConstructionError(f"{label} contains control characters.")
    return value


def _parse_note(value: Any, index: int) -> dict[str, Any]:
    label = f"pitchedNoteEvents[{index}]"
    if not isinstance(value, Mapping):
        raise ScoreConstructionError(f"{label} must be a mapping.")
    required = {"id", "startSeconds", "endSeconds", "midiNote", "confidence"}
    allowed = required | {"midiPitch", "sourceKind", "warnings"}
    unknown = set(value.keys()) - allowed
    if unknown:
        raise ScoreConstructionError(f"{label} has unsupported fields.")
    for key in required:
        if key not in value:
            raise ScoreConstructionError(f"{label} is missing {key}.")
    midi_note = _integer(value["midiNote"], f"{label}.midiNote", minimum=0, maximum=127)
    result = {
        "id": _text(value["id"], f"{label}.id"),
        "startSeconds": _number(value["startSeconds"], f"{label}.startSeconds", minimum=0.0, maximum=36000.0),
        "endSeconds": _number(value["endSeconds"], f"{label}.endSeconds", minimum=0.0, maximum=36000.0),
        "midiNote": midi_note,
        "confidence": _number(value["confidence"], f"{label}.confidence", minimum=0.0, maximum=1.0),
    }
    if "midiPitch" in value:
        midi_pitch = _number(value["midiPitch"], f"{label}.midiPitch", minimum=0.0, maximum=127.0)
        if abs(midi_pitch - midi_note) > 0.75:
            raise ScoreConstructionError(f"{label}.midiPitch is inconsistent with midiNote.")
        result["midiPitch"] = midi_pitch
    if "sourceKind" in value:
        source_kind = _text(value["sourceKind"], f"{label}.sourceKind")
        if not _SAFE_SOURCE_KIND.fullmatch(source_kind):
            raise ScoreConstructionError(f"{label}.sourceKind is invalid.")
        result["sourceKind"] = source_kind
    if "warnings" in value:
        source_warnings = value["warnings"]
        if (
            not isinstance(source_warnings, Sequence)
            or isinstance(source_warnings, (str, bytes))
            or len(source_warnings) > _MAX_EVENT_WARNINGS
        ):
            raise ScoreConstructionError(f"{label}.warnings must be a bounded sequence.")
        result["warnings"] = [
            _event_warning_text(item, f"{label}.warnings[{warning_index}]")
            for warning_index, item in enumerate(source_warnings)
        ]
    return result


def _parse_percussion_hit(value: Any, index: int) -> dict[str, Any]:
    label = f"percussionHits[{index}]"
    if not isinstance(value, Mapping):
        raise ScoreConstructionError(f"{label} must be a mapping.")
    required = {
        "eventId",
        "hitIndex",
        "sourceKind",
        "rawKind",
        "broadVoice",
        "resolved",
        "timeSeconds",
        "strength",
        "confidence",
    }
    allowed = required | {"interpretationPlacement"}
    if set(value.keys()) - allowed:
        raise ScoreConstructionError(f"{label} has unsupported fields.")
    for key in required:
        if key not in value:
            raise ScoreConstructionError(f"{label} is missing {key}.")
    broad_voice = value["broadVoice"]
    if broad_voice not in HEARD_PERCUSSION:
        raise ScoreConstructionError(f"{label}.broadVoice is not a supported broad voice.")
    resolved = value["resolved"]
    if type(resolved) is not bool:
        raise ScoreConstructionError(f"{label}.resolved must be a boolean.")
    if resolved == (broad_voice == UNRESOLVED_PERCUSSION_VOICE):
        raise ScoreConstructionError(
            f"{label} must be unresolved exactly when it uses the unresolved lane."
        )
    placement = value.get("interpretationPlacement")
    if placement is not None and placement not in _PERCUSSION_PLACEMENTS:
        raise ScoreConstructionError(f"{label}.interpretationPlacement is invalid.")
    source_kind = _text(value["sourceKind"], f"{label}.sourceKind")
    raw_kind = _text(value["rawKind"], f"{label}.rawKind")
    for name, token in (("sourceKind", source_kind), ("rawKind", raw_kind)):
        if not _SAFE_SOURCE_KIND.fullmatch(token):
            raise ScoreConstructionError(f"{label}.{name} is invalid.")
    return {
        "eventId": _text(value["eventId"], f"{label}.eventId"),
        "hitIndex": _integer(value["hitIndex"], f"{label}.hitIndex", minimum=0, maximum=63),
        "sourceKind": source_kind,
        "rawKind": raw_kind,
        "broadVoice": broad_voice,
        "resolved": resolved,
        "timeSeconds": _number(
            value["timeSeconds"], f"{label}.timeSeconds", minimum=0.0, maximum=36000.0
        ),
        "strength": _number(value["strength"], f"{label}.strength", minimum=0.0, maximum=1.0),
        "confidence": _number(
            value["confidence"], f"{label}.confidence", minimum=0.0, maximum=1.0
        ),
        "interpretationPlacement": placement,
    }


def _swing_evidence(
    notes: Sequence[Mapping[str, Any]],
    percussion_hits: Sequence[Mapping[str, Any]] | None,
    beat_of: Any,
) -> list[float]:
    """Onset beats of confident notes and drum hits, for :func:`detect_swing`."""
    return [
        *(beat_of(note["startSeconds"]) for note in notes if note["confidence"] >= GRID_MIN_CONFIDENCE),
        *_drum_beats(percussion_hits, beat_of),
    ]


def _drum_beats(percussion_hits: Any, beat_of: Any) -> list[float]:
    """Where confident drum hits sound, in beats."""
    beats = []
    if isinstance(percussion_hits, Sequence) and not isinstance(percussion_hits, (str, bytes)):
        for hit in percussion_hits:
            # Malformed hits are rejected when they are placed; they add no evidence.
            time = hit.get("timeSeconds") if isinstance(hit, Mapping) else None
            confidence = hit.get("confidence") if isinstance(hit, Mapping) else None
            if (
                isinstance(time, (int, float)) and not isinstance(time, bool) and math.isfinite(time)
                and isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
                and confidence >= GRID_MIN_CONFIDENCE
            ):
                beats.append(beat_of(float(time)))
    return beats


def _place_percussion_hits(
    percussion_hits: Sequence[Mapping[str, Any]],
    *,
    seconds_per_beat: float,
    beat_grid: Any = None,
    swing_ratio: float | None = None,
    steps_per_beat: int = 2,
) -> list[dict[str, Any]]:
    """Quantize hits to eighths, or sixteenths, and collapse same-voice duplicates.

    Every hit is kept with its raw provenance. When two hits of one broad
    voice land in the same grid slot, the most confident one is notated and
    the others are kept as ``collapsed`` evidence instead of being dropped.
    """
    if not isinstance(percussion_hits, Sequence) or isinstance(
        percussion_hits, (str, bytes)
    ):
        raise ScoreConstructionError("percussionHits must be a sequence.")
    if len(percussion_hits) > _MAX_PERCUSSION_HITS:
        raise ScoreConstructionError("Too many percussion hits.")
    hits = [_parse_percussion_hit(item, index) for index, item in enumerate(percussion_hits)]
    keys = [(hit["eventId"], hit["hitIndex"]) for hit in hits]
    if len(keys) != len(set(keys)):
        raise ScoreConstructionError("Duplicate percussion hit identity.")
    placed: list[dict[str, Any]] = []
    for hit in hits:
        if beat_grid is None:
            raw_beat = hit["timeSeconds"] / seconds_per_beat
            quantized = round(_straighten(raw_beat, swing_ratio) * steps_per_beat) / steps_per_beat
            shift_seconds = abs(swung_beat(quantized, swing_ratio) - raw_beat) * seconds_per_beat
        else:
            raw_beat = beat_grid.beat_at(hit["timeSeconds"])
            quantized = max(0.0, round(_straighten(raw_beat, swing_ratio) * steps_per_beat) / steps_per_beat)
            quantized = beat_grid.settled(quantized)
            shift_seconds = abs(
                beat_grid.seconds_at(swung_beat(quantized, swing_ratio)) - hit["timeSeconds"]
            )
        placed.append(
            {
                "eventId": hit["eventId"],
                "hitIndex": hit["hitIndex"],
                "sourceKind": hit["sourceKind"],
                "rawKind": hit["rawKind"],
                "broadVoice": hit["broadVoice"],
                "resolved": hit["resolved"],
                "rawTimeSeconds": hit["timeSeconds"],
                "rawBeat": round(raw_beat, 4),
                "quantizedBeat": quantized,
                "quantizationShiftSeconds": round(shift_seconds, 4),
                "strength": hit["strength"],
                "confidence": hit["confidence"],
                # An earlier step placed the hits on beats of its own. On the bars of this score
                # only the shift says how well a hit fits.
                "interpretationPlacement": hit["interpretationPlacement"] if beat_grid is None else None,
                "notation": "notated",
            }
        )
    by_slot: dict[tuple[str, float], list[dict[str, Any]]] = {}
    for hit in placed:
        by_slot.setdefault((hit["broadVoice"], hit["quantizedBeat"]), []).append(hit)
    for slot_hits in by_slot.values():
        slot_hits.sort(
            key=lambda item: (
                -item["confidence"],
                item["quantizationShiftSeconds"],
                item["eventId"],
                item["hitIndex"],
            )
        )
        for duplicate in slot_hits[1:]:
            duplicate["notation"] = "collapsed"
    placed.sort(
        key=lambda item: (
            item["quantizedBeat"],
            item["rawTimeSeconds"],
            item["eventId"],
            item["hitIndex"],
        )
    )
    return placed


def build_score_document(
    pitched_events: Sequence[Mapping[str, Any]],
    *,
    tempo_bpm: float,
    beats_per_measure: int = 4,
    chord_symbols: Sequence[str] | None = None,
    percussion_hits: Sequence[Mapping[str, Any]] | None = None,
    beat_grid: Any = None,
) -> dict[str, Any]:
    """Build a versioned draft score document with explicit quantization.

    When ``percussion_hits`` is supplied, every measure gains a separate
    ``percussionHits`` list on eighths, or on sixteenths when the hits
    themselves show them (``percussionGrid``); pitched notes and
    percussion hits never share a representation.

    ``beat_grid`` (an :class:`app.beat_grid.BeatGrid`) makes the bars follow
    tracked beats instead of one constant tempo: beat positions come from the
    grid, measure times are the real times of each bar line, and the reported
    tempo is the grid's. Raw event times are never changed.
    """
    if beat_grid is not None:
        tempo_bpm = beat_grid.tempo_bpm
    tempo = _number(tempo_bpm, "tempoBpm", minimum=20.0, maximum=300.0)
    meter = _integer(beats_per_measure, "beatsPerMeasure", minimum=1, maximum=12)
    if not isinstance(pitched_events, Sequence) or isinstance(pitched_events, (str, bytes)):
        raise ScoreConstructionError("pitchedNoteEvents must be a sequence.")
    if len(pitched_events) > _MAX_NOTES:
        raise ScoreConstructionError("Too many pitched-note events.")
    notes = [_parse_note(item, index) for index, item in enumerate(pitched_events)]
    for note in notes:
        if not note["startSeconds"] < note["endSeconds"]:
            raise ScoreConstructionError("Note must satisfy startSeconds < endSeconds.")
    ids = [note["id"] for note in notes]
    if len(ids) != len(set(ids)):
        raise ScoreConstructionError("Duplicate pitched-note event ID.")

    seconds_per_beat = 60.0 / tempo
    seconds_per_measure = seconds_per_beat * meter
    symbols: list[str] = []
    if chord_symbols is not None:
        if not isinstance(chord_symbols, Sequence) or isinstance(chord_symbols, (str, bytes)):
            raise ScoreConstructionError("chordSymbols must be a sequence.")
        for index, symbol in enumerate(chord_symbols):
            symbols.append(_text(symbol, f"chordSymbols[{index}]"))
        if len(symbols) > _MAX_MEASURES:
            raise ScoreConstructionError("Too many chord symbols.")

    sorted_notes = sorted(notes, key=lambda item: (item["startSeconds"], item["endSeconds"], item["id"]))

    def beat_of(seconds: float) -> float:
        return beat_grid.beat_at(seconds) if beat_grid is not None else seconds / seconds_per_beat

    # Bars with fewer beats than the time signature says; nothing is written in the missing ones.
    short = beat_grid.short if beat_grid is not None else {}

    def seconds_of(beat: float) -> float:
        return beat_grid.seconds_at(beat) if beat_grid is not None else beat * seconds_per_beat

    swing = detect_swing(_swing_evidence(sorted_notes, percussion_hits, beat_of))
    ratio = swing["ratio"] if swing is not None else None
    rhythm_grids = choose_rhythm_grids(
        sorted_notes, seconds_per_beat=seconds_per_beat, beat_grid=beat_grid
    )
    if swing is not None:
        # Swing is an eighth-note feel: every line is written in straight eighths.
        rhythm_grids = [
            {**grid, "unit": "eighth", "unitBeats": RHYTHM_GRID_UNITS["eighth"], "reason": "swing"}
            for grid in rhythm_grids
        ]
    # Swing already explains offbeats at two thirds of the beat, so a swung
    # recording has no triplet beats.
    rhythm = {} if swing is not None else _beat_rhythm(sorted_notes, percussion_hits, beat_of=beat_of, seconds_of=seconds_of)
    triplets_by_kind: dict[str, dict[int, int]] = {}
    for grid in rhythm_grids:
        line_rhythm = rhythm.get(grid["sourceKind"], _NO_RHYTHM)
        # The half beat at the end of a bar such as one of 7/8 has no room for a triplet.
        in_threes = {beat: parts for beat, parts in line_rhythm.triplets.items() if not in_half_beat(beat, meter, short)}
        triplets_by_kind[grid["sourceKind"]] = in_threes
        grid["tripletBeats"] = len(in_threes)
        if swing is None:
            unit = "sixteenth" if line_rhythm.sixteenths else "eighth"
            reason = "beat-rhythm" if line_rhythm.sixteenths else grid["reason"] if grid["unit"] == "eighth" else "insufficient-evidence"
            grid.update(unit=unit, unitBeats=RHYTHM_GRID_UNITS[unit], reason=reason)
    unit_for_kind = {grid["sourceKind"]: grid["unitBeats"] for grid in rhythm_grids}
    starts_by_kind: dict[str, set[int]] = {}
    for note in sorted_notes:
        starts_by_kind.setdefault(note.get("sourceKind", "unassigned"), set()).add(
            round(beat_of(note["startSeconds"]) * 4)
        )
    for note in sorted_notes:
        kind = note.get("sourceKind", "unassigned")
        unit = unit_for_kind[kind]
        triplet_beats = triplets_by_kind[kind]
        line_rhythm = rhythm.get(kind, _NO_RHYTHM)
        doubtful = DOUBT_WARNING in note.get("warnings", ())

        def place(raw: float, start: bool = False) -> float:
            """Where a note that starts or ends at ``raw`` is written."""
            if ratio is not None:
                return round(_straighten(raw, ratio) * 2) / 2
            beat, raw = in_time(raw, line_rhythm.late, seconds_of)
            if beat in triplet_beats:
                return round(raw * triplet_beats[beat]) / triplet_beats[beat]
            parts = line_rhythm.divided.get(beat, 2)
            sixteenth = round(raw * 4) / 4
            if not start or doubtful and abs(raw - sixteenth) * beat_seconds(beat, seconds_of) < _NEAR_SIXTEENTH_SECONDS:
                parts = 4  # ends and doubtful notes had no say in how the beat is divided
            if start and parts == 1 and abs(raw - round(raw)) < _WHOLE_BEAT_REACH:
                return float(round(raw))
            return sixteenth if parts == 4 and line_rhythm.sixteenths else round(raw * 2) / 2

        note["rawStartBeat"] = beat_of(note["startSeconds"])
        note["rawEndBeat"] = beat_of(note["endSeconds"])
        # Sound before bar 1 (a short lead-in) is placed on its first beat.
        note["quantizedStartBeat"] = max(0.0, place(note["rawStartBeat"], start=True))
        note["quantizedEndBeat"] = max(0.0, place(note["rawEndBeat"]))
        if unit == RHYTHM_GRID_UNITS["sixteenth"] and not triplet_beats.get(math.floor(note["rawEndBeat"])):
            note["quantizedEndBeat"] = _calm_end(note, starts_by_kind[kind])
        if note["quantizedEndBeat"] <= note["quantizedStartBeat"]:
            division = triplet_beats.get(math.floor(note["quantizedStartBeat"]))
            note["quantizedEndBeat"] = note["quantizedStartBeat"] + (1.0 / division if division else unit)
        note["quantizedStartBeat"] = settled(note["quantizedStartBeat"], meter, short)
        note["quantizedEndBeat"] = settled(note["quantizedEndBeat"], meter, short)
        if note["quantizedEndBeat"] <= note["quantizedStartBeat"]:
            note["quantizedEndBeat"] = position_after(note["quantizedStartBeat"], unit, meter, short)
        # Shifts are measured from where the written position is played.
        note["startShiftSeconds"] = abs(
            seconds_of(swung_beat(note["quantizedStartBeat"], ratio)) - note["startSeconds"]
        )
        note["endShiftSeconds"] = abs(
            seconds_of(swung_beat(note["quantizedEndBeat"], ratio)) - note["endSeconds"]
        )

    # A held note that the note model split in two (the same pitch restarting a
    # few milliseconds later) lands on one written start; a line cannot sound
    # one pitch twice at once, so the two pieces are written as one note. The
    # more confident piece is kept and lengthened to cover both; raw events are
    # unchanged.
    kept_by_slot: dict[tuple[str, int, float], dict[str, Any]] = {}
    joined_pieces = 0
    for note in list(sorted_notes):
        slot = (note.get("sourceKind", "unassigned"), note["midiNote"], note["quantizedStartBeat"])
        first = kept_by_slot.get(slot)
        if first is None:
            kept_by_slot[slot] = note
            continue
        keep, drop = (first, note) if first["confidence"] >= note["confidence"] else (note, first)
        if keep["quantizedEndBeat"] < drop["quantizedEndBeat"]:
            keep["quantizedEndBeat"] = drop["quantizedEndBeat"]
            keep["endShiftSeconds"] = drop["endShiftSeconds"]
        sorted_notes.remove(drop)
        kept_by_slot[slot] = keep
        joined_pieces += 1

    # One voice sounds one note at a time (app.one_voice).
    touches: set[str] = set()
    for kind in ONE_VOICE_KINDS & unit_for_kind.keys():
        line = [note for note in sorted_notes if note.get("sourceKind", "unassigned") == kind]
        written = {note["id"]: (note["quantizedStartBeat"], note["quantizedEndBeat"]) for note in line}
        kept_line, left_out = write_one_voice(
            line,
            unit=unit_for_kind[kind],
            fixed_beats=triplets_by_kind[kind],
            usable=lambda beat: beat >= 0.0 and settled(beat, meter, short) == beat,
        )
        touches.update(note["id"] for note in left_out)
        for note in kept_line:
            start, end = written[note["id"]]
            if note["quantizedStartBeat"] != start:
                note["startShiftSeconds"] = abs(
                    seconds_of(swung_beat(note["quantizedStartBeat"], ratio)) - note["startSeconds"]
                )
            if note["quantizedEndBeat"] != end:
                note["endShiftSeconds"] = abs(
                    seconds_of(swung_beat(note["quantizedEndBeat"], ratio)) - note["endSeconds"]
                )
    sorted_notes = [note for note in sorted_notes if note["id"] not in touches]

    for kind, unit in unit_for_kind.items():
        for note in _tidy_ends(
            [note for note in sorted_notes if note.get("sourceKind", "unassigned") == kind],
            triplets_by_kind[kind], unit=unit, bar_end=_bar_end(meter, short),
        ):
            note["endShiftSeconds"] = abs(seconds_of(swung_beat(note["quantizedEndBeat"], ratio)) - note["endSeconds"])

    drum_grid = (
        None
        if percussion_hits is None
        else choose_drum_grid(
            percussion_hits, seconds_per_beat=seconds_per_beat, beat_grid=beat_grid, swung=ratio is not None
        )
    )
    placed_hits = (
        None
        if percussion_hits is None
        else _place_percussion_hits(
            percussion_hits,
            seconds_per_beat=seconds_per_beat,
            beat_grid=beat_grid,
            swing_ratio=ratio,
            steps_per_beat=round(1 / RHYTHM_GRID_UNITS[drum_grid]),
        )
    )
    latest_end_beat = max(
        (note["quantizedEndBeat"] for note in sorted_notes), default=0.0
    )
    if placed_hits:
        # A hit occupies one grid slot, so its bar must contain that slot.
        latest_end_beat = max(latest_end_beat, placed_hits[-1]["quantizedBeat"] + RHYTHM_GRID_UNITS[drum_grid])
    required_measure_count = max(1, int(math.ceil(latest_end_beat / meter)))
    if required_measure_count > _MAX_MEASURES:
        raise ScoreConstructionError(
            "Score exceeds the supported measure limit; events were not collapsed."
        )
    measure_count = required_measure_count
    if beat_grid is None:
        measures: list[dict[str, Any]] = [
            {"measureIndex": index, "startSeconds": index * seconds_per_measure,
             "endSeconds": (index + 1) * seconds_per_measure, "notes": [], "chordSymbol": None}
            for index in range(measure_count)
        ]
    else:
        # Bar lines sit at the real time of each bar's first beat. A bar that
        # begins before the recording does is shown from 0 s.
        bar_lines = [
            max(0.0, beat_grid.seconds_at(index * meter)) for index in range(measure_count + 1)
        ]
        if any(end <= start for start, end in zip(bar_lines, bar_lines[1:])):
            raise ScoreConstructionError("The beat grid does not give every bar a duration.")
        measures = [
            {"measureIndex": index, "startSeconds": bar_lines[index],
             "endSeconds": bar_lines[index + 1], "notes": [], "chordSymbol": None}
            for index in range(measure_count)
        ]
        for index, beats in short.items():
            if index < measure_count:
                measures[index][SHORT_BAR_KEY] = beats
    if symbols:
        if len(symbols) > measure_count:
            raise ScoreConstructionError(
                "Chord symbols extend beyond the generated measure range."
            )
        for index, symbol in enumerate(symbols[:measure_count]):
            measures[index]["chordSymbol"] = symbol

    warnings: list[str] = []
    doubtful = 0
    large_start_shift = 0
    large_end_shift = 0
    fractional_pitch = 0
    for note in sorted_notes:
        if DOUBT_WARNING in note.get("warnings", ()):
            doubtful += 1
        shift = max(note["startShiftSeconds"], note["endShiftSeconds"])
        if note["startShiftSeconds"] > 0.050:
            large_start_shift += 1
        elif note["endShiftSeconds"] > 0.050:
            large_end_shift += 1
        midi_pitch = note.get("midiPitch")
        if midi_pitch is not None and abs(midi_pitch - note["midiNote"]) > 0.25:
            fractional_pitch += 1
        measure_index = int(note["quantizedStartBeat"] // meter)
        if not 0 <= measure_index < measure_count:
            raise ScoreConstructionError("Quantized note start is outside the measure range.")
        entry = {
            "id": note["id"],
            "sourceKind": note.get("sourceKind", "unassigned"),
            "sourceWarnings": note.get("warnings", []),
            "midiNote": note["midiNote"],
            "rawMidiPitch": midi_pitch,
            "noteName": _STEP_NAMES[note["midiNote"] % 12] + str(note["midiNote"] // 12 - 1),
            "startSeconds": note["startSeconds"],
            "endSeconds": note["endSeconds"],
            "startBeat": round(note["rawStartBeat"], 4),
            "endBeat": round(note["rawEndBeat"], 4),
            "quantizedBeat": note["quantizedStartBeat"],
            "quantizedEndBeat": note["quantizedEndBeat"],
            "quantizedDurationBeats": beats_between(
                note["quantizedStartBeat"], note["quantizedEndBeat"], meter, short
            ),
            "quantizationShiftSeconds": round(shift, 4),
            "confidence": note["confidence"],
        }
        measures[measure_index]["notes"].append(copy.deepcopy(entry))
    if joined_pieces:
        warnings.append(
            f"{counted(joined_pieces, 'note was', 'notes were')} heard in two pieces and "
            f"{'is' if joined_pieces == 1 else 'are'} written as one held note."
        )
    if touches:
        warnings.append(
            f"{counted(len(touches), 'note', 'notes')} too close to another one of the same voice to be written "
            f"{'is' if len(touches) == 1 else 'are'} left out, mostly slides into a note: a voice or a bass sounds one note at a time."
        )
    if doubtful:
        warnings.append(
            f"{counted(doubtful, 'note is', 'notes are')} doubtful: heard, but perhaps an overtone or another instrument. "
            f"{'It is' if doubtful == 1 else 'They are'} marked, and paler in the piano roll; check {'it' if doubtful == 1 else 'these'} first."
        )
    if large_start_shift:
        warnings.append(
            f"{counted(large_start_shift, 'note is', 'notes are')} written noticeably earlier or later than played, "
            f"to fit {_grid_phrase(rhythm_grids)}; check the rhythm by ear."
        )
    if large_end_shift:
        # A ringing or decaying note has no exact end, so this is milder.
        warnings.append(
            f"Written note lengths are rounded: {counted(large_end_shift, 'note rings', 'notes ring')} "
            "shorter or longer than written."
        )
    triplet_total = sum(grid["tripletBeats"] for grid in rhythm_grids)
    if triplet_total:
        lines = sum(1 for grid in rhythm_grids if grid["tripletBeats"])
        warnings.append(
            f"{counted(triplet_total, 'beat is', 'beats are')} written as triplets"
            f"{f', in {lines} different lines' if lines > 1 else ''}; check them by ear."
        )
    if swing is not None:
        warnings.append(
            f"The eighths swing: {swing['swungOnsets']} off-beat notes fall at about "
            f"{round(swing['ratio'] * 100)}% of the beat. They are written as straight eighths "
            "under a Swing marking, and MIDI plays them swung."
        )
    if fractional_pitch:
        warnings.append(
            f"{counted(fractional_pitch, 'note sounds', 'notes sound')} between two semitones; "
            "the notation and MIDI use the nearer one."
        )
    if not sorted_notes:
        warnings.append("No notes were heard, so the bars are empty.")
    if placed_hits is not None:
        for measure in measures:
            measure["percussionHits"] = []
        for hit in placed_hits:
            measure_index = int(hit["quantizedBeat"] // meter)
            if not 0 <= measure_index < measure_count:
                raise ScoreConstructionError("Quantized hit is outside the measure range.")
            measures[measure_index]["percussionHits"].append(dict(hit))
        warnings.extend(percussion_warnings(placed_hits, unit=drum_grid))
    warnings = warnings[:16]

    document = {
        "schemaVersion": SCORE_SCHEMA_VERSION,
        "builderVersion": SCORE_BUILDER_VERSION,
        "tempoBpm": tempo,
        "beatsPerMeasure": meter,
        "divisions": _DIVISIONS,
        "measureCount": measure_count,
        "noteCount": len(sorted_notes),
        "rhythmGrids": rhythm_grids,
        "swing": swing,
        "measures": measures,
        "warnings": warnings,
    }
    if placed_hits is not None:
        document["percussionHitCount"] = len(placed_hits)
        document["percussionGrid"] = drum_grid
    if beat_grid is not None:
        document["beatGrid"] = beat_grid.summary()
    return copy.deepcopy(document)


# Swung eighths: the offbeat eighth is played late, at about two thirds of the
# beat. They are written as straight eighths under a "Swing" marking, as
# musicians read them. See docs/rhythm-grids.md for the rule.
SWING_RANGE = (0.58, 0.72)  # offbeat position within the beat that counts as swung
SWING_TOLERANCE = 0.06  # around the straight offbeat (0.5) and the sixteenth (0.25)
SWING_MIN_ONSETS = 16
SWING_MIN_SHARE = 0.7  # swung offbeats among swung and straight offbeats
SWING_MAX_SIXTEENTH_SHARE = 0.15
SWING_FIRST_THIRD = (0.31, 0.40)
SWING_DOTTED = (0.72, 0.80)
SWING_MAX_DOTTED_SHARE = 0.5  # as many as this, and the offbeats are the sixteenths of a dotted rhythm
SWING_MAX_FIRST_THIRD_SHARE = 0.25  # where the first third is played as well, the beats are triplets


def detect_swing(onset_beats: Sequence[float]) -> dict[str, Any] | None:
    """Return ``{"ratio", "swungOnsets", "straightOnsets"}`` when the eighths swing.

    ``onset_beats`` are confident onsets in beats (on the tracked beat grid when
    there is one). The eighths swing when at least 16 offbeat onsets fall between
    0.58 and 0.72 of the beat, they are at least 70% of the offbeats (the rest
    sitting within 0.06 of the straight half beat), and onsets near the sixteenth
    after the beat are under 15% of the swung ones, since a line of real
    sixteenths is not swung eighths. Triplets also have a note on the first third
    of the beat; more than a quarter as many as swung ones, and it is no swing. In a dotted rhythm many lie beyond 0.72. ``ratio`` is the median swung position.
    """
    swung: list[float] = []
    straight = sixteenths = first_thirds = dotted = 0
    for beat in onset_beats:
        position = beat - math.floor(beat)
        if SWING_RANGE[0] <= position <= SWING_RANGE[1]:
            swung.append(position)
        elif abs(position - 0.5) <= SWING_TOLERANCE:
            straight += 1
        elif abs(position - 0.25) <= SWING_TOLERANCE:
            sixteenths += 1
        elif SWING_FIRST_THIRD[0] < position <= SWING_FIRST_THIRD[1]:
            first_thirds += 1
        elif SWING_DOTTED[0] < position <= SWING_DOTTED[1]:
            dotted += 1
    if (
        len(swung) < SWING_MIN_ONSETS
        or len(swung) < SWING_MIN_SHARE * (len(swung) + straight)
        or sixteenths > SWING_MAX_SIXTEENTH_SHARE * len(swung)
        or dotted > SWING_MAX_DOTTED_SHARE * len(swung)
        or first_thirds > SWING_MAX_FIRST_THIRD_SHARE * len(swung)
    ):
        return None
    swung.sort()
    middle = len(swung) // 2
    ratio = swung[middle] if len(swung) % 2 else (swung[middle - 1] + swung[middle]) / 2.0
    return {"ratio": round(ratio, 3), "swungOnsets": len(swung), "straightOnsets": straight}


def _compound(document: Mapping[str, Any], meter: int) -> bool:
    """Whether an export document's bars are written in eighths: 3 quarter beats as 6/8, 6 as 12/8."""
    value = document.get("compound", False)
    if type(value) is not bool:
        raise ScoreConstructionError("compound must be true or false.")
    if value and meter not in (3, 6):
        raise ScoreConstructionError("Only bars of three or six beats can be written in 6/8 or 12/8.")
    return value


def _write_compound(root: ET.Element, tempo: float, meter: int = 3) -> None:
    """Rewrite time signatures in eighths (6/8 or 12/8) and the tempo mark as dotted quarters.

    The bar keeps its length (three quarter notes are six eighths, six are
    twelve), so note durations are unchanged; the time signature and tempo
    mark tell the reader to count beats of three eighths.
    """
    for time_el in root.iter("time"):
        time_el.find("beats").text = str(meter * 2)
        time_el.find("beat-type").text = "8"
    for metronome in root.iter("metronome"):
        unit = metronome.find("beat-unit")
        if unit is not None and metronome.find("beat-unit-dot") is None:
            dot = ET.Element("beat-unit-dot")
            metronome.insert(list(metronome).index(unit) + 1, dot)
        per_minute = metronome.find("per-minute")
        if per_minute is not None:
            per_minute.text = str(int(round(tempo / 1.5)))


def _place_offset_marks(root: ET.Element) -> None:
    """Move mid-bar chord symbols and words to where they sound in the bar.

    They are first written at the start of the bar with an ``<offset>``, which
    MusicXML allows, but notation viewers (OSMD among them) draw a mark over
    the next note and ignore the offset. Each such mark is moved in front of a
    note, in any voice, that starts at its time; failing that, in front of the
    last note (or rest) of the bar's first voice that starts before it,
    keeping only the remainder as its offset. With neither, it stays put.
    """
    for measure_el in root.iter("measure"):
        children = list(measure_el)
        # (start, first voice?, element) for every note and forward in the bar.
        starts: list[tuple[int, bool, ET.Element]] = []
        position = 0
        first_voice = True
        for child in children:
            duration_el = child.find("duration")
            duration = int(duration_el.text) if duration_el is not None and duration_el.text else 0
            if child.tag == "backup":
                position -= duration
                first_voice = False
            elif child.tag == "forward":
                starts.append((position, first_voice, child))
                position += duration
            elif child.tag == "note" and child.find("chord") is None and child.find("grace") is None:
                starts.append((position, first_voice, child))
                position += duration
        for child in children:
            if child.tag not in ("harmony", "direction"):
                continue
            offset_el = child.find("offset")
            if offset_el is None or offset_el.text is None:
                continue
            target = int(offset_el.text)
            if target <= 0:
                continue
            exact = [item for item in starts if item[0] == target and item[2].tag == "note"]
            if exact:
                start, anchor = target, exact[0][2]
            else:
                # A forward is blank space a viewer cannot hang a mark on.
                earlier = [
                    item for item in starts if item[1] and item[2].tag == "note" and 0 < item[0] < target
                ]
                if not earlier:
                    continue
                start, _first, anchor = max(earlier, key=lambda item: item[0])
            measure_el.remove(child)
            measure_el.insert(list(measure_el).index(anchor), child)
            if target == start:
                child.remove(offset_el)
            else:
                offset_el.text = str(target - start)


def _swing_ratio(value: Any) -> float | None:
    """The swung offbeat position of an export document's ``swing``, or ``None``."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise ScoreConstructionError("swing must be a mapping.")
    return _number(value.get("ratio"), "swing.ratio", minimum=SWING_RANGE[0], maximum=SWING_RANGE[1])


def _straighten(beat: float, ratio: float | None) -> float:
    """Map a played position to where it is written: the swung offbeat to the half beat."""
    if ratio is None:
        return beat
    whole = math.floor(beat)
    position = beat - whole
    if position < ratio:
        return whole + 0.5 * position / ratio
    return whole + 0.5 + 0.5 * (position - ratio) / (1.0 - ratio)


def swung_beat(beat: float, ratio: float | None) -> float:
    """Where a written position is played: the half beat moves to ``ratio``. Triplets are even in any feel."""
    if ratio is None or is_triplet_position(beat):
        return beat
    whole = math.floor(beat)
    position = beat - whole
    if position < 0.5:
        return whole + 2.0 * ratio * position
    return whole + ratio + 2.0 * (1.0 - ratio) * (position - 0.5)


# A line needs so many beats in three or six before any is written so (:mod:`app.beat_rhythm`).
TRIPLET_MIN_BEATS = 2


def is_triplet_position(beat: float) -> bool:
    """Whether a quantized position is a third or sixth of a beat that is not also a sixteenth."""
    sixths = beat * 6.0
    sixteenths = beat * 4.0
    return abs(sixths - round(sixths)) < 1e-6 and abs(sixteenths - round(sixteenths)) > 1e-6


# A line earns a sixteenth grid only from clear onset evidence; eighths stay
# the default. See docs/rhythm-grids.md for the rule and its rationale.
RHYTHM_GRID_UNITS = {"eighth": 0.5, "sixteenth": 0.25}
RHYTHM_GRID_REASONS = frozenset(
    {"beat-rhythm", "off-eighth-onsets", "close-notes", "insufficient-evidence", "tempo-too-fast", "swing"}
)
GRID_MIN_CONFIDENCE = 0.50
GRID_ONSET_TOLERANCE_SECONDS = 0.030
GRID_MIN_SUPPORTING_ONSETS = 3
GRID_MIN_SUPPORTING_SHARE = 0.15
# A few sixteenths are enough when they stand out from the notes that fit neither grid.
GRID_MIN_FEW_ONSETS = 4
GRID_MIN_FEW_SHARE = 0.02
GRID_MIN_FEW_PER_STRAY = 0.1
GRID_MIN_SIXTEENTH_SECONDS = 0.090
GRID_MIN_FAST_SIXTEENTH_SECONDS = 0.075
GRID_FAST_ONSET_SHARE = 0.25


def sixteenths_supported(confident: int, supporting: int, stray: int | None) -> bool:
    """Whether a line's onsets earn the sixteenth grid at a tempo where sixteenths are readable.

    ``stray`` counts the confident onsets near neither an eighth nor a sixteenth;
    ``None`` asks for the larger share of sixteenths alone.
    """
    if supporting >= GRID_MIN_SUPPORTING_ONSETS and supporting >= GRID_MIN_SUPPORTING_SHARE * confident:
        return True
    return (
        stray is not None
        and supporting >= GRID_MIN_FEW_ONSETS
        and supporting >= GRID_MIN_FEW_SHARE * confident
        and supporting >= GRID_MIN_FEW_PER_STRAY * stray
    )


class _LineRhythm(NamedTuple):
    """How the beats of one line are divided (:mod:`app.beat_rhythm`)."""

    divided: Mapping[int, int]
    late: float  # seconds
    triplets: dict[int, int]  # the beats in three or six
    sixteenths: bool


_NO_RHYTHM = _LineRhythm({}, 0.0, {}, False)
#: In a beat that is not divided, a note this far from it still stands on the half: its place is no doubt.
_WHOLE_BEAT_REACH = 0.3
#: A doubtful note this near a sixteenth stands on it where its line has some.
_NEAR_SIXTEENTH_SECONDS = 0.030


def _goes_on(before: Mapping[str, Any], note: Mapping[str, Any]) -> bool:
    """Whether a note is the rest of a held one that the note model heard start a moment earlier."""
    first = before["endSeconds"] - before["startSeconds"]
    return (
        first < 0.11
        and note["startSeconds"] - before["endSeconds"] < 0.03
        and note["endSeconds"] - note["startSeconds"] > 5.0 * first
    )


def _beat_rhythm(
    notes: Sequence[Mapping[str, Any]],
    percussion_hits: Sequence[Mapping[str, Any]] | None,
    *,
    beat_of: Callable[[float], float],
    seconds_of: Callable[[float], float],
) -> dict[str, _LineRhythm]:
    """The rhythm of every source line, from the notes that are not doubtful. The drums help to tell twos from threes."""
    lines: dict[str, list[float]] = {}
    unsure: dict[str, list[float]] = {}
    sounding: dict[tuple[str, int], Mapping[str, Any]] = {}
    for note in notes:
        key = (note.get("sourceKind", "unassigned"), note["midiNote"])
        before, sounding[key] = sounding.get(key), note
        if before is not None and _goes_on(before, note):
            continue
        sure = DOUBT_WARNING not in note.get("warnings", ())
        (lines if sure else unsure).setdefault(note.get("sourceKind", "unassigned"), []).append(beat_of(note["startSeconds"]))
    kinds = {*lines, *unsure}
    heard = {**unsure, **lines}
    drums = _drum_beats(percussion_hits, beat_of)
    if drums:
        heard["drums"] = drums

    def triplets(kind: str, divided: Mapping[int, int], late: float) -> dict[int, int]:
        """The beats in three or six where a note needs it."""
        needed = {}
        for raw in heard[kind]:
            beat, raw = in_time(raw, late, seconds_of)
            parts = divided.get(beat, 2)
            if parts in (3, 6) and beat >= 0 and is_triplet_position(round(raw * parts) / parts):
                needed[beat] = parts
        return needed

    rhythm = divide_beats(heard, seconds_of)
    # A single beat in three in a whole song is more likely a slip.
    few = [kind for kind in kinds if 0 < len(triplets(kind, *rhythm[kind])) < TRIPLET_MIN_BEATS]
    if few:
        rhythm = divide_beats(heard, seconds_of, never_in_three=few)
    result = {}
    for kind in kinds:
        divided, late = rhythm[kind]
        in_three = triplets(kind, divided, late)
        if len(in_three) < TRIPLET_MIN_BEATS:
            in_three = {}
        placed = (in_time(raw, late, seconds_of) for raw in heard[kind])
        sixteenths = any(divided.get(beat) == 4 and round(raw * 4) % 2 for beat, raw in placed)
        result[kind] = _LineRhythm(divided, late, in_three, sixteenths)
    return result


def _calm_end(note: Mapping[str, Any], line_starts: set[int]) -> float:
    """Where a note of a sixteenth-note line ends, on an eighth unless a sixteenth is needed.

    The end of a note is heard less surely than its start. A note that starts on
    an eighth and seems to stop on a sixteenth, where no other note of its line
    starts, is written up to the nearest eighth instead.
    """
    start, end = note["quantizedStartBeat"], note["quantizedEndBeat"]
    if (start * 2) % 1 or not (end * 2) % 1 or round(end * 4) in line_starts:
        return end
    return max(round(note["rawEndBeat"] * 2) / 2, start + 0.5)


#: Across a gap of up to so many beats a note is held until the next of its line. See docs/rhythm-grids.md.
HELD_GAP_BEATS = 1.0


def _on_an_eighth(beat: float) -> bool:
    return abs(beat * 2 - round(beat * 2)) < 1e-6


def held_until(
    start: float, end: float, following: float, *, bar_end: float, triplet_beats: Collection[int] = ()
) -> float:
    """Where a note that seems to end at ``end`` is written to end when the next of its line starts at ``following``.

    The end of a note is heard too early more often than not: a string or a key fades long before it is let go. Where
    a gap of up to a beat was heard, the note really lasts about until the next one in 69 to 97 cases of 100. A longer gap
    stays a rest, and no note is held over a bar line for the sake of a gap. Where the note or the next one starts
    between the eighths, a rest on a beat between them stays: a tie would only take its place.
    """
    gap = following - end
    if not 1e-6 < gap <= HELD_GAP_BEATS + 1e-6 or end >= bar_end - 1e-6:
        return end
    to = min(following, bar_end)
    beat = math.ceil(end - 1e-6)
    if beat < to - 1e-6 and not (_on_an_eighth(start) and _on_an_eighth(following)):
        to = max(end, float(beat))
    first, last = math.floor(end + 1e-6), math.floor(to - 1e-6)
    if first != last and (first in triplet_beats or last in triplet_beats):
        return end  # a tie into or out of a triplet reads worse than the rest
    return to


def _bar_end(meter: int, short: Mapping[int, float]) -> Callable[[float], float]:
    """Where the bar ends in which a note ends."""
    def of(end: float) -> float:
        bar = max(0, math.ceil(end / meter - 1e-6) - 1)
        return float(bar * meter + short.get(bar, meter))

    return of


def _tidy_ends(
    line: Sequence[dict[str, Any]], triplet_beats: Mapping[int, int], *, unit: float, bar_end: Callable[[float], float]
) -> list[dict[str, Any]]:
    """Write the notes of a line as long as they are meant (:func:`held_until`); returns the notes that were changed.

    In a line on sixteenths, a note that is held a sixteenth past a beat, before a rest, ends on the beat.
    """
    starts = sorted({note["quantizedStartBeat"] for note in line})
    changed = []
    for note in line:
        end = note["quantizedEndBeat"]
        after = bisect_left(starts, end - 1e-6)
        following = starts[after] if after < len(starts) else math.inf
        to = held_until(note["quantizedStartBeat"], end, following, bar_end=bar_end(end), triplet_beats=triplet_beats)
        beat = float(math.floor(end + 1e-6))
        if (
            to == end
            and unit == RHYTHM_GRID_UNITS["sixteenth"]
            and abs(end - beat - unit) < 1e-6
            and note["quantizedStartBeat"] < beat - 1e-6
            and int(beat) not in triplet_beats
            and following > end + 1e-6
        ):
            to = beat
        if to != end:
            note["quantizedEndBeat"] = to
            changed.append(note)
    return changed


def choose_rhythm_grids(
    notes: Sequence[Mapping[str, Any]],
    *,
    seconds_per_beat: float,
    beat_grid: Any = None,
    few_may_do: bool = True,
) -> list[dict[str, Any]]:
    """Choose an eighth or sixteenth grid per source line from onset evidence.

    An onset supports sixteenths when it sits within 30 ms of an off-eighth
    sixteenth position (the "e" or "a" of a beat). Positions and distances are
    measured on ``beat_grid`` when given, so a recording whose tempo moves is
    judged against its own tracked beats. A line switches to sixteenths only
    with enough such confident onsets (:func:`sixteenths_supported`; without
    ``few_may_do`` only a clear share counts), and only when a sixteenth lasts at
    least 75 ms at this tempo. Below 90 ms the sixteenths are so close that any
    onset is near one, so an onset has to be nearer (a quarter of a sixteenth),
    a clear share is needed, and at least as many as fit neither grid. On a beat grid whose tempo moves, an onset also counts only where
    the local sixteenth lasts 90 ms (75 ms in a fast song), so a fast passage
    cannot earn sixteenths that would be unreadable there. The evidence counts are returned for review.
    """
    tempo_seconds_per_beat = (
        60.0 / beat_grid.tempo_bpm if beat_grid is not None else seconds_per_beat
    )
    tempo_allows = tempo_seconds_per_beat / 4.0 >= GRID_MIN_FAST_SIXTEENTH_SECONDS
    fast = tempo_seconds_per_beat / 4.0 < GRID_MIN_SIXTEENTH_SECONDS
    shortest = GRID_MIN_FAST_SIXTEENTH_SECONDS if fast else GRID_MIN_SIXTEENTH_SECONDS
    by_kind: dict[str, list[Mapping[str, Any]]] = {}
    for note in notes:
        by_kind.setdefault(note.get("sourceKind", "unassigned"), []).append(note)
    grids: list[dict[str, Any]] = []
    for source_kind in sorted(by_kind):
        confident = [
            note for note in by_kind[source_kind] if note["confidence"] >= GRID_MIN_CONFIDENCE
        ]
        supporting = 0
        locally_too_fast = 0
        stray = 0
        for note in confident:
            start = note["startSeconds"]
            if beat_grid is None:
                position = start / seconds_per_beat * 4.0
                slot = round(position)
                distance = abs(position - slot) * seconds_per_beat / 4.0
                local_sixteenth = seconds_per_beat / 4.0
            else:
                position = beat_grid.beat_at(start) * 4.0
                slot = round(position)
                distance = abs(beat_grid.seconds_at(slot / 4.0) - start)
                local_sixteenth = (
                    beat_grid.seconds_at(slot / 4.0 + 0.25) - beat_grid.seconds_at(slot / 4.0)
                )
            near = min(GRID_ONSET_TOLERANCE_SECONDS, GRID_FAST_ONSET_SHARE * local_sixteenth) if fast else GRID_ONSET_TOLERANCE_SECONDS
            if slot % 2 == 1 and distance <= near:
                if local_sixteenth >= shortest:
                    supporting += 1
                else:
                    locally_too_fast += 1
            elif distance > near:
                stray += 1
        sixteenth = tempo_allows and sixteenths_supported(
            len(confident), supporting, stray if few_may_do and not fast else None
        ) and not (fast and supporting < stray)
        if sixteenth:
            reason = "off-eighth-onsets"
        elif (not tempo_allows and supporting) or locally_too_fast:
            reason = "tempo-too-fast"
        else:
            reason = "insufficient-evidence"
        unit = "sixteenth" if sixteenth else "eighth"
        grids.append(
            {
                "sourceKind": source_kind,
                "unit": unit,
                "unitBeats": RHYTHM_GRID_UNITS[unit],
                "confidentOnsets": len(confident),
                "offEighthOnsets": supporting,
                "strayOnsets": stray,
                "reason": reason,
            }
        )
    return grids


def choose_drum_grid(
    percussion_hits: Sequence[Mapping[str, Any]],
    *,
    seconds_per_beat: float,
    beat_grid: Any = None,
    swung: bool = False,
) -> str:
    """Write the drums on ``"eighth"`` or ``"sixteenth"`` notes, by the evidence a pitched line needs.

    Each moment counts once, however many drums sound there. Swung eighths are
    never read as sixteenths.
    """
    if swung or not isinstance(percussion_hits, Sequence) or isinstance(percussion_hits, (str, bytes)):
        return "eighth"
    moments = {
        float(hit["timeSeconds"])
        for hit in percussion_hits
        if isinstance(hit, Mapping)
        and hit.get("resolved") is True
        and isinstance(hit.get("timeSeconds"), (int, float))
        and math.isfinite(hit["timeSeconds"])
    }
    if not moments:
        return "eighth"
    grid = choose_rhythm_grids(
        [{"startSeconds": moment, "confidence": 1.0, "sourceKind": "drums"} for moment in sorted(moments)],
        seconds_per_beat=seconds_per_beat,
        beat_grid=beat_grid,
        few_may_do=False,
    )
    return grid[0]["unit"]


def _grid_phrase(grids: Sequence[Mapping[str, Any]]) -> str:
    units = {grid["unit"] for grid in grids}
    if units == {"sixteenth"}:
        return "sixteenths"
    if units == {"eighth"} or not units:
        return "eighths"
    return "each line's eighths or sixteenths"


def percussion_hit_counts(hits: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize placed percussion hits for review: per voice and honesty counts."""
    by_voice = {voice: 0 for voice in PERCUSSION_NOTATION}
    counts = {
        "hits": 0,
        "notated": 0,
        "collapsed": 0,
        "unresolved": 0,
        "offGrid": 0,
        "unplaced": 0,
    }
    for hit in hits:
        counts["hits"] += 1
        by_voice[hit["broadVoice"]] += 1
        counts["notated" if hit["notation"] == "notated" else "collapsed"] += 1
        if not hit["resolved"]:
            counts["unresolved"] += 1
        if hit["quantizationShiftSeconds"] > _OFF_GRID_SECONDS:
            counts["offGrid"] += 1
        if hit.get("interpretationPlacement") == "unassigned":
            counts["unplaced"] += 1
    counts["byVoice"] = {voice: count for voice, count in by_voice.items() if count}
    return counts


def percussion_warnings(hits: Sequence[Mapping[str, Any]], *, unit: str = "eighth") -> list[str]:
    """Return honest review warnings for one placed percussion layer."""
    counts = percussion_hit_counts(hits)
    warnings: list[str] = []
    if counts["unresolved"]:
        warnings.append(
            f"{counted(counts['unresolved'], 'drum hit', 'drum hits')} could not be told apart; "
            f"{'it is' if counts['unresolved'] == 1 else 'they are'} written as a triangle on the middle line, not as a drum."
        )
    if counts["offGrid"]:
        warnings.append(
            f"{counted(counts['offGrid'], 'drum hit is', 'drum hits are')} written noticeably earlier or later than played, "
            + (
                "to fit sixteenths; check the fills."
                if unit == "sixteenth"
                else "to fit eighths; check fills and sixteenth-note figures."
            )
        )
    if counts["collapsed"]:
        warnings.append(
            "1 drum hit falls on the same written place as another hit of the same drum and is not written twice."
            if counts["collapsed"] == 1
            else f"{counts['collapsed']} drum hits fall on the same written place as another hit of the same drum "
            "and are not written twice."
        )
    if counts["unplaced"]:
        warnings.append(
            f"{counted(counts['unplaced'], 'drum hit had', 'drum hits had')} no clear place in the rhythm and "
            f"{'is' if counts['unplaced'] == 1 else 'are'} written at the nearest one."
        )
    return warnings


def _midi_varlen(value: int) -> bytes:
    if not 0 <= value <= 0x0FFFFFFF:
        raise ScoreConstructionError("MIDI tick value is out of range.")
    encoded = bytes([value & 0x7F])
    value >>= 7
    while value:
        encoded = bytes([(value & 0x7F) | 0x80]) + encoded
        value >>= 7
    return encoded


def _notated_percussion_hits(
    measure: Mapping[str, Any],
    position: int,
    *,
    meter: int,
    total_beats: int,
    seen: set[tuple[str, int]],
    slots: set[tuple[str, float]],
) -> list[dict[str, Any]]:
    """Validate one measure's optional percussion hits; return notated ones."""
    hits = measure.get("percussionHits")
    if hits is None:
        return []
    if not isinstance(hits, Sequence) or isinstance(hits, (str, bytes)):
        raise ScoreConstructionError("Measure percussion hits must be a sequence.")
    notated: list[dict[str, Any]] = []
    for hit in hits:
        if not isinstance(hit, Mapping):
            raise ScoreConstructionError("Score percussion hit must be a mapping.")
        identity = (
            _text(hit.get("eventId"), "percussion eventId"),
            _integer(hit.get("hitIndex"), "percussion hitIndex", minimum=0, maximum=63),
        )
        if identity in seen:
            raise ScoreConstructionError("Duplicate score percussion hit.")
        seen.add(identity)
        voice = hit.get("broadVoice")
        if voice not in PERCUSSION_NOTATION:
            raise ScoreConstructionError("Score percussion hit has an unsupported voice.")
        beat = _number(
            hit.get("quantizedBeat"), "percussion quantizedBeat", minimum=0.0, maximum=total_beats
        )
        if (
            int(beat // meter) != position
            or (beat * 8 != int(beat * 8) and not is_triplet_position(beat))
            or beat - position * meter >= measure_beats(measure, meter)
        ):
            raise ScoreConstructionError("Score percussion hit timing is inconsistent.")
        strength = _number(hit.get("strength"), "percussion strength", minimum=0.0, maximum=1.0)
        if hit.get("notation") not in _PERCUSSION_NOTATION_STATES:
            raise ScoreConstructionError("Score percussion hit notation state is invalid.")
        if hit["notation"] != "notated":
            continue
        if (voice, beat) in slots:
            raise ScoreConstructionError("Two notated percussion hits share one slot.")
        slots.add((voice, beat))
        stroke = hit.get("stroke")
        if stroke is not None and stroke not in DRUM_STROKES:
            raise ScoreConstructionError("Score percussion hit has an unsupported stroke.")
        notated.append({"broadVoice": voice, "quantizedBeat": beat, "strength": strength, "stroke": stroke})
    return notated


def _short_bars(document: Mapping[str, Any], measures: Sequence[Any], meter: int) -> dict[int, float]:
    """An export document's bars that are shorter than its time signature."""
    try:
        short = short_bars([item if isinstance(item, Mapping) else {} for item in measures], meter)
    except ValueError as exc:
        raise ScoreConstructionError(str(exc)) from exc
    if short and _compound(document, meter):
        raise ScoreConstructionError("Bars of 6/8 and 12/8 cannot be shortened.")
    return short


def _check_note_span(start: float, end: float, position: int, meter: int, short: Mapping[int, float]) -> None:
    """A note starts in its own bar, on a beat that bar has, and lasts some time."""
    if (
        int(start // meter) != position
        or settled(start, meter, short) != start
        or beats_between(start, end, meter, short) <= 0
    ):
        raise ScoreConstructionError("Score note timing is inconsistent.")


def _time_changes(short: Mapping[int, float], meter: int, measure_count: int) -> list[tuple[int, float]]:
    """Bars after the first whose number of beats differs from the bar before: ``(index, beats)``."""
    return [
        (index, short.get(index, meter))
        for index in sorted({*short, *(bar + 1 for bar in short)})
        if 0 < index < measure_count and short.get(index, meter) != short.get(index - 1, meter)
    ]


def score_to_midi_bytes(document: Mapping[str, Any], *, title: str | None = None) -> bytes:
    """Render an SMF type-1 MIDI file with one named track per score part.

    Track 0 carries tempo, meter, key and a marker for every section; the tempo changes
    at bar lines, so that every bar starts where it does in the recording. The parts follow the MusicXML
    export: one track per pitched source part (with its General MIDI
    program), one per fretted instrument, and the drum kit on channel 10.
    Documents without ``scoreParts`` keep one combined pitched track.
    """
    if not isinstance(document, Mapping):
        raise ScoreConstructionError("Score document must be a mapping.")
    if document.get("schemaVersion") != SCORE_SCHEMA_VERSION:
        raise ScoreConstructionError("Unsupported score schema version.")
    tab_instruments = _document_tab_instruments(document)
    tempo = _number(document.get("tempoBpm"), "tempoBpm", minimum=20.0, maximum=300.0)
    measures = document.get("measures")
    if not isinstance(measures, Sequence) or isinstance(measures, (str, bytes)):
        raise ScoreConstructionError("Score measures must be a sequence.")
    meter = _integer(document.get("beatsPerMeasure"), "beatsPerMeasure", minimum=1, maximum=12)
    measure_count = _integer(
        document.get("measureCount"), "measureCount", minimum=1, maximum=_MAX_MEASURES
    )
    if document.get("divisions") != _DIVISIONS:
        raise ScoreConstructionError("Unsupported score divisions.")
    if len(measures) != measure_count:
        raise ScoreConstructionError("Score measure count is inconsistent.")
    swing_ratio = _swing_ratio(document.get("swing"))
    total_beats = measure_count * meter
    short = _short_bars(document, measures, meter)

    def tick_of(position: float) -> int:
        """Ticks from the start; the missing beats of short bars take none."""
        return int(round(beats_between(0.0, swung_beat(position, swing_ratio), meter, short) * _DIVISIONS))

    notes: list[dict[str, Any]] = []
    drum_hits: list[dict[str, Any]] = []
    hit_ids: set[tuple[str, int]] = set()
    hit_slots: set[tuple[str, float]] = set()
    event_ids: set[str] = set()
    for position, measure in enumerate(measures):
        if not isinstance(measure, Mapping):
            raise ScoreConstructionError("Score measure must be a mapping.")
        measure_index = _integer(
            measure.get("measureIndex"),
            "measureIndex",
            minimum=0,
            maximum=_MAX_MEASURES - 1,
        )
        if measure_index != position:
            raise ScoreConstructionError("Score measure index is inconsistent.")
        drum_hits.extend(
            _notated_percussion_hits(
                measure,
                position,
                meter=meter,
                total_beats=total_beats,
                seen=hit_ids,
                slots=hit_slots,
            )
        )
        measure_notes = measure.get("notes", [])
        if not isinstance(measure_notes, Sequence) or isinstance(measure_notes, (str, bytes)):
            raise ScoreConstructionError("Measure notes must be a sequence.")
        for note in measure_notes:
            if not isinstance(note, Mapping):
                raise ScoreConstructionError("Score note must be a mapping.")
            midi_note = _integer(note.get("midiNote"), "midiNote", minimum=0, maximum=127)
            event_id = _text(note.get("id"), "score note id")
            if event_id in event_ids:
                raise ScoreConstructionError("Duplicate score event ID.")
            event_ids.add(event_id)
            start_beat = _number(
                note.get("quantizedBeat"), "quantizedBeat", minimum=0.0, maximum=total_beats
            )
            end_beat = _number(
                note.get("quantizedEndBeat"),
                "quantizedEndBeat",
                minimum=0.0,
                maximum=total_beats,
            )
            _check_note_span(start_beat, end_beat, position, meter, short)
            start_tick = tick_of(start_beat)
            # From a swung eighth to the last third of its beat there is no time at all.
            end_tick = max(start_tick + 1, tick_of(end_beat))
            source_kind = _text(note.get("sourceKind", "unassigned"), "sourceKind")
            if not _SAFE_SOURCE_KIND.fullmatch(source_kind):
                raise ScoreConstructionError("Score sourceKind is invalid.")
            tab = _parse_note_tab(note.get("tab"), midi_note, tab_instruments)
            notes.append(
                {
                    "start": start_tick,
                    "end": end_tick,
                    "midiNote": midi_note,
                    "id": event_id,
                    "sourceKind": source_kind,
                    "tab": tab["instrument"] if tab else None,
                }
            )
    if len(notes) > _MAX_NOTES:
        raise ScoreConstructionError("Too many MIDI events.")

    # The same parts, in the same order, as the MusicXML export.
    untabbed = [note for note in notes if note["tab"] is None]
    tracks: list[tuple[str, int | None, list[dict[str, Any]]]] = []
    if "scoreParts" in document:
        for item in plan_score_parts(untabbed):
            name, program = plain_part_name(item["id"]), SCORE_PARTS[item["id"]][2]
            members = [
                note for note in untabbed
                if _PART_FOR_SOURCE.get(note["sourceKind"], "other-lines") == item["id"]
            ]
            tracks.append((name, program, members))
    elif untabbed:
        tracks.append(("Draft pitched events", None, untabbed))
    for instrument in TAB_INSTRUMENT_ORDER:
        members = [note for note in notes if note["tab"] == instrument]
        if members:
            tracks.append((_TAB_PART_NAMES[instrument], _TAB_GM_PROGRAMS[instrument], members))

    # A note-off must not silence another still-held copy of the same pitch.
    # Different pitches can share a channel; overlapping unisons cannot, so a
    # part spills them onto spare channels that carry the same program.
    # General MIDI channel 10 is reserved for percussion, never pitched notes.
    pool = [channel for channel in range(16) if channel != PERCUSSION_MIDI_CHANNEL]
    track_payloads: list[bytes] = []
    end_of_score = tick_of(total_beats)

    conductor = bytearray(_midi_title(title) if title else b"")
    tempos = _midi_tempos(measures, meter, tempo)
    conductor += b"\x00\xff\x51\x03" + struct.pack(">I", tempos.pop(0))[1:]
    changes: list[tuple[int, bytes]] = [
        (tick_of(index * meter), b"\xff\x51\x03" + struct.pack(">I", microseconds)[1:])
        for index, microseconds in tempos.items()
    ]
    if _compound(document, meter):
        # 6/8 or 12/8: eighths, a click every dotted quarter (36 MIDI clocks).
        conductor += b"\x00\xff\x58\x04" + bytes((meter * 2, 3, 36, 8))
    else:
        conductor += b"\x00\xff\x58\x04" + _midi_signature(short.get(0, meter))
        for index, beats in _time_changes(short, meter, measure_count):
            changes.append((tick_of(index * meter), b"\xff\x58\x04" + _midi_signature(beats)))
    key = _parse_key_signature(document.get("keySignature"))
    if key:
        # MIDI knows only major/minor: modes use their parent major signature.
        minor = 1 if key["mode"] in _MIDI_MINOR_MODES else 0
        conductor += b"\x00\xff\x59\x02" + struct.pack(">bB", key["fifths"], minor)
        for index, change in _key_changes(document.get("keyChanges"), key, measure_count).items():
            minor = 1 if change["mode"] in _MIDI_MINOR_MODES else 0
            changes.append(
                (tick_of(index * meter), b"\xff\x59\x02" + struct.pack(">bB", change["fifths"], minor))
            )
    # DAWs show these markers above the bars. The text is that of the rehearsal marks in the MusicXML.
    changes.extend(
        (tick_of(index * meter), _midi_text(0x06, name))
        for index, name in _section_rehearsals(document.get("sections"), measure_count).items()
    )
    track_payloads.append(_midi_track(bytes(conductor), changes, end_of_score))

    for name, program, members in tracks:
        channels: list[int] = []
        channel_ends: dict[int, dict[int, int]] = {}
        events: list[tuple[int, bytes]] = []
        for note in sorted(members, key=lambda item: (item["start"], item["end"], item["id"])):
            pitch = note["midiNote"]
            channel = next(
                (ch for ch in channels if channel_ends[ch].get(pitch, 0) <= note["start"]),
                None,
            )
            if channel is None:
                if not pool:
                    raise ScoreConstructionError("MIDI overlapping unison channel limit exceeded.")
                channel = pool.pop(0)
                channels.append(channel)
                channel_ends[channel] = {}
            channel_ends[channel][pitch] = note["end"]
            events.append((note["start"], bytes((0x90 | channel, pitch, _MIDI_VELOCITY))))
            events.append((note["end"], bytes((0x80 | channel, pitch, 0x40))))
        head = bytearray(_midi_track_name(name))
        if program is not None:
            for channel in channels:
                head += b"\x00" + bytes((0xC0 | channel, program - 1))
        track_payloads.append(_midi_track(bytes(head), events, end_of_score))

    if drum_hits:
        # Percussion uses only General MIDI channel 10 and the documented table.
        # Velocity follows measured onset strength and the strokes that a musician marked; nothing else is inferred.
        events = []
        marked = any(hit["stroke"] for hit in drum_hits)
        for hit in drum_hits:
            gm_note = PERCUSSION_NOTATION[hit["broadVoice"]][3]
            start_tick = tick_of(hit["quantizedBeat"])
            velocity = max(1, min(127, int(round(40 + 80 * hit["strength"]))))
            if marked:
                # The marked strokes stand out from the plain ones, however strong those were.
                velocity = {"accent": 127, "ghost": 30}.get(hit["stroke"], min(100, velocity))
            events.append(
                (start_tick, bytes((0x90 | PERCUSSION_MIDI_CHANNEL, gm_note, velocity)))
            )
            events.append(
                (
                    start_tick + _PERCUSSION_MIDI_TICKS,
                    bytes((0x80 | PERCUSSION_MIDI_CHANNEL, gm_note, 0x40)),
                )
            )
        track_payloads.append(
            _midi_track(_midi_track_name(_DRUM_PART_NAME), events, end_of_score)
        )

    header = struct.pack(">4sIHHH", b"MThd", 6, 1, len(track_payloads), _DIVISIONS)
    return header + b"".join(
        struct.pack(">4sI", b"MTrk", len(payload)) + payload for payload in track_payloads
    )


# A bar line of the MIDI file may lie this far from the recording's before the tempo is set anew.
_MIDI_TEMPO_SLACK_SECONDS = 0.010


def _midi_tempos(measures: Sequence[Any], meter: int, tempo: float) -> dict[int, int]:
    """Microseconds per quarter note from bar 0 on, and from every bar where the tempo changes.

    The score's own tempo stays as long as it keeps the bar lines where the
    recording has them. Bars without times keep it throughout.
    """
    current = int(round(60_000_000 / tempo))
    tempos = {0: current}
    try:
        starts, ends, lengths = bar_times(measures, meter)
    except ValueError:
        return tempos
    clock = starts[0]
    for index, (end, beats) in enumerate(zip(ends, lengths)):
        if abs(clock + current * beats / 1e6 - end) > _MIDI_TEMPO_SLACK_SECONDS:
            current = min(0xFFFFFF, max(1, int(round((end - clock) * 1e6 / beats))))
            tempos[index] = current
        clock += current * beats / 1e6
    return tempos


def _midi_signature(beats: float) -> bytes:
    count, unit = signature_of(beats)
    return bytes((count, 3 if unit == 8 else 2, 24, 8))


def _midi_track_name(name: str) -> bytes:
    encoded = name.encode("ascii", "replace")[:127]
    return b"\x00\xff\x03" + _midi_varlen(len(encoded)) + encoded


def _midi_title(title: str) -> bytes:
    """The name of the whole file: that of its first track."""
    return b"\x00" + _midi_text(0x03, title)


def _midi_text(kind: int, text: str) -> bytes:
    """A text event, without its time. Long text is cut between characters, never within one."""
    encoded = text.encode("utf-8")[:120].decode("utf-8", "ignore").encode("utf-8")
    return bytes((0xFF, kind)) + _midi_varlen(len(encoded)) + encoded


def _midi_track(head: bytes, events: list[tuple[int, bytes]], end_tick: int) -> bytes:
    """One track: tick-0 meta and program events, then sorted channel events.

    Sorting by ``(tick, bytes)`` puts note-offs (0x8n) before note-ons (0x9n)
    at the same tick, so a re-struck pitch is released first.
    """
    track = bytearray(head)
    last_tick = 0
    for tick, payload in sorted(events, key=lambda item: (item[0], item[1])):
        track += _midi_varlen(tick - last_tick) + payload
        last_tick = tick
    track += _midi_varlen(max(0, end_tick - last_tick)) + b"\xff\x2f\x00"
    return bytes(track)


def _append_forward(parent: ET.Element, duration_ticks: int) -> None:
    if duration_ticks <= 0:
        return
    forward = ET.SubElement(parent, "forward")
    ET.SubElement(forward, "duration").text = str(duration_ticks)


def _parse_key_signature(value: Any) -> dict[str, Any] | None:
    """Validate an optional ``{fifths, mode}`` key signature."""
    if value is None:
        return None
    if not isinstance(value, Mapping) or set(value) != {"fifths", "mode"}:
        raise ScoreConstructionError("Key signature is malformed.")
    fifths = _integer(value["fifths"], "keySignature.fifths", minimum=-7, maximum=7)
    if value["mode"] not in _KEY_MODES:
        raise ScoreConstructionError("Key signature mode is unsupported.")
    return {"fifths": fifths, "mode": value["mode"]}


def _key_changes(value: Any, key: Mapping[str, Any] | None, measure_count: int) -> dict[int, dict[str, Any]]:
    """The bars where the key signature changes: bar index to signature."""
    if not value:
        return {}
    if key is None or not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ScoreConstructionError("keyChanges need a key signature to change from.")
    changes: dict[int, dict[str, Any]] = {}
    previous = 0
    for item in value:
        if not isinstance(item, Mapping):
            raise ScoreConstructionError("A key change is malformed.")
        start = _integer(item.get("startMeasure"), "keyChanges.startMeasure", minimum=1, maximum=measure_count - 1)
        signature = _parse_key_signature(item.get("keySignature"))
        if start <= previous or signature is None:
            raise ScoreConstructionError("Key changes must be in order and name a signature.")
        changes[start], previous = signature, start
    return changes


def _key_alterations(key: Mapping[str, Any] | None) -> dict[str, int]:
    """Return the step alterations implied by a key signature."""
    if not key:
        return {}
    fifths = key["fifths"]
    if fifths >= 0:
        return {step: 1 for step in _SHARP_ORDER[:fifths]}
    return {step: -1 for step in tuple(reversed(_SHARP_ORDER))[: -fifths]}


def _append_key(attrs: ET.Element, key: Mapping[str, Any] | None) -> None:
    if key:
        key_el = ET.SubElement(attrs, "key")
        ET.SubElement(key_el, "fifths").text = str(key["fifths"])
        ET.SubElement(key_el, "mode").text = key["mode"]


#: Noteheads of doubtful notes on the notation page. Dark enough to read on white, light enough to tell from black.
_GREY_NOTE = "#949494"
#: Doubtful chord symbols there. Text needs more contrast than a notehead.
_GREY_CHORD = "#707070"


def _musicxml_note(
    measure: ET.Element,
    *,
    midi_note: int,
    duration_ticks: int,
    voice: int,
    tie_stop: bool,
    tie_start: bool,
    staff: int = 1,
    technical: tuple[int, int] | None = None,
    spelled: tuple[str, int],
    chord: bool = False,
    ratio: tuple[int, int] | None = None,
    tuplet: str | None = None,
    grey: bool = False,
    mark: str | None = None,
) -> None:
    step, alter = spelled
    note_el = ET.SubElement(measure, "note", {NOTE_MARK: mark} if mark else {})
    if chord:
        ET.SubElement(note_el, "chord")
    pitch_el = ET.SubElement(note_el, "pitch")
    ET.SubElement(pitch_el, "step").text = step
    if alter:
        ET.SubElement(pitch_el, "alter").text = str(alter)
    ET.SubElement(pitch_el, "octave").text = str(written_octave(midi_note, alter))
    ET.SubElement(note_el, "duration").text = str(duration_ticks)
    tie_types = (["stop"] if tie_stop else []) + (["start"] if tie_start else [])
    for tie_type in tie_types:
        ET.SubElement(note_el, "tie", type=tie_type)
    ET.SubElement(note_el, "voice").text = str(voice)
    if ratio is not None:
        _append_time_modification(note_el, *ratio)
    if grey:
        ET.SubElement(note_el, "notehead", color=_GREY_NOTE).text = "normal"
    ET.SubElement(note_el, "staff").text = str(staff)
    if tie_types or technical is not None or tuplet:
        notations = ET.SubElement(note_el, "notations")
        for tie_type in tie_types:
            ET.SubElement(notations, "tied", type=tie_type)
        if tuplet:
            ET.SubElement(notations, "tuplet", type=tuplet, bracket="yes")
        if technical is not None:
            technical_el = ET.SubElement(notations, "technical")
            ET.SubElement(technical_el, "string").text = str(technical[0])
            ET.SubElement(technical_el, "fret").text = str(technical[1])


def _append_time_modification(note_el: ET.Element, actual: int = 3, normal: int = 2) -> None:
    """``actual`` notes in the time of ``normal``: 3:2 for triplets, 6:4 for sextuplets."""
    modification = ET.SubElement(note_el, "time-modification")
    ET.SubElement(modification, "actual-notes").text = str(actual)
    ET.SubElement(modification, "normal-notes").text = str(normal)


def _musicxml_rest(
    measure: ET.Element,
    *,
    duration_ticks: int,
    voice: int,
    staff: int | None,
    tuplet: str | None,
    ratio: tuple[int, int] = (3, 2),
) -> None:
    """A rest inside a tuplet group, so the group reads complete."""
    note_el = ET.SubElement(measure, "note")
    ET.SubElement(note_el, "rest")
    ET.SubElement(note_el, "duration").text = str(duration_ticks)
    ET.SubElement(note_el, "voice").text = str(voice)
    _append_time_modification(note_el, *ratio)
    if staff is not None:
        ET.SubElement(note_el, "staff").text = str(staff)
    if tuplet:
        ET.SubElement(ET.SubElement(note_el, "notations"), "tuplet", type=tuplet, bracket="yes")


def _part_clef(part_id: str, pitches: Sequence[int]) -> str:
    """Choose a clef from a part's range (documented in the cycle-13 issue)."""
    ordered = sorted(pitches)
    median = ordered[len(ordered) // 2]
    lowest, highest = ordered[0], ordered[-1]
    if part_id == "accompaniment":
        if lowest < _GRAND_SPLIT <= highest:
            return "grand"
        return "treble" if median >= _GRAND_SPLIT else "bass"
    if part_id == "bass-line":
        return "bass-8vb" if median < 48 else "bass"
    if part_id in {"lead-vocal", "melody"}:
        if median >= 60:
            return "treble"
        return "treble-8vb" if median >= 48 else "bass"
    if lowest < 55 and highest > 67 and highest - lowest >= 24:
        return "grand"
    return "treble" if median >= _GRAND_SPLIT else "bass"


def plain_part_name(part_id: str) -> str:
    """What a musician calls a part, for downloads and pages."""
    return _PLAIN_PART_NAMES[part_id]


def part_of_source(source_kind: Any) -> str:
    """The instrument part a source line is written in."""
    return _PART_FOR_SOURCE.get(source_kind, "other-lines")


def plan_score_parts(notes: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Group untabbed notes into instrument parts by their source line."""
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for note in notes:
        part_id = _PART_FOR_SOURCE.get(note.get("sourceKind", "unassigned"), "other-lines")
        grouped.setdefault(part_id, []).append(note)
    plan = []
    for part_id, (name, _sources, _program) in SCORE_PARTS.items():
        members = grouped.get(part_id)
        if not members:
            continue
        plan.append(
            {
                "id": part_id,
                "name": name,
                "sourceKinds": sorted({note.get("sourceKind", "unassigned") for note in members}),
                "clef": _part_clef(part_id, [note["midiNote"] for note in members]),
                "noteCount": len(members),
            }
        )
    return plan


def _document_tab_instruments(document: Mapping[str, Any]) -> dict[str, TabInstrument]:
    """The fretted instruments in the tunings the document's tablature uses."""
    tunings = document.get("tabTunings")
    capo = document.get("tabCapo")
    if tunings is None and capo is None:
        return dict(TAB_INSTRUMENTS)
    tunings = {} if tunings is None else tunings
    capo = {} if capo is None else capo
    if (
        not isinstance(tunings, Mapping)
        or set(tunings) - set(TAB_TUNINGS)
        or not isinstance(capo, Mapping)
        or set(capo) - set(TAB_TUNINGS)
    ):
        raise ScoreConstructionError("Score tablature tunings are invalid.")
    try:
        return {
            instrument_id: tuned_instrument(
                instrument_id, tunings.get(instrument_id, "standard"), capo.get(instrument_id, 0)
            )
            for instrument_id in TAB_INSTRUMENTS
        }
    except TablatureError as exc:
        raise ScoreConstructionError("Score tablature tunings are invalid.") from exc


def _parse_note_tab(
    value: Any, midi_note: int, instruments: Mapping[str, TabInstrument] | None = None
) -> dict[str, Any] | None:
    """Validate one note's optional tablature suggestion."""
    if value is None:
        return None
    if not isinstance(value, Mapping) or set(value) != {"instrument", "status", "string", "fret"}:
        raise ScoreConstructionError("Score note tablature is malformed.")
    instrument = value["instrument"]
    status = value["status"]
    if instrument not in TAB_INSTRUMENTS or status not in TAB_STATUSES:
        raise ScoreConstructionError("Score note tablature is unsupported.")
    string, fret = value["string"], value["fret"]
    if status == "assigned":
        if (
            isinstance(string, bool)
            or isinstance(fret, bool)
            or not isinstance(string, int)
            or not isinstance(fret, int)
            or not tab_position_is_consistent(midi_note, instrument, string, fret, instruments)
        ):
            raise ScoreConstructionError("Score note tablature does not sound the note's pitch.")
    elif string is not None or fret is not None:
        raise ScoreConstructionError("An unassigned tablature note cannot name a position.")
    return {"instrument": instrument, "status": status, "string": string, "fret": fret}


def _parse_technique(value: Any) -> dict[str, str | None] | None:
    try:
        return None if value is None else technique_of(value)
    except ValueError as exc:
        raise ScoreConstructionError(str(exc)) from None


def _voice_lanes(notes: Sequence[Mapping[str, Any]], first_voice: int) -> tuple[dict[str, int], int]:
    """Keep source kinds in separate voices and split overlaps into more voices.

    Notes of one source that start and end at the same time are one chord, so
    they share a voice; only notes that overlap with different timing need
    another voice.
    """
    voice_by_id: dict[str, int] = {}
    next_voice = first_voice
    for source_kind in sorted({note["sourceKind"] for note in notes}):
        source_notes = sorted(
            (note for note in notes if note["sourceKind"] == source_kind),
            key=lambda item: (item["quantizedBeat"], item["quantizedEndBeat"], item["id"]),
        )
        # Per lane: (start, end) of the chord it is holding.
        lanes: list[tuple[float, float]] = []
        for note in source_notes:
            span = (note["quantizedBeat"], note["quantizedEndBeat"])
            lane = next((index for index, held in enumerate(lanes) if held == span), None)
            if lane is None:
                lane = next(
                    (index for index, held in enumerate(lanes) if held[1] <= span[0]),
                    None,
                )
            if lane is None:
                lane = len(lanes)
                lanes.append(span)
            else:
                lanes[lane] = span
            voice_by_id[note["id"]] = next_voice + lane
        next_voice += len(lanes)
    return voice_by_id, next_voice


def _measure_fragments(
    notes: Sequence[Mapping[str, Any]],
    voice_by_id: Mapping[str, int],
    *,
    meter: int,
    budget: list[int],
    short: Mapping[int, float] | None = None,
) -> dict[int, dict[int, list[dict[str, Any]]]]:
    """Split sustained notes at bar lines; bound the total fragment count."""
    fragments_by_measure: dict[int, dict[int, list[dict[str, Any]]]] = {}
    for note in notes:
        first_measure = int(note["quantizedBeat"] // meter)
        end_measure = int(math.ceil(note["quantizedEndBeat"] / meter))
        budget[0] += end_measure - first_measure
        if budget[0] > _MAX_MUSICXML_FRAGMENTS:
            raise ScoreConstructionError(
                "MusicXML note splitting exceeds the supported fragment limit."
            )
        for position in range(first_measure, end_measure):
            bar_start = position * meter
            bar_end = bar_start + (short or {}).get(position, meter)
            fragment_start = max(note["quantizedBeat"], bar_start)
            fragment_end = min(note["quantizedEndBeat"], bar_end)
            if fragment_start >= fragment_end:
                continue
            fragment = {
                **note,
                "localStartBeat": fragment_start - bar_start,
                "localEndBeat": fragment_end - bar_start,
                "tieStop": note["quantizedBeat"] < bar_start,
                "tieStart": note["quantizedEndBeat"] > bar_start + meter,
                "voice": voice_by_id[note["id"]],
            }
            fragments_by_measure.setdefault(position, {}).setdefault(
                fragment["voice"], []
            ).append(fragment)
    return fragments_by_measure


_TRIPLET_TICKS = _DIVISIONS // 3
_SEXTUPLET_TICKS = _DIVISIONS // 6
_SIXTEENTH_TICKS = _DIVISIONS // 4
# Written values a tuplet note may take, in plain (untupled) ticks: sixteenth,
# dotted sixteenth, eighth, dotted eighth, quarter, dotted quarter, half, dotted half, whole.
_PLAIN_VALUES = (1920, 1440, 960, 720, 480, 360, 240, 180, 120)


def _lane_tuplet_groups(spans: Sequence[tuple[int, int]], bar_ticks: int) -> list[tuple[int, int, int, int]]:
    """Tuplet groups of one voice in a bar: ``(start, end, actual, normal)`` in ticks.

    - A beat whose note boundaries fall only on its thirds is an eighth-note
      triplet, 3 in the time of 2.
    - A beat whose boundaries fall on its sixths (and on at least one odd
      sixth, or on a third and the half) is a sixteenth-note sextuplet, 6 in
      the time of 4.
    - Two triplet beats joined by a note that crosses the beat between them are
      one quarter-note triplet group over both beats.
    - Four beats, from the first or another odd one, whose only note boundaries
      are their two thirds are one half-note triplet.
    - A beat with boundaries on thirds or sixths and on sixteenths too, as when a
      musician is halfway through writing a triplet, is written in twelfths,
      12 in the time of 8, so that every note has a value. With thirty-seconds
      beside thirds it takes 24 in the time of 16.
    """
    offsets: dict[int, set[int]] = {}
    for tick in {tick for span in spans for tick in span}:
        offset = tick % _DIVISIONS
        if offset:
            offsets.setdefault(tick // _DIVISIONS, set()).add(offset)
    thirds = {_TRIPLET_TICKS, 2 * _TRIPLET_TICKS}
    sixths = {_SEXTUPLET_TICKS * step for step in range(1, 6)}
    kinds: dict[int, int] = {}
    for beat, values in offsets.items():
        if values <= thirds:
            kinds[beat] = 3
        elif values <= sixths and (values & {_SEXTUPLET_TICKS, 5 * _SEXTUPLET_TICKS} or (values & thirds and _DIVISIONS // 2 in values)):
            kinds[beat] = 6
        elif values & sixths - {_DIVISIONS // 2} and all(tick % (_DIVISIONS // 12) == 0 for tick in values):
            kinds[beat] = 12
        elif values & sixths - {_DIVISIONS // 2} and all(tick % (_DIVISIONS // 24) == 0 for tick in values):
            kinds[beat] = 24
    groups: list[tuple[int, int, int, int]] = []
    beat_ticks = _DIVISIONS
    used: set[int] = set()
    ticks = {tick for span in spans for tick in span}
    for start in range(0, bar_ticks - 4 * beat_ticks + 1, 2 * beat_ticks):
        if start // beat_ticks not in used and {tick - start for tick in ticks if 0 < tick - start < 4 * beat_ticks} == {
            4 * _TRIPLET_TICKS, 8 * _TRIPLET_TICKS,
        }:
            groups.append((start, start + 4 * beat_ticks, 3, 2))
            used.update(range(start // beat_ticks, start // beat_ticks + 4))
    for beat in sorted(kinds):
        if beat in used:
            continue
        joined = (
            kinds[beat] == 3
            and kinds.get(beat + 1) == 3
            and any(start < (beat + 1) * beat_ticks < end and start >= beat * beat_ticks and end <= (beat + 2) * beat_ticks for start, end in spans)
        )
        if joined:
            groups.append((beat * beat_ticks, (beat + 2) * beat_ticks, 3, 2))
            used.update((beat, beat + 1))
        else:
            actual, normal = {3: (3, 2), 6: (6, 4), 12: (12, 8), 24: (24, 16)}[kinds[beat]]
            groups.append((beat * beat_ticks, (beat + 1) * beat_ticks, actual, normal))
            used.add(beat)
    return sorted(groups)


def _tuplet_values(duration: int, actual: int, normal: int) -> list[int]:
    """Split a tuplet length into written tuplet values, longest first."""
    fine = {12: (_DIVISIONS // 8,), 24: (_DIVISIONS * 3 // 16, _DIVISIONS // 8, _DIVISIONS // 16)}
    plain_values = (*_PLAIN_VALUES, *fine.get(actual, ()))
    values = [plain * normal // actual for plain in plain_values if plain * normal % actual == 0]
    pieces: list[int] = []
    remaining = duration
    while remaining > 0:
        value = next((value for value in values if value <= remaining), None)
        if value is None:
            return pieces + [remaining]  # not a tuplet multiple: leave it whole
        pieces.append(value)
        remaining -= value
    return pieces


def _lane_elements(fragments: Sequence[Mapping[str, Any]], bar_ticks: int) -> list[dict[str, Any]]:
    """One voice's notes, rests and spacers in bar order, with tuplet markup.

    Notes are split, tied, where they cross into or out of a tuplet group and
    where a length inside a group is not one written tuplet value, so every
    piece is a single tuplet value inside one group or a plain value outside.
    Gaps inside a group become rests so the group reads complete; other gaps
    are spacers here, which :mod:`app.engraving` turns into rests.
    """
    ordered = sorted(
        fragments,
        key=lambda item: (item["localStartBeat"], item["localEndBeat"], item["midiNote"], item["id"]),
    )
    spans = [
        (int(round(item["localStartBeat"] * _DIVISIONS)), int(round(item["localEndBeat"] * _DIVISIONS)))
        for item in ordered
    ]
    groups = _lane_tuplet_groups(spans, bar_ticks)
    cuts = sorted({tick for start, end, _a, _n in groups for tick in (start, end)})

    def group_of(start: int, end: int) -> int | None:
        for index, (group_start, group_end, _a, _n) in enumerate(groups):
            if group_start <= start and end <= group_end:
                return index
        return None

    def split(start: int, end: int) -> list[tuple[int, int, int | None]]:
        """Pieces of ``[start, end)`` at group edges, then at tuplet values inside groups."""
        bounds = [start] + [tick for tick in cuts if start < tick < end] + [end]
        pieces: list[tuple[int, int, int | None]] = []
        for a, b in zip(bounds, bounds[1:]):
            if b <= a:
                continue
            group = group_of(a, b)
            if group is None:
                pieces.append((a, b, None))
                continue
            _gs, _ge, actual, normal = groups[group]
            cursor = a
            for value in _tuplet_values(b - a, actual, normal):
                pieces.append((cursor, cursor + value, group))
                cursor += value
        return pieces

    def gap(start: int, end: int) -> list[dict[str, Any]]:
        return [
            {"kind": "rest" if group is not None else "forward", "start": a, "end": b, "group": group, "tuplet": None}
            for a, b, group in split(start, end)
        ]

    elements: list[dict[str, Any]] = []
    cursor = 0
    for (start, end), members in itertools.groupby(zip(ordered, spans), key=lambda item: item[1]):
        if start < cursor or end <= start:
            raise ScoreConstructionError("Overlapping score notes share a MusicXML voice.")
        elements.extend(gap(cursor, start))
        chord = [fragment for fragment, _span in members]
        pieces = split(start, end)
        # A chord in several tied pieces is written piece by piece, since a chord note belongs to the note before it.
        for position, (a, b, group) in enumerate(pieces):
            for index, fragment in enumerate(chord):
                elements.append(
                    {
                        "kind": "note", "start": a, "end": b, "fragment": fragment, "chord": index > 0,
                        "tieStop": fragment["tieStop"] if position == 0 else True,
                        "tieStart": fragment["tieStart"] if position == len(pieces) - 1 else True,
                        "group": group, "tuplet": None,
                    }
                )
        cursor = end
    elements.extend(gap(cursor, bar_ticks))
    # Bracket each group from its first to its last element; chord notes after
    # the first carry no bracket of their own.
    for index in range(len(groups)):
        members = [element for element in elements if element["group"] == index and not element.get("chord")]
        if len(members) > 1:
            members[0]["tuplet"] = "start"
            members[-1]["tuplet"] = "stop"
    for element in elements:
        group = element["group"]
        element["ratio"] = None if group is None else groups[group][2:]
    return elements


def _write_measure_voices(
    measure_el: ET.Element,
    voices: Sequence[tuple[int, Sequence[Mapping[str, Any]], int, bool]],
    bar_ticks: int,
) -> None:
    """Write ``(voice, fragments, staff, with_tab)`` lanes separated by backups.

    A forward is only a timing spacer; :mod:`app.engraving` writes the rests.
    """
    if not voices:
        _append_forward(measure_el, bar_ticks)
        return
    for index, (voice, fragments, staff, with_tab) in enumerate(voices):
        if index:
            ET.SubElement(ET.SubElement(measure_el, "backup"), "duration").text = str(bar_ticks)
        for element in _lane_elements(fragments, bar_ticks):
            if element["kind"] == "forward":
                _append_forward(measure_el, element["end"] - element["start"])
            elif element["kind"] == "rest":
                _musicxml_rest(
                    measure_el,
                    duration_ticks=element["end"] - element["start"],
                    voice=voice,
                    staff=staff,
                    tuplet=element["tuplet"],
                    ratio=element["ratio"],
                )
            else:
                fragment = element["fragment"]
                tab = fragment.get("tab")
                _musicxml_note(
                    measure_el,
                    midi_note=fragment["midiNote"],
                    duration_ticks=element["end"] - element["start"],
                    voice=voice,
                    tie_stop=element["tieStop"],
                    tie_start=element["tieStart"],
                    staff=staff,
                    technical=(tab["string"], tab["fret"]) if with_tab else None,
                    spelled=fragment["spelled"],
                    chord=element["chord"],
                    ratio=element["ratio"],
                    tuplet=element["tuplet"],
                    grey=fragment.get("grey") is True,
                    mark=fragment["id"] if fragment.get("marked") else None,
                )


def _musicxml_tab_score_part(part_list: ET.Element, instrument_id: str) -> None:
    part_id = _TAB_PART_IDS[instrument_id]
    score_part = ET.SubElement(part_list, "score-part", id=part_id)
    ET.SubElement(score_part, "part-name").text = _TAB_PART_NAMES[instrument_id]
    instrument = ET.SubElement(score_part, "score-instrument", id=f"{part_id}-I1")
    ET.SubElement(instrument, "instrument-name").text = TAB_INSTRUMENTS[instrument_id].label
    midi = ET.SubElement(score_part, "midi-instrument", id=f"{part_id}-I1")
    ET.SubElement(midi, "midi-program").text = str(_TAB_GM_PROGRAMS[instrument_id])


def _write_signature(time_el: ET.Element, beats: float) -> None:
    count, unit = signature_of(beats)
    ET.SubElement(time_el, "beats").text = str(count)
    ET.SubElement(time_el, "beat-type").text = str(unit)


def _append_signature_change(
    measure_el: ET.Element, *, beats: float | None = None, key: Mapping[str, Any] | None = None, tab: bool = False
) -> None:
    """A new key or time signature at the start of a bar that is not the first.

    With ``tab``, the key belongs to the standard staff only: TAB lines carry no signature.
    """
    attrs = ET.SubElement(measure_el, "attributes")
    _append_key(attrs, key)
    if tab and key:
        attrs.find("key").set("number", "1")
    if beats is not None:
        time_el = ET.SubElement(attrs, "time")
        _write_signature(time_el, beats)


def _musicxml_tab_part(
    root: ET.Element,
    instrument_id: str,
    notes: Sequence[Mapping[str, Any]],
    *,
    instrument: TabInstrument | None = None,
    measure_count: int,
    meter: int,
    budget: list[int],
    key: Mapping[str, Any] | None = None,
    directions: tuple[Sequence[Mapping[str, Any]], float] | None = None,
    shapes: Mapping[str, Any] | None = None,
    measures: Sequence[Mapping[str, Any]] = (),
    tempo: float,
    short: Mapping[int, float],
    key_changes: Mapping[int, Mapping[str, Any]],
) -> None:
    """Write one fretted instrument: standard staff 1 and TAB staff 2.

    Both staves carry the same notes and durations so they stay synchronized;
    notes without a playable position appear only on the standard staff.
    """
    instrument = instrument or TAB_INSTRUMENTS[instrument_id]
    voice_by_id, next_voice = _voice_lanes(notes, 1)
    standard = _measure_fragments(notes, voice_by_id, meter=meter, budget=budget, short=short)
    fingered = [note for note in notes if note["tab"]["status"] == "assigned"]
    tab_voice_by_id = {
        note_id: voice + max(4, next_voice - 1)
        for note_id, voice in voice_by_id.items()
    }
    tab = _measure_fragments(fingered, tab_voice_by_id, meter=meter, budget=budget, short=short)
    bar_ticks = [int(short.get(index, meter) * _DIVISIONS) for index in range(measure_count)]
    changes = dict(_time_changes(short, meter, measure_count))
    # The TAB lines are tuned to the strings as a capo makes them sound, so
    # frets count from the capo; the player is told where it is.
    capo_mark = _capo_mark(shapes) if shapes is not None else None
    part = ET.SubElement(root, "part", id=_TAB_PART_IDS[instrument_id])
    for position in range(measure_count):
        measure_el = ET.SubElement(part, "measure", number=str(position + 1))
        if position == 0:
            attrs = ET.SubElement(measure_el, "attributes")
            ET.SubElement(attrs, "divisions").text = str(_DIVISIONS)
            _append_key(attrs, key)
            time_el = ET.SubElement(attrs, "time")
            _write_signature(time_el, short.get(0, meter))
            ET.SubElement(attrs, "staves").text = "2"
            sign, line = _TAB_CLEFS[instrument_id]
            clef = ET.SubElement(attrs, "clef", number="1")
            ET.SubElement(clef, "sign").text = sign
            ET.SubElement(clef, "line").text = line
            # Fretted instruments sound an octave below written pitch; pitches
            # stay at sounding pitch and the clef carries the octave.
            ET.SubElement(clef, "clef-octave-change").text = "-1"
            tab_clef = ET.SubElement(attrs, "clef", number="2")
            ET.SubElement(tab_clef, "sign").text = "TAB"
            ET.SubElement(tab_clef, "line").text = "5"
            details = ET.SubElement(attrs, "staff-details", number="2")
            ET.SubElement(details, "staff-lines").text = str(len(instrument.strings))
            for line_number, open_note in enumerate(reversed(instrument.strings), start=1):
                tuning = ET.SubElement(details, "staff-tuning", line=str(line_number))
                pitch_class = open_note % 12
                ET.SubElement(tuning, "tuning-step").text = _STEP_BASE[pitch_class]
                if _STEP_ALTER[pitch_class]:
                    ET.SubElement(tuning, "tuning-alter").text = "1"
                ET.SubElement(tuning, "tuning-octave").text = str(open_note // 12 - 1)
        elif position in changes or position in key_changes:
            _append_signature_change(measure_el, beats=changes.get(position), key=key_changes.get(position), tab=True)
        if directions is not None:
            _append_directions(
                measure_el, directions[0][position], tempo=directions[1] if position == 0 else None,
                capo=capo_mark,
            )
        elif capo_mark is not None and position == 0:
            # Written as a tempo-line text (at the tempo already in force): notation
            # viewers join two plain texts at one spot, and the first shape is there.
            direction = ET.SubElement(measure_el, "direction", placement="above")
            ET.SubElement(ET.SubElement(direction, "direction-type"), "words").text = capo_mark
            ET.SubElement(direction, "staff").text = "1"
            ET.SubElement(direction, "sound", tempo=f"{tempo:.6g}")
        if shapes is not None:
            _append_chord_shapes(measure_el, measures[position], shapes["bars"][position])
        lanes = [
            (voice, fragments, 1, False)
            for voice, fragments in sorted(standard.get(position, {}).items())
        ] + [
            (voice, fragments, 2, True)
            for voice, fragments in sorted(tab.get(position, {}).items())
        ]
        _write_measure_voices(measure_el, lanes, bar_ticks[position])


def _percussion_instrument_id(voice: str) -> str:
    return f"P2-I{PERCUSSION_NOTATION[voice][3]}"


def _musicxml_percussion_score_part(part_list: ET.Element, voices: Sequence[str]) -> None:
    score_part = ET.SubElement(part_list, "score-part", id="P2")
    ET.SubElement(score_part, "part-name").text = _DRUM_PART_NAME
    for voice in voices:
        instrument = ET.SubElement(
            score_part, "score-instrument", id=_percussion_instrument_id(voice)
        )
        label = _DRUM_SOUND_NAMES[voice]
        if voice == UNRESOLVED_PERCUSSION_VOICE:
            label += " (review)"
        ET.SubElement(instrument, "instrument-name").text = label
    for voice in voices:
        midi = ET.SubElement(
            score_part, "midi-instrument", id=_percussion_instrument_id(voice)
        )
        ET.SubElement(midi, "midi-channel").text = str(PERCUSSION_MIDI_CHANNEL + 1)
        # MusicXML numbers unpitched MIDI keys from 1.
        ET.SubElement(midi, "midi-unpitched").text = str(PERCUSSION_NOTATION[voice][3] + 1)


def _musicxml_percussion_part(
    root: ET.Element,
    hits_by_measure: Sequence[Sequence[Mapping[str, Any]]],
    *,
    meter: int,
    short: Mapping[int, float],
    unresolved_present: bool,
    directions: tuple[Sequence[Mapping[str, Any]], float] | None = None,
) -> None:
    """Write broad drum voices as unpitched notes on a percussion staff.

    Hands and the low drum use two conventional voices (stems up and down).
    Every hit lasts an eighth here, or up to a hit a sixteenth later;
    :mod:`app.engraving` lets it last until the next hit or beat and writes the
    rests and beams.
    """
    slot_ticks = _DIVISIONS // 2
    bar_ticks = [int(short.get(index, meter) * _DIVISIONS) for index in range(len(hits_by_measure))]
    changes = dict(_time_changes(short, meter, len(hits_by_measure)))
    part = ET.SubElement(root, "part", id="P2")
    order = list(PERCUSSION_NOTATION)
    for position, hits in enumerate(hits_by_measure):
        measure_el = ET.SubElement(part, "measure", number=str(position + 1))
        if position == 0:
            attrs = ET.SubElement(measure_el, "attributes")
            ET.SubElement(attrs, "divisions").text = str(_DIVISIONS)
            time_el = ET.SubElement(attrs, "time")
            _write_signature(time_el, short.get(0, meter))
            ET.SubElement(ET.SubElement(attrs, "clef"), "sign").text = "percussion"
            if unresolved_present:
                direction = ET.SubElement(measure_el, "direction", placement="above")
                ET.SubElement(
                    ET.SubElement(direction, "direction-type"), "words"
                ).text = "Triangle: unknown drum"
        elif position in changes:
            _append_signature_change(measure_el, beats=changes[position])
        if directions is not None:
            _append_directions(
                measure_el, directions[0][position], tempo=directions[1] if position == 0 else None
            )
        groups = (
            (1, "up", [hit for hit in hits if hit["broadVoice"] not in _PERCUSSION_FOOT_VOICES]),
            (2, "down", [hit for hit in hits if hit["broadVoice"] in _PERCUSSION_FOOT_VOICES]),
        )
        written = False
        for voice_number, stem, group in groups:
            if not group:
                continue
            if written:
                ET.SubElement(ET.SubElement(measure_el, "backup"), "duration").text = str(
                    bar_ticks[position]
                )
            written = True
            by_tick: dict[int, list[Mapping[str, Any]]] = {}
            for hit in group:
                tick = int(round((hit["quantizedBeat"] - position * meter) * _DIVISIONS))
                by_tick.setdefault(tick, []).append(hit)
            strokes = [
                {"id": str(tick), "midiNote": 0, "localStartBeat": tick / _DIVISIONS, "localEndBeat": end / _DIVISIONS,
                 "tieStop": False, "tieStart": False}
                for tick, end in _stroke_spans(sorted(by_tick), slot_ticks, bar_ticks[position])
            ]
            for element in _lane_elements(strokes, bar_ticks[position]):
                length, ratio, tuplet = element["end"] - element["start"], element["ratio"], element["tuplet"]
                if element["kind"] == "forward":
                    _append_forward(measure_el, length)
                    continue
                if element["kind"] == "rest" or element["tieStop"]:
                    # A second piece would read as a second stroke: the hit has simply ended.
                    _musicxml_rest(measure_el, duration_ticks=length, voice=voice_number, staff=None, tuplet=tuplet, ratio=ratio)
                    continue
                chord_hits = sorted(by_tick[element["start"]], key=lambda item: order.index(item["broadVoice"]))
                for chord_index, hit in enumerate(chord_hits):
                    step, octave, notehead, _gm, _label = PERCUSSION_NOTATION[hit["broadVoice"]]
                    note_el = ET.SubElement(measure_el, "note")
                    if chord_index:
                        ET.SubElement(note_el, "chord")
                    unpitched = ET.SubElement(note_el, "unpitched")
                    ET.SubElement(unpitched, "display-step").text = step
                    ET.SubElement(unpitched, "display-octave").text = str(octave)
                    ET.SubElement(note_el, "duration").text = str(length)
                    ET.SubElement(
                        note_el, "instrument", id=_percussion_instrument_id(hit["broadVoice"])
                    )
                    ET.SubElement(note_el, "voice").text = str(voice_number)
                    if ratio is not None:
                        _append_time_modification(note_el, *ratio)
                    ET.SubElement(note_el, "stem").text = stem
                    if notehead != "normal" or hit.get("stroke") == "ghost":
                        head = ET.SubElement(note_el, "notehead")
                        head.text = notehead
                        if hit.get("stroke") == "ghost":
                            head.set("parentheses", "yes")
                    # One accent, and one bracket, for all that is struck together.
                    accent = any(item.get("stroke") == "accent" for item in chord_hits)
                    if not chord_index and (accent or tuplet):
                        notations = ET.SubElement(note_el, "notations")
                        if tuplet:
                            ET.SubElement(notations, "tuplet", type=tuplet, bracket="yes")
                        if accent:
                            ET.SubElement(ET.SubElement(notations, "articulations"), "accent")
        if not written:
            _append_forward(measure_el, bar_ticks[position])


def _stroke_spans(ticks: Sequence[int], slot_ticks: int, bar_ticks: int) -> list[tuple[int, int]]:
    """How long each stroke of one voice is written, from ``ticks`` in order.

    An eighth at most, and never over the beat. In a beat in triplets it lasts
    until the next stroke or beat; over two beats in triplets a stroke may
    reach into the second, which writes a quarter-note triplet.
    """
    offsets: dict[int, set[int]] = {}
    for tick in ticks:
        offsets.setdefault(tick // _DIVISIONS, set()).add(tick % _DIVISIONS)
    divided = {beat for beat, values in offsets.items() if any(value % (_SIXTEENTH_TICKS // 2) for value in values)}
    in_thirds = {beat for beat in divided if all(value % _TRIPLET_TICKS == 0 for value in offsets[beat])}
    spans = []
    joined = -1
    for tick, following in zip(ticks, [*ticks[1:], bar_ticks]):
        beat = tick // _DIVISIONS
        beat_end = (beat + 1) * _DIVISIONS
        if beat not in divided:
            spans.append((tick, min(tick + slot_ticks, following, beat_end)))
        elif {beat, beat + 1} <= in_thirds and beat != joined and beat_end < following < beat_end + _DIVISIONS:
            spans.append((tick, following))
            joined = beat + 1
        else:
            spans.append((tick, min(following, beat_end)))
    return spans


def _section_rehearsals(value: Any, measure_count: int) -> dict[int, str]:
    """Bar index -> section letter for a validated section summary, or nothing."""
    if not value:
        return {}
    from app.song_sections import SectionError, validate_sections

    try:
        sections = validate_sections(value, measure_count)["sections"]
    except SectionError as exc:
        raise ScoreConstructionError("Score sections are invalid.") from exc
    return {item["startMeasure"]: item.get("name") or item["label"] for item in sections}


def _has_chord(measure: Mapping[str, Any]) -> bool:
    return measure.get("chordSymbol") is not None or bool(measure.get("chordChanges"))


def _append_directions(
    measure_el: ET.Element,
    measure: Mapping[str, Any],
    *,
    tempo: float | None,
    capo: str | None = None,
) -> None:
    """Tempo and capo mark (first bar only) and the chord symbol, kept as exact text."""
    if tempo is not None:
        direction = ET.SubElement(measure_el, "direction", placement="above")
        if measure.get("swing"):
            # Swung eighths are written straight; the marking tells the reader.
            ET.SubElement(ET.SubElement(direction, "direction-type"), "words").text = "Swing"
        if capo is not None:
            ET.SubElement(ET.SubElement(direction, "direction-type"), "words").text = capo
        direction_type = ET.SubElement(direction, "direction-type")
        metronome = ET.SubElement(direction_type, "metronome")
        ET.SubElement(metronome, "beat-unit").text = "quarter"
        # The printed mark is a whole number a musician can set on a metronome;
        # playback keeps the exact tempo.
        ET.SubElement(metronome, "per-minute").text = str(int(round(tempo)))
        ET.SubElement(direction, "sound", tempo=f"{tempo:.6g}")
    rehearsal = measure.get("rehearsal")
    if rehearsal is not None:
        direction = ET.SubElement(measure_el, "direction", placement="above")
        ET.SubElement(
            ET.SubElement(direction, "direction-type"), "rehearsal", enclosure="square"
        ).text = rehearsal
    chord = measure.get("chordSymbol")
    # A whole-bar symbol (possibly a musician's correction) wins over half-bar changes.
    if chord is not None:
        changes = [{"beat": 0.0, "symbol": chord}]
    else:
        changes = measure.get("chordChanges") or []
    for change in changes:
        offset = int(round(change["beat"] * _DIVISIONS))
        parsed = parse_chord_symbol(change["symbol"])
        if parsed is None:
            # Text the parser does not fully understand is kept exactly, never guessed.
            direction = ET.SubElement(measure_el, "direction", placement="above")
            ET.SubElement(ET.SubElement(direction, "direction-type"), "words").text = change["symbol"]
            if offset:
                ET.SubElement(direction, "offset").text = str(offset)
        else:
            _append_harmony(measure_el, parsed, offset=offset, grey=change["beat"] in measure.get("greyChords", ()))


def _capo_shapes(document: Mapping[str, Any], key: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The shapes a chosen guitar capo makes of the document's chord symbols, and those of each bar under ``bars``."""
    from app.chord_shapes import capo_shapes, shapes_at

    shapes = capo_shapes(
        document["measures"],
        {"capo": document.get("tabCapo"), "tunings": document.get("tabTunings")},
        key_fifths=key["fifths"] if key else None,
        key_changes=document.get("keyChanges"),
    )
    return shapes and {**shapes, "bars": [shapes_at(shapes, bar) for bar in range(len(document["measures"]))]}


def _capo_mark(shapes: Mapping[str, Any]) -> str:
    # Viewers draw the mark above the whole system, so beside other parts it names the guitar.
    player = "Guitar: " if shapes["namesGuitar"] else ""
    return f"{player}Capo {shapes['capo']}" + (", chord shapes in brackets" if any(shapes["bars"]) else "")


def _append_chord_shapes(
    measure_el: ET.Element, measure: Mapping[str, Any], shapes: Mapping[str, str]
) -> None:
    """Write each chord's shape as bracketed text where the chord sounds.

    The chord symbols stay at concert pitch. A shape is plain words, not
    ``<harmony>``, so no program plays it or reads it as the sounding chord.
    On a guitar part that puts it between the standard staff and the TAB.
    """
    chord = measure.get("chordSymbol")
    changes = [{"beat": 0.0, "symbol": chord}] if chord is not None else measure.get("chordChanges") or []
    for change in changes:
        shape = shapes.get(change["symbol"])
        if shape is None:
            continue
        direction = ET.SubElement(measure_el, "direction", placement="below")
        ET.SubElement(ET.SubElement(direction, "direction-type"), "words").text = f"({shape})"
        offset = int(round(change["beat"] * _DIVISIONS))
        if offset:
            ET.SubElement(direction, "offset").text = str(offset)
        ET.SubElement(direction, "staff").text = "1"


# Chord-symbol suffix -> MusicXML <kind> value. Covers the harmony stage's vocabulary
# plus common spellings musicians type as corrections. :mod:`app.chord_names` reads more. Anything else stays <words>.
_HARMONY_KINDS: dict[str, str] = {
    "": "major", "maj": "major", "M": "major",
    "m": "minor", "min": "minor", "-": "minor",
    "dim": "diminished", "o": "diminished", "°": "diminished",
    "aug": "augmented", "+": "augmented",
    "sus2": "suspended-second", "sus4": "suspended-fourth", "sus": "suspended-fourth",
    "5": "power",
    "6": "major-sixth", "m6": "minor-sixth",
    "7": "dominant",
    "maj7": "major-seventh", "M7": "major-seventh", "Δ7": "major-seventh", "Δ": "major-seventh",
    "m7": "minor-seventh", "min7": "minor-seventh", "-7": "minor-seventh",
    "dim7": "diminished-seventh", "o7": "diminished-seventh", "°7": "diminished-seventh",
    "m7b5": "half-diminished", "ø": "half-diminished", "ø7": "half-diminished",
    "aug7": "augmented-seventh", "+7": "augmented-seventh",
    "mMaj7": "major-minor", "mmaj7": "major-minor", "m(maj7)": "major-minor",
    "9": "dominant-ninth", "maj9": "major-ninth", "m9": "minor-ninth",
    "11": "dominant-11th", "13": "dominant-13th",
}
_CHORD_SYMBOL_RE = re.compile(r"([A-G])([#b♯♭]?)(.*?)(?:/([A-G])([#b♯♭]?))?")
_ALTER = {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}


def _validate_chord_changes(value: Any, meter: float) -> None:
    """Chord changes inside a bar: at most one per beat, strictly increasing beats inside the bar."""
    if value is None:
        return
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) > max(2, math.ceil(meter)):
        raise ScoreConstructionError("chordChanges must be a short sequence.")
    previous = -1.0
    for change in value:
        if not isinstance(change, Mapping) or set(change) != {"beat", "symbol"}:
            raise ScoreConstructionError("chordChanges entries are malformed.")
        beat = _number(change["beat"], "chordChanges.beat", minimum=0.0, maximum=meter - 0.5)
        if beat <= previous:
            raise ScoreConstructionError("chordChanges beats must increase.")
        previous = beat
        _text(change["symbol"], "chordChanges.symbol")


def parse_chord_symbol(symbol: str) -> dict[str, Any] | None:
    """Parse a chord symbol into root, MusicXML kind, and optional bass, or None.

    The parse is strict: the whole text must match a known root, suffix, and
    optional slash bass. The original suffix is returned so exports print the
    symbol exactly as written.
    """
    if not isinstance(symbol, str):
        return None
    match = _CHORD_SYMBOL_RE.fullmatch(symbol.strip())
    if match is None:
        return None
    root_step, root_accidental, suffix, bass_step, bass_accidental = match.groups()
    read = (_HARMONY_KINDS[suffix], ()) if suffix in _HARMONY_KINDS else read_kind(suffix)
    if read is None:
        return None
    kind, degrees = read
    parsed: dict[str, Any] = {
        "rootStep": root_step,
        "rootAlter": _ALTER[root_accidental],
        "kind": kind,
        "kindText": suffix,
        "bassStep": None,
        "bassAlter": 0,
        "degrees": degrees,
    }
    if bass_step is not None:
        parsed["bassStep"] = bass_step
        parsed["bassAlter"] = _ALTER[bass_accidental or ""]
    return parsed


def _append_harmony(measure_el: ET.Element, parsed: Mapping[str, Any], *, offset: int = 0, grey: bool = False) -> None:
    harmony = ET.SubElement(measure_el, "harmony", {"print-frame": "no", **({"color": _GREY_CHORD} if grey else {})})
    root = ET.SubElement(harmony, "root")
    ET.SubElement(root, "root-step").text = parsed["rootStep"]
    if parsed["rootAlter"]:
        ET.SubElement(root, "root-alter").text = str(parsed["rootAlter"])
    ET.SubElement(harmony, "kind", text=parsed["kindText"]).text = parsed["kind"]
    if parsed["bassStep"] is not None:
        bass = ET.SubElement(harmony, "bass")
        ET.SubElement(bass, "bass-step").text = parsed["bassStep"]
        if parsed["bassAlter"]:
            ET.SubElement(bass, "bass-alter").text = str(parsed["bassAlter"])
    for value, alter, kind in parsed["degrees"]:
        # The text of the kind says them already.
        degree = ET.SubElement(harmony, "degree", {"print-object": "no"})
        ET.SubElement(degree, "degree-value").text = str(value)
        ET.SubElement(degree, "degree-alter").text = str(alter)
        ET.SubElement(degree, "degree-type").text = kind
    if offset:
        ET.SubElement(harmony, "offset").text = str(offset)


def _musicxml_pitched_score_part(part_list: ET.Element, xml_id: str, name: str, program: int | None) -> None:
    score_part = ET.SubElement(part_list, "score-part", id=xml_id)
    ET.SubElement(score_part, "part-name").text = name
    if program is not None:
        ET.SubElement(
            ET.SubElement(score_part, "score-instrument", id=f"{xml_id}-I1"), "instrument-name"
        ).text = name
        ET.SubElement(
            ET.SubElement(score_part, "midi-instrument", id=f"{xml_id}-I1"), "midi-program"
        ).text = str(program)


READING_REDUCTION_MAX_PER_STAFF = 4
# A faint, very short accompaniment note that starts in the same written slot
# as a drum hit is most likely the drum itself heard as a pitch (a kick as a
# low note, a cymbal as a high one); the notation leaves it out.
DRUM_SOUND_MAX_CONFIDENCE = 0.4
DRUM_SOUND_MAX_SECONDS = 0.2
# A faint note of the full mix's accompaniment from C6 up, above the melody and
# one or more octaves (or an octave and a fifth) over a sounding note, is most
# likely an overtone of it. Where the song has strong notes that high, such
# notes are music. Measured in docs/note-model.md.
OVERTONE_MIN_MIDI = 84
OVERTONE_MAX_CONFIDENCE = 0.4
_OVERTONE_STRONG = 0.5
_OVERTONE_STEPS = frozenset({12, 19, 24, 28, 31, 36})


def likely_drum_sound(note: Mapping[str, Any], drum_slots: Collection[float] | None) -> bool:
    """Whether an accompaniment note is probably a drum hit heard as a pitch."""
    if not drum_slots:
        return False
    confidence = note.get("confidence")
    seconds = note.get("soundSeconds")
    if seconds is None and isinstance(note.get("startSeconds"), (int, float)) and isinstance(
        note.get("endSeconds"), (int, float)
    ):
        seconds = note["endSeconds"] - note["startSeconds"]
    return (
        isinstance(confidence, (int, float))
        and not isinstance(confidence, bool)
        and confidence < DRUM_SOUND_MAX_CONFIDENCE
        and isinstance(seconds, (int, float))
        and seconds < DRUM_SOUND_MAX_SECONDS
        and note.get("quantizedBeat") in drum_slots
    )


def faint_overtones(notes: Sequence[Mapping[str, Any]]) -> frozenset[str]:
    """The IDs of accompaniment notes that are probably overtones, among all notes of a score."""
    high = [
        note for note in notes
        if note.get("sourceKind") == "mix_chords" and note["midiNote"] >= OVERTONE_MIN_MIDI
        and isinstance(note.get("confidence"), (int, float))
    ]
    faint = [note for note in high if note["confidence"] < OVERTONE_MAX_CONFIDENCE]
    if not faint or sum(note["confidence"] >= _OVERTONE_STRONG for note in high) >= len(faint):
        return frozenset()
    found = set()
    for note in faint:
        start, end, midi = note["quantizedBeat"], note["quantizedEndBeat"], note["midiNote"]
        under = [
            other for other in notes
            if other["midiNote"] < midi and other["quantizedBeat"] < end and other["quantizedEndBeat"] > start
        ]
        if any(other.get("sourceKind") == "mix_melody" for other in under) and any(
            midi - other["midiNote"] in _OVERTONE_STEPS and other["quantizedBeat"] <= start for other in under
        ):
            found.add(note["id"])
    return frozenset(found)


def _sound_seconds(note: Mapping[str, Any]) -> float | None:
    start, end = note.get("startSeconds"), note.get("endSeconds")
    if isinstance(start, bool) or isinstance(end, bool):
        return None
    if isinstance(start, (int, float)) and isinstance(end, (int, float)) and end > start:
        return float(end - start)
    return None


def _drum_slots(measures: Sequence[Any]) -> frozenset[float]:
    """The written starts of every drum hit in the score's measures."""
    return frozenset(
        float(hit["quantizedBeat"])
        for measure in measures
        if isinstance(measure, Mapping)
        for hit in (measure.get("percussionHits") or ())
        if isinstance(hit, Mapping)
        and isinstance(hit.get("quantizedBeat"), (int, float))
        and not isinstance(hit.get("quantizedBeat"), bool)
    )


def reading_reduction(
    notes: Sequence[Mapping[str, Any]],
    *,
    split_staves: bool = True,
    max_per_chord: int | None = READING_REDUCTION_MAX_PER_STAFF,
    drum_slots: Collection[float] | None = None,
    bar_end: Callable[[float], float] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Make a dense accompaniment readable on a grand staff.

    In each hand (:func:`app.two_hands.right_hand`) the notes that start together become one
    chord, held until the next chord on that staff starts (never longer than
    its longest note, but with ``bar_end`` over a short gap as in :func:`held_until`,
    unless the musician set its length). A chord keeps at most four notes, the most confident
    first; repeated pitches are written once. Returns the reduced notes, each with its
    ``rightHand``, and how many notes were left out. Only the notation uses this: the score data and
    MIDI keep every note with its own timing.

    With ``max_per_chord=None`` no note is left out (used for fretted parts,
    whose every note carries a fingering); only overlapping holds are shortened.
    With ``drum_slots`` (the written starts of drum hits), notes that are
    probably a drum heard as a pitch (:func:`likely_drum_sound`) are left out too.
    """
    reduced: list[dict[str, Any]] = []
    left_out = 0
    if drum_slots and max_per_chord is not None:
        kept = [note for note in notes if not likely_drum_sound(note, drum_slots)]
        left_out += len(notes) - len(kept)
        notes = kept
    if split_staves:
        notes = [{**note, "rightHand": right} for note, right in zip(notes, right_hand(notes))]
        sides = [[note for note in notes if note["rightHand"] == right] for right in (True, False)]
    else:
        sides = [list(notes)]
    for side in sides:
        groups: dict[float, list[Mapping[str, Any]]] = {}
        for note in side:
            groups.setdefault(note["quantizedBeat"], []).append(note)
        onsets = sorted(groups)
        for index, onset in enumerate(onsets):
            ranked = sorted(
                groups[onset],
                key=lambda note: (-(note.get("confidence") if note.get("confidence") is not None else 1.0),
                                  note["midiNote"], note["id"]),
            )
            chosen: list[Mapping[str, Any]] = []
            pitches: set[int] = set()
            for note in ranked:
                if max_per_chord is not None and (
                    note["midiNote"] in pitches or len(chosen) >= max_per_chord
                ):
                    left_out += 1
                    continue
                pitches.add(note["midiNote"])
                chosen.append(note)
            end = max(note["quantizedEndBeat"] for note in chosen)
            if index + 1 < len(onsets):
                end = min(end, onsets[index + 1])
                if bar_end is not None and not any(note.get("lengthSet") or note.get("added") for note in chosen):
                    thirds = {math.floor(beat) for beat in (end, onsets[index + 1]) if is_triplet_position(beat)}
                    end = held_until(onset, end, onsets[index + 1], bar_end=bar_end(end), triplet_beats=thirds)
            reduced.extend({**note, "quantizedEndBeat": end} for note in chosen)
    return reduced, left_out


def _append_transpose(attrs: ET.Element, written_for: Mapping[str, Any]) -> None:
    """From the written notes to the sound of the instrument, whole octaves apart."""
    octaves = -(-written_for["chromatic"] // 12)
    transpose = ET.SubElement(attrs, "transpose")
    ET.SubElement(transpose, "diatonic").text = str(written_for["diatonic"] - 7 * octaves)
    ET.SubElement(transpose, "chromatic").text = str(written_for["chromatic"] - 12 * octaves)
    if octaves:
        ET.SubElement(transpose, "octave-change").text = str(octaves)


def _musicxml_pitched_part(
    root: ET.Element,
    xml_id: str,
    notes: Sequence[Mapping[str, Any]],
    measures: Sequence[Mapping[str, Any]],
    *,
    clef: str,
    meter: int,
    short: Mapping[int, float],
    key_changes: Mapping[int, Mapping[str, Any]],
    key: Mapping[str, Any] | None,
    tempo: float,
    directions: bool,
    budget: list[int],
    shapes: Mapping[str, Any] | None = None,
    written_for: Mapping[str, Any] | None = None,
) -> None:
    """Write one pitched part on one staff, or on two for the right and the left hand."""
    if clef == "grand":
        hands = right_hand(notes)
        upper = [note for note, right in zip(notes, hands) if note.get("rightHand", right)]
        lower = [note for note, right in zip(notes, hands) if not note.get("rightHand", right)]
        upper_voices, next_voice = _voice_lanes(upper, 1)
        lower_voices, _ = _voice_lanes(lower, max(5, next_voice))
        staves = [
            (1, _measure_fragments(upper, upper_voices, meter=meter, budget=budget, short=short)),
            (2, _measure_fragments(lower, lower_voices, meter=meter, budget=budget, short=short)),
        ]
    else:
        voices, _ = _voice_lanes(notes, 1)
        staves = [(1, _measure_fragments(notes, voices, meter=meter, budget=budget, short=short))]
    bar_ticks = [int(short.get(index, meter) * _DIVISIONS) for index in range(len(measures))]
    changes = dict(_time_changes(short, meter, len(measures)))
    part = ET.SubElement(root, "part", id=xml_id)
    for position, measure in enumerate(measures):
        measure_el = ET.SubElement(part, "measure", number=str(position + 1))
        if position == 0:
            attrs = ET.SubElement(measure_el, "attributes")
            ET.SubElement(attrs, "divisions").text = str(_DIVISIONS)
            _append_key(attrs, key)
            time_el = ET.SubElement(attrs, "time")
            _write_signature(time_el, short.get(0, meter))
            if clef == "grand":
                ET.SubElement(attrs, "staves").text = "2"
                for number, (sign, line) in ((1, ("G", "2")), (2, ("F", "4"))):
                    clef_el = ET.SubElement(attrs, "clef", number=str(number))
                    ET.SubElement(clef_el, "sign").text = sign
                    ET.SubElement(clef_el, "line").text = line
            else:
                sign, line, octave = _CLEF_SPECS[clef]
                clef_el = ET.SubElement(attrs, "clef")
                ET.SubElement(clef_el, "sign").text = sign
                ET.SubElement(clef_el, "line").text = line
                if octave:
                    ET.SubElement(clef_el, "clef-octave-change").text = str(octave)
            if written_for is not None and written_for["chromatic"]:
                _append_transpose(attrs, written_for)
        elif position in changes or position in key_changes:
            _append_signature_change(measure_el, beats=changes.get(position), key=key_changes.get(position))
        if directions:
            _append_directions(
                measure_el, measure, tempo=tempo if position == 0 else None,
                capo=_capo_mark(shapes) if shapes is not None else None,
            )
            if shapes is not None:
                _append_chord_shapes(measure_el, measure, shapes["bars"][position])
        lanes = [
            (voice, fragments, staff, False)
            for staff, by_measure in staves
            for voice, fragments in sorted(by_measure.get(position, {}).items())
        ]
        _write_measure_voices(measure_el, lanes, bar_ticks[position])


def _close_with_final_barline(root: ET.Element) -> None:
    """End every part with the thin and thick line that says the music is over."""
    for part in root.findall("part"):
        barline = ET.SubElement(part.findall("measure")[-1], "barline", location="right")
        ET.SubElement(barline, "bar-style").text = "light-heavy"


def score_to_musicxml_text(
    document: Mapping[str, Any], *, only_part: str | None = None, title: str | None = None, by: str | None = None, grey: Collection[str] = (),
    grey_chords: Collection[tuple[int, float]] = (),
) -> str:
    """Render standards-shaped MusicXML with measured timing and tied bars.

    The notes whose IDs are in ``grey`` get grey noteheads, and the chord symbols in ``grey_chords``, by bar index
    and beat, are grey too.
    """
    if not isinstance(document, Mapping):
        raise ScoreConstructionError("Score document must be a mapping.")
    if document.get("schemaVersion") != SCORE_SCHEMA_VERSION:
        raise ScoreConstructionError("Unsupported score schema version.")
    tab_instruments = _document_tab_instruments(document)
    tempo = _number(document.get("tempoBpm"), "tempoBpm", minimum=20.0, maximum=300.0)
    meter = _integer(document.get("beatsPerMeasure"), "beatsPerMeasure", minimum=1, maximum=12)
    measures = document.get("measures")
    if not isinstance(measures, Sequence) or isinstance(measures, (str, bytes)):
        raise ScoreConstructionError("Score measures must be a sequence.")
    measure_count = _integer(
        document.get("measureCount"), "measureCount", minimum=1, maximum=_MAX_MEASURES
    )
    if len(measures) != measure_count:
        raise ScoreConstructionError("Score measure count is inconsistent.")
    if document.get("divisions") != _DIVISIONS:
        raise ScoreConstructionError("Unsupported score divisions.")
    key = _parse_key_signature(document.get("keySignature"))
    key_changes = _key_changes(document.get("keyChanges"), key, measure_count)
    rehearsals = _section_rehearsals(document.get("sections"), measure_count)
    swing_ratio = _swing_ratio(document.get("swing"))

    all_notes: list[dict[str, Any]] = []
    event_ids: set[str] = set()
    validated_measures: list[Mapping[str, Any]] = []
    drum_hits_by_measure: list[list[dict[str, Any]]] = []
    hit_ids: set[tuple[str, int]] = set()
    hit_slots: set[tuple[str, float]] = set()
    total_beats = measure_count * meter
    short = _short_bars(document, measures, meter)
    for position, measure in enumerate(measures):
        if not isinstance(measure, Mapping):
            raise ScoreConstructionError("Score measure must be a mapping.")
        measure_index = _integer(
            measure.get("measureIndex"),
            "measureIndex",
            minimum=0,
            maximum=_MAX_MEASURES - 1,
        )
        if measure_index != position:
            raise ScoreConstructionError("Score measure index is inconsistent.")
        label = rehearsals.get(position)
        marks: dict[str, Any] = {}
        if label:
            marks["rehearsal"] = label
        if swing_ratio is not None and position == 0:
            marks["swing"] = True
        if beats := {beat for index, beat in grey_chords if index == position}:
            marks["greyChords"] = beats
        validated_measures.append({**measure, **marks} if marks else measure)
        drum_hits_by_measure.append(
            _notated_percussion_hits(
                measure,
                position,
                meter=meter,
                total_beats=total_beats,
                seen=hit_ids,
                slots=hit_slots,
            )
        )
        notes = measure.get("notes", [])
        if not isinstance(notes, Sequence) or isinstance(notes, (str, bytes)):
            raise ScoreConstructionError("Measure notes must be a sequence.")
        chord = measure.get("chordSymbol")
        if chord is not None:
            _text(chord, "chordSymbol")
        _validate_chord_changes(measure.get("chordChanges"), short.get(position, meter))
        for note in notes:
            if not isinstance(note, Mapping):
                raise ScoreConstructionError("Score note must be a mapping.")
            event_id = _text(note.get("id"), "score note id")
            if event_id in event_ids:
                raise ScoreConstructionError("Duplicate score event ID.")
            event_ids.add(event_id)
            start_beat = _number(
                note.get("quantizedBeat"), "quantizedBeat", minimum=0.0, maximum=total_beats
            )
            end_beat = _number(
                note.get("quantizedEndBeat"),
                "quantizedEndBeat",
                minimum=0.0,
                maximum=total_beats,
            )
            _check_note_span(start_beat, end_beat, position, meter, short)
            midi_note = _integer(note.get("midiNote"), "midiNote", minimum=0, maximum=127)
            source_kind = note.get("sourceKind", "unassigned")
            if midi_note < 12:
                raise ScoreConstructionError(
                    "Note is below the supported MusicXML pitch range (C0 and above)."
                )
            source_kind = _text(source_kind, "sourceKind")
            if not _SAFE_SOURCE_KIND.fullmatch(source_kind):
                raise ScoreConstructionError("Score sourceKind is invalid.")
            all_notes.append(
                {
                    "id": event_id,
                    "sourceKind": source_kind,
                    "midiNote": midi_note,
                    "quantizedBeat": start_beat,
                    "quantizedEndBeat": end_beat,
                    "tab": _parse_note_tab(note.get("tab"), midi_note, tab_instruments),
                    "technique": _parse_technique(note.get("technique")),
                    "confidence": note.get("confidence"),
                    "soundSeconds": _sound_seconds(note),
                    "grey": event_id in grey,
                }
            )
    spellings = note_spellings(validated_measures, key, meter, changes=document.get("keyChanges"))
    for note in all_notes:
        note["spelled"] = spellings[note["id"]]
    if len(all_notes) > _MAX_NOTES:
        raise ScoreConstructionError("Too many score notes.")

    marks = {
        instrument: written_techniques(
            note for note in all_notes if note["tab"] and note["tab"]["instrument"] == instrument
        )
        for instrument in TAB_INSTRUMENT_ORDER
    }
    articulations = {
        note["id"]: note["technique"]["played"] for note in all_notes
        if note["technique"] and note["technique"]["played"] in ARTICULATIONS
    }
    slurs = written_slurs(all_notes)
    slurred = {name for slur in slurs for end in slur for name in end}
    for note in all_notes:
        note["marked"] = note["id"] in articulations or note["id"] in slurred or bool(note["tab"]) and note["id"] in marks[note["tab"]["instrument"]]

    all_notes, graces = take_graces(all_notes)
    led_to = {name for _run, targets in graces for name in targets}
    for note in all_notes:
        note["marked"] = note["marked"] or note["id"] in led_to
    lyrics = {index: bar[LYRICS_KEY] for index, bar in enumerate(validated_measures) if is_bar_lyrics(bar.get(LYRICS_KEY))}
    sung = sung_moments(all_notes, meter) if lyrics else {}
    under = {name for index in lyrics for names in sung.get(index, ()) for name in names}
    for note in all_notes:
        note["marked"] = note["marked"] or note["id"] in under

    # Fretted parts keep every note and fingering; overlapping holds are
    # shortened to the next note so the staff reads in few voices.
    tab_notes = {
        instrument: reading_reduction(
            [note for note in all_notes if note["tab"] and note["tab"]["instrument"] == instrument],
            split_staves=False,
            max_per_chord=None,
        )[0]
        for instrument in TAB_INSTRUMENT_ORDER
    }
    combined_notes = [note for note in all_notes if note["tab"] is None]
    drum_voices = sorted(
        {hit["broadVoice"] for hits in drum_hits_by_measure for hit in hits},
        key=list(PERCUSSION_NOTATION).index,
    )
    # Schema-5 documents carry ``scoreParts``: untabbed notes are split into
    # instrument parts by source line. Earlier documents keep one part.
    if "scoreParts" in document:
        pitched = []
        for item in plan_score_parts(combined_notes):
            members = [
                note for note in combined_notes
                if _PART_FOR_SOURCE.get(note["sourceKind"], "other-lines") == item["id"]
            ]
            if item["id"] == "accompaniment":
                # A reading reduction; the data and MIDI keep every note.
                overtones = faint_overtones(all_notes)
                members = [note for note in members if note["id"] not in overtones]
                members = reading_reduction(
                    members, drum_slots=_drum_slots(measures), bar_end=_bar_end(meter, short)
                )[0]
            pitched.append((item["id"], plain_part_name(item["id"]), item["clef"], SCORE_PARTS[item["id"]][2], members))
    else:
        pitched = [
            ("combined", plain_part_name("other-lines" if any(tab_notes.values()) else "pitched-lines"),
             "treble", None, combined_notes)
        ]
    written_for = document.get("writtenFor")  # from app.written_for, which leaves one part
    if written_for is not None:
        pitched = [
            (part_id, f"{name} for {written_for['name']}", written_for["clef"], written_for["program"], members)
            for part_id, name, _clef, _program, members in pitched
        ]
        if written_for.get("part"):  # a part with a TAB, without it
            members = reading_reduction(combined_notes, split_staves=False, max_per_chord=None)[0]
            name = f"{_TAB_PART_NAMES['bass']} for {written_for['name']}"
            pitched = [(written_for["part"], name, written_for["clef"], written_for["program"], members)]
    sequence: list[tuple[str, str]] = []  # (logical id, kind)
    sequence += [(item[0], "pitched") for item in pitched]
    sequence += [(f"{instrument}-tab", "tab") for instrument in TAB_INSTRUMENT_ORDER if tab_notes[instrument]]
    if drum_voices:
        sequence.append(("drums", "drums"))
    if only_part is not None:
        sequence = [item for item in sequence if item[0] == only_part]
        if not sequence:
            raise ScoreConstructionError("The requested part is not in this score.")
    elif not sequence or (sequence == [("drums", "drums")] and any(_has_chord(item) for item in validated_measures)):
        # Chords are read from a staff of their own, not from the drums; a score without any note is one empty staff.
        name = "Chords" if sequence else plain_part_name("pitched-lines")
        sequence.insert(0, ("combined", "pitched"))
        pitched = [("combined", name, "treble", None, [])]

    budget = [0]
    root = ET.Element("score-partwise", version="3.1")
    if title:
        ET.SubElement(ET.SubElement(root, "work"), "work-title").text = title
    identification = ET.SubElement(root, "identification")
    if by:
        ET.SubElement(identification, "creator", type="artist").text = by
    encoding = ET.SubElement(identification, "encoding")
    ET.SubElement(encoding, "software").text = f"PopEx {SCORE_BUILDER_VERSION}"
    ET.SubElement(encoding, "encoding-description").text = "Draft; review required"
    credit = ET.SubElement(root, "credit", page="1")
    ET.SubElement(credit, "credit-type").text = "subtitle"
    ET.SubElement(credit, "credit-words").text = _DRAFT_NOTE
    part_list = ET.SubElement(root, "part-list")
    pitched_by_id = {item[0]: item for item in pitched}
    xml_ids: dict[str, str] = {}
    extra = 5
    for logical, kind in sequence:
        if kind == "pitched":
            if not xml_ids.get("_first"):
                xml_ids["_first"] = logical
                xml_ids[logical] = "P1"
            else:
                xml_ids[logical] = f"P{extra}"
                extra += 1
            _id, name, _clef, program, _notes = pitched_by_id[logical]
            _musicxml_pitched_score_part(part_list, xml_ids[logical], name, program)
        elif kind == "tab":
            _musicxml_tab_score_part(part_list, logical[: -len("-tab")])
        else:
            _musicxml_percussion_score_part(part_list, drum_voices)

    # Shapes belong to the guitar part. Without one they sit under the chord
    # symbols, for a guitarist who plays from those.
    shapes = _capo_shapes(document, key)
    if shapes is not None:
        shapes["namesGuitar"] = len(sequence) > 1 or sequence[0][0] == "bass-tab"
    guitar_has_tab = bool(tab_notes["guitar"])
    directions_written = False
    for logical, kind in sequence:
        if kind == "pitched":
            _id, _name, clef, _program, notes = pitched_by_id[logical]
            _musicxml_pitched_part(
                root,
                xml_ids[logical],
                notes,
                validated_measures,
                clef=clef,
                meter=meter,
                short=short,
                key_changes=key_changes,
                key=key,
                tempo=tempo,
                directions=not directions_written,
                budget=budget,
                shapes=None if guitar_has_tab else shapes,
                written_for=written_for,
            )
            directions_written = True
        elif kind == "tab":
            _musicxml_tab_part(
                root,
                logical[: -len("-tab")],
                tab_notes[logical[: -len("-tab")]],
                instrument=tab_instruments[logical[: -len("-tab")]],
                measure_count=measure_count,
                meter=meter,
                budget=budget,
                key=key,
                directions=None if directions_written else (validated_measures, tempo),
                shapes=shapes if logical == "guitar-tab" or not (guitar_has_tab or directions_written) else None,
                measures=validated_measures,
                tempo=tempo,
                short=short,
                key_changes=key_changes,
            )
            directions_written = True
        else:
            _musicxml_percussion_part(
                root,
                drum_hits_by_measure,
                meter=meter,
                short=short,
                unresolved_present=UNRESOLVED_PERCUSSION_VOICE in drum_voices,
                directions=None if directions_written else (validated_measures, tempo),
            )

    compound = _compound(document, meter)
    if compound:
        _write_compound(root, tempo, meter)
    engrave_rhythm(root, divisions=_DIVISIONS, meter=meter, compound=compound, short=short)
    if graces:
        write_graces(root, graces, set(_TAB_PART_IDS.values()))
    keys = signature_by_bar(measure_count, key, document.get("keyChanges"))
    engrave_accidentals(root, [_key_alterations(item) for item in keys])
    if slurs:
        write_slurs(root, slurs)
    if articulations:
        write_articulations(root, articulations, set(_TAB_PART_IDS.values()))
    for instrument, found in marks.items():
        for part in root.iter("part"):  # one part alone may be another one
            if part.get("id") == _TAB_PART_IDS[instrument]:
                write_techniques(part, found)
    if lyrics:
        write_lyrics(root, lyrics, sung)
    if document.get("writtenFor") is None:  # players of the wind instruments read their ledger lines
        write_octave_lines(root)
    for element in root.iter("note"):
        element.attrib.pop(NOTE_MARK, None)
    write_bar_words(root, {index: bar[WORDS_KEY] for index, bar in enumerate(validated_measures) if is_bar_words(bar.get(WORDS_KEY))})
    _place_offset_marks(root)
    _close_with_final_barline(root)
    text = ET.tostring(root, encoding="unicode")
    if len(text) > MAX_MUSICXML_CHARACTERS:
        raise ScoreConstructionError("Generated MusicXML is too large.")
    return text


__all__ = [
    "ACCOMPANIMENT_SOURCE_KINDS",
    "PERCUSSION_MIDI_CHANNEL",
    "DRUM_STROKES",
    "HEARD_PERCUSSION",
    "PERCUSSION_NOTATION",
    "SCORE_BUILDER_VERSION",
    "faint_overtones",
    "likely_drum_sound",
    "SCORE_SCHEMA_VERSION",
    "ScoreConstructionError",
    "UNRESOLVED_PERCUSSION_VOICE",
    "WRITTEN_PERCUSSION",
    "SCORE_PARTS",
    "SCORE_PART_CLEFS",
    "GRID_MIN_SUPPORTING_ONSETS",
    "GRID_MIN_SUPPORTING_SHARE",
    "sixteenths_supported",
    "RHYTHM_GRID_REASONS",
    "RHYTHM_GRID_UNITS",
    "build_score_document",
    "choose_drum_grid",
    "choose_rhythm_grids",
    "percussion_hit_counts",
    "part_of_source",
    "plain_part_name",
    "plan_score_parts",
    "percussion_warnings",
    "score_to_midi_bytes",
    "score_to_musicxml_text",
]
