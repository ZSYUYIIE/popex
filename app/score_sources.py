"""Exact upstream-evidence identity for persisted score construction.

A persisted score is derived from several independently versioned layers
(audio analysis, raw transcription, and optionally the editable interpretation
and harmonic context). This module turns a job record into one canonical
identity mapping and a SHA-256 fingerprint of that mapping. The fingerprint is
captured when a score attempt is claimed, re-checked atomically when the
attempt completes, stored with the published score, and compared on every read
so a score built from older evidence is reported as out of date instead of
being silently combined with newer layers.

The module is intentionally dependency-free so the database layer can use it
inside a write transaction without importing the analysis stack.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
from collections.abc import Mapping, Sequence
from typing import Any

from app.short_bars import is_bar_length
from app.tablature import CAPO_INSTRUMENTS, MAX_CAPO, TAB_TUNINGS, TabInstrument, tuned_instrument

SCORE_SOURCE_IDENTITY_VERSION = 1

# Canonical artifact pointers. Tests pin these to the owning modules'
# constants; they are duplicated here to keep this module import-light.
ANALYSIS_FILE_NAME = "analysis/audio-analysis.json"
RAW_TRANSCRIPTION_FILE_NAME = "transcription/raw-events.json"
INTERPRETATION_FILE_NAME = "interpretation/draft.json"
_HARMONY_FILE_RE = re.compile(r"harmony/harmonic-context(?:\.[a-f0-9]{32})?\.json")
_FINGERPRINT_RE = re.compile(r"[a-f0-9]{64}")

# Tablature choices: which transcribed line each fretted instrument fingers.
# The default tabs only the separated bass-stem line; guitar is never inferred.
TAB_SOURCE_KINDS = ("vocals", "bass", "other", "full_mix", "mix_melody", "mix_bass", "mix_chords")
TAB_REQUEST_INSTRUMENTS = ("bass", "guitar")
DEFAULT_TABLATURE_REQUEST: dict[str, str | None] = {"bass": "bass", "guitar": None}


def validate_tablature_request(value: Any) -> dict[str, Any]:
    """Return a normalized tablature request or raise ``ValueError``.

    A request names the line each instrument fingers and, optionally, a
    ``tunings`` map. Only tunings other than standard are kept, and the key is
    left out when every instrument is in standard tuning, so a request made
    before tunings existed is unchanged.
    """
    keys = set(TAB_REQUEST_INSTRUMENTS)
    if not isinstance(value, Mapping) or set(value) - {"tunings", "capo"} != keys:
        raise ValueError("Tablature choices must name exactly bass and guitar.")
    request: dict[str, Any] = {}
    for instrument in TAB_REQUEST_INSTRUMENTS:
        source = value[instrument]
        if source is not None and source not in TAB_SOURCE_KINDS:
            raise ValueError(f"The {instrument} tablature line is not supported.")
        request[instrument] = source
    chosen = [source for source in request.values() if source is not None]
    if len(chosen) != len(set(chosen)):
        raise ValueError("Bass and guitar tablature must use different lines.")
    tunings = value.get("tunings")
    if tunings is not None:
        if not isinstance(tunings, Mapping) or set(tunings) - keys:
            raise ValueError("Tablature tunings must name bass or guitar.")
        kept = {}
        for instrument in TAB_REQUEST_INSTRUMENTS:
            tuning = tunings.get(instrument, "standard")
            if not isinstance(tuning, str) or tuning not in TAB_TUNINGS[instrument]:
                raise ValueError(f"The {instrument} tuning is not supported.")
            if tuning != "standard":
                kept[instrument] = tuning
        if kept:
            request["tunings"] = kept
    capo = value.get("capo")
    if capo is not None:
        if not isinstance(capo, Mapping) or set(capo) - CAPO_INSTRUMENTS:
            raise ValueError("A capo can only be set for guitar.")
        frets = {}
        for instrument in sorted(capo):
            fret = capo[instrument]
            if type(fret) is not int or not 0 <= fret <= MAX_CAPO:
                raise ValueError(f"The {instrument} capo must be a fret from 0 to {MAX_CAPO}.")
            if fret:
                frets[instrument] = fret
        if frets:
            request["capo"] = frets
    return request


def request_tab_instruments(request: Mapping[str, Any] | None) -> dict[str, TabInstrument]:
    """The instruments, in their chosen tunings, that a tablature request fingers on."""
    tunings = request.get("tunings") if isinstance(request, Mapping) else None
    tunings = tunings if isinstance(tunings, Mapping) else {}
    capo = request.get("capo") if isinstance(request, Mapping) else None
    capo = capo if isinstance(capo, Mapping) else {}
    return {
        instrument: tuned_instrument(instrument, tunings.get(instrument, "standard"), capo.get(instrument, 0))
        for instrument in TAB_REQUEST_INSTRUMENTS
    }


def tablature_line(
    instrument: str, request: Mapping[str, str | None], present_kinds: frozenset[str] | set[str]
) -> str | None:
    """Return the line an instrument actually fingers for a request.

    Bass tablature asked for on the bass-stem line fingers the full mix's
    lowest line when the score has no bass-stem notes but has that line (a
    recording drafted without stems), unless guitar already fingers it.
    """
    source = request.get(instrument)
    if (
        instrument == "bass"
        and source == "bass"
        and "bass" not in present_kinds
        and "mix_bass" in present_kinds
        and "mix_bass" not in (request.get(name) for name in TAB_REQUEST_INSTRUMENTS)
    ):
        return "mix_bass"
    return source


def stored_tablature_request(record: Mapping[str, Any] | None) -> dict[str, str | None] | None:
    """Return the musician's saved choice, or ``None`` when the default applies."""
    if not isinstance(record, Mapping):
        return None
    raw = record.get("score_tablature_request")
    if not isinstance(raw, str) or len(raw) > 256:
        return None
    try:
        request = validate_tablature_request(json.loads(raw))
    except (ValueError, TypeError):
        return None
    return None if request == DEFAULT_TABLATURE_REQUEST else request


