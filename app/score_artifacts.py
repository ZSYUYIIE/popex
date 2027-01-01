"""Confined, attempt-scoped storage for persisted draft-score documents.

Each score attempt publishes exactly one immutable file,
``score/score-document.<attempt>.json``, inside the job's export directory.
The database pointer switches to a new file only after a successful,
fingerprint-checked completion, so the previous successful score stays
readable while a rebuild runs or fails. Files that are neither the durable
score nor the active attempt are removed only while the caller holds the
job's database write lease.

Safety rules:
- job and attempt identifiers are validated before any path is formed;
- the job and ``score`` directories must be real directories (no symlinks)
  that stay inside the exports root and keep their identity during I/O;
- reads are bounded, regular-file-only, ``O_NOFOLLOW`` and stable across the
  read; JSON is strict (no NaN/Infinity);
- publication writes a private temporary file then hard-links it into place,
  so an existing attempt file is never overwritten with different content.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
import stat
from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.beat_grid import BAR_PHASE_SOURCES, GRID_MODES
from app.config import Settings
from app.song_sections import SectionError, validate_sections
from app.bar_words import WORDS_KEY, is_bar_words
from app.lyrics import LYRICS_KEY, is_bar_lyrics
from app.playing_techniques import is_written
from app.score_construction import (
    DRUM_STROKES,
    PERCUSSION_NOTATION,
    RHYTHM_GRID_REASONS,
    RHYTHM_GRID_UNITS,
    SWING_MIN_ONSETS,
    SWING_MIN_SHARE,
    SWING_RANGE,
    sixteenths_supported,
    TRIPLET_MIN_BEATS,
    UNRESOLVED_PERCUSSION_VOICE,
    is_triplet_position,
    SCORE_PART_CLEFS,
    plan_score_parts,
)
from app.score_limits import MAX_DRUM_HITS, MAX_SCORE_NOTES
from app.score_sources import (
    TAB_REQUEST_INSTRUMENTS,
    is_score_fingerprint,
    request_tab_instruments,
    score_source_fingerprint,
    tablature_line,
    validate_bar_line_request,
    MAX_TAPPED_BEATS,
    MIN_TAPPED_BEATS,
    validate_short_bars_request,
    validate_meter_request,
    validate_tempo_request,
    validate_tablature_request,
)
from app.short_bars import SHORT_BAR_KEY, is_bar_length
from app.tablature import TAB_INSTRUMENTS, TAB_STATUSES, TablatureError, tab_position_is_consistent
from app.tonal_context import COLLECTIONS, KEY_SIGNATURE_MIN_CONFIDENCE, key_signature, key_signature_for

# Schema 2 adds a separate percussion part, schema 3 a tablature layer, and
# schema 4 the modal tonal context, schema 7 song sections, schema 8 the
# per-line rhythm grids, schema 9 half-bar chord changes, schema 10 a key
# signature confidence separate from the tonal centre's, schema 11 the swing
# feel, schema 12 triplet beats, schema 13 the 6/8 compound meter, schema 14 a
# time signature the musician chose, schema 15 a 6/8 bar's chord change on its
# second dotted quarter, schema 16 12/8 (compound bars of six quarter beats),
# schema 17 chord changes on any beat, schema 18 a first beat found from the
# harmony, schema 19 drums on sixteenths, schema 20 bar lines the musician set,
# schema 21 beats per bar heard from the notes, schema 22 the onsets that fit
# no grid, schema 23 bars shorter than the time signature (``beats``),
# schema 24 changes of key signature (``tonality.keyChanges``), schema 25 a
# bass after a slash in the chord changes of a bar, schema 26 chord changes
# on any of the four beats of a 12/8 bar, schema 27 what else a chord could
# be (``others`` of a harmony entry), and schema 28 the slower tempo that a
# musician may well count (``timing.slowerTempoBpm``);
# earlier documents remain readable.
SCORE_ARTIFACT_SCHEMA_VERSION = 28
SUPPORTED_SCORE_ARTIFACT_SCHEMA_VERSIONS = frozenset(
    {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28}
)
SCORE_ARTIFACT_TYPE = "popex-draft-score"
SCORE_DIRECTORY_NAME = "score"

_JOB_ID = re.compile(r"[a-f0-9]{32}")
_ATTEMPT_ID = re.compile(r"[a-f0-9]{32}")
_ARTIFACT_FILE = re.compile(r"score/score-document\.([a-f0-9]{32})\.json")
_ARTIFACT_LEAF = re.compile(r"score-document\.([a-f0-9]{32})\.json")
_TEMPORARY_LEAF = re.compile(r"\.score-document\.([a-f0-9]{32})\.[a-f0-9]{32}\.tmp")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}")
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
_MAX_MEASURES = 2048
_MAX_NOTES = MAX_SCORE_NOTES
_MAX_WARNINGS = 32
_MAX_TEXT = 500
_MAX_PARTS = 64
_MAX_MEASURE_HARMONY = 16
_MAX_OTHER_CHORDS = 3
_MAX_PERCUSSION_HITS = MAX_DRUM_HITS
_TOP_LEVEL_KEYS_V1 = frozenset(
    {
        "schemaVersion",
        "artifactType",
        "jobId",
        "pipelineVersion",
        "builderVersion",
        "createdAt",
        "sourceFingerprint",
        "sources",
        "layers",
        "timing",
        "parts",
        "measures",
        "counts",
        "warnings",
        "exports",
    }
)
_TOP_LEVEL_KEYS_V2 = _TOP_LEVEL_KEYS_V1 | {"percussion"}
_TOP_LEVEL_KEYS_V3 = _TOP_LEVEL_KEYS_V2 | {"tablature"}
_TOP_LEVEL_KEYS_V4 = _TOP_LEVEL_KEYS_V3 | {"tonality"}
_TOP_LEVEL_KEYS_V5 = _TOP_LEVEL_KEYS_V4 | {"scoreParts"}
_TOP_LEVEL_KEYS_V7 = _TOP_LEVEL_KEYS_V5 | {"sections"}
_TOP_LEVEL_KEYS_V8 = _TOP_LEVEL_KEYS_V7 | {"rhythmGrids"}
_RHYTHM_GRID_KEYS = frozenset(
    {"sourceKind", "unit", "unitBeats", "confidentOnsets", "offEighthOnsets", "reason"}
)
_CANDIDATE_KEYS = frozenset(
    {"tonalCenter", "rootPitchClass", "collection", "displayName", "score", "confidence"}
)
_REGION_KEYS = frozenset(
    {
        "startMeasure",
        "endMeasure",
        "tonalCenter",
        "rootPitchClass",
        "collection",
        "displayName",
        "confidence",
        "differsFromWhole",
    }
)
_TAB_COUNT_KEYS = frozenset({"tabNotes", "fingeredTabNotes"})
_TAB_INSTRUMENT_KEYS = frozenset(
    {
        "instrument",
        "label",
        "sourceKind",
        "tuningName",
        "strings",
        "frets",
        "noteCount",
        "assignedCount",
        "outOfRangeCount",
        "unplayableCount",
    }
)
_COUNT_KEYS_V1 = frozenset(
    {
        "measures",
        "notes",
        "chordSymbols",
        "harmonyWindows",
        "unresolvedHarmonyWindows",
        "ambiguousHarmonyMeasures",
        "percussionEvents",
        "notesWithPart",
    }
)
_PERCUSSION_COUNT_KEYS = frozenset(
    {
        "percussionHits",
        "notatedPercussionHits",
        "collapsedPercussionHits",
        "unresolvedPercussionHits",
        "offGridPercussionHits",
        "unplacedPercussionHits",
    }
)
_COUNT_KEYS_V2 = _COUNT_KEYS_V1 | _PERCUSSION_COUNT_KEYS
_COUNT_KEYS_V3 = _COUNT_KEYS_V2 | _TAB_COUNT_KEYS
_MEASURE_KEYS_V1 = frozenset(
    {"measureIndex", "startSeconds", "endSeconds", "notes", "chordSymbol", "harmony"}
)
_MEASURE_KEYS_V2 = _MEASURE_KEYS_V1 | {"percussionHits"}
_MEASURE_KEYS_V9 = _MEASURE_KEYS_V2 | {"chordChanges"}
_HIT_KEYS = frozenset(
    {
        "eventId",
        "hitIndex",
        "sourceKind",
        "rawKind",
        "broadVoice",
        "resolved",
        "rawTimeSeconds",
        "rawBeat",
        "quantizedBeat",
        "quantizationShiftSeconds",
        "strength",
        "confidence",
        "interpretationPlacement",
        "notation",
    }
)
# "musician": no drums were heard and every hit was added; only in the corrected view.
_VOICE_SOURCES = frozenset({"interpretation", "raw-hit-kinds", "musician", "none"})
_LAYER_KEYS = frozenset(
    {"pitchedNotes", "chordSymbols", "partLabels", "percussion", "tablature"}
)
_LAYER_STATUSES = frozenset({"included", "omitted"})


class ScoreArtifactError(RuntimeError):
    """A persisted score artifact could not be stored or read safely."""


class ScoreArtifactValidationError(ScoreArtifactError, ValueError):
    """A persisted score document failed structural validation."""


def score_attempt_artifact_file_name(attempt_id: str) -> str:
    if not isinstance(attempt_id, str) or not _ATTEMPT_ID.fullmatch(attempt_id):
        raise ScoreArtifactError("The score attempt identity is invalid.")
    return f"score/score-document.{attempt_id}.json"


def is_score_artifact_file_name(value: object) -> bool:
    return isinstance(value, str) and _ARTIFACT_FILE.fullmatch(value) is not None


# ---------------------------------------------------------------------------
# Validation and encoding


def _fail(message: str) -> ScoreArtifactValidationError:
    return ScoreArtifactValidationError(message)


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise _fail(f"{label} must be an object.")
    return value


def _sequence(value: Any, label: str, maximum: int) -> Sequence[Any]:
    if not isinstance(value, list):
        raise _fail(f"{label} must be an array.")
    if len(value) > maximum:
        raise _fail(f"{label} is too long.")
    return value


def _integer(value: Any, label: str, minimum: int = 0, maximum: int = 2**31) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _fail(f"{label} must be an integer.")
    if not minimum <= value <= maximum:
        raise _fail(f"{label} is out of range.")
    return value


def _number(value: Any, label: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail(f"{label} must be a number.")
    if not math.isfinite(float(value)) or not minimum <= value <= maximum:
        raise _fail(f"{label} is out of range.")
    return float(value)


def _optional_number(value: Any, label: str, minimum: float, maximum: float) -> None:
    if value is not None:
        _number(value, label, minimum, maximum)


def _text(value: Any, label: str, maximum: int = _MAX_TEXT) -> str:
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise _fail(f"{label} must be bounded text.")
    if any(ord(character) < 32 and character not in "\t\n\r" for character in value):
        raise _fail(f"{label} contains control characters.")
    return value


def _token(value: Any, label: str) -> str:
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise _fail(f"{label} must be a safe identifier.")
    return value


def _exact_keys(value: Mapping[str, Any], expected: frozenset[str], label: str) -> None:
    if set(value) != set(expected):
        raise _fail(f"{label} has missing or unsupported fields.")


def _validate_sources(value: Any) -> None:
    sources = _mapping(value, "sources")
    base_keys = frozenset(
        {"identityVersion", "analysis", "transcription", "interpretation", "harmony"}
    )
    _exact_keys(
        sources,
        base_keys
        | ({"tablature"} if "tablature" in sources else set())
        | ({"meter"} if "meter" in sources else set())
        | ({"tempo"} if "tempo" in sources else set())
        | ({"barLine"} if "barLine" in sources else set())
        | ({"shortBars"} if "shortBars" in sources else set())
        | ({"tappedBeats"} if "tappedBeats" in sources else set()),
        "sources",
    )
    if "barLine" in sources:
        try:
            if validate_bar_line_request(sources["barLine"]) is None:
                raise ValueError("automatic is never recorded")
        except ValueError as exc:
            raise _fail("sources.barLine is invalid.") from exc
    if "shortBars" in sources:
        try:
            if sources["shortBars"] is None or validate_short_bars_request(sources["shortBars"]) != sources["shortBars"]:
                raise ValueError("the saved form is the validated one")
        except ValueError as exc:
            raise _fail("sources.shortBars is invalid.") from exc
    if "tappedBeats" in sources:
        taps = _mapping(sources["tappedBeats"], "sources.tappedBeats")
        _exact_keys(taps, {"beats", "digest"}, "sources.tappedBeats")
        _integer(taps["beats"], "sources.tappedBeats.beats", MIN_TAPPED_BEATS, MAX_TAPPED_BEATS)
        if not isinstance(taps["digest"], str) or not re.fullmatch(r"[0-9a-f]{16}", taps["digest"]):
            raise _fail("sources.tappedBeats.digest is invalid.")
    if "tempo" in sources:
        try:
            if validate_tempo_request(sources["tempo"]) is None:
                raise ValueError("automatic is never recorded")
        except ValueError as exc:
            raise _fail("sources.tempo is invalid.") from exc
    if "meter" in sources:
        try:
            if validate_meter_request(sources["meter"]) is None:
                raise ValueError("automatic is never recorded")
        except ValueError as exc:
            raise _fail("sources.meter is invalid.") from exc
    if "tablature" in sources:
        try:
            validate_tablature_request(sources["tablature"])
        except ValueError as exc:
            raise _fail("sources.tablature is invalid.") from exc
    _integer(sources["identityVersion"], "sources.identityVersion", 1, 1)
    for name in ("analysis", "transcription"):
        layer = _mapping(sources[name], f"sources.{name}")
        for key in ("fileName", "version", "createdAt"):
            _text(layer.get(key), f"sources.{name}.{key}", 256)
    for name in ("interpretation", "harmony"):
        layer = sources[name]
        if layer is None:
            continue
        layer = _mapping(layer, f"sources.{name}")
        _exact_keys(layer, frozenset({"fileName", "version", "createdAt"}), f"sources.{name}")
        for key in ("fileName", "version", "createdAt"):
            _text(layer[key], f"sources.{name}.{key}", 256)


def _validate_layers(value: Any, schema_version: int) -> dict[str, str]:
    layers = _mapping(value, "layers")
    _exact_keys(layers, _LAYER_KEYS, "layers")
    statuses = {}
    for name in sorted(_LAYER_KEYS):
        layer = _mapping(layers[name], f"layers.{name}")
        _exact_keys(layer, frozenset({"status", "note"}), f"layers.{name}")
        if layer["status"] not in _LAYER_STATUSES:
            raise _fail(f"layers.{name}.status is invalid.")
        _text(layer["note"], f"layers.{name}.note")
        statuses[name] = layer["status"]
    if statuses["pitchedNotes"] != "included" or (
        schema_version < 3 and statuses["tablature"] != "omitted"
    ):
        raise _fail("layers do not match the supported score package.")
    return statuses


_BEAT_GRID_KEYS = frozenset(
    {
        "version",
        "mode",
        "barPhaseSource",
        "barPhaseConfidence",
        "onsetShiftSeconds",
        "trackedBeats",
        "firstBeatSeconds",
    }
)
_TIMING_KEYS_V1 = frozenset(
    {
        "tempoBpm",
        "beatsPerMeasure",
        "divisions",
        "meterSource",
        "tempoConfidence",
        "tempoStable",
        "meterConfidence",
    }
)
_TIMING_KEYS_V6 = _TIMING_KEYS_V1 | {"beatGrid"}
_TIMING_KEYS_V11 = _TIMING_KEYS_V6 | {"swing"}
_TIMING_KEYS_V13 = _TIMING_KEYS_V11 | {"compound"}
_TIMING_KEYS_V28 = _TIMING_KEYS_V13 | {"slowerTempoBpm"}
_SWING_KEYS = frozenset({"ratio", "swungOnsets", "straightOnsets"})


def _validate_swing(value: Any) -> bool:
    """Check the detected swing feel (schema 11); return whether the eighths swing."""
    if value is None:
        return False
    swing = _mapping(value, "timing.swing")
    _exact_keys(swing, _SWING_KEYS, "timing.swing")
    _number(swing["ratio"], "timing.swing.ratio", SWING_RANGE[0], SWING_RANGE[1])
    swung = _integer(swing["swungOnsets"], "timing.swing.swungOnsets", SWING_MIN_ONSETS, 1_000_000)
    straight = _integer(swing["straightOnsets"], "timing.swing.straightOnsets", 0, 1_000_000)
    if swung < SWING_MIN_SHARE * (swung + straight):
        raise _fail("timing.swing claims swing without enough swung onsets.")
    return True


def _validate_beat_grid(value: Any, schema_version: int) -> None:
    """Check the summary of how bar lines were placed (schema 6 and later).

    ``None`` means the bars use one constant tempo because too few beats were
    tracked to follow the recording.
    """
    if value is None:
        return
    grid = _mapping(value, "timing.beatGrid")
    _exact_keys(grid, _BEAT_GRID_KEYS, "timing.beatGrid")
    if not isinstance(grid["version"], str) or not _VERSION.fullmatch(grid["version"]):
        raise _fail("timing.beatGrid.version is invalid.")
    if grid["mode"] not in GRID_MODES:
        raise _fail("timing.beatGrid.mode is invalid.")
    allowed = (
        BAR_PHASE_SOURCES
        if schema_version >= 20
        else BAR_PHASE_SOURCES - {"musician"}
        if schema_version >= 18
        else {"drums", "analysis", "none"}
    )
    if grid["barPhaseSource"] not in allowed:
        raise _fail("timing.beatGrid.barPhaseSource is invalid.")
    _optional_number(
        grid["barPhaseConfidence"], "timing.beatGrid.barPhaseConfidence", 0.0, 1.0
    )
    if (grid["barPhaseSource"] == "none") != (grid["barPhaseConfidence"] is None):
        raise _fail("timing.beatGrid bar-phase confidence does not match its source.")
    _number(grid["onsetShiftSeconds"], "timing.beatGrid.onsetShiftSeconds", -1.0, 1.0)
    _integer(grid["trackedBeats"], "timing.beatGrid.trackedBeats", 1, 100_000)
    _number(grid["firstBeatSeconds"], "timing.beatGrid.firstBeatSeconds", -60.0, 60.0)


def _validate_timing(value: Any, schema_version: int = 5) -> tuple[float, int]:
    timing = _mapping(value, "timing")
    _exact_keys(
        timing,
        _TIMING_KEYS_V28 if schema_version >= 28
        else _TIMING_KEYS_V13 if schema_version >= 13
        else _TIMING_KEYS_V11 if schema_version >= 11
        else _TIMING_KEYS_V6 if schema_version >= 6
        else _TIMING_KEYS_V1,
        "timing",
    )
    if schema_version >= 11:
        _validate_swing(timing["swing"])
    if schema_version >= 13:
        if type(timing["compound"]) is not bool:
            raise _fail("timing.compound is invalid.")
        # 6/8 is written from bars of three quarter-note beats; from schema
        # 16, 12/8 from bars of six.
        allowed = (3, 6) if schema_version >= 16 else (3,)
        if timing["compound"] and timing["beatsPerMeasure"] not in allowed:
            raise _fail("timing.compound needs bars of three (or, from schema 16, six) beats.")
    if schema_version >= 6:
        _validate_beat_grid(timing["beatGrid"], schema_version)
    tempo = _number(timing["tempoBpm"], "timing.tempoBpm", 20.0, 300.0)
    if schema_version >= 28 and timing["slowerTempoBpm"] is not None:
        slower = _number(timing["slowerTempoBpm"], "timing.slowerTempoBpm", 10.0, 150.0)
        if timing["compound"] or abs(2 * slower - tempo) > 0.05 * tempo:
            raise _fail("timing.slowerTempoBpm must be half of the tempo.")
    meter = _integer(timing["beatsPerMeasure"], "timing.beatsPerMeasure", 1, 12)
    _integer(timing["divisions"], "timing.divisions", 1, 9600)
    sources = {"analysis", "fallback-4/4", "drums-and-bass"}
    if schema_version >= 14:
        sources.add("musician")
    if schema_version >= 21:
        sources.add("notes")
    if timing["meterSource"] not in sources:
        raise _fail("timing.meterSource is invalid.")
    _optional_number(timing["tempoConfidence"], "timing.tempoConfidence", 0.0, 1.0)
    _optional_number(timing["meterConfidence"], "timing.meterConfidence", 0.0, 1.0)
    if timing["tempoStable"] is not None and type(timing["tempoStable"]) is not bool:
        raise _fail("timing.tempoStable is invalid.")
    return tempo, meter


def _validate_parts(value: Any) -> set[str]:
    parts = _sequence(value, "parts", _MAX_PARTS)
    ids: set[str] = set()
    for index, raw in enumerate(parts):
        part = _mapping(raw, f"parts[{index}]")
        _exact_keys(
            part,
            frozenset({"id", "role", "instrumentKind", "sourceKind", "noteCount"}),
            f"parts[{index}]",
        )
        part_id = _token(part["id"], f"parts[{index}].id")
        if part_id in ids:
            raise _fail("parts contains a duplicate ID.")
        ids.add(part_id)
        for key in ("role", "instrumentKind", "sourceKind"):
            _token(part[key], f"parts[{index}].{key}")
        _integer(part["noteCount"], f"parts[{index}].noteCount", 0, _MAX_NOTES)
    return ids


def _validate_percussion_hit(
    value: Any,
    label: str,
    position: int,
    meter: int,
    seen: set[tuple[str, int]],
    slots: set[tuple[str, float]],
    totals: dict[str, Any],
    steps_per_beat: int,
    bar_beats: float,
    in_triplets: bool,
) -> None:
    hit = _mapping(value, label)
    # Only the musician says how a hit was struck; its measured strength stays beside it.
    _exact_keys(hit, _HIT_KEYS | ({"stroke"} & set(hit)), label)
    if "stroke" in hit and hit["stroke"] not in DRUM_STROKES:
        raise _fail(f"{label}.stroke is invalid.")
    identity = (
        _text(hit["eventId"], f"{label}.eventId", 256),
        _integer(hit["hitIndex"], f"{label}.hitIndex", 0, 63),
    )
    if identity in seen:
        raise _fail("measures contain a duplicate percussion hit.")
    seen.add(identity)
    for key in ("sourceKind", "rawKind"):
        _token(hit[key], f"{label}.{key}")
    voice = hit["broadVoice"]
    if voice not in PERCUSSION_NOTATION:
        raise _fail(f"{label}.broadVoice is not a supported broad voice.")
    if type(hit["resolved"]) is not bool or hit["resolved"] == (
        voice == UNRESOLVED_PERCUSSION_VOICE
    ):
        raise _fail(f"{label} must be unresolved exactly in the unresolved lane.")
    _number(hit["rawTimeSeconds"], f"{label}.rawTimeSeconds", 0.0, 1e6)
    # A hit just before bar 1 has a slightly negative raw beat on a beat grid.
    _number(hit["rawBeat"], f"{label}.rawBeat", -16.0, 1e7)
    beat = _number(hit["quantizedBeat"], f"{label}.quantizedBeat", 0.0, 1e7)
    if (
        int(beat // meter) != position
        or beat - position * meter >= bar_beats
        or (beat * steps_per_beat != int(beat * steps_per_beat) and not (in_triplets and (beat * 8 == int(beat * 8) or is_triplet_position(beat))))
    ):
        raise _fail(f"{label}.quantizedBeat is outside the measure grid.")
    _number(hit["quantizationShiftSeconds"], f"{label}.quantizationShiftSeconds", 0.0, 60.0)
    _number(hit["strength"], f"{label}.strength", 0.0, 1.0)
    _number(hit["confidence"], f"{label}.confidence", 0.0, 1.0)
    if hit["interpretationPlacement"] not in {None, "placed", "unassigned"}:
        raise _fail(f"{label}.interpretationPlacement is invalid.")
    if hit["notation"] not in {"notated", "collapsed"}:
        raise _fail(f"{label}.notation is invalid.")
    if hit["notation"] == "notated":
        if (voice, beat) in slots:
            raise _fail("Two notated percussion hits share one grid slot.")
        slots.add((voice, beat))
        totals["notatedPercussionHits"] += 1
    else:
        totals["collapsedPercussionHits"] += 1
    totals["percussionHits"] += 1
    if not hit["resolved"]:
        totals["unresolvedPercussionHits"] += 1
    if hit["quantizationShiftSeconds"] > 0.050:
        totals["offGridPercussionHits"] += 1
    if hit["interpretationPlacement"] == "unassigned":
        totals["unplacedPercussionHits"] += 1
    totals["byVoice"][voice] = totals["byVoice"].get(voice, 0) + 1


def _validate_note_tab(
    note: Mapping[str, Any],
    label: str,
    totals: dict[str, Any],
    tab_instruments: Mapping[str, Any] | None = None,
) -> None:
    if "tab" not in note:
        raise _fail(f"{label}.tab is required.")
    tab = note["tab"]
    if tab is None:
        return
    tab = _mapping(tab, f"{label}.tab")
    _exact_keys(tab, frozenset({"instrument", "status", "string", "fret"}), f"{label}.tab")
    instrument = tab["instrument"]
    if instrument not in TAB_INSTRUMENTS or tab["status"] not in TAB_STATUSES:
        raise _fail(f"{label}.tab is unsupported.")
    if tab["status"] == "assigned":
        string, fret = tab["string"], tab["fret"]
        if (
            type(string) is not int
            or type(fret) is not int
            or not tab_position_is_consistent(note["midiNote"], instrument, string, fret, tab_instruments)
        ):
            raise _fail(f"{label}.tab does not sound the note's pitch.")
        totals["fingeredTabNotes"] += 1
    elif tab["string"] is not None or tab["fret"] is not None:
        raise _fail(f"{label}.tab cannot name a position without assignment.")
    totals["tabNotes"] += 1
    counts = totals["tabByInstrument"].setdefault(
        instrument,
        {"noteCount": 0, "assignedCount": 0, "outOfRangeCount": 0, "unplayableCount": 0, "sources": set()},
    )
    counts["noteCount"] += 1
    key = {"assigned": "assignedCount", "out_of_range": "outOfRangeCount", "unplayable": "unplayableCount"}[
        tab["status"]
    ]
    counts[key] += 1
    counts["sources"].add(note.get("sourceKind"))


def _allowed_tab_lines(instrument_id: str, request: Mapping[str, Any], present_kinds: set[Any]) -> set[Any]:
    """The requested line, plus the full mix's lowest line for bass without a bass stem.

    The lowest line need not still be present: corrections may delete all of it.
    """
    allowed = {request[instrument_id], tablature_line(instrument_id, request, present_kinds | {"mix_bass"})}
    return allowed


def _document_tab_instruments(document: Mapping[str, Any]) -> dict[str, Any] | None:
    """The tuned instruments named by the document's tablature request, if it has one."""
    tablature = document.get("tablature")
    if not isinstance(tablature, Mapping):
        return None
    try:
        return request_tab_instruments(validate_tablature_request(tablature.get("request")))
    except (ValueError, TablatureError) as exc:
        raise _fail("tablature.request is invalid.") from exc