def effective_tablature_request(
    record: Mapping[str, Any] | None,
) -> tuple[dict[str, str | None], str]:
    """Return ``(request, origin)`` where origin is ``default`` or ``musician``."""
    stored = stored_tablature_request(record)
    if stored is None:
        return dict(DEFAULT_TABLATURE_REQUEST), "default"
    return stored, "musician"


# A musician's choice of time signature, written instead of the detected one.
METER_REQUESTS = ("2/4", "3/4", "4/4", "5/4", "7/4", "5/8", "6/8", "7/8", "12/8")
#: Bars of so many eighths, which are no dotted beats.
ODD_EIGHTHS_REQUESTS = {"5/8": 5, "7/8": 7}
COMPOUND_METER_REQUESTS = ("6/8", "12/8")
# A musician's tempo, in beats per minute as they count them.
MIN_TEMPO_REQUEST, MAX_TEMPO_REQUEST = 30, 300


def validate_tempo_request(value: Any) -> int | None:
    """``None`` for automatic detection, or a whole number of beats per minute."""
    if value is None:
        return None
    if type(value) is not int or not MIN_TEMPO_REQUEST <= value <= MAX_TEMPO_REQUEST:
        raise ValueError(f"The tempo must be a whole number from {MIN_TEMPO_REQUEST} to {MAX_TEMPO_REQUEST}.")
    return value


def stored_tempo_request(record: Mapping[str, Any] | None) -> int | None:
    """The record's saved tempo choice; anything unreadable is automatic."""
    if not isinstance(record, Mapping):
        return None
    try:
        return validate_tempo_request(record.get("score_tempo_request"))
    except ValueError:
        return None


# A bar line the musician set, as a moment in the recording.
MAX_BAR_LINE_SECONDS = 24 * 3600.0


def validate_bar_line_request(value: Any) -> float | None:
    """``None`` for automatic detection, or the time in seconds of one bar line."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0.0 <= value <= MAX_BAR_LINE_SECONDS:
        raise ValueError("The bar line must be a moment in the recording.")
    return round(float(value), 3)


def stored_bar_line_request(record: Mapping[str, Any] | None) -> float | None:
    """The record's saved bar line; anything unreadable is automatic."""
    if not isinstance(record, Mapping):
        return None
    try:
        return validate_bar_line_request(record.get("score_bar_line_request"))
    except ValueError:
        return None


MAX_SHORT_BARS = 64
MAX_PARTS = 16


def validate_short_bars_request(value: Any) -> dict[str, Any] | None:
    """The bars the musician found shorter, or ``None``: ``{"bars": [...], "barLine": ...}``.

    Every bar is ``{"seconds", "beats"}``: the moment it starts and how many
    quarter notes it has, with a half where it is counted in eighths. ``barLine`` is a moment where a bar starts for
    certain, on the side of the last marked bar that the musician called
    right; ``None`` leaves that to the bar lines the musician set, or to the
    first marked bar. An empty list says that every bar is whole; without a
    request, shorter bars are looked for. ``inParts`` is there, and true, where the bars were marked in a song whose
    parts have different time signatures: those are still looked for, and each mark counts for its own part. ``parts`` are those that the musician set, each with the moment it starts and the beats
    of its bars; none are looked for then.
    """
    if value is None:
        return None
    if not isinstance(value, Mapping) or set(value) - {"inParts", "parts"} != {"bars", "barLine"} or value.get("inParts", True) is not True:
        raise ValueError("Shorter bars need a list and a bar line.")
    listed = value["bars"]
    if not isinstance(listed, Sequence) or isinstance(listed, (str, bytes)) or len(listed) > MAX_SHORT_BARS:
        raise ValueError(f"A song can have at most {MAX_SHORT_BARS} shorter bars.")
    bars: dict[float, float] = {}
    for item in listed:
        if not isinstance(item, Mapping) or set(item) != {"seconds", "beats"}:
            raise ValueError("A shorter bar needs a moment and a number of beats.")
        seconds, beats = validate_bar_line_request(item["seconds"]), item["beats"]
        if seconds is None or not is_bar_length(beats) or beats > 11 or seconds in bars:
            raise ValueError("A shorter bar needs a moment of its own and a number of beats.")
        bars[seconds] = beats
    return {
        "bars": [{"seconds": seconds, "beats": bars[seconds]} for seconds in sorted(bars)],
        "barLine": validate_bar_line_request(value["barLine"]),
        **({"inParts": True} if "inParts" in value else {}),
        **({"parts": _set_parts(value)} if "parts" in value else {}),
    }


def _set_parts(value: Mapping[str, Any]) -> list[dict[str, Any]]:
    parts = value["parts"]
    if "inParts" not in value or not isinstance(parts, Sequence) or isinstance(parts, (str, bytes)) or not 2 <= len(parts) <= MAX_PARTS:
        raise ValueError(f"A song can have 2 to {MAX_PARTS} parts.")
    found: list[dict[str, Any]] = []
    for item in parts:
        if not isinstance(item, Mapping) or set(item) != {"seconds", "beats"}:
            raise ValueError("A part needs a moment and a number of beats.")
        seconds, beats = validate_bar_line_request(item["seconds"]), item["beats"]
        if seconds is None or not is_bar_length(beats) or beats > 7 or found and (seconds <= found[-1]["seconds"] or beats == found[-1]["beats"]):
            raise ValueError("Each part starts after the one before it and has bars of another length.")
        found.append({"seconds": seconds, "beats": beats})
    return found


def encode_short_bars_request(value: Any) -> str | None:
    """The request as saved with the recording."""
    request = validate_short_bars_request(value)
    return None if request is None else json.dumps(request, sort_keys=True, separators=(",", ":"))