def _validate_tablature_summary(
    value: Any,
    sources: Mapping[str, Any],
    by_instrument: Mapping[str, Any],
    present_kinds: set[Any] | None = None,
) -> None:
    summary = _mapping(value, "tablature")
    _exact_keys(summary, frozenset({"version", "origin", "request", "instruments"}), "tablature")
    if not isinstance(summary["version"], str) or not _VERSION.fullmatch(summary["version"]):
        raise _fail("tablature.version is invalid.")
    try:
        request = validate_tablature_request(summary["request"])
    except ValueError as exc:
        raise _fail("tablature.request is invalid.") from exc
    if summary["origin"] == "musician":
        if sources.get("tablature") != request:
            raise _fail("tablature.request does not match the recorded score inputs.")
    elif summary["origin"] != "default" or "tablature" in sources:
        raise _fail("tablature.origin does not match the recorded score inputs.")
    instruments = _sequence(summary["instruments"], "tablature.instruments", len(TAB_INSTRUMENTS))
    listed: set[str] = set()
    for index, raw in enumerate(instruments):
        label = f"tablature.instruments[{index}]"
        item = _mapping(raw, label)
        _exact_keys(item, _TAB_INSTRUMENT_KEYS, label)
        instrument_id = item["instrument"]
        instrument = request_tab_instruments(request).get(instrument_id)
        if instrument is None or instrument_id in listed:
            raise _fail(f"{label}.instrument is invalid.")
        listed.add(instrument_id)
        if (
            item["sourceKind"] not in _allowed_tab_lines(instrument_id, request, present_kinds or set())
            or item["label"] != instrument.label
            or item["tuningName"] != instrument.tuning_name
            or item["strings"] != list(instrument.strings)
            or item["frets"] != instrument.frets
        ):
            raise _fail(f"{label} does not match the tablature request or tuning.")
        expected = by_instrument.get(
            instrument_id,
            {"noteCount": 0, "assignedCount": 0, "outOfRangeCount": 0, "unplayableCount": 0, "sources": set()},
        )
        for key in ("noteCount", "assignedCount", "outOfRangeCount", "unplayableCount"):
            if _integer(item[key], f"{label}.{key}", 0, _MAX_NOTES) != expected[key]:
                raise _fail(f"{label}.{key} does not match the measures.")
        if expected["sources"] - {item["sourceKind"]}:
            raise _fail(f"{label} covers notes from another line.")
    requested = {name for name in TAB_REQUEST_INSTRUMENTS if request.get(name) is not None}
    if listed != requested or set(by_instrument) - listed:
        raise _fail("tablature.instruments does not match the request.")


def _validate_candidate(value: Any, label: str, keys: frozenset[str]) -> Mapping[str, Any]:
    item = _mapping(value, label)
    _exact_keys(item, keys, label)
    if item["collection"] not in COLLECTIONS:
        raise _fail(f"{label}.collection is not supported.")
    _integer(item["rootPitchClass"], f"{label}.rootPitchClass", 0, 11)
    _text(item["tonalCenter"], f"{label}.tonalCenter", 3)
    _text(item["displayName"], f"{label}.displayName", 64)
    _number(item["confidence"], f"{label}.confidence", 0.0, 1.0)
    return item


_TONALITY_KEYS = frozenset(
    {
        "version",
        "evidence",
        "primaryCandidate",
        "candidates",
        "ambiguousWith",
        "localRegions",
        "chromaticismScore",
        "keySignature",
        "notes",
    }
)


def _validate_tonality(value: Any, measure_count: int, schema_version: int = 9) -> None:
    tonality = _mapping(value, "tonality")
    _exact_keys(
        tonality,
        _TONALITY_KEYS
        | ({"signatureConfidence"} if schema_version >= 10 else set())
        | ({"keyChanges"} if schema_version >= 24 else set())
        | ({"chosenKey"} if schema_version >= 24 and "chosenKey" in tonality else set()),
        "tonality",
    )
    if not isinstance(tonality["version"], str) or not _VERSION.fullmatch(tonality["version"]):
        raise _fail("tonality.version is invalid.")
    evidence = _mapping(tonality["evidence"], "tonality.evidence")
    _exact_keys(
        evidence,
        frozenset({"noteCount", "weightedBeats", "bassSource", "usesAnalysisChroma"}),
        "tonality.evidence",
    )
    _integer(evidence["noteCount"], "tonality.evidence.noteCount", 0, _MAX_NOTES)
    _number(evidence["weightedBeats"], "tonality.evidence.weightedBeats", 0.0, 1e7)
    if evidence["bassSource"] is not None:
        _text(evidence["bassSource"], "tonality.evidence.bassSource", 64)
    if type(evidence["usesAnalysisChroma"]) is not bool:
        raise _fail("tonality.evidence.usesAnalysisChroma is invalid.")
    candidates = _sequence(tonality["candidates"], "tonality.candidates", 8)
    keys = _CANDIDATE_KEYS
    for index, raw in enumerate(candidates):
        candidate = _validate_candidate(raw, f"tonality.candidates[{index}]", keys)
        _number(candidate["score"], f"tonality.candidates[{index}].score", -1e6, 1e6)
    primary = tonality["primaryCandidate"]
    if primary is None:
        if candidates or tonality["keySignature"] is not None:
            raise _fail("tonality without a primary candidate cannot rank candidates.")
    else:
        primary = _validate_candidate(primary, "tonality.primaryCandidate", keys)
        if not candidates or dict(candidates[0]) != dict(primary):
            raise _fail("tonality.primaryCandidate must lead the candidates.")
    for index, name in enumerate(_sequence(tonality["ambiguousWith"], "tonality.ambiguousWith", 3)):
        _text(name, f"tonality.ambiguousWith[{index}]", 64)
    previous_start = -1
    for index, raw in enumerate(_sequence(tonality["localRegions"], "tonality.localRegions", 32)):
        label = f"tonality.localRegions[{index}]"
        region = _validate_candidate(raw, label, _REGION_KEYS)
        start = _integer(region["startMeasure"], f"{label}.startMeasure", 0, measure_count - 1)
        end = _integer(region["endMeasure"], f"{label}.endMeasure", start, measure_count - 1)
        if start <= previous_start or end < start:
            raise _fail(f"{label} is out of order.")
        previous_start = start
        if type(region["differsFromWhole"]) is not bool:
            raise _fail(f"{label}.differsFromWhole is invalid.")
    if tonality["chromaticismScore"] is not None:
        _number(tonality["chromaticismScore"], "tonality.chromaticismScore", 0.0, 1.0)
    signature = tonality["keySignature"]
    if schema_version >= 10:
        # Schema 10: a confident note collection writes its signature even when
        # the tonal centre is uncertain, then without naming a mode.
        signature_confidence = tonality["signatureConfidence"]
        if primary is None:
            if signature_confidence is not None:
                raise _fail("tonality.signatureConfidence needs a primary candidate.")
            expected = None
        else:
            signature_confidence = _number(
                signature_confidence, "tonality.signatureConfidence", 0.0, 1.0
            )
            expected = key_signature_for(
                primary["confidence"], signature_confidence,
                primary["rootPitchClass"], primary["collection"],
            )
    else:
        expected = (
            key_signature(primary["rootPitchClass"], primary["collection"])
            if primary is not None and primary["confidence"] >= KEY_SIGNATURE_MIN_CONFIDENCE
            else None
        )
    if schema_version >= 24 and "chosenKey" in tonality:
        # A correction: how many sharps or flats is the musician's word, not the prediction's.
        if tonality["chosenKey"] is not True:
            raise _fail("tonality.chosenKey is invalid.")
        _validate_signature(signature, "tonality.keySignature")
    elif signature != expected:
        raise _fail("tonality.keySignature does not follow the primary candidate.")
    if schema_version >= 24:
        _validate_key_changes(tonality["keyChanges"], signature, measure_count)
    for index, note in enumerate(_sequence(tonality["notes"], "tonality.notes", 4)):
        _text(note, f"tonality.notes[{index}]")