def stored_short_bars_request(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The record's saved shorter bars; anything unreadable is none."""
    saved = record.get("score_short_bars_request") if isinstance(record, Mapping) else None
    if not isinstance(saved, str):
        return None
    try:
        return validate_short_bars_request(json.loads(saved))
    except ValueError:
        return None


MIN_TAPPED_BEATS = 8
MAX_TAPPED_BEATS = 6000
SHORTEST_TAPPED_BEAT = 0.2
LONGEST_TAPPED_BEAT = 3.0


def validate_tapped_beats_request(value: Any) -> list[float] | None:
    """``None`` for a tracked beat, or the moments the musician tapped, the first of them on beat 1 of a bar."""
    if value is None:
        return None
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or not MIN_TAPPED_BEATS <= len(value) <= MAX_TAPPED_BEATS:
        raise ValueError(f"Tap at least {MIN_TAPPED_BEATS} beats, and at most {MAX_TAPPED_BEATS}.")
    taps = [validate_bar_line_request(item) for item in value]
    if any(tap is None for tap in taps) or any(b <= a for a, b in zip(taps, taps[1:])):
        raise ValueError("Tapped beats must be moments in the recording, one after the other.")
    usual = statistics.median(b - a for a, b in zip(taps, taps[1:]))
    if not SHORTEST_TAPPED_BEAT <= usual <= LONGEST_TAPPED_BEAT:
        raise ValueError("Tap one beat at a time, from 20 to 300 beats per minute.")
    return taps


def encode_tapped_beats_request(value: Any) -> str | None:
    """The taps as saved with the recording."""
    taps = validate_tapped_beats_request(value)
    return None if taps is None else json.dumps(taps, separators=(",", ":"))


def stored_tapped_beats_request(record: Mapping[str, Any] | None) -> list[float] | None:
    """The record's saved taps; anything unreadable is none."""
    saved = record.get("score_tapped_beats_request") if isinstance(record, Mapping) else None
    if not isinstance(saved, str):
        return None
    try:
        return validate_tapped_beats_request(json.loads(saved))
    except ValueError:
        return None


def tapped_beats_identity(taps: Sequence[float]) -> dict[str, Any]:
    """How a score names the taps it was written with."""
    encoded = json.dumps(list(taps), separators=(",", ":")).encode()
    return {"beats": len(taps), "digest": hashlib.sha256(encoded).hexdigest()[:16]}


def validate_meter_request(value: Any) -> str | None:
    """``None`` for automatic detection, or one of :data:`METER_REQUESTS`."""
    if value is None or value == "auto":
        return None
    if value not in METER_REQUESTS:
        raise ValueError("The time signature must be automatic, 2/4, 3/4, 4/4, 5/4, 7/4, 6/8 or 12/8.")
    return value


def stored_meter_request(record: Mapping[str, Any] | None) -> str | None:
    """The record's saved time signature choice; anything unreadable is automatic."""
    if not isinstance(record, Mapping):
        return None
    try:
        return validate_meter_request(record.get("score_meter_request"))
    except ValueError:
        return None


def encode_tablature_request(request: Mapping[str, Any]) -> str | None:
    """Return the database value for a request; the default is stored as NULL."""
    normalized = validate_tablature_request(request)
    if normalized == DEFAULT_TABLATURE_REQUEST:
        return None
    return json.dumps(normalized, sort_keys=True, separators=(",", ":"))


def _text(record: Mapping[str, Any], key: str) -> str | None:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        return None
    return value


def _count(record: Mapping[str, Any], key: str) -> int | None:
    value = record.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def score_source_identity(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Return the evidence identity a score would use, or ``None`` if unready.

    Analysis and raw transcription are required. Interpretation and harmony
    are included only when their stage is completed with a canonical pointer;
    otherwise they are recorded as ``None`` (an explicitly omitted layer).
    A musician's non-default tablature choice is a score input, so it is
    recorded under ``tablature``; the default adds no key, which keeps
    fingerprints of earlier scores unchanged.
    """
    if not isinstance(record, Mapping):
        return None
    if (
        record.get("preparation_status") != "completed"
        or record.get("analysis_status") != "completed"
        or record.get("analysis_json_file_name") != ANALYSIS_FILE_NAME
        or record.get("transcription_status") != "completed"
        or record.get("transcription_artifact_file_name")
        != RAW_TRANSCRIPTION_FILE_NAME
    ):
        return None
    analysis_version = _text(record, "analysis_version")
    analyzed_at = _text(record, "analyzed_at")
    transcription_version = _text(record, "transcription_version")
    transcribed_at = _text(record, "transcribed_at")
    counts = {
        "pitchedEventCount": _count(record, "pitched_event_count"),
        "percussionEventCount": _count(record, "percussion_event_count"),
        "alignedEventCount": _count(record, "aligned_event_count"),
    }
    if (
        analysis_version is None
        or analyzed_at is None
        or transcription_version is None
        or transcribed_at is None
        or any(value is None for value in counts.values())
    ):
        return None

    interpretation = None
    if (
        record.get("interpretation_status") == "completed"
        and record.get("interpretation_artifact_file_name")
        == INTERPRETATION_FILE_NAME
        and _text(record, "interpretation_version") is not None
        and _text(record, "interpreted_at") is not None
    ):
        interpretation = {
            "fileName": INTERPRETATION_FILE_NAME,
            "version": record["interpretation_version"],
            "createdAt": record["interpreted_at"],
        }

    harmony = None
    harmony_file = record.get("harmony_artifact_file_name")
    if (
        record.get("harmony_status") == "completed"
        and isinstance(harmony_file, str)
        and _HARMONY_FILE_RE.fullmatch(harmony_file) is not None
        and _text(record, "harmony_version") is not None
        and _text(record, "harmonized_at") is not None
    ):
        harmony = {
            "fileName": harmony_file,
            "version": record["harmony_version"],
            "createdAt": record["harmonized_at"],
        }

    identity: dict[str, Any] = {
        "identityVersion": SCORE_SOURCE_IDENTITY_VERSION,
        "analysis": {
            "fileName": ANALYSIS_FILE_NAME,
            "version": analysis_version,
            "createdAt": analyzed_at,
        },
        "transcription": {
            "fileName": RAW_TRANSCRIPTION_FILE_NAME,
            "version": transcription_version,
            "createdAt": transcribed_at,
            **counts,
        },
        "interpretation": interpretation,
        "harmony": harmony,
    }
    tablature = stored_tablature_request(record)
    if tablature is not None:
        identity["tablature"] = tablature
    meter = stored_meter_request(record)
    if meter is not None:
        identity["meter"] = meter
    tempo = stored_tempo_request(record)
    if tempo is not None:
        identity["tempo"] = tempo
    bar_line = stored_bar_line_request(record)
    if bar_line is not None:
        identity["barLine"] = bar_line
    shorter = stored_short_bars_request(record)
    if shorter is not None:
        identity["shortBars"] = shorter
    taps = stored_tapped_beats_request(record)
    if taps is not None:
        identity["tappedBeats"] = tapped_beats_identity(taps)
    return identity


def score_source_fingerprint(identity: Mapping[str, Any]) -> str:
    """Return a stable SHA-256 hex digest of one source identity mapping."""
    encoded = json.dumps(
        identity,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def current_score_fingerprint(record: Mapping[str, Any] | None) -> str | None:
    """Return the fingerprint of the record's current evidence, if ready."""
    identity = score_source_identity(record)
    return None if identity is None else score_source_fingerprint(identity)


def is_score_fingerprint(value: object) -> bool:
    return isinstance(value, str) and _FINGERPRINT_RE.fullmatch(value) is not None


__all__ = [
    "DEFAULT_TABLATURE_REQUEST",
    "SCORE_SOURCE_IDENTITY_VERSION",
    "TAB_REQUEST_INSTRUMENTS",
    "TAB_SOURCE_KINDS",
    "COMPOUND_METER_REQUESTS",
    "MAX_TEMPO_REQUEST",
    "METER_REQUESTS",
    "ODD_EIGHTHS_REQUESTS",
    "MIN_TEMPO_REQUEST",
    "effective_tablature_request",
    "encode_tablature_request",
    "stored_bar_line_request",
    "stored_short_bars_request",
    "stored_tapped_beats_request",
    "tapped_beats_identity",
    "validate_tapped_beats_request",
    "encode_tapped_beats_request",
    "stored_meter_request",
    "stored_tablature_request",
    "stored_tempo_request",
    "tablature_line",
    "validate_bar_line_request",
    "validate_short_bars_request",
    "encode_short_bars_request",
    "MAX_SHORT_BARS",
    "validate_meter_request",
    "validate_tempo_request",
    "request_tab_instruments",
    "validate_tablature_request",
    "current_score_fingerprint",
    "is_score_fingerprint",
    "score_source_fingerprint",
    "score_source_identity",
]