def _validate_signature(value: Any, label: str) -> Mapping[str, Any]:
    signature = _mapping(value, label)
    _exact_keys(signature, frozenset({"fifths", "mode"}), label)
    _integer(signature["fifths"], f"{label}.fifths", -7, 7)
    if signature["mode"] != "none" and signature["mode"] not in {mode for *_rest, mode in COLLECTIONS.values()}:
        raise _fail(f"{label}.mode is invalid.")
    return signature


def _validate_key_changes(value: Any, first: Mapping[str, Any] | None, measure_count: int) -> None:
    """Changes of key signature: in order, each to another number of sharps or flats."""
    before, start = first, 0
    for index, raw in enumerate(_sequence(value, "tonality.keyChanges", 32)):
        label = f"tonality.keyChanges[{index}]"
        change = _mapping(raw, label)
        _exact_keys(change, frozenset({"startMeasure", "keySignature", "displayName"}), label)
        start = _integer(change["startMeasure"], f"{label}.startMeasure", start + 1, measure_count - 1)
        signature = _validate_signature(change["keySignature"], f"{label}.keySignature")
        if before is None or signature["fifths"] == before["fifths"]:
            raise _fail(f"{label} does not change the key signature.")
        if change["displayName"] is not None:
            _text(change["displayName"], f"{label}.displayName", 64)
        before = signature


def _validate_measures(
    value: Any,
    part_ids: set[str],
    meter: int,
    schema_version: int,
    compound: bool = False,
    tab_instruments: Mapping[str, Any] | None = None,
    typed_chords: Collection[int] = (),
) -> dict[str, Any]:
    measures = _sequence(value, "measures", _MAX_MEASURES)
    if not measures:
        raise _fail("measures must not be empty.")
    note_ids: set[str] = set()
    hit_ids: set[tuple[str, int]] = set()
    hit_slots: set[tuple[str, float]] = set()
    totals: dict[str, Any] = {
        "notes": 0,
        "chordSymbols": 0,
        "notesWithPart": 0,
        "harmonyEntries": 0,
        **{key: 0 for key in _PERCUSSION_COUNT_KEYS},
        "byVoice": {},
        "tabNotes": 0,
        "fingeredTabNotes": 0,
        "tabByInstrument": {},
    }
    for position, raw in enumerate(measures):
        label = f"measures[{position}]"
        measure = _mapping(raw, label)
        bar_beats = meter
        extra = frozenset()
        if schema_version >= 23 and SHORT_BAR_KEY in measure:
            # Only a bar shorter than the time signature carries its own length.
            bar_beats = measure[SHORT_BAR_KEY]
            if compound or not is_bar_length(bar_beats) or bar_beats >= meter:
                raise _fail(f"{label}.{SHORT_BAR_KEY} is not shorter than the time signature.")
            extra = frozenset({SHORT_BAR_KEY})
        for written, is_clean in ((WORDS_KEY, is_bar_words), (LYRICS_KEY, is_bar_lyrics)):
            if written in measure:
                if not is_clean(measure[written]):
                    raise _fail(f"{label}.{written} is not one line of text.")
                extra |= {written}
        _exact_keys(
            measure,
            extra | (_MEASURE_KEYS_V9 if schema_version >= 9 else _MEASURE_KEYS_V2 if schema_version >= 2 else _MEASURE_KEYS_V1),
            label,
        )
        if _integer(measure["measureIndex"], f"{label}.measureIndex") != position:
            raise _fail(f"{label}.measureIndex is inconsistent.")
        start = _number(measure["startSeconds"], f"{label}.startSeconds", 0.0, 1e6)
        end = _number(measure["endSeconds"], f"{label}.endSeconds", 0.0, 1e6)
        if end <= start:
            raise _fail(f"{label} has an invalid time range.")
        if measure["chordSymbol"] is not None:
            _text(measure["chordSymbol"], f"{label}.chordSymbol", 64)
            totals["chordSymbols"] += 1
        harmony = _sequence(measure["harmony"], f"{label}.harmony", _MAX_MEASURE_HARMONY)
        for index, raw_entry in enumerate(harmony):
            entry_label = f"{label}.harmony[{index}]"
            entry = _mapping(raw_entry, entry_label)
            _exact_keys(
                entry,
                frozenset(
                    {"segmentId", "startBeat", "endBeat", "symbol", "confidence", "unresolved"}
                    | ({"others"} if schema_version >= 27 else set())
                ),
                entry_label,
            )
            _token(entry["segmentId"], f"{entry_label}.segmentId")
            entry_start = _number(entry["startBeat"], f"{entry_label}.startBeat", 0.0, bar_beats)
            entry_end = _number(entry["endBeat"], f"{entry_label}.endBeat", 0.0, bar_beats)
            if entry_end <= entry_start:
                raise _fail(f"{entry_label} has an invalid beat range.")
            if type(entry["unresolved"]) is not bool:
                raise _fail(f"{entry_label}.unresolved is invalid.")
            others = _sequence(entry.get("others", []), f"{entry_label}.others", _MAX_OTHER_CHORDS)
            for other in others:
                _text(other, f"{entry_label}.others", 64)
            if others and entry["unresolved"]:
                raise _fail(f"{entry_label} must not name other chords when unresolved.")
            if entry["unresolved"]:
                if entry["symbol"] is not None or entry["confidence"] is not None:
                    raise _fail(f"{entry_label} must not name a chord when unresolved.")
            else:
                _text(entry["symbol"], f"{entry_label}.symbol", 64)
                _number(entry["confidence"], f"{entry_label}.confidence", 0.0, 1.0)
        totals["harmonyEntries"] += len(harmony)
        if schema_version >= 9 and measure["measureIndex"] in typed_chords:
            # What a musician wrote needs no evidence, only beats of the bar.
            _validate_beat_chord_changes(measure, None, bar_beats, label, step=1.5 if compound else 1.0)
        elif schema_version >= 9:
            _validate_chord_changes(
                measure,
                harmony,
                bar_beats,
                label,
                compound=compound and schema_version >= 15,
                on_beats=schema_version >= 17,
                with_bass=schema_version >= 25,
                on_dotted_beats=schema_version >= 26,
            )
        notes = _sequence(measure["notes"], f"{label}.notes", _MAX_NOTES)
        for index, raw_note in enumerate(notes):
            note_label = f"{label}.notes[{index}]"
            note = _mapping(raw_note, note_label)
            note_id = _text(note.get("id"), f"{note_label}.id", 256)
            if note_id in note_ids:
                raise _fail("measures contain a duplicate note ID.")
            note_ids.add(note_id)
            _integer(note.get("midiNote"), f"{note_label}.midiNote", 0, 127)
            _number(note.get("confidence"), f"{note_label}.confidence", 0.0, 1.0)
            if "partId" not in note:
                raise _fail(f"{note_label}.partId is required.")
            if schema_version >= 3:
                _validate_note_tab(note, note_label, totals, tab_instruments)
            if "technique" in note and not is_written(note):
                raise _fail(f"{note_label}.technique is not one of this note.")
            if note["partId"] is not None:
                if note["partId"] not in part_ids:
                    raise _fail(f"{note_label}.partId references an unknown part.")
                totals["notesWithPart"] += 1
        totals["notes"] += len(notes)
        if totals["notes"] > _MAX_NOTES:
            raise _fail("measures contain too many notes.")
        if schema_version >= 2:
            hits = _sequence(
                measure["percussionHits"], f"{label}.percussionHits", _MAX_PERCUSSION_HITS
            )
            for index, raw_hit in enumerate(hits):
                _validate_percussion_hit(
                    raw_hit,
                    f"{label}.percussionHits[{index}]",
                    position,
                    meter,
                    hit_ids,
                    hit_slots,
                    totals,
                    # A correction may place a hit on any sixteenth or in a triplet, whatever the grid.
                    4 if schema_version >= 19 else 2,
                    bar_beats,
                    schema_version >= 19 and not compound,
                )
            if totals["percussionHits"] > _MAX_PERCUSSION_HITS:
                raise _fail("measures contain too many percussion hits.")
    totals["measures"] = len(measures)
    return totals


def _validate_percussion_summary(value: Any, by_voice: Mapping[str, int], schema_version: int) -> None:
    summary = _mapping(value, "percussion")
    keys = {"voiceSource", "voices"} | ({"gridUnit"} if schema_version >= 19 else set())
    _exact_keys(summary, frozenset(keys), "percussion")
    if schema_version >= 19 and summary["gridUnit"] not in RHYTHM_GRID_UNITS:
        raise _fail("percussion.gridUnit is invalid.")
    if summary["voiceSource"] not in _VOICE_SOURCES:
        raise _fail("percussion.voiceSource is invalid.")
    if (summary["voiceSource"] == "none") != (not by_voice):
        raise _fail("percussion.voiceSource does not match the hits.")
    voices = _sequence(summary["voices"], "percussion.voices", len(PERCUSSION_NOTATION))
    listed: dict[str, int] = {}
    for index, raw in enumerate(voices):
        label = f"percussion.voices[{index}]"
        voice = _mapping(raw, label)
        _exact_keys(
            voice,
            frozenset(
                {
                    "broadVoice",
                    "label",
                    "displayStep",
                    "displayOctave",
                    "notehead",
                    "gmNote",
                    "hitCount",
                }
            ),
            label,
        )
        name = voice["broadVoice"]
        if name not in PERCUSSION_NOTATION or name in listed:
            raise _fail(f"{label}.broadVoice is invalid.")
        step, octave, notehead, gm_note, voice_label = PERCUSSION_NOTATION[name]
        if (
            voice["label"],
            voice["displayStep"],
            voice["displayOctave"],
            voice["notehead"],
            voice["gmNote"],
        ) != (voice_label, step, octave, notehead, gm_note):
            raise _fail(f"{label} does not match the documented notation table.")
        listed[name] = _integer(voice["hitCount"], f"{label}.hitCount", 1, _MAX_PERCUSSION_HITS)
    if listed != dict(by_voice):
        raise _fail("percussion.voices does not match the measures.")


def _validate_chord_changes(
    measure: Mapping[str, Any],
    harmony: Sequence[Mapping[str, Any]],
    meter: int,
    label: str,
    *,
    compound: bool = False,
    on_beats: bool = False,
    with_bass: bool = False,
    on_dotted_beats: bool = False,
) -> None:
    """Half-bar changes: none, or two different chords at the bar's start and middle.

    The middle of an even bar is a beat; a 6/8 bar (schema 15) of three quarter
    beats splits on its second dotted quarter, beat 1.5. With ``on_beats``
    (schema 17) a bar that is not 6/8 or 12/8 may instead change on any beats, and
    with ``on_dotted_beats`` (schema 26) a 12/8 bar on any of its four.

    Each symbol must come from a resolved harmonic window that overlaps its span,
    so a saved change can always be traced back to its evidence. ``with_bass``
    (schema 25) lets it add a bass after a slash, which the bass line tells.
    """
    if on_beats and not compound:
        _validate_beat_chord_changes(measure, harmony, meter, label, with_bass)
        return
    if on_dotted_beats and compound and meter == 6:
        _validate_beat_chord_changes(measure, harmony, meter, label, with_bass, step=1.5)
        return
    changes = _sequence(measure["chordChanges"], f"{label}.chordChanges", 2)
    if not changes:
        return
    if len(changes) != 2 or (meter % 2 and not (compound and meter == 3)):
        raise _fail(f"{label}.chordChanges must split an even bar in two.")
    halves = ((0.0, meter / 2), (meter / 2, float(meter)))
    symbols = []
    for (start, end), raw in zip(halves, changes):
        change = _mapping(raw, f"{label}.chordChanges")
        _exact_keys(change, frozenset({"beat", "symbol"}), f"{label}.chordChanges")
        if change["beat"] != start:
            raise _fail(f"{label}.chordChanges must start at the bar and its middle.")
        symbol = _text(change["symbol"], f"{label}.chordChanges.symbol", 64)
        if not _was_heard(symbol, harmony, start, end, with_bass):
            raise _fail(f"{label}.chordChanges names a chord without harmonic evidence.")
        symbols.append(symbol)
    if symbols[0] == symbols[1]:
        raise _fail(f"{label}.chordChanges must name two different chords.")


def _was_heard(symbol: str, harmony: Sequence[Mapping[str, Any]], start: float, end: float, with_bass: bool) -> bool:
    names = {symbol, symbol.partition("/")[0]} if with_bass else {symbol}
    return any(
        entry["symbol"] in names and entry["startBeat"] < end and entry["endBeat"] > start for entry in harmony
    )


def _validate_beat_chord_changes(
    measure: Mapping[str, Any], harmony: Sequence[Mapping[str, Any]] | None, meter: float, label: str, with_bass: bool = False,
    *, step: float = 1.0,
) -> None:
    """Changes on beats: none, or two or more on whole beats from beat 1, each a new chord.

    ``step`` is a beat in quarters. Without ``harmony`` the chords are not traced to what was heard.
    """
    changes = _sequence(measure["chordChanges"], f"{label}.chordChanges", 12)
    if not changes:
        return
    if len(changes) < 2 or len(changes) > math.ceil(meter / step):
        raise _fail(f"{label}.chordChanges must hold two or more changes, at most one per beat.")
    beats: list[float] = []
    symbols: list[str] = []
    for raw in changes:
        change = _mapping(raw, f"{label}.chordChanges")
        _exact_keys(change, frozenset({"beat", "symbol"}), f"{label}.chordChanges")
        beat = _number(change["beat"], f"{label}.chordChanges.beat", 0.0, (math.ceil(meter / step) - 1) * step)
        if beat % step or (beats and beat <= beats[-1]) or (not beats and beat != 0.0):
            raise _fail(f"{label}.chordChanges must start at the bar and move on whole beats.")
        beats.append(beat)
        symbols.append(_text(change["symbol"], f"{label}.chordChanges.symbol", 64))
    for index, (start, symbol) in enumerate(zip(beats, symbols)):
        end = beats[index + 1] if index + 1 < len(beats) else float(meter)
        if index and symbol == symbols[index - 1]:
            raise _fail(f"{label}.chordChanges must name a different chord at each change.")
        if harmony is not None and not _was_heard(symbol, harmony, start, end, with_bass):
            raise _fail(f"{label}.chordChanges names a chord without harmonic evidence.")


def _validate_rhythm_grids(value: Any, measures: Sequence[Any], schema_version: int = 8) -> None:
    """Check each line's grid decision and that every note sits on its grid."""
    grids = _sequence(value, "rhythmGrids", 64)
    unit_for_kind: dict[str, float] = {}
    triplets_for_kind: dict[str, int] = {}
    for index, raw in enumerate(grids):
        label = f"rhythmGrids[{index}]"
        grid = _mapping(raw, label)
        keys = _RHYTHM_GRID_KEYS | ({"tripletBeats"} if schema_version >= 12 else set())
        # Beats that the musician wrote on thirds, beside those that were heard.
        by_hand = {"writtenTripletBeats"} & set(grid) if schema_version >= 12 else set()
        _exact_keys(grid, keys | ({"strayOnsets"} if schema_version >= 22 else set()) | by_hand, label)
        triplets = 0
        if schema_version >= 12:
            triplets = _integer(grid["tripletBeats"], f"{label}.tripletBeats", 0, 1_000_000)
            if 0 < triplets < TRIPLET_MIN_BEATS or (triplets and grid["reason"] == "swing"):
                raise _fail(f"{label} claims triplets without enough evidence.")
            if by_hand:
                triplets += _integer(grid["writtenTripletBeats"], f"{label}.writtenTripletBeats", 1, 1_000_000)
        triplets_for_kind[str(grid["sourceKind"])] = triplets
        kind = _token(grid["sourceKind"], f"{label}.sourceKind")
        if kind in unit_for_kind:
            raise _fail("rhythmGrids lists a source line twice.")
        unit = grid["unit"]
        if unit not in RHYTHM_GRID_UNITS or grid["unitBeats"] != RHYTHM_GRID_UNITS[unit]:
            raise _fail(f"{label} has an unsupported grid unit.")
        if grid["reason"] not in RHYTHM_GRID_REASONS or (
            (unit == "sixteenth") != (grid["reason"] in {"beat-rhythm", "off-eighth-onsets", "close-notes"})
        ):
            raise _fail(f"{label} reason does not match its unit.")
        confident = _integer(grid["confidentOnsets"], f"{label}.confidentOnsets", 0, 1_000_000)
        supporting = _integer(grid["offEighthOnsets"], f"{label}.offEighthOnsets", 0, confident)
        # Before schema 22 only a clear share of sixteenths earned the grid.
        stray = (
            _integer(grid["strayOnsets"], f"{label}.strayOnsets", 0, confident - supporting)
            if schema_version >= 22
            else None
        )
        if grid["reason"] == "off-eighth-onsets" and not sixteenths_supported(confident, supporting, stray):
            raise _fail(f"{label} claims sixteenths without enough supporting onsets.")
        unit_for_kind[kind] = RHYTHM_GRID_UNITS[unit]
    # The grids describe how the prediction was quantized. Corrections may
    # move a note to any thirty-second or delete a whole line, so the stored
    # document is only held to the finest grid here; the pipeline checks each
    # predicted note against its own line's grid before saving.
    finest = min(RHYTHM_GRID_UNITS.values()) / 2
    triplet_beats: dict[str, set[int]] = {}
    for measure in measures:
        for note in measure["notes"]:
            kind = note.get("sourceKind", "unassigned")
            if kind not in unit_for_kind:
                raise _fail("A note's source line has no rhythm grid.")
            for key in ("quantizedBeat", "quantizedEndBeat"):
                position = _number(note.get(key), f"note.{key}", 0.0, 1e7)
                # Schema 12: a line's triplet beats also hold notes on thirds.
                if triplets_for_kind[kind] and is_triplet_position(position):
                    triplet_beats.setdefault(kind, set()).add(int(position // 1))
                    continue
                steps = position / finest
                if abs(steps - round(steps)) > 1e-9:
                    raise _fail("A note is not on a thirty-second-note position.")
    for kind, beats in triplet_beats.items():
        if len(beats) > triplets_for_kind[kind]:
            raise _fail("Notes sit on thirds in more beats than their line's triplet beats.")


def _validate_score_parts(value: Any, planned: list[dict[str, Any]]) -> None:
    """The saved parts are those of the notes. Their names and clefs may be from an earlier PopEx, which chose others."""
    parts = _sequence(value, "scoreParts", _MAX_PARTS)
    for index, raw in enumerate(parts):
        part = _mapping(raw, f"scoreParts[{index}]")
        _exact_keys(part, frozenset({"id", "name", "sourceKinds", "clef", "noteCount"}), f"scoreParts[{index}]")
        _text(part["name"], f"scoreParts[{index}].name", 128)
        if part["clef"] not in SCORE_PART_CLEFS:
            raise _fail(f"scoreParts[{index}].clef is invalid.")
    if [[part[key] for key in ("id", "sourceKinds", "noteCount")] for part in parts] != [
        [part[key] for key in ("id", "sourceKinds", "noteCount")] for part in planned
    ]:
        raise _fail("scoreParts does not match the notes' source lines.")


def validate_score_artifact(payload: Any, *, typed_chords: Collection[int] = ()) -> dict[str, Any]:
    """Validate one persisted score document and return a detached copy.

    ``typed_chords`` are the bars whose chords a musician wrote in a corrected copy.
    """
    document = _mapping(payload, "score document")
    schema_version = document.get("schemaVersion")
    if (
        type(schema_version) is not int
        or schema_version not in SUPPORTED_SCORE_ARTIFACT_SCHEMA_VERSIONS
    ):
        raise _fail("Unsupported score document schema version.")
    _exact_keys(
        document,
        {
            1: _TOP_LEVEL_KEYS_V1,
            2: _TOP_LEVEL_KEYS_V2,
            3: _TOP_LEVEL_KEYS_V3,
            4: _TOP_LEVEL_KEYS_V4,
            5: _TOP_LEVEL_KEYS_V5,
            6: _TOP_LEVEL_KEYS_V5,
            7: _TOP_LEVEL_KEYS_V7,
            8: _TOP_LEVEL_KEYS_V8,
            9: _TOP_LEVEL_KEYS_V8,
            10: _TOP_LEVEL_KEYS_V8,
            11: _TOP_LEVEL_KEYS_V8,
            12: _TOP_LEVEL_KEYS_V8,
            13: _TOP_LEVEL_KEYS_V8,
            14: _TOP_LEVEL_KEYS_V8,
            15: _TOP_LEVEL_KEYS_V8,
            16: _TOP_LEVEL_KEYS_V8,
            17: _TOP_LEVEL_KEYS_V8,
            18: _TOP_LEVEL_KEYS_V8,
            19: _TOP_LEVEL_KEYS_V8,
            20: _TOP_LEVEL_KEYS_V8,
            21: _TOP_LEVEL_KEYS_V8,
            22: _TOP_LEVEL_KEYS_V8,
            23: _TOP_LEVEL_KEYS_V8,
            24: _TOP_LEVEL_KEYS_V8,
            25: _TOP_LEVEL_KEYS_V8,
            26: _TOP_LEVEL_KEYS_V8,
            27: _TOP_LEVEL_KEYS_V8,
            28: _TOP_LEVEL_KEYS_V8,
        }[schema_version],
        "score document",
    )
    if document["artifactType"] != SCORE_ARTIFACT_TYPE:
        raise _fail("Unsupported score document type.")
    if not isinstance(document["jobId"], str) or not _JOB_ID.fullmatch(document["jobId"]):
        raise _fail("jobId is invalid.")
    for key in ("pipelineVersion", "builderVersion"):
        if not isinstance(document[key], str) or not _VERSION.fullmatch(document[key]):
            raise _fail(f"{key} is invalid.")
    _text(document["createdAt"], "createdAt", 128)
    fingerprint = document["sourceFingerprint"]
    if not is_score_fingerprint(fingerprint):
        raise _fail("sourceFingerprint is invalid.")
    _validate_sources(document["sources"])
    if score_source_fingerprint(document["sources"]) != fingerprint:
        raise _fail("sourceFingerprint does not match the recorded sources.")
    layers = _validate_layers(document["layers"], schema_version)
    _tempo, meter = _validate_timing(document["timing"], schema_version)
    part_ids = _validate_parts(document["parts"])
    compound = schema_version >= 13 and document["timing"]["compound"] is True
    totals = _validate_measures(
        document["measures"], part_ids, meter, schema_version, compound, _document_tab_instruments(document), typed_chords
    )
    counts = _mapping(document["counts"], "counts")
    count_keys = {
        1: _COUNT_KEYS_V1,
        2: _COUNT_KEYS_V2,
        3: _COUNT_KEYS_V3,
        4: _COUNT_KEYS_V3,
        5: _COUNT_KEYS_V3,
        6: _COUNT_KEYS_V3,
        7: _COUNT_KEYS_V3,
        8: _COUNT_KEYS_V3,
        9: _COUNT_KEYS_V3,
        10: _COUNT_KEYS_V3,
        11: _COUNT_KEYS_V3,
        12: _COUNT_KEYS_V3,
        13: _COUNT_KEYS_V3,
        14: _COUNT_KEYS_V3,
        15: _COUNT_KEYS_V3,
        16: _COUNT_KEYS_V3,
        17: _COUNT_KEYS_V3,
        18: _COUNT_KEYS_V3,
        19: _COUNT_KEYS_V3,
        20: _COUNT_KEYS_V3,
        21: _COUNT_KEYS_V3,
        22: _COUNT_KEYS_V3,
        23: _COUNT_KEYS_V3,
        24: _COUNT_KEYS_V3,
        25: _COUNT_KEYS_V3,
        26: _COUNT_KEYS_V3,
        27: _COUNT_KEYS_V3,
        28: _COUNT_KEYS_V3,
    }[schema_version]
    _exact_keys(counts, count_keys, "counts")
    for key in sorted(count_keys):
        _integer(counts[key], f"counts.{key}", 0, 1_000_000)
    checked = ["measures", "notes", "chordSymbols", "notesWithPart"]
    if schema_version >= 2:
        checked += sorted(_PERCUSSION_COUNT_KEYS)
    if schema_version >= 3:
        checked += sorted(_TAB_COUNT_KEYS)
    for key in checked:
        if counts[key] != totals[key]:
            raise _fail(f"counts.{key} does not match the measures.")
    if schema_version >= 2:
        _validate_percussion_summary(document["percussion"], totals["byVoice"], schema_version)
        if (layers["percussion"] == "included") != bool(totals["percussionHits"]):
            raise _fail("The percussion layer status does not match its hits.")
    elif layers["percussion"] != "omitted":
        raise _fail("Schema-1 score documents cannot carry percussion.")
    if schema_version >= 3:
        _validate_tablature_summary(
            document["tablature"],
            document["sources"],
            totals["tabByInstrument"],
            {note.get("sourceKind") for measure in document["measures"] for note in measure["notes"]},
        )
        if (layers["tablature"] == "included") != bool(totals["fingeredTabNotes"]):
            raise _fail("The tablature layer status does not match its notes.")
    if schema_version >= 4:
        _validate_tonality(document["tonality"], len(document["measures"]), schema_version)
    if schema_version >= 5:
        untabbed = [
            note
            for measure in document["measures"]
            for note in measure["notes"]
            if note.get("tab") is None
        ]
        _validate_score_parts(document["scoreParts"], plan_score_parts(untabbed))
    if schema_version >= 7:
        try:
            validate_sections(document["sections"], len(document["measures"]))
        except SectionError as exc:
            raise _fail(str(exc)) from None
    if schema_version >= 8:
        _validate_rhythm_grids(document["rhythmGrids"], document["measures"], schema_version)
        swung = schema_version >= 11 and document["timing"]["swing"] is not None
        # Every line is written in swung eighths exactly when the eighths swing.
        if any((grid["reason"] == "swing") != swung for grid in document["rhythmGrids"]):
            raise _fail("rhythmGrids do not match the swing feel.")
    if counts["unresolvedHarmonyWindows"] > counts["harmonyWindows"]:
        raise _fail("counts.unresolvedHarmonyWindows is inconsistent.")
    if layers["chordSymbols"] == "omitted" and (
        counts["chordSymbols"] or totals["harmonyEntries"]
    ):
        raise _fail("An omitted chord-symbol layer cannot carry harmony.")
    if layers["partLabels"] == "omitted" and (counts["notesWithPart"] or part_ids):
        raise _fail("An omitted part-label layer cannot carry parts.")
    warnings = _sequence(document["warnings"], "warnings", _MAX_WARNINGS)
    for index, warning in enumerate(warnings):
        _text(warning, f"warnings[{index}]")
    exports = _mapping(document["exports"], "exports")
    _exact_keys(exports, frozenset({"midi", "musicxml"}), "exports")
    for key in ("midi", "musicxml"):
        if not isinstance(exports[key], str) or not _VERSION.fullmatch(exports[key]):
            raise _fail(f"exports.{key} is invalid.")
    return copy.deepcopy(dict(document))


def encode_score_artifact(payload: Mapping[str, Any]) -> bytes:
    """Return canonical UTF-8 JSON bytes for a validated score document."""
    validated = validate_score_artifact(payload)
    try:
        data = json.dumps(
            validated,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ScoreArtifactValidationError(
            "Score document could not be serialized safely."
        ) from exc
    if len(data) > _MAX_ARTIFACT_BYTES:
        raise ScoreArtifactValidationError("Score document is too large.")
    return data


# ---------------------------------------------------------------------------
# Filesystem confinement


def _directory_identity(path: Path) -> tuple[int, int, int]:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise ScoreArtifactError("Score storage directory is unsafe.")
    return info.st_dev, info.st_ino, info.st_mode


def _job_directory(job_id: str, settings: Settings) -> Path:
    if not isinstance(job_id, str) or not _JOB_ID.fullmatch(job_id):
        raise ScoreArtifactError("The score request is invalid.")
    try:
        root = settings.exports_dir.resolve(strict=True)
        job_dir = root / job_id
        _directory_identity(job_dir)
        if job_dir.resolve(strict=True).parent != root:
            raise ScoreArtifactError("Score job directory is unsafe.")
    except ScoreArtifactError:
        raise
    except OSError as exc:
        raise ScoreArtifactError("Score job directory is unavailable.") from exc
    return job_dir


def _score_directory(job_dir: Path, *, create: bool) -> Path | None:
    directory = job_dir / SCORE_DIRECTORY_NAME
    try:
        directory.lstat()
    except FileNotFoundError:
        if not create:
            return None
        try:
            directory.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as exc:
            raise ScoreArtifactError("Score directory could not be created safely.") from exc
    except OSError as exc:
        raise ScoreArtifactError("Score directory could not be inspected safely.") from exc
    try:
        _directory_identity(directory)
        if directory.resolve(strict=True).parent != job_dir.resolve(strict=True):
            raise ScoreArtifactError("Score directory is unsafe.")
    except ScoreArtifactError:
        raise
    except OSError as exc:
        raise ScoreArtifactError("Score directory is unsafe.") from exc
    return directory


def _snapshot(paths: Sequence[Path]) -> tuple[tuple[int, int, int], ...]:
    try:
        return tuple(_directory_identity(path) for path in paths)
    except OSError as exc:
        raise ScoreArtifactError("Score storage directory changed.") from exc


def _file_state(info: os.stat_result) -> tuple:
    state = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
    # Windows lstat and fstat may disagree on creation time for one file.
    return state if os.name == "nt" else (*state, info.st_ctime_ns)


_READ_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
)


def _read_stable_file(path: Path, directories: Sequence[Path]) -> bytes | None:
    """Read one bounded regular file whose identity is stable during the read."""
    before_directories = _snapshot(directories)
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ScoreArtifactError("Saved score is unavailable.") from exc
    if not stat.S_ISREG(before.st_mode) or before.st_size > _MAX_ARTIFACT_BYTES:
        raise ScoreArtifactError("Saved score is unsafe or too large.")
    try:
        with os.fdopen(os.open(path, _READ_FLAGS), "rb") as reader:
            if _file_state(os.fstat(reader.fileno())) != _file_state(before):
                raise ScoreArtifactError("Saved score changed during validation.")
            data = reader.read(_MAX_ARTIFACT_BYTES + 1)
            after_read = os.fstat(reader.fileno())
        if (
            len(data) > _MAX_ARTIFACT_BYTES
            or _file_state(after_read) != _file_state(before)
            or _file_state(path.lstat()) != _file_state(before)
            or _snapshot(directories) != before_directories
        ):
            raise ScoreArtifactError("Saved score changed during validation.")
    except ScoreArtifactError:
        raise
    except OSError as exc:
        raise ScoreArtifactError("Saved score could not be read safely.") from exc
    return data


def _reject_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant: {value}")


def _decode(data: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(data.decode("utf-8"), parse_constant=_reject_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ScoreArtifactValidationError("Saved score is unreadable.") from exc
    return validate_score_artifact(payload)


def load_score_artifact(
    job_id: str,
    settings: Settings,
    *,
    artifact_file_name: str,
) -> dict[str, Any] | None:
    """Load and revalidate one persisted score document; ``None`` if absent."""
    match = _ARTIFACT_FILE.fullmatch(artifact_file_name or "")
    if match is None:
        raise ScoreArtifactError("The saved score pointer is invalid.")
    job_dir = _job_directory(job_id, settings)
    directory = _score_directory(job_dir, create=False)
    if directory is None:
        return None
    data = _read_stable_file(
        directory / f"score-document.{match.group(1)}.json",
        (settings.exports_dir, job_dir, directory),
    )
    if data is None:
        return None
    document = _decode(data)
    if document["jobId"] != job_id:
        raise ScoreArtifactValidationError("Saved score belongs to a different job.")
    return document


def write_score_artifact(
    job_id: str,
    settings: Settings,
    payload: Mapping[str, Any],
    *,
    artifact_file_name: str,
) -> None:
    """Publish one immutable attempt-scoped score document atomically."""
    match = _ARTIFACT_FILE.fullmatch(artifact_file_name or "")
    if match is None:
        raise ScoreArtifactError("The score attempt pointer is invalid.")
    if payload.get("jobId") != job_id:
        raise ScoreArtifactValidationError("Score document belongs to a different job.")
    encoded = encode_score_artifact(payload)
    job_dir = _job_directory(job_id, settings)
    directory = _score_directory(job_dir, create=True)
    assert directory is not None
    directories = (settings.exports_dir, job_dir, directory)
    before = _snapshot(directories)
    attempt_id = match.group(1)
    destination = directory / f"score-document.{attempt_id}.json"
    temporary = directory / f".score-document.{attempt_id}.{uuid4().hex}.tmp"
    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_BINARY", 0)
    )
    try:
        descriptor = os.open(temporary, flags, 0o600)
        with os.fdopen(descriptor, "wb") as writer:
            writer.write(encoded)
            writer.flush()
            os.fsync(writer.fileno())
        if _snapshot(directories) != before:
            raise ScoreArtifactError("Score storage changed during publication.")
        try:
            os.link(temporary, destination)
        except FileExistsError:
            existing = _read_stable_file(destination, directories)
            if existing != encoded:
                raise ScoreArtifactError(
                    "A different score is already saved for this attempt."
                ) from None
        except (NotImplementedError, PermissionError):
            # Filesystems without hard links: the attempt-scoped name is unique
            # per claim, so only a duplicate worker of this attempt can race.
            if os.path.lexists(destination):
                raise ScoreArtifactError(
                    "A score is already saved for this attempt."
                ) from None
            os.replace(temporary, destination)
        if _snapshot(directories) != before:
            raise ScoreArtifactError("Score storage changed during publication.")
        if _read_stable_file(destination, directories) != encoded:
            raise ScoreArtifactError("Saved score could not be verified.")
        _fsync_directory(directory)
    except ScoreArtifactError:
        raise
    except OSError as exc:
        raise ScoreArtifactError("Score could not be saved safely.") from exc
    finally:
        try:
            info = temporary.lstat()
        except OSError:
            pass
        else:
            if stat.S_ISREG(info.st_mode):
                try:
                    temporary.unlink()
                except OSError:
                    pass


def _fsync_directory(directory: Path) -> None:
    if os.name != "posix":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(directory, flags)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def remove_unowned_score_artifacts(
    job_id: str,
    settings: Settings,
    lease: Callable[[], AbstractContextManager[tuple[str | None, str | None]]],
) -> int:
    """Remove score files that are neither durable nor the active attempt.

    ``lease`` must hold the job's database write lock and yield the durable
    pointer and active attempt ID, so ownership cannot change mid-cleanup.
    Returns the number of entries removed. Directories and unexpected names
    are left untouched.
    """
    job_dir = _job_directory(job_id, settings)
    directory = _score_directory(job_dir, create=False)
    if directory is None:
        return 0
    removed = 0
    with lease() as (durable, active):
        durable_leaf = durable.split("/", 1)[1] if is_score_artifact_file_name(durable) else None
        identity = _directory_identity(directory)
        use_descriptor = (
            os.name == "posix"
            and os.unlink in os.supports_dir_fd
            and os.scandir in os.supports_fd
        )
        descriptor = None
        if use_descriptor:
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(directory, flags)
        try:
            if descriptor is not None:
                opened = os.fstat(descriptor)
                if (opened.st_dev, opened.st_ino, opened.st_mode) != identity:
                    raise ScoreArtifactError("Score directory changed during cleanup.")
                names = [entry.name for entry in os.scandir(descriptor)]
            else:
                names = [entry.name for entry in os.scandir(directory)]
            for name in sorted(names):
                artifact = _ARTIFACT_LEAF.fullmatch(name)
                temporary = _TEMPORARY_LEAF.fullmatch(name)
                owner = artifact or temporary
                if owner is None:
                    continue
                if name == durable_leaf or owner.group(1) == active:
                    continue
                try:
                    if descriptor is not None:
                        info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                        if stat.S_ISDIR(info.st_mode):
                            continue
                        os.unlink(name, dir_fd=descriptor)
                    else:
                        if _directory_identity(directory) != identity:
                            raise ScoreArtifactError(
                                "Score directory changed during cleanup."
                            )
                        path = directory / name
                        if stat.S_ISDIR(path.lstat().st_mode):
                            continue
                        path.unlink()
                except FileNotFoundError:
                    continue
                removed += 1
        except OSError as exc:
            raise ScoreArtifactError("Score cleanup could not complete safely.") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
    return removed


__all__ = [
    "SCORE_ARTIFACT_SCHEMA_VERSION",
    "SCORE_ARTIFACT_TYPE",
    "ScoreArtifactError",
    "ScoreArtifactValidationError",
    "encode_score_artifact",
    "is_score_artifact_file_name",
    "load_score_artifact",
    "remove_unowned_score_artifacts",
    "score_attempt_artifact_file_name",
    "validate_score_artifact",
    "write_score_artifact",
]
