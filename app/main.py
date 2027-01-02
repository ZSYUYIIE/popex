from __future__ import annotations

import hashlib
import json
import logging
import math
import mimetypes
import re
import sqlite3
import threading
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, get_args
from urllib.parse import quote, urlparse
from uuid import uuid4

from fastapi import (
    BackgroundTasks,
    Body,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StrictBool, StrictInt, StrictStr
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.compiled_cache import claim as claim_compiled_cache
from app.config import data_dir_from_env

claim_compiled_cache(data_dir_from_env())  # before anything below loads librosa

from app import db
from app.analysis import (
    ANALYSIS_JSON_RELATIVE_PATH,
    SILENT_AUDIO,
    AudioAnalysisError,
    AudioAnalysisResult,
    analysis_json_path,
    analyze_audio,
    load_analysis,
)
from app.backup import backup_parts, backup_size
from app.beat_grid import BEAT_GRID_VERSION
from app.config import SUPPORTED_MEDIA_EXTENSIONS, Settings, separation_setup_command
from app.media import (
    MediaProcessingError,
    MediaResult,
    cleanup_job_dir,
    dependency_report,
    earlier_copy,
    friendly_error,
    generated_source_name,
    process_upload,
    process_url,
    secure_job_dir,
)
from app.one_server import only_server
from app.separation import StemSeparationResult, separate_stems
from app.separation_artifacts import (
    StemArtifactError,
    StemKindNotFoundError,
    StemManifestUnavailableError,
    load_stem_details,
    resolve_stem_artifact,
)
from app.audio_chords import AUDIO_CHORDS_VERSION, AudioChordsError, load_audio_chords_artifact
from app.draft_chain import DraftStep, DraftTracker, OneByOne, StepResult
from app.separation_capability import STATE_DOWNLOAD_REQUIRED
from app.separation_service import (
    SeparationJobNotFound,
    SeparationService,
    SeparationStartConflict,
)
from app.interpretation_artifacts import (
    InterpretationArtifactError,
    InterpretationArtifactUnavailableError,
    interpretation_json_path,
    load_interpretation_details,
)
from app.interpretation_pipeline import (
    INTERPRETATION_PIPELINE_VERSION,
    InterpretationPipelineError,
    InterpretationPipelineResult,
    interpret_transcription_job,
)
from app.harmony_artifacts import (
    harmony_raw_evidence,
    harmony_raw_evidence_matches,
    HARMONY_ARTIFACT_RELATIVE_PATH,
    HarmonyArtifactError,
    HarmonyArtifactUnavailableError,
    harmony_artifact_path,
    harmony_artifact_scope,
    harmony_attempt_artifact_file_name,
    load_harmony_artifact,
    reconcile_harmony_attempt_artifacts,
    remove_harmony_artifact,
)
from app.harmony_pipeline import (
    HARMONY_PIPELINE_VERSION,
    HarmonyPipelineError,
    HarmonyPipelineResult,
    infer_harmony_job,
)
from app.recording_tuning import pace, recording_tuning
from app.same_music import MOST_OFFERED, bars_with_the_same_chords, repeats
from app.same_video import earlier_link
from app.score_artifacts import (
    validate_score_artifact,
    ScoreArtifactError,
    is_score_artifact_file_name,
    load_score_artifact,
    remove_unowned_score_artifacts,
    score_attempt_artifact_file_name,
)
from app.score_construction import (
    ScoreConstructionError,
    plain_part_name,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from app.score_name import content_disposition, file_name, score_by, score_title
from app.disk_room import draft_mb, shortage
from app.doubtful_chords import doubtful_chords
from app.note_model import DOUBT_WARNING, NoteModelError, mix_as_heard
from app.score_pipeline import (
    PRE_DOUBT_PIPELINE_VERSIONS,
    SCORE_PIPELINE_VERSION,
    ScorePipelineError,
    ScorePipelineResult,
    better_tuning,
    construct_score,
    part_for_instrument,
    score_export_document,
    score_outdated_reason,
    score_beat_tempo,
    score_time_signature,
)
from app.written_for import INSTRUMENTS, WRITABLE_PARTS, WrittenForError
from app.short_bars import SHORT_BAR_KEY, bar_lengths, bar_times, measure_beats, shared_length, signature_of
from app.song_sections import public_sections, score_section_form
from app.instrument_ranges import instrument_range_checks, range_check_warnings
from app.chord_shapes import capo_shapes, has_shape_chords
from app.network_address import address_for_others, in_a_container
from app.own_pages import OwnPagesOnly
from app.recording_removal import DiskFullError, RemovalError, finish_removals, remove_recording
from app.review_notes import of_every_draft, to_act_on
from app.song_names import namesakes, song_key, suggest_filing
from app.spelling import spell_document
from app.tonal_context import plain_key_name, score_key_text
from app.library import (
    VERSION_KINDS,
    LibraryError,
    clean_arrangement_name,
    clean_credits,
    clean_recording_name,
    clean_title,
    clean_version,
    compare_bars_of_versions,
    compare_versions,
    is_library_id,
    most_alike,
    version_summary,
)
from app.score_corrections import (
    MAX_OPERATIONS,
    MOST_TOGETHER,
    CorrectionError,
    active_operations,
    anchor_operations,
    apply_corrections,
    chord_text,
    copied_chords,
    correction_step,
    empty_log,
    is_anchored,
    new_operation,
    open_lines,
    new_step,
    steps,
    takes_triplets,
    validate_log,
    with_room,
)
from app.score_sources import (
    MAX_TAPPED_BEATS,
    MAX_TEMPO_REQUEST,
    METER_REQUESTS,
    MIN_TAPPED_BEATS,
    MIN_TEMPO_REQUEST,
    TAB_SOURCE_KINDS,
    current_score_fingerprint,
    effective_tablature_request,
    encode_tablature_request,
    request_tab_instruments,
    stored_meter_request,
    encode_short_bars_request,
    encode_tapped_beats_request,
    stored_bar_line_request,
    stored_short_bars_request,
    stored_tapped_beats_request,
    stored_tempo_request,
    validate_meter_request,
    validate_bar_line_request,
    validate_tempo_request,
)
from app.tablature import CAPO_INSTRUMENTS, MAX_CAPO, TAB_INSTRUMENT_ORDER, TAB_INSTRUMENTS, TAB_TUNINGS
from app.score_audio import (
    HEAR as SCORE_HEAR,
    SOUNDS as SCORE_SOUNDS,
    STEM_KINDS,
    ScoreAudioError,
    one_part,
    recording_without,
    score_audio_file,
    stem_of_part,
)
from app.tune_example import TUNE_LINE, TuneExampleError, moves_to_the_tune
from app.version_bars import Heard, heard
from app.score_api import (
    PARTS_WARNING,
    ScorePreviewError,
    ScorePreviewUnavailableError,
    build_score_preview,
    chord_grid_is_current,
    render_score_download,
)
from app.transcription_draft import INTERPRETATION_DRAFT_RELATIVE_PATH
from app.transcription_artifacts import (
    TranscriptionArtifactError,
    TranscriptionArtifactUnavailableError,
    load_transcription_details,
    transcription_json_path,
)
from app.transcription_events import (
    RAW_TRANSCRIPTION_RELATIVE_PATH,
    RawTranscriptionError,
    load_raw_transcription,
)
from app.transcription_pipeline import (
    TRANSCRIPTION_VERSION,
    TranscriptionPipelineError,
    TranscriptionPipelineResult,
    transcribe_job,
)


UrlProcessor = Callable[
    [str, str, Settings, Callable[[str, str, float], None], Callable[[float], None]],
    MediaResult,
]
UploadProcessor = Callable[
    [str, str, str, Settings, Callable[[str, str, float], None], Callable[[float], None]],
    MediaResult,
]
AnalysisProcessor = Callable[
    [str, Settings, Callable[[str, str, float], None]],
    AudioAnalysisResult,
]
SeparationProcessor = Callable[..., StemSeparationResult]
TranscriptionProcessor = Callable[
    [str, Settings, Callable[[str, str, float], None]],
    TranscriptionPipelineResult,
]
InterpretationProcessor = Callable[
    [str, Settings, Callable[[str, str, float], None]],
    InterpretationPipelineResult,
]
HarmonyProcessor = Callable[..., HarmonyPipelineResult]
ScoreProcessor = Callable[..., ScorePipelineResult]

BASE_DIR = Path(__file__).resolve().parent
ALLOWED_MIME_PREFIXES = ("audio/", "video/")
ALLOWED_GENERIC_MIME_TYPES = {
    "",
    "application/octet-stream",
    "application/x-m4a",
    "application/ogg",
}
ANALYSIS_STAGES = {
    "analyzing_audio",
    "detecting_beats",
    "estimating_key",
    "saving_analysis",
}
PREPARATION_PROGRESS_LIMIT = 64.0
ANALYSIS_FAILURE_PROGRESS = 95.0
_HARMONY_ARTIFACT_FILE_RE = re.compile(
    r"harmony/harmonic-context(?:\.[a-f0-9]{32})?\.json"
)
_INTERNAL_SEPARATION_FIELDS = frozenset(
    {
        "separation_status",
        "separation_stage",
        "separation_progress",
        "separation_message",
        "separation_version",
        "separation_model",
        "stem_manifest_file_name",
        "separated_at",
        "separation_error",
    }
)
_INTERNAL_TRANSCRIPTION_FIELDS = frozenset(
    {
        "transcription_status",
        "transcription_stage",
        "transcription_progress",
        "transcription_message",
        "transcription_version",
        "transcription_artifact_file_name",
        "transcribed_at",
        "pitched_event_count",
        "percussion_event_count",
        "aligned_event_count",
        "transcription_error",
    }
)

_INTERNAL_INTERPRETATION_FIELDS = frozenset(
    {
        "interpretation_status",
        "interpretation_stage",
        "interpretation_progress",
        "interpretation_message",
        "interpretation_version",
        "interpretation_artifact_file_name",
        "interpreted_at",
        "interpretation_part_count",
        "interpretation_phrase_count",
        "interpretation_pitched_item_count",
        "interpretation_percussion_item_count",
        "interpretation_warning_count",
        "interpretation_error",
    }
)


_INTERNAL_HARMONY_FIELDS = frozenset(
    {
        "harmony_status",
        "harmony_stage",
        "harmony_progress",
        "harmony_message",
        "harmony_attempt_id",
        "harmony_attempt_version",
        "harmony_version",
        "harmony_artifact_file_name",
        "harmonized_at",
        "harmony_source_transcription_version",
        "harmony_source_transcription_artifact_file_name",
        "harmony_source_transcribed_at",
        "harmony_event_count",
        "harmony_segment_count",
        "harmony_resolved_segment_count",
        "harmony_unresolved_segment_count",
        "harmony_unresolved_event_count",
        "harmony_warning_count",
        "harmony_used_interpretation_context",
        "harmony_error",
    }
)

def _is_drafted(recording: Mapping[str, Any]) -> bool:
    return recording["score_status"] == "completed" and is_score_artifact_file_name(recording["score_artifact_file_name"])


_VERSION_FIELDS = frozenset({"arrangement_id", "version_label", "version_kind"})

_INTERNAL_SCORE_FIELDS = frozenset(
    {
        "score_status",
        "score_stage",
        "score_progress",
        "score_message",
        "score_attempt_id",
        "score_attempt_fingerprint",
        "score_version",
        "score_artifact_file_name",
        "scored_at",
        "score_source_fingerprint",
        "score_measure_count",
        "score_note_count",
        "score_chord_symbol_count",
        "score_warning_count",
        "score_error",
        "score_key_name",
        "score_section_form",
        "score_tablature_request",
        "score_meter_request",
        "score_tempo_request",
        "score_bar_line_request",
        "score_short_bars_request",
        "score_tapped_beats_request",
        "score_time_signature",
        "score_tempo_bpm",
    }
)
_SCORE_DOWNLOADS = {
    "midi": ("mid", "audio/midi"),
    "musicxml": ("musicxml", "application/vnd.recordare.musicxml+xml"),
    "json": ("json", "application/json"),
}


class JobCreate(BaseModel):
    url: HttpUrl
    again: StrictBool = False


def _fingerprinted_page(name: str, assets: tuple[str, ...]) -> str:
    """A page whose scripts and styles carry a content hash, so an upgraded app never runs a stale one."""
    html = (BASE_DIR / "templates" / name).read_text(encoding="utf-8")
    for asset in assets:
        digest = hashlib.sha256((BASE_DIR / "static" / asset).read_bytes()).hexdigest()[:12]
        html = html.replace(f'/static/{asset}"', f'/static/{asset}?v={digest}"')
    return html


def _fingerprinted_index_html() -> str:
    html = (BASE_DIR / "templates" / "index.html").read_text(encoding="utf-8")
    for asset in ("theme.js", "styles.css", "app.js"):
        digest = hashlib.sha256((BASE_DIR / "static" / asset).read_bytes()).hexdigest()[:12]
        html = html.replace(f"/static/{asset}\"", f"/static/{asset}?v={digest}\"")
    return html


class DraftStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowModelDownload: StrictBool = False


class SeparationStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowModelDownload: StrictBool = False


class CorrectionAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expectedRevision: StrictInt
    operation: dict[str, Any]


class CorrectionAgainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expectedRevision: StrictInt
    measureIndex: StrictInt = Field(ge=0, le=100_000)
    bars: list[StrictInt] = Field(min_length=1, max_length=MOST_OFFERED)


class CorrectionTogetherRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expectedRevision: StrictInt
    operations: list[dict[str, Any]] = Field(min_length=1, max_length=MOST_TOGETHER)


class CorrectionTuneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expectedRevision: StrictInt
    noteIds: list[StrictStr] = Field(min_length=1, max_length=MOST_TOGETHER)


class CorrectionRevisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expectedRevision: StrictInt


class CompositionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    credits: str | None = None
    arrangementName: str | None = None


class CompositionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    credits: str | None = None


class RecordingNameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str


class ArrangementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str


class JobVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arrangementId: str | None
    label: str | None = None
    kind: str | None = None


class LibraryFileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    credits: str | None = None
    kind: str | None = None
    label: str | None = None
    songId: str | None = None
    newSong: bool = False


class MeterChoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meter: str


class TempoChoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tempo: int | None


class TappedBeatsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    beats: list[float] | None = Field(max_length=MAX_TAPPED_BEATS)


class BarLineChoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    moveBeats: int | None


class ShortBarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    measureIndex: int
    beats: int | float
    # Which bars around it are right in the score on screen.
    right: Literal["before", "after"]


class PartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    # The bar of the score on screen from which the song has this time signature, up to its next change.
    measureIndex: int
    meter: Literal["2/4", "3/4", "4/4", "5/4", "6/4", "7/4", "5/8", "7/8"]


class TablatureChoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bass: str | None
    guitar: str | None
    tunings: dict[str, str] | None = None
    capo: dict[str, int] | None = None


#: So many drafts, the newest, are kept in mind to tell whether a new recording is another version of one of them.
_MOST_HEARD = 500
_TAB_SOURCE_LABELS = {
    "bass": "Bass line (stem, or the lowest line of the mix)",
    "vocals": "Vocal stem",
    "other": "Accompaniment stem",
    "full_mix": "Full-mix melody",
    "mix_melody": "Melody of the full mix",
    "mix_bass": "Full-mix lowest line",
    "mix_chords": "Rest of the full mix",
}


def _meter_choice(job_id: str, record: Mapping[str, Any]) -> dict[str, Any]:
    """The recording's time signature choice: ``auto`` or one the musician set."""
    request = stored_meter_request(record)
    return {
        "meter": request or "auto",
        "options": ["auto", *METER_REQUESTS],
        "settingsUrl": f"/api/jobs/{job_id}/score/meter",
    }


def _tempo_choice(job_id: str, record: Mapping[str, Any]) -> dict[str, Any]:
    """The tempo the musician set, in beats per minute as they count them, or ``None``."""
    return {
        "tempo": stored_tempo_request(record),
        "tappedBeats": len(stored_tapped_beats_request(record) or ()),
        "minimumTappedBeats": MIN_TAPPED_BEATS,
        "tappedBeatsUrl": f"/api/jobs/{job_id}/score/tapped-beats",
        "minimum": MIN_TEMPO_REQUEST,
        "maximum": MAX_TEMPO_REQUEST,
        "settingsUrl": f"/api/jobs/{job_id}/score/tempo",
    }


def _bar_line_choice(job_id: str, record: Mapping[str, Any]) -> dict[str, Any]:
    """Whether the musician set the bar lines, and by how many beats they can be moved.

    The beats of 6/8 and 12/8 are three eighths long (``eighthsPerBeat``), and those of 5/8 and 7/8 are eighths.
    """
    beats, _, unit = str(record.get("score_time_signature") or "").partition("/")
    dotted = unit == "8" and beats in ("6", "12")
    eighths = unit == "8" and beats in ("5", "7")
    count = int(beats) // 3 if dotted else int(beats) if (unit == "4" or eighths) and beats.isdigit() else 0
    return {
        "set": stored_bar_line_request(record) is not None,
        "moves": list(range(1, min(count, 12))) if record.get("score_status") == "completed" else [],
        "eighthsPerBeat": 3 if dotted else 1 if eighths else 2,
        "settingsUrl": f"/api/jobs/{job_id}/score/bar-lines",
    }


def _moved_bar_line(document: Mapping[str, Any], beats: int) -> float:
    """The moment ``beats`` beats after a bar line in the middle of the saved score."""
    measures = [measure for measure in document["measures"] if measure["startSeconds"] >= 0]
    # Counted from a bar with all its beats when there is one.
    measures = [measure for measure in measures if SHORT_BAR_KEY not in measure] or measures
    measure = measures[len(measures) // 2]
    length = measure["endSeconds"] - measure["startSeconds"]
    if document["timing"].get("compound"):
        beats *= 1.5  # they are dotted quarters
    elif (score_time_signature(document) or "").endswith("/8"):
        beats /= 2  # they are eighths
    return measure["startSeconds"] + length * beats / measure_beats(measure, document["timing"]["beatsPerMeasure"])


def _short_bar_choice(job_id: str, record: Mapping[str, Any]) -> dict[str, Any]:
    """The bars the musician found shorter, and how many beats such a bar may have.

    Bars of 6/8 and 12/8 have no choices: their beats are not the quarter
    notes the bars are built from. Among those of 5/8 and 7/8 (``usualBeats``) a bar may be longer as well.
    """
    saved = stored_short_bars_request(record)
    moved = _bar_line_choice(job_id, record)
    usual = (moved["moves"][-1] + 1) / 2 if moved["moves"] and moved["eighthsPerBeat"] == 1 else None
    if usual is not None:
        lengths = [beats for beats in bar_lengths(math.ceil(usual) + 1) if beats != usual]
    else:
        lengths = bar_lengths(moved["moves"][-1] + 1) if moved["moves"] and moved["eighthsPerBeat"] == 2 else []
    return {
        # Without the musician's own list, the score's bars show which ones were found.
        "set": saved is not None,
        "bars": saved["bars"] if saved is not None else [],
        "beats": lengths,
        **({} if usual is None else {"usualBeats": usual}),
        "settingsUrl": f"/api/jobs/{job_id}/score/short-bars",
    }


def _current_short_bars(record: Mapping[str, Any], document: Mapping[str, Any]) -> dict[str, Any]:
    """The musician's shorter bars, or the ones found in the score on screen."""
    saved = stored_short_bars_request(record)
    if saved is not None:
        return saved
    if any(text.startswith(PARTS_WARNING) for text in document["warnings"]):
        return {"bars": [], "barLine": None, "inParts": True}
    usual = shared_length(document["measures"], document["timing"]["beatsPerMeasure"])
    found = [
        {"seconds": round(measure["startSeconds"], 3), "beats": measure[SHORT_BAR_KEY]}
        for measure in document["measures"] if measure.get(SHORT_BAR_KEY, usual) != usual
    ]
    return {"bars": found, "barLine": None}


def _with_short_bar(
    saved: Mapping[str, Any], document: Mapping[str, Any], index: int, beats: float, right: str
) -> dict[str, Any]:
    """The saved shorter bars with one more, at bar ``index`` of the score on screen.

    When the bars before it are right, it starts where that bar starts now.
    When the bars after it are right, it ends where that bar ends now. Bars
    are counted from there. A bar marked at the same place is replaced.
    """
    measures, meter = document["measures"], document["timing"]["beatsPerMeasure"]
    measure = measures[index]
    beat = (measure["endSeconds"] - measure["startSeconds"]) / measure_beats(measure, meter)
    start = measure["startSeconds"] if right == "before" else measure["endSeconds"] - beats * beat
    kept = [dict(item) for item in saved["bars"] if abs(item["seconds"] - start) >= meter * beat / 2]
    start = round(max(0.0, start), 3)
    return {**saved, "bars": [*kept, {"seconds": start, "beats": beats}], "barLine": start}


#: A part of a song in another time signature has at least this many bars; what is shorter is a shorter bar or two.
_FEWEST_BARS_IN_PART = 4


def _part_choice(job_id: str, record: Mapping[str, Any]) -> dict[str, Any]:
    """The time signatures the musician set for parts of the song, and those a part can have."""
    saved = stored_short_bars_request(record) or {}
    offered = _bar_line_choice(job_id, record)
    return {
        "parts": [{"seconds": part["seconds"], "meter": "{}/{}".format(*signature_of(part["beats"]))} for part in saved.get("parts", ())],
        # Bars of 6/8 and 12/8 are not counted in quarters.
        "meters": list(get_args(PartRequest.model_fields["meter"].annotation)) if offered["moves"] and offered["eighthsPerBeat"] != 3 else [],
        "settingsUrl": f"/api/jobs/{job_id}/score/parts",
    }


def _with_part(saved: Mapping[str, Any], document: Mapping[str, Any], index: int, beats: float) -> dict[str, Any] | None:
    """The saved bars with another time signature from bar ``index`` of the score on screen, up to the next change.

    ``None`` where those bars have it already. The parts before and after it, set or found, stay.
    """
    measures, meter = document["measures"], document["timing"]["beatsPerMeasure"]
    moment = lambda at: round(max(0.0, measures[at]["startSeconds"]), 3)  # noqa: E731
    parts = [dict(part) for part in saved.get("parts", ())]
    if not parts:
        place = 0
        for length, same in groupby(measure_beats(measure, meter) for measure in measures):
            bars = len(list(same))
            if bars >= _FEWEST_BARS_IN_PART and not (parts and parts[-1]["beats"] == length):
                parts.append({"seconds": moment(place if parts else 0), "beats": length})
            place += bars
        parts = parts or [{"seconds": moment(0), "beats": meter}]
    start = moment(index)
    beat = (measures[index]["endSeconds"] - measures[index]["startSeconds"]) / measure_beats(measures[index], meter)
    ahead = [part for part in parts if part["seconds"] < start - beat / 2]
    after = [part for part in parts if part["seconds"] > start + beat / 2]
    if index == 0:
        ahead, start = [], parts[0]["seconds"]
        after = parts[1:]
    merged: list[dict[str, Any]] = []
    for part in [*ahead, {"seconds": start, "beats": beats}, *after]:
        if not merged or merged[-1]["beats"] != part["beats"]:
            merged.append(part)
    if merged == parts or len(merged) < 2:
        return None
    end = after[0]["seconds"] if after else math.inf
    # Shorter bars among those that are counted anew are forgotten.
    bars = [bar for bar in saved["bars"] if not start - beat / 2 <= bar["seconds"] < end - beat / 2]
    return {"bars": bars, "barLine": None, "inParts": True, "parts": merged}


def _without_part(saved: Mapping[str, Any], position: int) -> dict[str, Any] | None:
    """The saved bars without one time signature, whose bars are counted like those before it."""
    parts: list[dict[str, Any]] = []
    for number, part in enumerate(saved["parts"]):
        if number != position and not (parts and parts[-1]["beats"] == part["beats"]):
            parts.append(part)
    if len(parts) >= 2:
        return {**saved, "parts": parts}
    return {"bars": saved["bars"], "barLine": None} if saved["bars"] else None


def _with_moved_parts(saved: Mapping[str, Any], document: Mapping[str, Any], beats: int) -> dict[str, Any]:
    """The saved parts and their shorter bars, all this many beats later."""
    beat = 60.0 / document["timing"]["tempoBpm"]
    if (score_time_signature(document) or "").endswith("/8"):
        beat /= 2  # they are eighths
    later = lambda items: [{**item, "seconds": round(item["seconds"] + beats * beat, 3)} for item in items]  # noqa: E731
    return {**saved, "bars": later(saved["bars"]), "parts": later(saved["parts"])}


def _tablature_choices(job_id: str, record: dict) -> dict[str, Any]:
    request, origin = effective_tablature_request(record)
    return {
        "request": request,
        "origin": origin,
        "sources": [
            {"sourceKind": kind, "label": _TAB_SOURCE_LABELS[kind]} for kind in TAB_SOURCE_KINDS
        ],
        "instruments": [
            {
                "id": instrument_id,
                "label": TAB_INSTRUMENTS[instrument_id].label,
                "tuning": (request.get("tunings") or {}).get(instrument_id, "standard"),
                "tuningName": request_tab_instruments(request)[instrument_id].tuning_name,
                "tunings": [
                    {"id": tuning_id, "name": name}
                    for tuning_id, (name, _strings) in TAB_TUNINGS[instrument_id].items()
                ],
                "capo": (request.get("capo") or {}).get(instrument_id, 0),
                "maxCapo": MAX_CAPO if instrument_id in CAPO_INSTRUMENTS else 0,
            }
            for instrument_id in TAB_INSTRUMENT_ORDER
        ],
        "settingsUrl": f"/api/jobs/{job_id}/score/tablature",
    }


def _record_saved_timing(settings: Settings) -> None:
    """Fill in the time signature, tempo and key of scores saved before they were recorded.

    Runs once per such score at startup; a score file that cannot be read is
    skipped and stays without one (it is simply never flagged as 6/8).
    """
    try:
        pending = db.scores_without_timing(settings.database_path)
    except sqlite3.Error:
        logging.warning("Saved scores without timing could not be listed.", exc_info=True)
        return
    for job_id, artifact_file_name in pending:
        try:
            document = load_score_artifact(job_id, settings, artifact_file_name=artifact_file_name)
            value = score_time_signature(document) if document is not None else None
            if value is not None:
                db.record_score_time_signature(settings.database_path, job_id, artifact_file_name, value)
            tempo = score_beat_tempo(document) if document is not None else None
            if tempo is not None:
                db.record_score_tempo(settings.database_path, job_id, artifact_file_name, tempo)
            if document is not None:
                db.record_score_key(settings.database_path, job_id, artifact_file_name, score_key_text(document))
        except Exception:  # one unreadable score must not stop the app from starting
            logging.info("The timing of a saved score could not be read.", exc_info=True)


def _anchor_saved_corrections(settings: Settings) -> None:
    """Record what older corrections point at, while their score is still the one they were made on.

    A later redraft may number notes, hits and bars differently.
    """
    try:
        pending = db.jobs_with_score_corrections(settings.database_path)
    except sqlite3.Error:
        logging.warning("Saved score corrections could not be listed.", exc_info=True)
        return
    for job_id, artifact_file_name in pending:
        try:
            log = validate_log(json.loads(db.get_score_corrections(settings.database_path, job_id) or "{}"))
            if all(is_anchored(item) for item in log["operations"] + log["redo"]):
                continue
            document = load_score_artifact(job_id, settings, artifact_file_name=artifact_file_name)
            if document is None:
                continue
            anchored = {
                **log,
                "operations": anchor_operations(document, log["operations"]),
                "redo": anchor_operations(document, log["redo"]),
            }
            if anchored != log:
                db.annotate_score_corrections(
                    settings.database_path, job_id, revision=log["revision"], payload=_encoded_log(anchored)
                )
        except Exception:  # one unreadable score must not stop the app from starting
            logging.info("The corrections of a saved score could not be anchored.", exc_info=True)


def _encoded_log(log: Mapping[str, Any]) -> str:
    return json.dumps(log, ensure_ascii=False, separators=(",", ":"))


def create_app(
    settings: Settings | None = None,
    url_processor: UrlProcessor = process_url,
    upload_processor: UploadProcessor = process_upload,
    analysis_processor: AnalysisProcessor = analyze_audio,
    separation_runtime_client: Any | None = None,
    separation_processor: SeparationProcessor = separate_stems,
    transcription_processor: TranscriptionProcessor = transcribe_job,
    interpretation_processor: InterpretationProcessor = interpret_transcription_job,
    harmony_processor: HarmonyProcessor = infer_harmony_job,
    score_processor: ScoreProcessor = construct_score,
) -> FastAPI:
    app_settings = settings or Settings.from_env()
    separation_service = SeparationService(
        app_settings,
        runtime_client=separation_runtime_client,
        processor=separation_processor,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app_settings.ensure_directories()
        with only_server(app_settings.data_dir):  # before anything in it is changed
            db.init_database(app_settings.database_path)
            db.fail_incomplete_jobs(app_settings.database_path)
            finish_removals(app_settings)
            _record_saved_timing(app_settings)
            _anchor_saved_corrections(app_settings)
            app.state.dependencies = dependency_report(app_settings)
            app.state.separation_service = separation_service
            separation_service.initialize()
            if (
                not app.state.dependencies["ffmpeg"]
                or not app.state.dependencies["ffprobe"]
            ):
                logging.warning(
                    "PopEx started without FFmpeg/ffprobe. Media jobs will fail until "
                    "the missing executable is installed."
                )
            _go_on_with_the_line()
            yield

    app = FastAPI(
        title="PopEx",
        version="0.3.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
    )
    app.state.separation_service = separation_service
    app.add_middleware(OwnPagesOnly, names=app_settings.server_names)
    app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

    draft_tracker = DraftTracker(
        on_turn=lambda job_id: db.update_job(app_settings.database_path, job_id, draft_waiting=None)
    )
    uploads = OneByOne()  # made ready one after another, beside at most one draft
    app.state.draft_tracker = draft_tracker

    def serialize_job(record: dict) -> dict:
        # A draft can end between reading the recording and asking how far its draft is. The answer would then say that the
        # draft is finished while its score is still being written, so what is known to be finished is read once more.
        progress = draft_tracker.status(record["id"]) if "id" in record else None
        if progress and progress["finishedAt"]:
            record = db.get_job(app_settings.database_path, record["id"]) or record
        return _serialize_job(record, app_settings, separation_service, progress)

    index_html = _fingerprinted_index_html()
    recording_html = index_html.replace('<body data-page="home"', '<body data-page="recording"')
    notation_html = _fingerprinted_page("score-notation.html", (
        "theme.js", "styles.css", "score-notation.css", "score-notation-audio.js", "score-notation-stand.js", "score-notation.js",
    ))
    not_found_html = _fingerprinted_page("not-found.html", ("theme.js", "styles.css", "score-notation.css"))
    page_headers = {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        ),
    }

    @app.exception_handler(StarletteHTTPException)
    async def explain_missing_page(request: Request, exc: StarletteHTTPException) -> Response:
        """A person who opens a dead address gets a page; programs and the API keep their JSON."""
        for_a_person = (
            exc.status_code == status.HTTP_404_NOT_FOUND
            and request.method == "GET"
            and not request.url.path.startswith(("/api/", "/static/"))
            and "text/html" in request.headers.get("accept", "")
        )
        if not for_a_person:
            return await http_exception_handler(request, exc)
        return Response(content=not_found_html, status_code=404, media_type="text/html; charset=utf-8", headers=page_headers)

    @app.exception_handler(RequestValidationError)
    async def explain_wrong_request(_request: Request, exc: RequestValidationError) -> Response:
        """Say which field is wrong and why, without repeating what was sent: not everything sent can be written as JSON."""
        detail = [{"type": error["type"], "loc": list(error["loc"]), "msg": error["msg"]} for error in exc.errors()]
        return Response(json.dumps({"detail": detail}), status_code=422, media_type="application/json")

    @app.get("/", include_in_schema=False)
    def index() -> Response:
        # Asset URLs carry a content hash so an upgraded app never runs a
        # stale cached script or stylesheet against a newer API.
        return Response(
            content=index_html,
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/api/health")
    def health() -> dict:
        dependencies = getattr(
            app.state,
            "dependencies",
            dependency_report(app_settings),
        )
        return {
            "status": "ok" if all(dependencies.values()) else "degraded",
            "dependencies": dependencies,
            # Optional: never part of the health status. The command is the
            # repository's own installer; no local path is exposed.
            "stemSeparation": {
                "enabled": bool(app_settings.stem_separation_enabled),
                "foundAutomatically": bool(app_settings.stem_separation_detected),
                "setupCommand": separation_setup_command(),
            },
        }

    @app.get("/api/network")
    def network(request: Request) -> dict:
        """Where other devices find PopEx: ``address`` is null while only this computer can open it."""
        server = request.scope.get("server") or (None, None)
        address = address_for_others(server[1]) if isinstance(server[1], int) else None
        return {"address": address, "container": in_a_container()}

    @app.get("/jobs/{job_id}", include_in_schema=False)
    def recording_page(job_id: str) -> Response:
        if re.fullmatch(r"[a-f0-9]{32}", job_id) is None or db.get_job(app_settings.database_path, job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return Response(content=recording_html, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})

    @app.get("/jobs/{job_id}/notation", include_in_schema=False)
    def score_notation_page(job_id: str) -> Response:
        if re.fullmatch(r"[a-f0-9]{32}", job_id) is None or db.get_job(app_settings.database_path, job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return Response(content=notation_html, media_type="text/html; charset=utf-8", headers=page_headers)

    @app.post("/api/jobs", status_code=status.HTTP_202_ACCEPTED)
    def submit_url_job(
        payload: JobCreate,
        background_tasks: BackgroundTasks,
    ) -> Any:
        """Fetch a link as a new recording. A video that is here already is refused with 409, unless ``again`` is true."""
        source_url = str(payload.url)
        _validate_source_url(source_url, app_settings.allowed_hosts)
        twin = None if payload.again else earlier_link(source_url, db.list_jobs(app_settings.database_path))
        if twin is not None:
            where = f"as “{twin['title']}”" if twin["title"] else "and is being fetched"
            return JSONResponse({"detail": f"This video is already here {where}.", "jobId": twin["id"]}, status_code=409)
        job_id = uuid4().hex
        job = db.create_job(
            app_settings.database_path,
            job_id,
            source_type="url",
            source_url=source_url,
        )
        background_tasks.add_task(
            _run_url_job,
            job_id,
            source_url,
            app_settings,
            url_processor,
            analysis_processor,
        )
        return serialize_job(job)

    @app.post("/api/uploads", status_code=status.HTTP_202_ACCEPTED)
    async def submit_upload_job(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(...),
        again: bool = Form(False),
    ) -> Any:
        """Save a file as a new recording. A file that is here already is refused with 409, unless ``again`` is true."""
        original_filename = file.filename or ""
        extension = Path(original_filename).suffix.lower()
        if extension not in SUPPORTED_MEDIA_EXTENSIONS:
            await file.close()
            raise HTTPException(
                status_code=422,
                detail=(
                    "Unsupported file extension. Supported types: "
                    + ", ".join(SUPPORTED_MEDIA_EXTENSIONS)
                ),
            )

        content_type = (file.content_type or "").lower()
        if not (
            content_type.startswith(ALLOWED_MIME_PREFIXES)
            or content_type in ALLOWED_GENERIC_MIME_TYPES
        ):
            await file.close()
            raise HTTPException(
                status_code=422,
                detail=f"Unsupported media MIME type '{content_type}'.",
            )

        full = shortage(app_settings.data_dir, (file.size or 0) / 1_000_000)
        if full:
            await file.close()
            raise HTTPException(status_code=507, detail=full)

        job_id = uuid4().hex
        job = db.create_job(
            app_settings.database_path,
            job_id,
            source_type="upload",
            original_filename=original_filename,
        )
        db.update_job(
            app_settings.database_path,
            job_id,
            status="processing",
            stage="validating",
            progress=2,
            message="Validating local upload.",
            preparation_status="processing",
        )

        try:
            job_dir = secure_job_dir(app_settings, job_id, create=True)
            safe_name = generated_source_name(extension)
            temporary_path = job_dir / f"{safe_name}.uploading"
            source_path = job_dir / safe_name
            total = 0
            with temporary_path.open("xb") as output:
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > app_settings.max_upload_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail=(
                                f"Upload exceeds the "
                                f"{settings.max_upload_mb} MB limit."
                            ),
                        )
                    output.write(chunk)
            if total == 0:
                raise HTTPException(
                    status_code=422,
                    detail="The uploaded file is empty.",
                )
            records = [] if again else db.list_jobs(app_settings.database_path)
            twin = await run_in_threadpool(earlier_copy, temporary_path, records, app_settings) if records else None
            if twin is not None:
                cleanup_job_dir(job_dir)
                db.update_job(app_settings.database_path, job_id, status="failed", preparation_status="failed")
                db.delete_job(app_settings.database_path, job_id)
                name = twin["title"] or twin["original_filename"] or "a recording"
                return JSONResponse(
                    {"detail": f"This file is already here as “{name}”.", "jobId": twin["id"]}, status_code=409
                )
            temporary_path.replace(source_path)
            db.update_job(
                app_settings.database_path,
                job_id,
                stage="queued" if uploads.at_work else "importing",
                progress=15,
                message="The file is saved and is made ready next.",
                source_file_name=safe_name,
                source_format=extension.lstrip("."),
            )
        except HTTPException as exc:
            cleanup_job_dir(app_settings.exports_dir / job_id)
            db.update_job(
                app_settings.database_path,
                job_id,
                status="failed",
                stage="failed",
                message="Upload rejected.",
                preparation_status="failed",
                error=str(exc.detail),
            )
            raise
        except OSError:
            logging.exception("Could not store upload for job %s", job_id)
            cleanup_job_dir(app_settings.exports_dir / job_id)
            db.update_job(
                app_settings.database_path,
                job_id,
                status="failed",
                stage="failed",
                message="Upload storage failed.",
                preparation_status="failed",
                error="The uploaded file could not be saved.",
            )
            raise HTTPException(
                status_code=500,
                detail="The uploaded file could not be saved.",
            )
        finally:
            await file.close()

        background_tasks.add_task(
            uploads.run,
            _run_upload_job,
            job_id,
            safe_name,
            original_filename,
            app_settings,
            upload_processor,
            analysis_processor,
        )
        current = db.get_job(app_settings.database_path, job_id)
        return serialize_job(current or job)

    @app.patch("/api/jobs/{job_id}")
    def rename_recording(job_id: str, payload: RecordingNameRequest) -> dict:
        """Give a recording another name. Its file, analysis and score stay as they are."""
        try:
            title = clean_recording_name(payload.title)
        except LibraryError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        if re.fullmatch(r"[a-f0-9]{32}", job_id) is None or db.get_job(app_settings.database_path, job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found")
        db.update_job(app_settings.database_path, job_id, title=title)
        return serialize_job(db.get_job(app_settings.database_path, job_id))

    def unfinished_recordings(records: list[dict]) -> bool:
        return any(db.job_is_busy(record) or draft_tracker.is_running(record["id"]) for record in records)

    @app.get("/api/backup")
    def about_backup() -> dict:
        """What a backup would hold, and whether it can be made now."""
        records = db.list_jobs(app_settings.database_path)
        return {
            "recordings": len(records),
            "bytes": backup_size(app_settings, [record["id"] for record in records]),
            "ready": not unfinished_recordings(records),
        }

    @app.get("/api/backup/download")
    def download_backup() -> StreamingResponse:
        """Everything in one ZIP file, to be kept elsewhere or taken to another computer."""
        if unfinished_recordings(db.list_jobs(app_settings.database_path)):
            raise HTTPException(
                status_code=409,
                detail="A recording is still being worked on. Save the backup when that has finished.",
            )
        name = f"popex-backup-{date.today()}.zip"
        return StreamingResponse(
            backup_parts(app_settings),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
        )

    @app.delete("/api/jobs/{job_id}")
    def delete_recording(job_id: str) -> dict:
        """Delete a recording with its files, score and corrections. It cannot be undone."""
        if re.fullmatch(r"[a-f0-9]{32}", job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found")
        busy = HTTPException(
            status_code=409,
            detail="A step is still working on this recording. Delete it when that has finished.",
        )
        if draft_tracker.is_at_work(job_id):
            raise busy
        try:
            outcome = remove_recording(app_settings, job_id)
        except RemovalError as error:
            raise HTTPException(
                status_code=409,
                detail=f"{error} Nothing was deleted. Stop playing it, close other programs that use it, and try again.",
            ) from None
        except DiskFullError as error:
            raise HTTPException(status_code=507, detail=str(error)) from None
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise busy
        draft_tracker.forget(job_id)
        return {"deleted": True, "id": job_id}

    @app.get("/api/jobs")
    def jobs() -> list[dict]:
        return [
            serialize_job(job)
            for job in db.list_jobs(app_settings.database_path)
        ]

    def _library_payload() -> dict[str, Any]:
        snapshot = db.library_snapshot(app_settings.database_path)
        versions: dict[str, list[dict[str, Any]]] = {}
        unassigned = []
        songs = [{key: item[key] for key in ("id", "title", "credits")} for item in snapshot["compositions"]]
        drafted = sum(map(_is_drafted, snapshot["recordings"]))
        for recording in snapshot["recordings"]:
            job_id = recording["id"]
            scored = _is_drafted(recording)
            key_name, section_form = _score_facts(app_settings, recording) if scored else (None, None)
            entry = {
                "jobId": job_id,
                "title": recording["title"] or recording["original_filename"] or "Untitled recording",
                "label": recording["version_label"],
                "kind": recording["version_kind"],
                "scoreStatus": recording["score_status"] or "not_started",
                "createdAt": recording["created_at"],
                "durationSeconds": recording["duration_seconds"],
                "tempoBpm": recording["score_tempo_bpm"] if scored and recording["score_tempo_bpm"] else recording["tempo_bpm"],
                "tempoSource": "score" if scored and recording["score_tempo_bpm"] else ("analysis" if recording["tempo_bpm"] else None),
                "keySymbol": plain_key_name(key_name) if key_name else None if scored else recording["key_symbol"],
                "keySource": "score" if key_name else "analysis" if recording["key_symbol"] and not scored else None,
                "sectionForm": section_form,
                "bars": recording["score_measure_count"] if scored else None,
                "notationUrl": f"/jobs/{job_id}/notation" if scored else None,
                "downloadUrls": {
                    name: f"/api/jobs/{job_id}/score/saved/download?format={name}"
                    for name in ("musicxml", "midi")
                }
                if scored
                else None,
            }
            if recording["arrangement_id"]:
                versions.setdefault(recording["arrangement_id"], []).append(entry)
            else:
                entry["suggestion"] = suggest_filing(
                    entry["title"], songs, artist=recording["uploader"] if recording["original_filename"] else None
                )
                entry["fileUrl"] = f"/api/jobs/{job_id}/library"
                entry["alikeUrl"] = f"/api/jobs/{job_id}/library/alike" if scored and drafted > 1 else None
                unassigned.append(entry)
        arrangements: dict[str, list[dict[str, Any]]] = {}
        for arrangement in snapshot["arrangements"]:
            arrangements.setdefault(arrangement["composition_id"], []).append(
                {
                    "id": arrangement["id"],
                    "name": arrangement["name"],
                    "versions": versions.get(arrangement["id"], []),
                    "url": f"/api/arrangements/{arrangement['id']}",
                }
            )
        return {
            "versionKinds": [{"id": key, "label": label} for key, label in VERSION_KINDS.items()],
            "compositions": [
                {
                    "id": composition["id"],
                    "title": composition["title"],
                    "credits": composition["credits"],
                    "createdAt": composition["created_at"],
                    "arrangements": arrangements.get(composition["id"], []),
                    "url": f"/api/compositions/{composition['id']}",
                    "comparisonUrl": f"/api/compositions/{composition['id']}/comparison",
                }
                for composition in snapshot["compositions"]
            ],
            "unassigned": unassigned,
        }

    def _refuse_the_same_song(title: str, credits: str | None) -> None:
        """Two songs may have one title, but only when a reader can tell them apart."""
        by = song_key(credits or "")
        for song in namesakes(title, db.library_snapshot(app_settings.database_path)["compositions"]):
            if not by or by == song_key(song["credits"] or ""):
                raise HTTPException(
                    status_code=409,
                    detail=f"“{song['title']}”{' by ' + song['credits'] if song['credits'] else ''} is in your library already. "
                    "If this is another song of that name, say in the credits who it is by.",
                )

    def _library_id(value: str, label: str) -> str:
        if not is_library_id(value):
            raise HTTPException(status_code=404, detail=f"{label} not found")
        return value

    @app.get("/api/library")
    def get_library() -> dict:
        return _library_payload()

    @app.post("/api/compositions", status_code=status.HTTP_201_CREATED)
    def create_composition(payload: CompositionCreateRequest) -> dict:
        try:
            title = clean_title(payload.title)
            credits = clean_credits(payload.credits)
            arrangement = (
                clean_arrangement_name(payload.arrangementName)
                if payload.arrangementName is not None and payload.arrangementName.strip()
                else "Main arrangement"
            )
        except LibraryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        _refuse_the_same_song(title, credits)
        composition_id, arrangement_id = db.create_composition(
            app_settings.database_path, title=title, credits=credits, arrangement_name=arrangement
        )
        return {"id": composition_id, "arrangementId": arrangement_id, "library": _library_payload()}

    @app.patch("/api/compositions/{composition_id}")
    def update_composition(composition_id: str, payload: CompositionUpdateRequest) -> dict:
        _library_id(composition_id, "Song")
        try:
            title, credits = clean_title(payload.title), clean_credits(payload.credits)
        except LibraryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        if not db.update_composition(
            app_settings.database_path, composition_id, title=title, credits=credits
        ):
            raise HTTPException(status_code=404, detail="Song not found")
        return _library_payload()

    @app.delete("/api/compositions/{composition_id}")
    def delete_composition(composition_id: str) -> dict:
        _library_id(composition_id, "Song")
        outcome = db.delete_composition(app_settings.database_path, composition_id)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Song not found")
        if outcome == "in_use":
            raise HTTPException(
                status_code=409,
                detail="Move or ungroup this song's recordings before deleting it.",
            )
        return _library_payload()

    @app.post("/api/compositions/{composition_id}/arrangements", status_code=status.HTTP_201_CREATED)
    def create_arrangement(composition_id: str, payload: ArrangementRequest) -> dict:
        _library_id(composition_id, "Song")
        try:
            name = clean_arrangement_name(payload.name)
        except LibraryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        arrangement_id = db.create_arrangement(app_settings.database_path, composition_id, name=name)
        if arrangement_id is None:
            raise HTTPException(status_code=404, detail="Song not found")
        return {"id": arrangement_id, "library": _library_payload()}

    @app.patch("/api/arrangements/{arrangement_id}")
    def update_arrangement(arrangement_id: str, payload: ArrangementRequest) -> dict:
        _library_id(arrangement_id, "Arrangement")
        try:
            name = clean_arrangement_name(payload.name)
        except LibraryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        if not db.update_arrangement(app_settings.database_path, arrangement_id, name=name):
            raise HTTPException(status_code=404, detail="Arrangement not found")
        return _library_payload()

    @app.delete("/api/arrangements/{arrangement_id}")
    def delete_arrangement(arrangement_id: str) -> dict:
        _library_id(arrangement_id, "Arrangement")
        outcome = db.delete_arrangement(app_settings.database_path, arrangement_id)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Arrangement not found")
        if outcome == "in_use":
            raise HTTPException(
                status_code=409,
                detail="Move or ungroup this arrangement's recordings before deleting it.",
            )
        return _library_payload()

    @app.put("/api/jobs/{job_id}/version")
    def put_job_version(job_id: str, payload: JobVersionRequest) -> dict:
        if payload.arrangementId is not None and not is_library_id(payload.arrangementId):
            raise HTTPException(status_code=422, detail="The arrangement is not valid.")
        try:
            label, kind = clean_version(payload.label, payload.kind)
        except LibraryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        if payload.arrangementId is None:
            label, kind = None, None  # an ungrouped recording keeps no version metadata
        outcome = db.set_job_version(
            app_settings.database_path,
            job_id,
            arrangement_id=payload.arrangementId,
            label=label,
            kind=kind,
        )
        if outcome == "missing_job":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "missing_arrangement":
            raise HTTPException(status_code=422, detail="The arrangement does not exist.")
        return serialize_job(db.get_job(app_settings.database_path, job_id) or {})

    @lru_cache(maxsize=_MOST_HEARD)
    def _heard(job_id: str, artifact_file_name: str) -> Heard | None:
        """What a draft sounds like. A score that is drafted again has another file name."""
        try:
            document = load_score_artifact(job_id, app_settings, artifact_file_name=artifact_file_name)
        except ScoreArtifactError:
            logging.warning("The score of job %s could not be read to compare it", job_id)
            return None
        return None if document is None else heard(document)

    @app.get("/api/jobs/{job_id}/library/alike")
    def find_alike(job_id: str) -> dict:
        """Say which recording is of the same song, by the notes of both drafts. Nothing is filed or changed."""
        snapshot = db.library_snapshot(app_settings.database_path)
        record = next((item for item in snapshot["recordings"] if item["id"] == job_id), None)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        mine = _heard(job_id, record["score_artifact_file_name"]) if _is_drafted(record) else None
        others = [item for item in snapshot["recordings"] if item["id"] != job_id and _is_drafted(item)][-_MOST_HEARD + 1 :]
        sounds = ((item, _heard(item["id"], item["score_artifact_file_name"])) for item in others)
        found = most_alike(mine, ((item, sound) for item, sound in sounds if sound)) if mine else None
        if found is None:
            return {"alike": None}
        other, semitones = found
        song = db.get_arrangement_song(app_settings.database_path, other["arrangement_id"])
        return {
            "alike": {
                "jobId": other["id"],
                "title": other["version_label"] or other["title"] or other["original_filename"] or "Untitled recording",
                "songId": song["id"] if song else None,
                "songTitle": song["title"] if song else None,
                "semitones": semitones,
            }
        }

    @app.post("/api/jobs/{job_id}/library")
    def file_job_in_library(job_id: str, payload: LibraryFileRequest) -> dict:
        """File a recording under a song in one step.

        A song whose title matches loosely (case, spacing, punctuation and a
        leading article ignored) is reused, with its first arrangement;
        otherwise a new song with a "Main arrangement" is created. Of several
        songs with the title, ``songId`` names the one that is meant, and
        ``newSong`` says that it is none of them.
        """
        if db.get_job(app_settings.database_path, job_id) is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            title = clean_title(payload.title)
            credits = clean_credits(payload.credits)
            label, kind = clean_version(payload.label, payload.kind)
        except LibraryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        snapshot = db.library_snapshot(app_settings.database_path)
        if payload.newSong:
            if payload.songId is not None:
                raise HTTPException(status_code=422, detail="Choose a song of the library or a new one, not both.")
            _refuse_the_same_song(title, credits)
            song = None
        elif payload.songId is not None:
            song = next((item for item in snapshot["compositions"] if item["id"] == payload.songId), None)
            if song is None:
                raise HTTPException(status_code=404, detail="That song is no longer in your library.")
        else:
            song = next(iter(namesakes(title, snapshot["compositions"], credits)), None)
        created = song is None
        if song is None:
            composition_id, arrangement_id = db.create_composition(
                app_settings.database_path,
                title=title,
                credits=credits,
                arrangement_name="Main arrangement",
            )
        else:
            composition_id = song["id"]
            arrangement_id = next(
                (item["id"] for item in snapshot["arrangements"] if item["composition_id"] == composition_id),
                None,
            ) or db.create_arrangement(
                app_settings.database_path, composition_id, name="Main arrangement"
            )
        outcome = db.set_job_version(
            app_settings.database_path,
            job_id,
            arrangement_id=arrangement_id,
            label=label,
            kind=kind,
        )
        if outcome == "missing_job":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "missing_arrangement":
            raise HTTPException(status_code=409, detail="The song changed while filing; try again.")
        return {
            "songId": composition_id,
            "arrangementId": arrangement_id,
            "createdSong": created,
            "job": serialize_job(db.get_job(app_settings.database_path, job_id) or {}),
            "library": _library_payload(),
        }

    @app.get("/api/compositions/{composition_id}/comparison")
    def compare_composition(composition_id: str) -> dict:
        _library_id(composition_id, "Song")
        composition = db.get_composition(app_settings.database_path, composition_id)
        if composition is None:
            raise HTTPException(status_code=404, detail="Song not found")
        summaries, documents = [], []
        for record in db.list_composition_jobs(app_settings.database_path, composition_id):
            document, stale, active, unreadable = None, False, 0, False
            pointer = record.get("score_artifact_file_name")
            if is_score_artifact_file_name(pointer):
                try:
                    saved = load_score_artifact(
                        record["id"], app_settings, artifact_file_name=pointer
                    )
                    if saved is not None:
                        document, state = _score_view_document(
                            app_settings, record["id"], saved, "corrected"
                        )
                        active = state["activeCount"] if state else 0
                        stale = (
                            current_score_fingerprint(record) != saved["sourceFingerprint"]
                            or score_outdated_reason(record) is not None
                        )
                except (ScoreArtifactError, HTTPException):
                    logging.exception("Comparison could not read the score for job %s", record["id"])
                    document, unreadable = None, True
            summary = version_summary(record, document, stale=stale, corrections_active=active)
            summary["arrangementId"] = record["arrangement_id"]
            summary["arrangementName"] = record["arrangement_name"]
            summary["scoreUnreadable"] = unreadable
            summaries.append(summary)
            documents.append(document)
        return {
            "composition": {
                "id": composition["id"],
                "title": composition["title"],
                "credits": composition["credits"],
            },
            "note": (
                "Each recording version keeps its own analysis, score, and corrections. "
                "This comparison places their estimates side by side and never merges parts."
            ),
            "versions": compare_bars_of_versions(compare_versions(summaries), documents),
        }

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return serialize_job(record)

    @app.post(
        "/api/jobs/{job_id}/analyze",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def analyze_existing_job(
        job_id: str,
        background_tasks: BackgroundTasks,
        force: bool = Query(False),
    ) -> dict:
        if not app_settings.audio_analysis_enabled:
            raise HTTPException(
                status_code=409,
                detail="Audio analysis is disabled by configuration.",
            )

        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if record.get("analysis_status") == "processing" or (
            record.get("status") == "processing"
            and record.get("stage") in ANALYSIS_STAGES
        ):
            raise HTTPException(
                status_code=409,
                detail="Audio analysis is already running.",
            )

        wav_name = record.get("normalized_file_name") or "analysis.wav"
        wav_path = _resolve_job_file(app_settings, job_id, wav_name)
        if not wav_path.is_file():
            raise HTTPException(
                status_code=409,
                detail="Analysis audio is missing for this job.",
            )

        if (
            record.get("analysis_status") == "completed"
            and record.get("analysis_version")
            == app_settings.audio_analysis_version
            and not force
        ):
            return serialize_job(record)

        db.update_job(
            app_settings.database_path,
            job_id,
            status="processing",
            stage="analyzing_audio",
            progress=66,
            message="Analyzing timing.",
            preparation_status="completed",
            error=None,
            analysis_status="processing",
            analysis_version=app_settings.audio_analysis_version,
            analysis_error=None,
        )
        background_tasks.add_task(
            _run_analysis_job,
            job_id,
            app_settings,
            analysis_processor,
        )
        current = db.get_job(app_settings.database_path, job_id)
        return serialize_job(current or record)

    @app.post(
        "/api/jobs/{job_id}/separate",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def separate_existing_job(
        job_id: str,
        background_tasks: BackgroundTasks,
        payload: SeparationStartRequest = Body(
            default_factory=SeparationStartRequest
        ),
    ) -> dict:
        try:
            record = separation_service.request_start(
                job_id,
                allow_model_download=payload.allowModelDownload,
                schedule=background_tasks.add_task,
             )
        except SeparationJobNotFound:
            raise HTTPException(status_code=404, detail="Job not found") from None
        except SeparationStartConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return serialize_job(record)

    @app.post(
        "/api/jobs/{job_id}/transcribe",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def transcribe_existing_job(
        job_id: str,
        background_tasks: BackgroundTasks,
        force: str | None = Query(None),
    ) -> dict:
        force_value = _strict_query_bool(force, field="force", default=False)
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if (
            record.get("preparation_status") != "completed"
            or record.get("analysis_status") != "completed"
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Source preparation and audio analysis must be complete before "
                    "raw transcription."
                ),
            )
        transcription_status = record.get("transcription_status") or "not_started"
        if transcription_status == "processing":
            raise HTTPException(
                status_code=409,
                detail="Raw transcription is already running.",
            )
        if transcription_status == "completed" and not force_value:
            raise HTTPException(
                status_code=409,
                detail="Raw transcription is already complete; use force=true to rerun.",
            )
        claimed = db.claim_transcription_attempt(
            app_settings.database_path,
            job_id,
            transcription_version=TRANSCRIPTION_VERSION,
            force=force_value,
        )
        if not claimed:
            raise HTTPException(
                status_code=409,
                detail="Raw transcription could not be started in the current state.",
            )
        background_tasks.add_task(
            _run_transcription_job,
            job_id,
            app_settings,
            transcription_processor,
        )
        current = db.get_job(app_settings.database_path, job_id)
        return serialize_job(current or record)

    @app.post(
        "/api/jobs/{job_id}/interpret",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def interpret_existing_job(
        job_id: str,
        background_tasks: BackgroundTasks,
        force: str | None = Query(None),
    ) -> dict:
        force_value = _strict_query_bool(force, field="force", default=False)
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if (
            record.get("transcription_status") != "completed"
            or record.get("transcription_artifact_file_name")
            != RAW_TRANSCRIPTION_RELATIVE_PATH
        ):
            raise HTTPException(
                status_code=409,
                detail="Completed raw transcription is required before editable interpretation.",
            )
        try:
            transcription_json_path(job_id, app_settings, record)
        except (
            TranscriptionArtifactUnavailableError,
            TranscriptionArtifactError,
        ):
            raise HTTPException(
                status_code=409,
                detail="A valid published raw transcription is required before editable interpretation.",
            ) from None

        interpretation_status = record.get("interpretation_status") or "not_started"
        if interpretation_status == "processing":
            raise HTTPException(
                status_code=409,
                detail="Editable interpretation is already running.",
            )
        if interpretation_status == "completed" and not force_value:
            raise HTTPException(
                status_code=409,
                detail="Editable interpretation is already complete; use force=true to re-interpret.",
            )
        claimed = db.claim_interpretation_attempt(
            app_settings.database_path,
            job_id,
            interpretation_version=INTERPRETATION_PIPELINE_VERSION,
            force=force_value,
        )
        if not claimed:
            raise HTTPException(
                status_code=409,
                detail="Editable interpretation could not be started in the current state.",
            )
        background_tasks.add_task(
            _run_interpretation_job,
            job_id,
            app_settings,
            interpretation_processor,
        )
        current = db.get_job(app_settings.database_path, job_id)
        return serialize_job(current or record)

    @app.post(
        "/api/jobs/{job_id}/harmonize",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def harmonize_existing_job(
        job_id: str,
        background_tasks: BackgroundTasks,
        force: str | None = Query(None),
    ) -> dict:
        force_value = _strict_query_bool(force, field="force", default=False)
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if (
            record.get("preparation_status") != "completed"
            or record.get("analysis_status") != "completed"
            or record.get("analysis_json_file_name")
            != ANALYSIS_JSON_RELATIVE_PATH
            or not isinstance(record.get("analysis_version"), str)
            or not record.get("analysis_version")
            or record.get("transcription_status") != "completed"
            or record.get("transcription_artifact_file_name")
            != RAW_TRANSCRIPTION_RELATIVE_PATH
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Completed canonical audio analysis and raw transcription "
                    "are required before harmonic context."
                ),
            )
        raw_transcription = _load_matching_raw_transcription_for_harmony(
            job_id,
            app_settings,
            record,
        )
        if raw_transcription is None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "A valid matching raw transcription is required before "
                    "harmonic context."
                ),
            )
        try:
            analysis = load_analysis(job_id, app_settings)
        except (AudioAnalysisError, MediaProcessingError):
            raise HTTPException(
                status_code=409,
                detail=(
                    "A valid matching audio analysis is required before "
                    "harmonic context."
                ),
            ) from None
        if (
            not isinstance(analysis, dict)
            or analysis.get("analysisVersion") != record.get("analysis_version")
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "A valid matching audio analysis is required before "
                    "harmonic context."
                ),
            )

        harmony_status = record.get("harmony_status") or "not_started"
        if harmony_status == "processing" and not force_value:
            raise HTTPException(
                status_code=409,
                detail="Harmonic-context processing is already running.",
            )
        if harmony_status == "completed" and not force_value:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Harmonic context is already complete; use force=true to "
                    "re-harmonize."
                ),
            )
        attempt_id = db.claim_harmony_attempt(
            app_settings.database_path,
            job_id,
            harmony_version=HARMONY_PIPELINE_VERSION,
            force=force_value,
        )
        if attempt_id is None:
            raise HTTPException(
                status_code=409,
                detail="Harmonic context could not be started in the current state.",
            )
        if not isinstance(attempt_id, str) or not attempt_id:
            logging.error("Harmony claim returned an invalid attempt ID for %s", job_id)
            raise HTTPException(
                status_code=500,
                detail="Harmonic context could not be started safely.",
            )
        current = db.get_job(app_settings.database_path, job_id)
        background_tasks.add_task(
            _run_harmony_job,
            job_id,
            app_settings,
            harmony_processor,
            attempt_id,
        )
        return serialize_job(current or record)

    @app.get("/api/jobs/{job_id}/analysis")
    def get_analysis(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            result = load_analysis(job_id, app_settings)
        except (AudioAnalysisError, MediaProcessingError) as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return {
            "available": result is not None,
            "status": record.get("analysis_status") or "not_started",
            "analysisVersion": record.get("analysis_version"),
            "summary": _analysis_summary(record),
            "result": result,
            "warnings": result.get('warnings', []) if result else [],
            "downloadUrl": (
                f"/api/jobs/{job_id}/analysis/download" if result else None
            ),
            "error": record.get("analysis_error"),
        }

    @app.get("/api/jobs/{job_id}/analysis/download")
    def download_analysis(job_id: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if record.get("analysis_json_file_name") != ANALYSIS_JSON_RELATIVE_PATH:
            raise HTTPException(
                status_code=404,
                detail="Audio analysis is not available",
            )
        try:
            path = analysis_json_path(job_id, app_settings)
        except MediaProcessingError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Audio analysis is not available",
            )
        return FileResponse(
            path,
            filename="audio-analysis.json",
            media_type="application/json",
        )

    @app.get("/api/jobs/{job_id}/transcription")
    def get_transcription(
        job_id: str,
        include_events: str | None = Query(None, alias="includeEvents"),
    ) -> dict:
        include_events_value = _strict_query_bool(
            include_events, field="includeEvents", default=False
        )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            details = load_transcription_details(job_id, app_settings, record)
        except TranscriptionArtifactUnavailableError:
            raise HTTPException(
                status_code=404,
                detail="Published raw transcription is unavailable.",
            ) from None
        except TranscriptionArtifactError:
            logging.exception(
                "Published raw transcription failed validation for job %s", job_id
            )
            raise HTTPException(
                status_code=500,
                detail="Published raw transcription could not be validated.",
            ) from None
        return details.payload(include_events=include_events_value)

    @app.get("/api/jobs/{job_id}/transcription/download")
    def download_transcription(job_id: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            path = transcription_json_path(job_id, app_settings, record)
        except TranscriptionArtifactUnavailableError:
            raise HTTPException(
                status_code=404,
                detail="Published raw transcription is unavailable.",
            ) from None
        except TranscriptionArtifactError:
            logging.exception(
                "Published raw transcription failed validation for job %s", job_id
            )
            raise HTTPException(
                status_code=500,
                detail="Published raw transcription could not be validated.",
            ) from None
        return FileResponse(
            path,
            filename="raw-transcription.json",
            media_type="application/json",
        )

    @app.get("/api/jobs/{job_id}/interpretation")
    def get_interpretation(
        job_id: str,
        include_items: str | None = Query(None, alias="includeItems"),
    ) -> dict:
        include_items_value = _strict_query_bool(
            include_items, field="includeItems", default=False
        )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            details = load_interpretation_details(job_id, app_settings, record)
        except InterpretationArtifactUnavailableError:
            raise HTTPException(
                status_code=404,
                detail="Published editable interpretation is unavailable.",
            ) from None
        except InterpretationArtifactError:
            logging.exception(
                "Published editable interpretation failed validation for job %s", job_id
            )
            raise HTTPException(
                status_code=500,
                detail="Published editable interpretation could not be validated.",
            ) from None
        return details.payload(include_items=include_items_value)

    @app.get("/api/jobs/{job_id}/interpretation/download")
    def download_interpretation(job_id: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            path = interpretation_json_path(job_id, app_settings, record)
        except InterpretationArtifactUnavailableError:
            raise HTTPException(
                status_code=404,
                detail="Published editable interpretation is unavailable.",
            ) from None
        except InterpretationArtifactError:
            logging.exception(
                "Published editable interpretation failed validation for job %s", job_id
            )
            raise HTTPException(
                status_code=500,
                detail="Published editable interpretation could not be validated.",
            ) from None
        return FileResponse(
            path,
            filename="editable-interpretation.json",
            media_type="application/json",
        )

    @app.get("/api/jobs/{job_id}/harmony")
    def get_harmony(
        job_id: str,
        include_segments: str | None = Query(None, alias="includeSegments"),
    ) -> dict:
        include_segments_value = _strict_query_bool(
            include_segments,
            field="includeSegments",
            default=False,
        )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        artifact = _load_harmony_for_http(job_id, app_settings, record)
        return _harmony_details_payload(
            artifact,
            record,
            include_segments=include_segments_value,
        )

    @app.get("/api/jobs/{job_id}/harmony/download")
    def download_harmony(job_id: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        artifact_file_name = record.get("harmony_artifact_file_name")
        if not _is_harmony_artifact_file_name(artifact_file_name):
            raise HTTPException(
                status_code=404,
                detail="Published harmonic context is unavailable.",
            )
        _load_harmony_for_http(job_id, app_settings, record)
        try:
            path = harmony_artifact_path(
                job_id,
                app_settings,
                artifact_file_name=artifact_file_name,
            )
        except HarmonyArtifactUnavailableError:
            raise HTTPException(
                status_code=404,
                detail="Published harmonic context is unavailable.",
            ) from None
        except HarmonyArtifactError:
            logging.exception(
                "Published harmonic context failed path validation for job %s",
                job_id,
            )
            raise HTTPException(
                status_code=500,
                detail="Published harmonic context could not be validated.",
            ) from None
        return FileResponse(
            path,
            filename="harmonic-context.json",
            media_type="application/json",
        )

    @app.get("/api/jobs/{job_id}/score")
    def get_score(
        job_id: str,
        include_measures: str | None = Query(None, alias="includeMeasures"),
    ) -> dict:
        include_measures_value = _strict_query_bool(
            include_measures,
            field="includeMeasures",
            default=False,
        )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            return build_score_preview(
                job_id,
                app_settings,
                record,
                include_measures=include_measures_value,
            )
        except ScorePreviewUnavailableError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        except ScorePreviewError:
            logging.exception("Score preview failed validation for job %s", job_id)
            raise HTTPException(
                status_code=500,
                detail="Score preview could not be validated.",
            ) from None

    @app.get("/api/jobs/{job_id}/score/download")
    def download_score(job_id: str, format: str | None = Query(None)) -> Response:
        if format not in ("midi", "musicxml"):
            raise HTTPException(
                status_code=422,
                detail="Query parameter 'format' must be 'midi' or 'musicxml'.",
            )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            payload, filename, media_type = render_score_download(
                job_id,
                app_settings,
                record,
                format=format,
            )
        except ScorePreviewUnavailableError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        except ScorePreviewError:
            logging.exception("Score download failed validation for job %s", job_id)
            raise HTTPException(
                status_code=500,
                detail="Score download could not be validated.",
            ) from None
        return Response(
            content=payload,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ------------------------------------------------------------------
    # One action: draft the whole score

    def _draft_steps(allow_model_download: bool) -> list[DraftStep]:
        database = app_settings.database_path

        def record_of(job_id: str) -> dict:
            return db.get_job(database, job_id) or {}

        def separate(job_id: str, force: bool) -> StepResult:
            if not app_settings.stem_separation_enabled:
                return StepResult(
                    "skipped",
                    "Stem separation is not set up on this computer, so the full mix was transcribed.",
                )
            if record_of(job_id).get("separation_status") == "completed" and not force:
                return StepResult("reused")
            capability = separation_service.refresh_capability()
            if capability is None or not capability.actionable:
                return StepResult(
                    "skipped",
                    "Stem separation is unavailable right now, so the full mix was transcribed.",
                )
            if capability.state == STATE_DOWNLOAD_REQUIRED and not allow_model_download:
                return StepResult(
                    "skipped",
                    "Stem separation needs your permission to download its model once; "
                    "the full mix was transcribed.",
                )
            try:
                separation_service.request_start(
                    job_id,
                    allow_model_download=allow_model_download,
                    schedule=lambda run, *args, **kwargs: run(*args, **kwargs),
                )
            except (SeparationStartConflict, SeparationJobNotFound):
                return StepResult(
                    "skipped", "Stem separation could not start, so the full mix was transcribed."
                )
            if record_of(job_id).get("separation_status") == "completed":
                return StepResult("ran")
            return StepResult(
                "failed", "Stem separation did not finish, so the full mix was transcribed."
            )

        def transcribe(job_id: str, force: bool) -> StepResult:
            record = record_of(job_id)
            status_value = record.get("transcription_status")
            audio_exists = (app_settings.exports_dir / job_id / "analysis.wav").is_file()
            if status_value == "completed" and not force and not (audio_exists and _transcription_out_of_date(record)):
                return StepResult("reused")
            if not db.claim_transcription_attempt(
                database,
                job_id,
                transcription_version=TRANSCRIPTION_VERSION,
                force=status_value == "completed" or force,
            ):
                return StepResult("failed", "Note and drum detection could not start.")
            _run_transcription_job(job_id, app_settings, transcription_processor)
            if record_of(job_id).get("transcription_status") == "completed":
                return StepResult("ran")
            return StepResult("failed", "Note and drum detection did not finish.")

        def interpret(job_id: str, force: bool) -> StepResult:
            record = record_of(job_id)
            status_value = record.get("interpretation_status")
            if status_value == "completed" and not force and not _interpretation_out_of_date(record):
                return StepResult("reused")
            if not db.claim_interpretation_attempt(
                database,
                job_id,
                interpretation_version=INTERPRETATION_PIPELINE_VERSION,
                force=status_value == "completed" or force,
            ):
                return StepResult("failed", "Parts and rhythm could not be organised, so notes carry no part labels.")
            _run_interpretation_job(job_id, app_settings, interpretation_processor)
            if record_of(job_id).get("interpretation_status") == "completed":
                return StepResult("ran")
            return StepResult("failed", "Parts and rhythm could not be organised, so notes carry no part labels.")

        def harmonize(job_id: str, force: bool) -> StepResult:
            record = record_of(job_id)
            status_value = record.get("harmony_status")
            if status_value == "completed" and _harmony_out_of_date(record):
                force = True
            if status_value == "completed" and not force:
                heard = None
                try:
                    heard = load_audio_chords_artifact(
                        app_settings, job_id, str(record.get("harmonized_at") or "")
                    )
                except AudioChordsError:
                    heard = None
                audio_exists = (app_settings.exports_dir / job_id / "analysis.wav").is_file()
                # Heard on an older grid, or before the time signature choice changed.
                stale_grid = heard is not None and not chord_grid_is_current(
                    heard.get("gridVersion"),
                    stored_meter_request(record),
                    stored_tempo_request(record),
                    stored_bar_line_request(record),
                    stored_short_bars_request(record),
                    stored_tapped_beats_request(record),
                )
                # Chords heard before sevenths could be named are heard again.
                stale_chords = heard is not None and heard.get("chordsVersion") != AUDIO_CHORDS_VERSION
                if (heard is not None and not stale_grid and not stale_chords) or not audio_exists:
                    return StepResult("reused")
                # Harmony from before chords were heard in the audio: run it
                # again so the score gets the far more complete chords.
                force = True
            attempt_id = db.claim_harmony_attempt(
                database,
                job_id,
                harmony_version=HARMONY_PIPELINE_VERSION,
                force=status_value == "completed" or force,
            )
            if not isinstance(attempt_id, str) or not attempt_id:
                return StepResult("failed", "Chords could not be found, so the score has no chord symbols.")
            _run_harmony_job(job_id, app_settings, harmony_processor, attempt_id)
            if record_of(job_id).get("harmony_status") == "completed":
                return StepResult("ran")
            return StepResult("failed", "Chords could not be found, so the score has no chord symbols.")

        def build_score(job_id: str, force: bool) -> StepResult:
            record = record_of(job_id)
            status_value = record.get("score_status")
            fresh = (
                status_value == "completed"
                and record.get("score_source_fingerprint") == current_score_fingerprint(record)
                and record.get("score_version") == SCORE_PIPELINE_VERSION
            )
            if fresh and not force:
                return StepResult("reused")
            attempt_id = db.claim_score_attempt(
                database,
                job_id,
                score_version=SCORE_PIPELINE_VERSION,
                force=status_value == "completed" or force or status_value == "failed",
            )
            if not isinstance(attempt_id, str) or not attempt_id:
                return StepResult("failed", "The score could not be built.")
            _run_score_job(job_id, app_settings, score_processor, attempt_id)
            if record_of(job_id).get("score_status") == "completed":
                return StepResult("ran")
            return StepResult("failed", "The score could not be built.")

        return [
            DraftStep("separate", "Separating vocals, bass, drums and accompaniment", False, separate),
            DraftStep("transcribe", "Detecting notes and drum hits", True, transcribe),
            DraftStep("interpret", "Organising parts and rhythm", False, interpret),
            DraftStep("harmonize", "Listening for chords", False, harmonize),
            DraftStep("score", "Writing the score", True, build_score),
        ]

    def _draft_readiness(job_id: str) -> tuple[str, str | None]:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            return "failed", "The recording no longer exists."
        preparation = record.get("preparation_status")
        analysis_value = record.get("analysis_status")
        if preparation == "failed" or (record.get("status") == "failed" and preparation != "completed"):
            return "failed", "The recording could not be prepared, so no score was drafted."
        if (reason := _nothing_to_draft(record)) is not None:
            return "failed", reason
        if analysis_value == "failed":
            return "failed", "Audio analysis did not finish, so no score was drafted. Draft the score to try it again."
        if preparation == "completed" and analysis_value == "completed":
            return "ready", None
        if preparation == "completed" and analysis_value == "not_started" and not app_settings.audio_analysis_enabled:
            return "failed", "Audio analysis is turned off, so no score can be drafted."
        return "waiting", None

    @app.post(
        "/api/jobs/{job_id}/draft",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def draft_job_score(
        job_id: str,
        background_tasks: BackgroundTasks,
        payload: DraftStartRequest = Body(default_factory=DraftStartRequest),
    ) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        analyse_again = (
            record.get("preparation_status") == "completed" and record.get("analysis_status") == "failed"
            and _nothing_to_draft(record) is None
        )
        if not analyse_again and _draft_readiness(job_id)[0] == "failed":
            raise HTTPException(status_code=409, detail=_draft_readiness(job_id)[1])
        if any(record.get(field) == "processing" for field in _DRAFT_STAGE_FIELDS[1:]):
            raise HTTPException(
                status_code=409,
                detail="A step is already running for this recording; wait for it to finish.",
            )
        stems = app_settings.stem_separation_enabled and record.get("separation_status") != "completed"
        full = shortage(app_settings.data_dir, draft_mb(record.get("duration_seconds"), stems=stems))
        if full and not draft_tracker.is_running(job_id):
            raise HTTPException(status_code=507, detail=full)
        if analyse_again and not draft_tracker.is_running(job_id):
            analyze_existing_job(job_id, background_tasks, force=True)  # runs before the draft, which waits for it
        steps = _draft_steps(payload.allowModelDownload)
        already = HTTPException(status_code=409, detail="This recording is already being drafted.")
        if draft_tracker.is_running(job_id):
            raise already
        db.update_job(
            app_settings.database_path, job_id, draft_waiting="draft-with-model" if payload.allowModelDownload else "draft"
        )
        if not draft_tracker.claim(job_id, steps):
            raise already
        background_tasks.add_task(draft_tracker.run, job_id, steps, **_place_in_line(record))
        return serialize_job(db.get_job(app_settings.database_path, job_id) or record)

    def _place_in_line(record: dict) -> dict[str, Any]:
        return {
            "readiness": _draft_readiness,
            "timeout_seconds": float(app_settings.audio_analysis_timeout_seconds) + 1800.0,
            "next_in_line": record.get("score_status") == "completed",
        }

    def _go_on_with_the_line() -> None:
        """What only waited when PopEx stopped waits again, in the order it came. What was at work does not start by
        itself: if it is what made PopEx stop, it would do so again."""
        records = db.list_jobs(app_settings.database_path)[::-1]
        files = db.files_to_make_ready(app_settings.database_path)
        nobody_at_work = False
        for record in records:
            if record["draft_waiting"] and _draft_readiness(record["id"])[0] == "failed":
                # Its beat and key were looked for when PopEx stopped. It says so, and how it goes on.
                db.update_job(app_settings.database_path, record["id"], draft_waiting=None)
            elif record["draft_waiting"]:
                steps = _draft_steps(record["draft_waiting"] == "draft-with-model")
                if draft_tracker.claim(record["id"], steps):
                    nobody_at_work |= draft_tracker.line_up(record["id"], steps, **_place_in_line(record))
        if nobody_at_work:
            threading.Thread(target=draft_tracker.work, name="popex-drafts", daemon=True).start()

        def make_ready() -> None:
            for record in files:
                uploads.run(
                    _run_upload_job, record["id"], record["source_file_name"], record["original_filename"] or "",
                    app_settings, upload_processor, analysis_processor,
                )

        if files:
            threading.Thread(target=make_ready, name="popex-uploads", daemon=True).start()

    @app.post(
        "/api/jobs/{job_id}/score/construct",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def construct_job_score(
        job_id: str,
        background_tasks: BackgroundTasks,
        force: str | None = Query(None),
    ) -> dict:
        force_value = _strict_query_bool(force, field="force", default=False)
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if current_score_fingerprint(record) is None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Completed audio analysis and raw transcription are required "
                    "before building a score."
                ),
            )
        score_status = record.get("score_status") or "not_started"
        if score_status == "processing":
            raise HTTPException(
                status_code=409,
                detail="Score construction is already running.",
            )
        if score_status == "completed" and not force_value:
            raise HTTPException(
                status_code=409,
                detail="A draft score is already saved; use force=true to rebuild it.",
            )
        attempt_id = db.claim_score_attempt(
            app_settings.database_path,
            job_id,
            score_version=SCORE_PIPELINE_VERSION,
            force=force_value,
        )
        if attempt_id is None:
            raise HTTPException(
                status_code=409,
                detail="Score construction could not be started in the current state.",
            )
        background_tasks.add_task(
            _run_score_job,
            job_id,
            app_settings,
            score_processor,
            attempt_id,
        )
        current = db.get_job(app_settings.database_path, job_id)
        return serialize_job(current or record)

    def _saved_document_or_404(job_id: str) -> tuple[dict, dict[str, Any]]:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return record, _load_saved_score_for_http(job_id, app_settings, record)

    def _commit_corrections(
        job_id: str,
        document: dict[str, Any],
        log: dict[str, Any],
        *,
        operations: list[dict[str, Any]],
        redo: list[dict[str, Any]],
        expected_revision: int,
        new_operation_ids: frozenset[str] = frozenset(),
    ) -> dict[str, Any]:
        if expected_revision != log["revision"]:
            raise HTTPException(
                status_code=409,
                detail="This score was corrected in another window. Its latest state is shown here now, so please try again.",
            )
        kept = with_room(operations)
        if kept is None:
            raise HTTPException(
                status_code=409,
                detail=f"This score holds {MAX_OPERATIONS:,} corrections, and no more can be kept. "
                "Press Undo to take back some of them, or Take out my corrections to start over.",
            )
        operations = kept
        corrected, report = apply_corrections(document, operations)
        if not new_operation_ids <= set(report["applied"]):
            reason = next(
                (item["reason"] for item in report["notApplicable"] if item["id"] in new_operation_ids),
                "The correction does not apply to this score.",
            )
            raise HTTPException(status_code=422, detail=reason)
        try:
            validate_score_artifact(corrected, typed_chords=_typed_chords(report))
        except ScoreArtifactError:
            raise HTTPException(
                status_code=422, detail="That correction would make the score invalid."
            ) from None
        candidate = {
            "schemaVersion": log["schemaVersion"],
            "revision": log["revision"] + 1,
            "operations": anchor_operations(document, operations),
            "redo": anchor_operations(document, redo),
        }
        validate_log(candidate)
        outcome = db.save_score_corrections(
            app_settings.database_path,
            job_id,
            expected_revision=expected_revision,
            revision=candidate["revision"],
            payload=_encoded_log(candidate),
        )
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "conflict":
            raise HTTPException(
                status_code=409,
                detail="This score was corrected in another window. Its latest state is shown here now, so please try again.",
            )
        return _corrections_state(job_id, candidate, report)

    @app.get("/api/jobs/{job_id}/score/corrections")
    def get_score_corrections(job_id: str) -> dict:
        _record, document = _saved_document_or_404(job_id)
        log = _load_correction_log(app_settings, job_id)
        _corrected, report = apply_corrections(document, log["operations"])
        return _corrections_state(job_id, log, report)

    @app.post("/api/jobs/{job_id}/score/corrections")
    def add_score_correction(job_id: str, payload: CorrectionAddRequest) -> dict:
        _record, document = _saved_document_or_404(job_id)
        try:
            operation = new_operation(payload.operation)
        except CorrectionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        log = _load_correction_log(app_settings, job_id)
        state = _commit_corrections(
            job_id,
            document,
            log,
            operations=[*log["operations"], operation],
            redo=[],
            expected_revision=payload.expectedRevision,
            new_operation_ids=frozenset({operation["id"]}),
        )
        if operation["op"] in {"set_chord", "set_bar_chords"}:
            state["again"] = _same_music(document, log["operations"], operation, state["review"])
        return state

    @app.post("/api/jobs/{job_id}/score/corrections/again")
    def add_score_corrections_again(job_id: str, payload: CorrectionAgainRequest) -> dict:
        """Write the chords of one bar in others too, as one step."""
        _record, document = _saved_document_or_404(job_id)
        log = _load_correction_log(app_settings, job_id)
        corrected, _report = apply_corrections(document, log["operations"])
        measures, bars = corrected["measures"], payload.bars
        if len(set(bars)) != len(bars) or payload.measureIndex in bars or not all(
            0 <= bar < len(measures) for bar in (payload.measureIndex, *bars)
        ):
            raise HTTPException(status_code=422, detail="Choose other bars of this score, each once.")
        operations = new_step(copied_chords(measures[payload.measureIndex], bar) for bar in sorted(bars))
        return _commit_corrections(
            job_id,
            document,
            log,
            operations=[*log["operations"], *operations],
            redo=[],
            expected_revision=payload.expectedRevision,
            new_operation_ids=frozenset(operation["id"] for operation in operations),
        )

    @app.post("/api/jobs/{job_id}/score/corrections/together")
    def add_score_corrections_together(job_id: str, payload: CorrectionTogetherRequest) -> dict:
        """Change several notes or assign one voice to selected drum hits atomically."""
        _record, document = _saved_document_or_404(job_id)
        try:
            operations = correction_step(payload.operations)
        except CorrectionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        log = _load_correction_log(app_settings, job_id)
        return _commit_corrections(
            job_id,
            document,
            log,
            operations=[*log["operations"], *operations],
            redo=[],
            expected_revision=payload.expectedRevision,
            new_operation_ids=frozenset(operation["id"] for operation in operations),
        )

    @app.post("/api/jobs/{job_id}/score/corrections/tune")
    def find_the_rest_of_the_tune(job_id: str, payload: CorrectionTuneRequest) -> dict:
        """Put the chosen phrase in the melody and the rest of the tune with it, found by its sound, as one step."""
        _record, document = _saved_document_or_404(job_id)
        log = _load_correction_log(app_settings, job_id)
        corrected, report = apply_corrections(document, log["operations"])

        def listen() -> tuple[Any, float]:
            path = app_settings.exports_dir / job_id / "analysis.wav"
            if not path.is_file():
                raise TuneExampleError("The recording is not on this computer any more, so its sound cannot be compared.")
            cents = recording_tuning(path)
            return mix_as_heard(path, cents), pace(cents)

        try:
            chosen, found = moves_to_the_tune(document, corrected, log["operations"], payload.noteIds, listen)
        except (TuneExampleError, NoteModelError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        operations = new_step(chosen, found=found)
        if operations:
            state = _commit_corrections(
                job_id,
                document,
                log,
                operations=[*log["operations"], *operations],
                redo=[],
                expected_revision=payload.expectedRevision,
                new_operation_ids=frozenset(operation["id"] for operation in operations),
            )
        else:
            state = _corrections_state(job_id, log, report)
        into = sum(operation["line"] == TUNE_LINE for operation in operations)
        return {**state, "tune": {"into": into, "out": len(operations) - into}}

    @app.post("/api/jobs/{job_id}/score/corrections/undo")
    def undo_score_correction(job_id: str, payload: CorrectionRevisionRequest) -> dict:
        _record, document = _saved_document_or_404(job_id)
        log = _load_correction_log(app_settings, job_id)
        if not log["operations"]:
            raise HTTPException(status_code=409, detail="There is no correction to undo.")
        kept = len(log["operations"]) - steps(log["operations"])[-1]
        return _commit_corrections(
            job_id,
            document,
            log,
            operations=log["operations"][:kept],
            redo=[*log["operations"][kept:], *log["redo"]],
            expected_revision=payload.expectedRevision,
        )

    @app.post("/api/jobs/{job_id}/score/corrections/redo")
    def redo_score_correction(job_id: str, payload: CorrectionRevisionRequest) -> dict:
        _record, document = _saved_document_or_404(job_id)
        log = _load_correction_log(app_settings, job_id)
        if not log["redo"]:
            raise HTTPException(status_code=409, detail="There is no correction to redo.")
        again = steps(log["redo"])[0]
        return _commit_corrections(
            job_id,
            document,
            log,
            operations=[*log["operations"], *log["redo"][:again]],
            redo=log["redo"][again:],
            expected_revision=payload.expectedRevision,
        )

    @app.post("/api/jobs/{job_id}/score/corrections/reset")
    def reset_score_corrections(job_id: str, payload: CorrectionRevisionRequest) -> dict:
        _record, document = _saved_document_or_404(job_id)
        log = _load_correction_log(app_settings, job_id)
        if not active_operations(log["operations"]):
            raise HTTPException(status_code=409, detail="There are no corrections to reset.")
        operation = new_operation({"op": "reset_all"})
        return _commit_corrections(
            job_id,
            document,
            log,
            operations=[*log["operations"], operation],
            redo=[],
            expected_revision=payload.expectedRevision,
        )

    @app.get("/api/jobs/{job_id}/score/meter")
    def get_score_meter(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return _meter_choice(job_id, record)

    @app.put("/api/jobs/{job_id}/score/meter")
    def put_score_meter(job_id: str, payload: MeterChoiceRequest) -> dict:
        try:
            request = validate_meter_request(payload.meter)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        saved = stored_short_bars_request(db.get_job(app_settings.database_path, job_id))
        if saved is not None and "parts" in saved:
            save_short_bars(job_id, {"bars": saved["bars"], "barLine": None} if saved["bars"] else None)  # it holds for the whole song
        outcome = db.set_score_meter_request(app_settings.database_path, job_id, request)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise HTTPException(
                status_code=409,
                detail="A score is being built; change the time signature after it finishes.",
            )
        record = db.get_job(app_settings.database_path, job_id)
        return _meter_choice(job_id, record or {})

    @app.get("/api/jobs/{job_id}/score/tempo")
    def get_score_tempo(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return _tempo_choice(job_id, record)

    @app.put("/api/jobs/{job_id}/score/tempo")
    def put_score_tempo(job_id: str, payload: TempoChoiceRequest) -> dict:
        try:
            request = validate_tempo_request(payload.tempo)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        outcome = db.set_score_tempo_request(app_settings.database_path, job_id, request)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise HTTPException(
                status_code=409,
                detail="A score is being built; change the tempo after it finishes.",
            )
        record = db.get_job(app_settings.database_path, job_id)
        return _tempo_choice(job_id, record or {})

    @app.put("/api/jobs/{job_id}/score/tapped-beats")
    def put_score_tapped_beats(job_id: str, payload: TappedBeatsRequest) -> dict:
        """Save every beat the musician tapped, the first on beat 1, or track the beat again with ``null``."""
        try:
            encoded = encode_tapped_beats_request(payload.beats)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        outcome = db.set_score_tapped_beats_request(app_settings.database_path, job_id, encoded)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise HTTPException(
                status_code=409, detail="A score is being built; save the beats you tapped after it finishes."
            )
        return _tempo_choice(job_id, db.get_job(app_settings.database_path, job_id) or {})

    def require_followed_beat(document: Mapping[str, Any], possible: str) -> None:
        if document["timing"].get("beatGrid") is None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "The beat could not be followed in this recording, so its bars use one even tempo. "
                    f"Set the tempo and draft again; then {possible}."
                ),
            )

    @app.get("/api/jobs/{job_id}/score/bar-lines")
    def get_score_bar_lines(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return _bar_line_choice(job_id, record)

    @app.put("/api/jobs/{job_id}/score/bar-lines")
    def put_score_bar_lines(job_id: str, payload: BarLineChoiceRequest) -> dict:
        seconds = None
        if payload.moveBeats is not None:
            record, document = _saved_document_or_404(job_id)
            if payload.moveBeats not in _bar_line_choice(job_id, record)["moves"]:
                raise HTTPException(
                    status_code=422, detail="Bar lines can only be moved by whole beats, and by less than a bar."
                )
            require_followed_beat(document, "the bar lines can be moved")
            saved = stored_short_bars_request(record)
            if saved is not None and "parts" in saved:
                save_short_bars(job_id, _with_moved_parts(saved, document, payload.moveBeats))
                return _bar_line_choice(job_id, db.get_job(app_settings.database_path, job_id) or {})
            seconds = validate_bar_line_request(_moved_bar_line(document, payload.moveBeats))
        outcome = db.set_score_bar_line_request(app_settings.database_path, job_id, seconds)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise HTTPException(
                status_code=409, detail="A score is being built; move the bar lines after it finishes."
            )
        shorter = stored_short_bars_request(db.get_job(app_settings.database_path, job_id))
        if shorter is not None:
            # From now on the bars are counted from the moved bar lines.
            save_short_bars(job_id, {**shorter, "barLine": None})
        return _bar_line_choice(job_id, db.get_job(app_settings.database_path, job_id) or {})

    @app.get("/api/jobs/{job_id}/score/short-bars")
    def get_score_short_bars(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return _short_bar_choice(job_id, record)

    def save_short_bars(job_id: str, request: Mapping[str, Any] | None) -> dict:
        try:
            encoded = encode_short_bars_request(request)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        outcome = db.set_score_short_bars_request(app_settings.database_path, job_id, encoded)
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise HTTPException(
                status_code=409, detail="A score is being built; change its bars after it finishes."
            )
        return _short_bar_choice(job_id, db.get_job(app_settings.database_path, job_id) or {})

    @app.post("/api/jobs/{job_id}/score/short-bars")
    def add_score_short_bar(job_id: str, payload: ShortBarRequest) -> dict:
        record, document = _saved_document_or_404(job_id)
        if payload.beats not in _short_bar_choice(job_id, record)["beats"]:
            raise HTTPException(
                status_code=422, detail="A shorter bar has at least one beat, and fewer than the other bars."
            )
        if payload.measureIndex == 0:
            # Its first beats may lie before the recording, so only its end can move.
            raise HTTPException(status_code=422, detail="To change where bar 1 ends, move the bar lines instead.")
        if not 0 < payload.measureIndex < len(document["measures"]):
            raise HTTPException(
                status_code=422, detail=f"This score has bars 1 to {len(document['measures'])}."
            )
        require_followed_beat(document, "single bars can be made shorter")
        return save_short_bars(
            job_id,
            _with_short_bar(
                _current_short_bars(record, document), document, payload.measureIndex, payload.beats, payload.right
            ),
        )

    @app.delete("/api/jobs/{job_id}/score/short-bars/{position}")
    def delete_score_short_bar(job_id: str, position: int) -> dict:
        saved = _current_short_bars(*_saved_document_or_404(job_id))
        if not 0 <= position < len(saved["bars"]):
            raise HTTPException(status_code=404, detail="That shorter bar is not saved.")
        kept = [bar for index, bar in enumerate(saved["bars"]) if index != position]
        # Bars counted from the removed one are counted from another that is left.
        removed = saved["bars"][position]["seconds"] == saved["barLine"]
        if not kept and "inParts" in saved and "parts" not in saved:
            return save_short_bars(job_id, None)
        return save_short_bars(job_id, {**saved, "bars": kept, "barLine": None if removed else saved["barLine"]})

    @app.get("/api/jobs/{job_id}/score/parts")
    def get_score_parts(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return _part_choice(job_id, record)

    @app.post("/api/jobs/{job_id}/score/parts")
    def add_score_part(job_id: str, payload: PartRequest) -> dict:
        record, document = _saved_document_or_404(job_id)
        if payload.meter not in _part_choice(job_id, record)["meters"]:
            raise HTTPException(status_code=422, detail="Parts can be set in a score that is counted in quarter notes.")
        if not 0 <= payload.measureIndex < len(document["measures"]):
            raise HTTPException(status_code=422, detail=f"This score has bars 1 to {len(document['measures'])}.")
        require_followed_beat(document, "parts can have a time signature of their own")
        count, unit = map(int, payload.meter.split("/"))
        request = _with_part(
            _current_short_bars(record, document), document, payload.measureIndex, count if unit == 4 else count / 2
        )
        if request is None:
            raise HTTPException(status_code=422, detail=f"Bar {payload.measureIndex + 1} and the bars after it are in {payload.meter} already, "
                                "or the whole song would be. For the whole song, choose it under Time signature.")
        save_short_bars(job_id, request)
        # The parts are saved where the bars on screen start, so bar lines moved before are in them.
        db.set_score_bar_line_request(app_settings.database_path, job_id, None)
        return _part_choice(job_id, db.get_job(app_settings.database_path, job_id) or {})

    @app.delete("/api/jobs/{job_id}/score/parts/{position}")
    def delete_score_part(job_id: str, position: int) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        saved = stored_short_bars_request(record)
        if saved is None or not 0 < position < len(saved.get("parts", ())):
            raise HTTPException(status_code=404, detail="That time signature is not saved.")
        save_short_bars(job_id, _without_part(saved, position))
        return _part_choice(job_id, db.get_job(app_settings.database_path, job_id) or {})

    @app.delete("/api/jobs/{job_id}/score/short-bars")
    def detect_score_short_bars(job_id: str) -> dict:
        """Look for shorter bars again, in place of the musician's list."""
        return save_short_bars(job_id, None)

    @app.get("/api/jobs/{job_id}/score/tablature")
    def get_score_tablature(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return _tablature_choices(job_id, record)

    @app.put("/api/jobs/{job_id}/score/tablature")
    def put_score_tablature(job_id: str, payload: TablatureChoiceRequest) -> dict:
        try:
            encoded = encode_tablature_request(payload.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        outcome = db.set_score_tablature_request(
            app_settings.database_path, job_id, encoded
        )
        if outcome == "missing":
            raise HTTPException(status_code=404, detail="Job not found")
        if outcome == "busy":
            raise HTTPException(
                status_code=409,
                detail="A score is being built; change tablature choices after it finishes.",
            )
        record = db.get_job(app_settings.database_path, job_id)
        return _tablature_choices(job_id, record or {})

    @app.get("/api/jobs/{job_id}/score/saved")
    def get_saved_score(
        job_id: str,
        include_measures: str | None = Query(None, alias="includeMeasures"),
        include_measure_timing: str | None = Query(None, alias="includeMeasureTiming"),
        view: str | None = Query(None),
    ) -> dict:
        include_measures_value = _strict_query_bool(
            include_measures,
            field="includeMeasures",
            default=False,
        )
        include_measure_timing_value = _strict_query_bool(
            include_measure_timing,
            field="includeMeasureTiming",
            default=False,
        )
        view_value = _score_view(view)
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        document = _load_saved_score_for_http(job_id, app_settings, record)
        shown, corrections = _score_view_document(app_settings, job_id, document, view_value)
        payload = _saved_score_payload(
            job_id,
            shown,
            record,
            include_measures=include_measures_value,
        )
        song = db.get_arrangement_song(app_settings.database_path, record.get("arrangement_id"))
        payload["name"] = {"title": score_title(record, song), "by": score_by(record, song)}
        payload["view"] = view_value
        payload["corrections"] = corrections
        still_doubtful = _doubtful_notes(shown, corrections, view_value)
        unsure_bars = _doubtful_chords(shown, corrections, view_value)
        payload["counts"] = {
            **payload["counts"],
            "doubtfulNotes": len(still_doubtful),
            "doubtfulChords": sum(len(chords) for chords in unsure_bars.values()),
        }
        if include_measures_value:
            # What was heard says where the music comes again, whatever was corrected since.
            for measure, again in zip(payload["measures"], repeats(document)):
                measure["sameMusic"] = again
        if corrections and view_value != "original" and include_measures_value:
            for measure in payload["measures"]:
                measure["doubtfulChords"] = unsure_bars.get(measure["measureIndex"], [])
                for note in measure["notes"]:
                    note["doubtful"] = note["id"] in still_doubtful
        if include_measure_timing_value:
            payload["measureTiming"] = [
                {key: measure[key] for key in ("measureIndex", "startSeconds", "endSeconds")}
                for measure in shown["measures"]
            ]
        return payload

    @app.get("/api/jobs/{job_id}/score/saved/download")
    def download_saved_score(
        job_id: str,
        format: str | None = Query(None),
        view: str | None = Query(None),
        part: str | None = Query(None),
        instrument: str | None = Query(None),
        doubtful: str | None = Query(None),
    ) -> Response:
        if doubtful not in (None, "grey") or (doubtful and format != "musicxml"):
            raise HTTPException(status_code=422, detail="Query parameter 'doubtful' can only be 'grey', for MusicXML.")
        if format not in _SCORE_DOWNLOADS:
            raise HTTPException(
                status_code=422,
                detail="Query parameter 'format' must be 'midi', 'musicxml', or 'json'.",
            )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        view_value = _score_view(view)
        document, _corrections = _score_view_document(
            app_settings,
            job_id,
            _load_saved_score_for_http(job_id, app_settings, record),
            view_value,
        )
        suffix, media_type = _SCORE_DOWNLOADS[format]
        song = db.get_arrangement_song(app_settings.database_path, record.get("arrangement_id"))
        title, details = score_title(record, song), []
        if part is not None:
            names = {item["id"]: item["name"] for item in _export_parts(job_id, document)}
            if format != "musicxml" or part not in names:
                raise HTTPException(
                    status_code=404,
                    detail="That part is not in this score, or only MusicXML parts are available.",
                )
            details.append(names[part].split(" (")[0] if instrument is None else names[part].removesuffix(" with TAB"))
        exported = None
        if instrument is not None:
            try:
                exported = part_for_instrument(document, part or "", instrument)
            except WrittenForError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            details.append(f"for {INSTRUMENTS[instrument].name}")
        if view_value == "original":
            details.append("original prediction")
        try:
            if format == "json":
                content = _public_score_document_bytes(document)
            elif format == "midi":
                content = score_to_midi_bytes(score_export_document(document), title=title)
            else:
                content = score_to_musicxml_text(
                    exported or score_export_document(document), only_part=part, title=title, by=score_by(record, song),
                    grey=_doubtful_notes(document, _corrections, view_value) if doubtful else (),
                    grey_chords=[
                        (index, chord["beat"])
                        for index, chords in _doubtful_chords(document, _corrections, view_value).items() for chord in chords
                    ] if doubtful else (),
                ).encode("utf-8")
        except (ScoreArtifactError, ScoreConstructionError):
            logging.exception("Saved score export failed for job %s", job_id)
            raise HTTPException(
                status_code=500,
                detail="The saved draft score could not be exported.",
            ) from None
        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Content-Disposition": content_disposition(file_name(title, suffix, *details)),
                "Cache-Control": "no-store",
                "X-PopEx-Score-Created-At": document["createdAt"],
                "X-PopEx-Correction-Revision": str(_corrections["revision"]),
                "X-PopEx-Score-View": view_value,
                # How many octaves from the recording the line was moved to suit the instrument.
                **({"X-PopEx-Octaves-Moved": str(exported["writtenFor"]["octave"])} if exported else {}),
            },
        )

    @app.get("/api/jobs/{job_id}/score/saved/audio")
    def play_saved_score(
        job_id: str,
        sound: str | None = Query(None),
        view: str | None = Query(None),
        part: str | None = Query(None),
        hear: str | None = Query(None),
    ) -> FileResponse:
        """The written notes as sound, in the recording's own time (docs/hear-the-score.md)."""
        # One part, or all but one, of the written notes or of the recording.
        if sound not in SCORE_SOUNDS and not (sound == "recording" and part is not None):
            raise HTTPException(
                status_code=422,
                detail="Query parameter 'sound' must be 'written', 'together' or 'count', or 'recording' with a part.",
            )
        if (part is None) != (hear is None) or (hear is not None and hear not in SCORE_HEAR) or (part and sound == "count"):
            raise HTTPException(
                status_code=422,
                detail="Query parameter 'part' needs 'hear' to be 'only' or 'without', and cannot be used with the count.",
            )
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        document, _corrections = _score_view_document(
            app_settings,
            job_id,
            _load_saved_score_for_http(job_id, app_settings, record),
            _score_view(view),
        )
        job_dir = app_settings.exports_dir / job_id
        if part is not None and part not in {item["id"] for item in _export_parts(job_id, document)}:
            raise HTTPException(status_code=404, detail="The score has no such part.")
        try:
            if sound == "recording":
                stem = stem_of_part(document, part)
                if stem is None:
                    raise HTTPException(status_code=404, detail="This part was not written from a separated stem.")
                stems = {
                    kind: _stem_artifact_or_http_error(job_id, kind, app_settings, record).path
                    for kind in (STEM_KINDS if hear == "without" else (stem,))
                }
                path = stems[stem] if hear == "only" else recording_without(stems, stem, job_dir)
            else:
                path = score_audio_file(document if part is None else one_part(document, part, hear), job_dir, sound)
        except (ScoreAudioError, OSError):
            logging.exception("The written notes could not be played for job %s", job_id)
            raise HTTPException(
                status_code=500,
                detail="This sound could not be made. The score and its downloads are unchanged.",
            ) from None
        return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "no-cache"})

    @app.get("/api/jobs/{job_id}/stems")
    def get_stems(job_id: str) -> dict:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        try:
            details = load_stem_details(job_id, app_settings, record)
        except StemArtifactError:
            logging.exception("Published stem details failed validation for job %s", job_id)
            raise HTTPException(
                status_code=500,
                detail="Published stem artifacts could not be validated.",
            ) from None
        if not details.available:
            raise HTTPException(
                status_code=404,
                detail="Published stem artifacts are unavailable.",
            )
        return details.payload()

    @app.get("/api/jobs/{job_id}/stems/{kind}/preview")
    def preview_stem(job_id: str, kind: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        artifact = _stem_artifact_or_http_error(
            job_id,
            kind,
            app_settings,
            record,
        )
        return FileResponse(artifact.path, media_type=artifact.media_type)

    @app.get("/api/jobs/{job_id}/stems/{kind}/download")
    def download_stem(job_id: str, kind: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")
        artifact = _stem_artifact_or_http_error(
            job_id,
            kind,
            app_settings,
            record,
        )
        return FileResponse(
            artifact.path,
            filename=artifact.download_name,
            media_type=artifact.media_type,
        )

    @app.get("/api/jobs/{job_id}/files/{file_name}")
    def download_file(job_id: str, file_name: str) -> FileResponse:
        record = db.get_job(app_settings.database_path, job_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Job not found")

        if file_name not in _persisted_artifact_names(record):
            raise HTTPException(status_code=404, detail="File not found")
        path = _resolve_job_file(app_settings, job_id, file_name)
        if not path.is_file():
            raise HTTPException(status_code=404, detail="File not found")

        download_name = path.name
        if (
            record.get("source_type") == "upload"
            and path.name == record.get("source_file_name")
            and record.get("original_filename")
        ):
            download_name = _safe_download_name(record["original_filename"])
        return FileResponse(
            path,
            filename=download_name,
            media_type=_media_type(path),
        )

    return app


def _run_url_job(
    job_id: str,
    source_url: str,
    settings: Settings,
    processor: UrlProcessor,
    analysis_processor: AnalysisProcessor,
) -> None:
    db.update_job(
        settings.database_path,
        job_id,
        status="processing",
        stage="validating",
        progress=1,
        message="Validating source URL.",
        preparation_status="processing",
        error=None,
    )
    _execute_processor(
        job_id,
        settings,
        lambda stage_callback, progress_callback: processor(
            job_id,
            source_url,
            settings,
            stage_callback,
            progress_callback,
        ),
        analysis_processor,
    )


def _run_upload_job(
    job_id: str,
    source_file_name: str,
    original_filename: str,
    settings: Settings,
    processor: UploadProcessor,
    analysis_processor: AnalysisProcessor,
) -> None:
    _execute_processor(
        job_id,
        settings,
        lambda stage_callback, progress_callback: processor(
            job_id,
            source_file_name,
            original_filename,
            settings,
            stage_callback,
            progress_callback,
        ),
        analysis_processor,
    )


def _execute_processor(
    job_id: str,
    settings: Settings,
    execute: Callable[
        [Callable[[str, str, float], None], Callable[[float], None]],
        MediaResult,
    ],
    analysis_processor: AnalysisProcessor,
) -> None:
    def map_preparation_progress(progress: float) -> float:
        if not settings.audio_analysis_enabled:
            return progress
        return progress * PREPARATION_PROGRESS_LIMIT / 100.0

    def update_stage(stage: str, message: str, progress: float) -> None:
        db.update_job(
            settings.database_path,
            job_id,
            status="processing",
            stage=stage,
            message=message,
            progress=round(
                max(0.0, min(100.0, map_preparation_progress(progress))),
                1,
            ),
            preparation_status="processing",
            error=None,
        )

    def update_progress(progress: float) -> None:
        db.update_job(
            settings.database_path,
            job_id,
            progress=round(
                max(0.0, min(100.0, map_preparation_progress(progress))),
                1,
            ),
        )

    try:
        result = execute(update_stage, update_progress)
    except MediaProcessingError as exc:
        db.update_job(
            settings.database_path,
            job_id,
            status="failed",
            stage="failed",
            message="Media preparation failed.",
            preparation_status="failed",
            error=str(exc),
        )
        return
    except Exception:
        logging.exception("Unexpected media processing failure for job %s", job_id)
        db.update_job(
            settings.database_path,
            job_id,
            status="failed",
            stage="failed",
            message="Media preparation failed.",
            preparation_status="failed",
            error="Unexpected processing failure. Check server logs.",
        )
        return

    analysis_enabled = settings.audio_analysis_enabled
    db.update_job(
        settings.database_path,
        job_id,
        status="processing" if analysis_enabled else "completed",
        stage="analyzing_audio" if analysis_enabled else "completed",
        progress=PREPARATION_PROGRESS_LIMIT if analysis_enabled else 100,
        message=(
            "Analyzing timing."
            if analysis_enabled
            else "Source and analysis audio are ready."
        ),
        title=(db.get_job(settings.database_path, job_id) or {}).get("title") or result.title,  # a name given meanwhile stays
        uploader=result.uploader,
        duration_seconds=result.duration_seconds,
        source_format=result.source_format,
        sample_rate=result.sample_rate,
        channel_count=result.channel_count,
        source_file_name=result.source_file_name,
        normalized_file_name=result.normalized_file_name,
        metadata_file_name="metadata.json",
        preparation_status="completed",
        error=None,
        analysis_status="processing" if analysis_enabled else "not_started",
        analysis_version=(
            settings.audio_analysis_version if analysis_enabled else None
        ),
        analysis_error=None,
    )
    if analysis_enabled:
        _run_analysis_job(job_id, settings, analysis_processor)


def _run_analysis_job(
    job_id: str,
    settings: Settings,
    processor: AnalysisProcessor,
) -> None:
    def update_stage(stage: str, message: str, progress: float) -> None:
        db.update_job(
            settings.database_path,
            job_id,
            status="processing",
            stage=stage,
            progress=round(max(65.0, min(99.0, progress)), 1),
            message=message,
            preparation_status="completed",
            error=None,
            analysis_status="processing",
            analysis_error=None,
        )

    try:
        result = processor(job_id, settings, update_stage)
    except (AudioAnalysisError, MediaProcessingError) as exc:
        _record_analysis_failure(settings, job_id, str(exc))
    except Exception:
        logging.exception("Unexpected audio analysis failure for job %s", job_id)
        _record_analysis_failure(
            settings,
            job_id,
            "Unexpected audio analysis failure. Check server logs.",
        )
    else:
        db.update_job(
            settings.database_path,
            job_id,
            status="completed",
            stage="completed",
            progress=100,
            message="Audio analysis complete.",
            preparation_status="completed",
            error=None,
            analysis_status="completed",
            analysis_version=result.analysis_version,
            tempo_bpm=result.tempo_bpm,
            tempo_confidence=result.tempo_confidence,
            key_symbol=result.key_symbol,
            key_confidence=result.key_confidence,
            analysis_json_file_name=result.analysis_json_file_name,
            analyzed_at=result.analyzed_at,
            analysis_error=None,
        )


def _run_transcription_job(
    job_id: str,
    settings: Settings,
    processor: TranscriptionProcessor,
) -> None:
    last_progress = 1.0

    def update_stage(stage: str, message: str, progress: float) -> None:
        nonlocal last_progress
        try:
            numeric_progress = float(progress)
        except (TypeError, ValueError):
            numeric_progress = last_progress
        numeric_progress = max(last_progress, min(99.0, max(1.0, numeric_progress)))
        last_progress = round(numeric_progress, 1)
        db.update_job(
            settings.database_path,
            job_id,
            transcription_status="processing",
            transcription_stage=stage,
            transcription_progress=last_progress,
            transcription_message=message,
            transcription_error=None,
        )

    try:
        result = processor(job_id, settings, update_stage)
    except TranscriptionPipelineError as exc:
        _record_transcription_failure(
            settings,
            job_id,
            _safe_transcription_error(str(exc), settings),
            progress=last_progress,
        )
    except Exception:
        logging.exception("Unexpected raw transcription failure for job %s", job_id)
        _record_transcription_failure(
            settings,
            job_id,
            "Unexpected raw transcription failure. Check server logs.",
            progress=last_progress,
        )
    else:
        if (
            not isinstance(result, TranscriptionPipelineResult)
            or result.artifact_file_name != RAW_TRANSCRIPTION_RELATIVE_PATH
            or not isinstance(result.transcription_version, str)
            or not result.transcription_version
            or not isinstance(result.transcribed_at, str)
            or not result.transcribed_at
            or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in (
                    result.pitched_event_count,
                    result.percussion_event_count,
                    result.aligned_event_count,
                )
            )
        ):
            logging.error("Transcription processor returned an invalid result for %s", job_id)
            _record_transcription_failure(
                settings,
                job_id,
                "Raw transcription returned an invalid result.",
                progress=last_progress,
            )
            return
        db.update_job(
            settings.database_path,
            job_id,
            transcription_status="completed",
            transcription_stage="completed",
            transcription_progress=100,
            transcription_message="Raw transcription complete.",
            transcription_version=result.transcription_version,
            transcription_artifact_file_name=result.artifact_file_name,
            transcribed_at=result.transcribed_at,
            pitched_event_count=result.pitched_event_count,
            percussion_event_count=result.percussion_event_count,
            aligned_event_count=result.aligned_event_count,
            transcription_error=None,
        )


def _record_transcription_failure(
    settings: Settings,
    job_id: str,
    error: str,
    *,
    progress: float,
) -> None:
    db.update_job(
        settings.database_path,
        job_id,
        transcription_status="failed",
        transcription_stage="failed",
        transcription_progress=round(max(1.0, min(99.0, progress)), 1),
        transcription_message=(
            "Raw transcription stopped; prepared audio and any previous result remain available."
        ),
        transcription_error=error,
    )


def _safe_transcription_error(value: str, settings: Settings) -> str:
    text = str(value)
    lowered = text.lower()
    if "traceback (most recent call last)" in lowered or "stack trace" in lowered:
        return "Raw transcription failed."
    try:
        cleaned = friendly_error(text, settings=settings)
    except (OSError, RuntimeError, ValueError):
        return "Raw transcription failed."
    cleaned = re.sub(r"(?i)\b(?:https?|file)://[^\s]+", "<external location>", cleaned)
    cleaned = re.sub(
        r"(?i)\b(?:token|password|secret|api[_-]?key|authorization|bearer)"
        r"\s*(?:=|:)?\s*[^\s,;]+",
        "<redacted>",
        cleaned,
    )
    cleaned = re.sub(r"(?i)0x[0-9a-f]{6,}", "<address>", cleaned)
    cleaned = " ".join(cleaned.replace("\x00", "").split()).strip()
    if not cleaned:
        return "Raw transcription failed."
    return cleaned[:500]


def _run_interpretation_job(
    job_id: str,
    settings: Settings,
    processor: InterpretationProcessor,
) -> None:
    last_progress = 1.0

    def update_stage(stage: str, message: str, progress: float) -> None:
        nonlocal last_progress
        try:
            numeric_progress = float(progress)
        except (TypeError, ValueError):
            numeric_progress = last_progress
        numeric_progress = max(last_progress, min(99.0, max(1.0, numeric_progress)))
        last_progress = round(numeric_progress, 1)
        db.update_job(
            settings.database_path,
            job_id,
            interpretation_status="processing",
            interpretation_stage=stage,
            interpretation_progress=last_progress,
            interpretation_message=message,
            interpretation_error=None,
        )

    try:
        result = processor(job_id, settings, update_stage)
    except InterpretationPipelineError as exc:
        _record_interpretation_failure(
            settings,
            job_id,
            _safe_interpretation_error(str(exc), settings),
            progress=last_progress,
        )
    except Exception:
        logging.exception("Unexpected editable interpretation failure for job %s", job_id)
        _record_interpretation_failure(
            settings,
            job_id,
            "Unexpected editable interpretation failure. Check server logs.",
            progress=last_progress,
        )
    else:
        counts = (
            result.part_count if isinstance(result, InterpretationPipelineResult) else None,
            result.phrase_count if isinstance(result, InterpretationPipelineResult) else None,
            result.pitched_item_count if isinstance(result, InterpretationPipelineResult) else None,
            result.percussion_item_count if isinstance(result, InterpretationPipelineResult) else None,
            result.warning_count if isinstance(result, InterpretationPipelineResult) else None,
        )
        if (
            not isinstance(result, InterpretationPipelineResult)
            or result.draft_file_name != INTERPRETATION_DRAFT_RELATIVE_PATH
            or not isinstance(result.version, str)
            or not result.version
            or not isinstance(result.created_at, str)
            or not result.created_at
            or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in counts
            )
            or not isinstance(result.warnings, tuple)
            or result.warning_count != len(result.warnings)
        ):
            logging.error("Interpretation processor returned an invalid result for %s", job_id)
            _record_interpretation_failure(
                settings,
                job_id,
                "Editable interpretation returned an invalid result.",
                progress=last_progress,
            )
            return
        db.update_job(
            settings.database_path,
            job_id,
            interpretation_status="completed",
            interpretation_stage="completed",
            interpretation_progress=100,
            interpretation_message="Editable interpretation complete.",
            interpretation_version=result.version,
            interpretation_artifact_file_name=result.draft_file_name,
            interpreted_at=result.created_at,
            interpretation_part_count=result.part_count,
            interpretation_phrase_count=result.phrase_count,
            interpretation_pitched_item_count=result.pitched_item_count,
            interpretation_percussion_item_count=result.percussion_item_count,
            interpretation_warning_count=result.warning_count,
            interpretation_error=None,
        )


def _record_interpretation_failure(
    settings: Settings,
    job_id: str,
    error: str,
    *,
    progress: float,
) -> None:
    db.update_job(
        settings.database_path,
        job_id,
        interpretation_status="failed",
        interpretation_stage="failed",
        interpretation_progress=round(max(1.0, min(99.0, progress)), 1),
        interpretation_message=(
            "Editable interpretation stopped; raw transcription and any previous draft remain available."
        ),
        interpretation_error=error,
    )


def _safe_interpretation_error(value: str, settings: Settings) -> str:
    text = str(value)
    lowered = text.lower()
    if "traceback (most recent call last)" in lowered or "stack trace" in lowered:
        return "Editable interpretation failed."
    try:
        cleaned = friendly_error(text, settings=settings)
    except (OSError, RuntimeError, ValueError):
        return "Editable interpretation failed."
    cleaned = re.sub(r"(?i)\b(?:https?|file)://[^\s]+", "<external location>", cleaned)
    cleaned = re.sub(
        r"(?i)\b(?:token|password|secret|api[_-]?key|authorization|bearer)"
        r"\s*(?:=|:)?\s*[^\s,;]+",
        "<redacted>",
        cleaned,
    )
    cleaned = re.sub(r"(?i)0x[0-9a-f]{6,}", "<address>", cleaned)
    cleaned = " ".join(cleaned.replace("\x00", "").split()).strip()
    if not cleaned:
        return "Editable interpretation failed."
    return cleaned[:500]


def _harmony_attempt_is_active(
    record: dict[str, Any] | None,
    attempt_id: str | None,
) -> bool:
    return (
        record is not None
        and record.get("harmony_status") == "processing"
        and record.get("harmony_attempt_id") == attempt_id
    )


def _harmony_protection_state(
    record: dict[str, Any] | None,
) -> tuple[str, str | None, str | None] | None:
    if record is None:
        return None
    status = record.get("harmony_status")
    durable = record.get("harmony_artifact_file_name")
    active = record.get("harmony_attempt_id")
    if not isinstance(status, str) or status not in {
        "not_started",
        "processing",
        "completed",
        "failed",
    }:
        return None
    if durable is not None and not _is_harmony_artifact_file_name(durable):
        return None
    if active is not None:
        try:
            harmony_attempt_artifact_file_name(active)
        except HarmonyArtifactError:
            return None
    if status != "processing" and active is not None:
        return None
    return status, durable, active


def _run_harmony_job(
    job_id: str,
    settings: Settings,
    processor: HarmonyProcessor,
    attempt_id: str | None = None,
) -> None:
    try:
        expected_artifact_file_name = harmony_attempt_artifact_file_name(attempt_id)
    except HarmonyArtifactError:
        logging.error(
            "Harmony worker received an invalid attempt identity for job %s",
            job_id,
        )
        return
    try:
        started = db.start_harmony_attempt(
            settings.database_path,
            job_id,
            attempt_id=attempt_id,
        )
    except ValueError:
        logging.error(
            "Harmony worker received an invalid attempt identity for job %s",
            job_id,
        )
        return
    if not started:
        return
    last_progress = 2.0
    current_before_processor = db.get_job(settings.database_path, job_id)
    if not _harmony_attempt_is_active(current_before_processor, attempt_id):
        return

    def read_protection_state() -> tuple[str, str | None, str | None] | None:
        return _harmony_protection_state(
            db.get_job(settings.database_path, job_id)
        )

    def cleanup_lease():
        return db.harmony_cleanup_lease(
            settings.database_path,
            job_id,
            status="processing",
            durable_artifact_file_name=current_before_processor.get(
                "harmony_artifact_file_name"
            ),
            active_attempt_id=attempt_id,
        )

    try:
        reconcile_harmony_attempt_artifacts(
            job_id,
            settings,
            durable_artifact_file_name=current_before_processor.get(
                "harmony_artifact_file_name"
            ),
            active_attempt_id=attempt_id,
            protection_state_reader=read_protection_state,
            cleanup_lease=cleanup_lease,
        )
    except HarmonyArtifactError:
        logging.exception(
            "Harmony attempt artifact reconciliation failed for job %s",
            job_id,
        )
        _record_harmony_failure(
            settings,
            job_id,
            "Harmony attempt artifacts could not be reconciled safely.",
            attempt_id=attempt_id,
        )
        return
    if not _harmony_attempt_is_active(
        db.get_job(settings.database_path, job_id),
        attempt_id,
    ):
        return

    def update_stage(stage: str, message: str, progress: float) -> None:
        nonlocal last_progress
        try:
            numeric_progress = float(progress)
        except (TypeError, ValueError):
            numeric_progress = last_progress
        numeric_progress = max(
            last_progress,
            min(99.0, max(1.0, numeric_progress)),
        )
        next_progress = round(numeric_progress, 1)
        updated = db.update_harmony_progress(
            settings.database_path,
            job_id,
            stage=stage,
            progress=next_progress,
            message=message,
            attempt_id=attempt_id,
        )
        if not updated:
            raise HarmonyPipelineError(
                "Harmonic-context attempt is no longer active."
            )
        last_progress = next_progress

    try:
        with harmony_artifact_scope(expected_artifact_file_name):
            result = processor(
                job_id,
                settings,
                update_stage,
                attempt_id=attempt_id,
            )
    except HarmonyPipelineError as exc:
        failed = _record_harmony_failure(
            settings,
            job_id,
            _safe_harmony_error(str(exc), settings),
            attempt_id=attempt_id,
        )
        if failed and attempt_id is not None:
            _cleanup_harmony_artifact(
                settings,
                job_id,
                expected_artifact_file_name,
            )
    except Exception:
        logging.exception(
            "Unexpected harmonic-context failure for job %s",
            job_id,
        )
        failed = _record_harmony_failure(
            settings,
            job_id,
            "Unexpected harmonic-context failure. Check server logs.",
            attempt_id=attempt_id,
        )
        if failed and attempt_id is not None:
            _cleanup_harmony_artifact(
                settings,
                job_id,
                expected_artifact_file_name,
            )
    else:
        if not _validate_harmony_processor_result(
            job_id,
            settings,
            result,
            attempt_id=attempt_id,
        ):
            logging.error(
                "Harmony processor returned an invalid result for %s",
                job_id,
            )
            failed = _record_harmony_failure(
                settings,
                job_id,
                "Harmonic context returned an invalid result.",
                attempt_id=attempt_id,
            )
            if failed and attempt_id is not None:
                _cleanup_harmony_artifact(
                    settings,
                    job_id,
                    expected_artifact_file_name,
                )
            return
        current = db.get_job(settings.database_path, job_id)
        raw_transcription = (
            _load_matching_raw_transcription_for_harmony(
                job_id,
                settings,
                current,
            )
            if current is not None
            else None
        )
        if (
            raw_transcription is None
            or result.payload.get("rawEvidence")
            != harmony_raw_evidence(raw_transcription)
        ):
            logging.warning(
                "Discarded stale harmonic-context result for job %s",
                job_id,
            )
            failed = _record_harmony_failure(
                settings,
                job_id,
                "Harmonic-context source changed during processing.",
                attempt_id=attempt_id,
            )
            if failed and attempt_id is not None:
                _cleanup_harmony_artifact(
                    settings,
                    job_id,
                    expected_artifact_file_name,
                )
            return
        previous_artifact_file_name = (
            current.get("harmony_artifact_file_name")
            if current is not None
            else None
        )
        completed = db.complete_harmony_attempt(
            settings.database_path,
            job_id,
            harmony_version=result.version,
            artifact_file_name=result.artifact_file_name,
            harmonized_at=result.created_at,
            event_count=result.event_count,
            segment_count=result.segment_count,
            resolved_segment_count=result.resolved_segment_count,
            unresolved_segment_count=result.unresolved_segment_count,
            unresolved_event_count=result.unresolved_event_count,
            warning_count=result.warning_count,
            used_interpretation_context=result.used_interpretation_context,
            attempt_id=attempt_id,
        )
        if not completed:
            logging.warning(
                "Discarded stale harmonic-context completion for job %s",
                job_id,
            )
            return
        if (
            isinstance(previous_artifact_file_name, str)
            and previous_artifact_file_name != result.artifact_file_name
            and _is_harmony_artifact_file_name(previous_artifact_file_name)
        ):
            _cleanup_harmony_artifact(
                settings,
                job_id,
                previous_artifact_file_name,
            )


def _validate_harmony_processor_result(
    job_id: str,
    settings: Settings,
    result: object,
    *,
    attempt_id: str | None,
) -> bool:
    if not isinstance(result, HarmonyPipelineResult):
        return False
    try:
        expected_artifact_file_name = (
            HARMONY_ARTIFACT_RELATIVE_PATH
            if attempt_id is None
            else harmony_attempt_artifact_file_name(attempt_id)
        )
    except HarmonyArtifactError:
        return False
    counts = (
        result.event_count,
        result.segment_count,
        result.resolved_segment_count,
        result.unresolved_segment_count,
        result.unresolved_event_count,
        result.warning_count,
    )
    if (
        result.artifact_file_name != expected_artifact_file_name
        or not isinstance(result.version, str)
        or not result.version
        or not isinstance(result.created_at, str)
        or not result.created_at
        or any(
            isinstance(value, bool) or not isinstance(value, int) or value < 0
            for value in counts
        )
        or result.segment_count
        != result.resolved_segment_count + result.unresolved_segment_count
        or result.unresolved_event_count > result.event_count
        or type(result.used_interpretation_context) is not bool
        or (
            result.used_interpretation_context
            and (
                not isinstance(result.interpretation_version, str)
                or not result.interpretation_version
            )
        )
        or (
            not result.used_interpretation_context
            and result.interpretation_version is not None
        )
        or not isinstance(result.warnings, tuple)
        or result.warning_count != len(result.warnings)
        or not isinstance(result.payload, dict)
    ):
        return False
    try:
        artifact = load_harmony_artifact(
            job_id,
            settings,
            artifact_file_name=expected_artifact_file_name,
        )
    except HarmonyArtifactError:
        return False
    if artifact is None or artifact != result.payload:
        return False
    diagnostics = artifact.get("diagnostics")
    if not isinstance(diagnostics, dict):
        return False
    expected_counts = {
        "eventCount": result.event_count,
        "segmentCount": result.segment_count,
        "resolvedSegmentCount": result.resolved_segment_count,
        "unresolvedSegmentCount": result.unresolved_segment_count,
        "unresolvedEventCount": result.unresolved_event_count,
    }
    if (
        artifact.get("harmonyVersion") != result.version
        or artifact.get("createdAt") != result.created_at
        or any(diagnostics.get(name) != value for name, value in expected_counts.items())
        or tuple(artifact.get("warnings", ())) != result.warnings
        or ("sourceInterpretation" in artifact)
        != result.used_interpretation_context
    ):
        return False
    if result.used_interpretation_context:
        source = artifact.get("sourceInterpretation")
        if (
            not isinstance(source, dict)
            or source.get("draftVersion") != result.interpretation_version
        ):
            return False
    return True


def _cleanup_harmony_artifact(
    settings: Settings,
    job_id: str,
    artifact_file_name: str,
) -> None:
    def authorize_cleanup() -> None:
        state = _harmony_protection_state(
            db.get_job(settings.database_path, job_id)
        )
        if state is None:
            raise HarmonyArtifactError(
                "Harmony cleanup state could not be verified."
            )
        status, durable_artifact_file_name, active_attempt_id = state
        if durable_artifact_file_name == artifact_file_name:
            raise HarmonyArtifactError(
                "The durable harmony artifact cannot be removed."
            )
        if status == "processing":
            try:
                active_artifact_file_name = (
                    HARMONY_ARTIFACT_RELATIVE_PATH
                    if active_attempt_id is None
                    else harmony_attempt_artifact_file_name(active_attempt_id)
                )
            except HarmonyArtifactError as exc:
                raise HarmonyArtifactError(
                    "Harmony cleanup state could not be verified."
                ) from exc
            if active_artifact_file_name == artifact_file_name:
                raise HarmonyArtifactError(
                    "The active harmony artifact cannot be removed."
                )

    try:
        authorize_cleanup()
        remove_harmony_artifact(
            job_id,
            settings,
            artifact_file_name=artifact_file_name,
            cleanup_authorizer=authorize_cleanup,
        )
    except HarmonyArtifactError:
        logging.warning(
            "Could not clean a non-durable harmony artifact for job %s",
            job_id,
        )


def _record_harmony_failure(
    settings: Settings,
    job_id: str,
    error: str,
    *,
    attempt_id: str | None = None,
) -> bool:
    return db.fail_harmony_attempt(
        settings.database_path,
        job_id,
        error=error,
        attempt_id=attempt_id,
    )


def _safe_harmony_error(value: str, settings: Settings) -> str:
    text = str(value)
    lowered = text.lower()
    if "traceback (most recent call last)" in lowered or "stack trace" in lowered:
        return "Harmony processing failed."
    try:
        cleaned = friendly_error(text, settings=settings)
    except (OSError, RuntimeError, ValueError):
        return "Harmony processing failed."
    cleaned = re.sub(
        r"(?i)\b(?:https?|file)://[^\s]+",
        "<external location>",
        cleaned,
    )
    cleaned = re.sub(
        r"(?i)\b(?:token|password|secret|api[_-]?key|authorization|bearer)"
        r"\s*(?:=|:)?\s*[^\s,;]+",
        "<redacted>",
        cleaned,
    )
    cleaned = re.sub(r"(?i)0x[0-9a-f]{6,}", "<address>", cleaned)
    cleaned = " ".join(cleaned.replace("\x00", "").split()).strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned:
        return "Harmony processing failed."
    return cleaned[:500]


def _record_analysis_failure(
    settings: Settings,
    job_id: str,
    error: str,
) -> None:
    db.update_job(
        settings.database_path,
        job_id,
        status="completed",
        stage="completed",
        progress=ANALYSIS_FAILURE_PROGRESS,
        message=(
            "Source preparation is complete; audio analysis could not be completed."
        ),
        preparation_status="completed",
        error=None,
        analysis_status="failed",
        analysis_error=error,
    )


def _validate_source_url(
    source_url: str,
    allowed_hosts: tuple[str, ...],
) -> None:
    parsed = urlparse(source_url)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"}:
        raise HTTPException(
            status_code=422,
            detail="Only HTTP(S) URLs are supported",
        )
    if parsed.username or parsed.password:
        raise HTTPException(
            status_code=422,
            detail="URLs containing credentials are rejected",
        )
    allowed = any(
        hostname == allowed_host or hostname.endswith(f".{allowed_host}")
        for allowed_host in allowed_hosts
    )
    if not allowed:
        raise HTTPException(
            status_code=422,
            detail=f"Source host '{hostname or 'unknown'}' is not allowed",
        )


def _serialize_job(
    job: dict,
    settings: Settings,
    separation_service: SeparationService | None = None,
    draft_progress: dict[str, Any] | None = None,
) -> dict:
    payload = {
        key: value
        for key, value in job.items()
        if key not in _INTERNAL_SEPARATION_FIELDS
        and key not in _INTERNAL_TRANSCRIPTION_FIELDS
        and key not in _INTERNAL_INTERPRETATION_FIELDS
        and key not in _INTERNAL_HARMONY_FIELDS
        and key not in _INTERNAL_SCORE_FIELDS
        and key not in _VERSION_FIELDS
    }
    payload["version"] = {
        "arrangementId": job.get("arrangement_id"),
        "label": job.get("version_label"),
        "kind": job.get("version_kind"),
        "url": f"/api/jobs/{job['id']}/version",
    }
    payload["files"] = []
    job_dir = settings.exports_dir / job["id"]
    allowed_names = _persisted_artifact_names(job)
    if job_dir.is_dir():
        payload["files"] = [
            _serialize_file(job, path)
            for path in sorted(job_dir.iterdir())
            if path.is_file() and path.name in allowed_names
        ]
    payload["preparation"] = {
        "status": job.get("preparation_status") or "pending",
        "sourceAvailable": bool(
            job.get("source_file_name") in allowed_names
            and (job_dir / str(job.get("source_file_name"))).is_file()
        ),
        "analysisAudioAvailable": bool(
            job.get("normalized_file_name") in allowed_names
            and (job_dir / str(job.get("normalized_file_name"))).is_file()
        ),
    }
    payload["analysis"] = {
        "status": job.get("analysis_status") or "not_started",
        "version": job.get("analysis_version"),
        **_analysis_summary(job),
        "endpoint": f"/api/jobs/{job['id']}/analysis",
        "download_url": (
            f"/api/jobs/{job['id']}/analysis/download"
            if job.get("analysis_json_file_name")
            == ANALYSIS_JSON_RELATIVE_PATH
            else None
        ),
        "error": job.get("analysis_error"),
    }
    if separation_service is not None:
        separation = separation_service.serialize_job(job)
        if separation is not None:
            payload["separation"] = separation
    transcription = _serialize_transcription(job)
    if transcription is not None:
        payload["transcription"] = transcription
    interpretation = _serialize_interpretation(job)
    if interpretation is not None:
        payload["interpretation"] = interpretation
    harmony = _serialize_harmony(job)
    if harmony is not None:
        payload["harmony"] = harmony
    score = _serialize_score(job)
    if score is not None:
        payload["score"] = score
    draft = _serialize_draft(job, draft_progress)
    if draft is not None:
        payload["draft"] = draft
    return payload


def _later(first: Any, second: Any) -> bool:
    """True when ISO timestamp ``first`` is later than ``second``."""
    return isinstance(first, str) and isinstance(second, str) and first > second


def _transcription_out_of_date(record: Mapping[str, Any]) -> bool:
    """Saved notes come from an older detector, or stems arrived after them."""
    return record.get("transcription_version") != TRANSCRIPTION_VERSION or (
        record.get("separation_status") == "completed"
        and _later(record.get("separated_at"), record.get("transcribed_at"))
    )


def _interpretation_out_of_date(record: Mapping[str, Any]) -> bool:
    return _later(record.get("transcribed_at"), record.get("interpreted_at"))


def _harmony_out_of_date(record: Mapping[str, Any]) -> bool:
    source = record.get("harmony_source_transcribed_at")
    return isinstance(source, str) and source != record.get("transcribed_at")


_DRAFT_STAGE_FIELDS = (
    "analysis_status",
    "separation_status",
    "transcription_status",
    "interpretation_status",
    "harmony_status",
    "score_status",
)


def _nothing_to_draft(job: Mapping[str, Any]) -> str | None:
    """Why no draft can come of this recording, however often it is tried."""
    if job.get("analysis_status") != "failed" or job.get("analysis_error") != SILENT_AUDIO:
        return None
    return (
        "PopEx hears no sound in this recording, or hardly any, so there is nothing to write down. "
        "Check that the file plays and that the right input was recorded, then add it again."
    )


def _serialize_draft(job: dict, progress: dict[str, Any] | None) -> dict[str, Any] | None:
    """State of the one-action draft for a recording."""
    if job.get("preparation_status") == "failed":
        return None
    job_id = job["id"]
    running = bool(progress and progress["state"] in {"waiting", "running"})
    busy = any(job.get(field) == "processing" for field in _DRAFT_STAGE_FIELDS[1:])
    nothing = _nothing_to_draft(job)
    return {
        "startUrl": f"/api/jobs/{job_id}/draft",
        "canStart": not running and not busy and nothing is None,
        "nothingToDraft": nothing,
        "running": running,
        "progress": progress,
    }


def _serialize_transcription(job: dict) -> dict[str, Any] | None:
    status_value = job.get("transcription_status")
    status = status_value if isinstance(status_value, str) and status_value else "not_started"
    should_expose = (
        job.get("analysis_status") == "completed"
        or status != "not_started"
        or job.get("transcription_artifact_file_name") is not None
    )
    if not should_expose:
        return None
    job_id = job["id"]
    available = (
        job.get("transcription_artifact_file_name")
        == RAW_TRANSCRIPTION_RELATIVE_PATH
    )
    ready = (
        job.get("preparation_status") == "completed"
        and job.get("analysis_status") == "completed"
    )
    return {
        "enabled": True,
        "status": status,
        "stage": job.get("transcription_stage") or "not_started",
        "progress": _safe_progress(job.get("transcription_progress")),
        "message": job.get("transcription_message"),
        "version": job.get("transcription_version"),
        "available": available,
        "counts": {
            "pitched": _safe_count(job.get("pitched_event_count")),
            "percussion": _safe_count(job.get("percussion_event_count")),
            "aligned": _safe_count(job.get("aligned_event_count")),
        },
        "canStart": ready and status in {"not_started", "failed"},
        "startUrl": f"/api/jobs/{job_id}/transcribe",
        "detailsUrl": f"/api/jobs/{job_id}/transcription?includeEvents=false",
        "downloadUrl": (
            f"/api/jobs/{job_id}/transcription/download" if available else None
        ),
        "error": job.get("transcription_error"),
    }


def _serialize_interpretation(job: dict) -> dict[str, Any] | None:
    status_value = job.get("interpretation_status")
    status = status_value if isinstance(status_value, str) and status_value else "not_started"
    should_expose = (
        job.get("transcription_status") == "completed"
        or status != "not_started"
        or job.get("interpretation_artifact_file_name") is not None
    )
    if not should_expose:
        return None
    job_id = job["id"]
    available = (
        job.get("interpretation_artifact_file_name")
        == INTERPRETATION_DRAFT_RELATIVE_PATH
    )
    ready = (
        job.get("transcription_status") == "completed"
        and job.get("transcription_artifact_file_name")
        == RAW_TRANSCRIPTION_RELATIVE_PATH
    )
    return {
        "enabled": True,
        "status": status,
        "stage": job.get("interpretation_stage") or "not_started",
        "progress": _safe_progress(job.get("interpretation_progress")),
        "message": job.get("interpretation_message"),
        "version": job.get("interpretation_version"),
        "available": available,
        "counts": {
            "parts": _safe_count(job.get("interpretation_part_count")),
            "phrases": _safe_count(job.get("interpretation_phrase_count")),
            "pitched": _safe_count(job.get("interpretation_pitched_item_count")),
            "percussion": _safe_count(job.get("interpretation_percussion_item_count")),
            "warnings": _safe_count(job.get("interpretation_warning_count")),
        },
        "canStart": ready and status in {"not_started", "failed"},
        "canReinterpret": ready and status == "completed",
        "startUrl": f"/api/jobs/{job_id}/interpret",
        "detailsUrl": f"/api/jobs/{job_id}/interpretation?includeItems=false",
        "fullDetailsUrl": f"/api/jobs/{job_id}/interpretation?includeItems=true",
        "downloadUrl": (
            f"/api/jobs/{job_id}/interpretation/download" if available else None
        ),
        "error": job.get("interpretation_error"),
    }


def _serialize_harmony(job: dict) -> dict[str, Any] | None:
    status_value = job.get("harmony_status")
    status = (
        status_value
        if isinstance(status_value, str) and status_value
        else "not_started"
    )
    should_expose = (
        job.get("transcription_status") == "completed"
        or status != "not_started"
        or job.get("harmony_artifact_file_name") is not None
    )
    if not should_expose:
        return None
    job_id = job["id"]
    available = _is_harmony_artifact_file_name(
        job.get("harmony_artifact_file_name")
    )
    ready = (
        job.get("analysis_status") == "completed"
        and job.get("analysis_json_file_name")
        == ANALYSIS_JSON_RELATIVE_PATH
        and job.get("transcription_status") == "completed"
        and job.get("transcription_artifact_file_name")
        == RAW_TRANSCRIPTION_RELATIVE_PATH
    )
    context_value = job.get("harmony_used_interpretation_context")
    used_context = (
        bool(context_value)
        if type(context_value) is int and context_value in {0, 1}
        else None
    )
    return {
        "enabled": True,
        "status": status,
        "stage": job.get("harmony_stage") or "not_started",
        "progress": _safe_progress(job.get("harmony_progress")),
        "message": job.get("harmony_message"),
        "attemptVersion": job.get("harmony_attempt_version"),
        "version": job.get("harmony_version"),
        "createdAt": job.get("harmonized_at"),
        "available": available,
        "counts": {
            "events": _safe_count(job.get("harmony_event_count")),
            "segments": _safe_count(job.get("harmony_segment_count")),
            "resolved": _safe_count(
                job.get("harmony_resolved_segment_count")
            ),
            "unresolved": _safe_count(
                job.get("harmony_unresolved_segment_count")
            ),
            "unresolvedEvents": _safe_count(
                job.get("harmony_unresolved_event_count")
            ),
            "warnings": _safe_count(job.get("harmony_warning_count")),
        },
        "usedInterpretationContext": used_context,
        "canStart": ready and status in {"not_started", "failed"},
        "canReharmonize": ready and status == "completed",
        "startUrl": f"/api/jobs/{job_id}/harmonize",
        "detailsUrl": f"/api/jobs/{job_id}/harmony?includeSegments=false",
        "fullDetailsUrl": f"/api/jobs/{job_id}/harmony?includeSegments=true",
        "downloadUrl": (
            f"/api/jobs/{job_id}/harmony/download" if available else None
        ),
        "error": job.get("harmony_error"),
    }


def _strict_query_bool(value: str | None, *, field: str, default: bool) -> bool:
    if value is None:
        return default
    if value == "true":
        return True
    if value == "false":
        return False
    raise HTTPException(
        status_code=422,
        detail=f"{field} must be true or false.",
    )


def _safe_progress(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    number = float(value)
    if not math.isfinite(number):
        return 0.0
    return round(max(0.0, min(100.0, number)), 1)


def _safe_count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


def _analysis_summary(job: dict) -> dict:
    return {
        "tempoBpm": job.get("tempo_bpm"),
        "tempoConfidence": job.get("tempo_confidence"),
        "keySymbol": job.get("key_symbol"),
        "keyConfidence": job.get("key_confidence"),
        "analyzedAt": job.get("analyzed_at"),
    }


def _persisted_artifact_names(job: dict) -> set[str]:
    return {
        name
        for name in (
            job.get("source_file_name"),
            job.get("normalized_file_name"),
            job.get("metadata_file_name"),
        )
        if isinstance(name, str) and name
    }


def _serialize_file(job: dict, path: Path) -> dict:
    if path.name == job.get("normalized_file_name"):
        label = "Analysis audio"
        kind = "analysis"
    elif path.name == job.get("source_file_name"):
        label = "Source file"
        kind = "source"
    else:
        label = "Metadata"
        kind = "metadata"
    url = f"/api/jobs/{job['id']}/files/{quote(path.name, safe='')}"
    return {
        "name": path.name,
        "label": label,
        "kind": kind,
        "size_bytes": path.stat().st_size,
        "download_url": url,
        "preview_url": (
            url
            if path.suffix.lower()
            in {".mp3", ".wav", ".ogg", ".m4a", ".aac"}
            else None
        ),
    }


def _load_matching_raw_transcription_for_harmony(
    job_id: str,
    settings: Settings,
    record: dict,
) -> dict[str, Any] | None:
    try:
        raw = load_raw_transcription(job_id, settings)
    except (RawTranscriptionError, MediaProcessingError, OSError, RuntimeError):
        return None
    if raw is None:
        return None
    source_analysis = raw.get("sourceAnalysis")
    if not isinstance(source_analysis, dict):
        return None
    aligned_count = sum(
        1
        for candidate in raw.get("alignmentCandidates", ())
        if isinstance(candidate, dict) and "alignedTimeSeconds" in candidate
    )
    expected_counts = (
        ("pitched_event_count", len(raw.get("pitchedNoteEvents", ()))),
        ("percussion_event_count", len(raw.get("percussionEvents", ()))),
        ("aligned_event_count", aligned_count),
    )
    return raw if (
        raw.get("transcriptionVersion") == record.get("transcription_version")
        and raw.get("createdAt") == record.get("transcribed_at")
        and source_analysis.get("fileName") == ANALYSIS_JSON_RELATIVE_PATH
        and source_analysis.get("analysisVersion") == record.get("analysis_version")
        and all(
            record.get(field) == value
            and isinstance(record.get(field), int)
            and not isinstance(record.get(field), bool)
            and value >= 0
            for field, value in expected_counts
        )
    ) else None


def _is_harmony_artifact_file_name(value: object) -> bool:
    return isinstance(value, str) and _HARMONY_ARTIFACT_FILE_RE.fullmatch(value) is not None


def _load_harmony_for_http(
    job_id: str,
    settings: Settings,
    record: dict,
) -> dict[str, Any]:
    artifact_file_name = record.get("harmony_artifact_file_name")
    if not _is_harmony_artifact_file_name(artifact_file_name):
        raise HTTPException(
            status_code=404,
            detail="Published harmonic context is unavailable.",
        )
    try:
        artifact = load_harmony_artifact(
            job_id,
            settings,
            artifact_file_name=artifact_file_name,
        )
    except HarmonyArtifactError:
        logging.exception(
            "Published harmonic context failed validation for job %s",
            job_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Published harmonic context could not be validated.",
        ) from None
    if artifact is None:
        raise HTTPException(
            status_code=404,
            detail="Published harmonic context is unavailable.",
        )
    raw_transcription = _load_matching_raw_transcription_for_harmony(
        job_id,
        settings,
        record,
    )
    if (
        raw_transcription is None
        or not _harmony_artifact_matches_record(
            artifact,
            record,
            raw_transcription,
        )
    ):
        logging.error(
            "Published harmonic context metadata mismatch for job %s",
            job_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Published harmonic context could not be validated.",
        )
    return artifact


def _harmony_artifact_matches_record(
    artifact: dict[str, Any],
    record: dict,
    raw_transcription: dict[str, Any] | None = None,
) -> bool:
    diagnostics = artifact.get("diagnostics")
    transcription = artifact.get("sourceTranscription")
    analysis = artifact.get("sourceAnalysis")
    if not all(
        isinstance(value, dict)
        for value in (diagnostics, transcription, analysis)
    ):
        return False
    context_value = record.get("harmony_used_interpretation_context")
    if type(context_value) is not int or context_value not in {0, 1}:
        return False
    expected_counts = {
        "eventCount": record.get("harmony_event_count"),
        "segmentCount": record.get("harmony_segment_count"),
        "resolvedSegmentCount": record.get(
            "harmony_resolved_segment_count"
        ),
        "unresolvedSegmentCount": record.get(
            "harmony_unresolved_segment_count"
        ),
        "unresolvedEventCount": record.get(
            "harmony_unresolved_event_count"
        ),
    }
    raw_evidence_matches = True
    if raw_transcription is not None:
        raw_evidence_matches = harmony_raw_evidence_matches(
            artifact.get("rawEvidence"),
            harmony_raw_evidence(raw_transcription),
            allow_legacy_missing_warnings=(
                record.get("harmony_artifact_file_name")
                == HARMONY_ARTIFACT_RELATIVE_PATH
            ),
        )
    return (
        artifact.get("harmonyVersion") == record.get("harmony_version")
        and artifact.get("createdAt") == record.get("harmonized_at")
        and transcription.get("fileName")
        == RAW_TRANSCRIPTION_RELATIVE_PATH
        and transcription.get("transcriptionVersion")
        == record.get("harmony_source_transcription_version")
        and record.get("transcription_version")
        == record.get("harmony_source_transcription_version")
        and record.get("transcription_artifact_file_name")
        == record.get("harmony_source_transcription_artifact_file_name")
        == RAW_TRANSCRIPTION_RELATIVE_PATH
        and record.get("transcribed_at")
        == record.get("harmony_source_transcribed_at")
        and analysis.get("fileName") == ANALYSIS_JSON_RELATIVE_PATH
        and analysis.get("analysisVersion")
        == record.get("analysis_version")
        and all(
            diagnostics.get(name) == value
            and isinstance(value, int)
            and not isinstance(value, bool)
            and value >= 0
            for name, value in expected_counts.items()
        )
        and len(artifact.get("warnings", ()))
        == record.get("harmony_warning_count")
        and ("sourceInterpretation" in artifact) == bool(context_value)
        and raw_evidence_matches
    )


def _harmony_details_payload(
    artifact: dict[str, Any],
    record: dict,
    *,
    include_segments: bool,
) -> dict[str, Any]:
    diagnostics = artifact["diagnostics"]
    payload: dict[str, Any] = {
        "available": True,
        "status": record.get("harmony_status") or "not_started",
        "schemaVersion": artifact["schemaVersion"],
        "harmonyVersion": artifact["harmonyVersion"],
        "createdAt": artifact["createdAt"],
        "sourceTranscription": artifact["sourceTranscription"],
        "sourceAnalysis": artifact["sourceAnalysis"],
        "algorithms": artifact["algorithms"],
        "tonalContext": artifact["tonalContext"],
        "counts": {
            "events": diagnostics["eventCount"],
            "segments": diagnostics["segmentCount"],
            "resolved": diagnostics["resolvedSegmentCount"],
            "unresolved": diagnostics["unresolvedSegmentCount"],
            "unresolvedEvents": diagnostics["unresolvedEventCount"],
            "warnings": len(artifact["warnings"]),
        },
        "usedInterpretationContext": "sourceInterpretation" in artifact,
        "warnings": artifact["warnings"],
        "diagnostics": diagnostics,
        "segmentsIncluded": include_segments,
        "downloadUrl": f"/api/jobs/{record['id']}/harmony/download",
    }
    if "sourceInterpretation" in artifact:
        payload["sourceInterpretation"] = artifact[
            "sourceInterpretation"
        ]
    if include_segments:
        payload["rawEvidence"] = artifact["rawEvidence"]
        payload["segments"] = artifact["segments"]
        payload["unresolvedEventIds"] = artifact[
            "unresolvedEventIds"
        ]
    return payload


def _stem_artifact_or_http_error(
    job_id: str,
    kind: str,
    settings: Settings,
    record: dict,
):
    try:
        return resolve_stem_artifact(job_id, kind, settings, record)
    except (StemManifestUnavailableError, StemKindNotFoundError):
        raise HTTPException(
            status_code=404,
            detail="The requested stem artifact is unavailable.",
        ) from None
    except StemArtifactError:
        logging.exception("Published stem artifact failed validation for job %s", job_id)
        raise HTTPException(
            status_code=500,
            detail="Published stem artifacts could not be validated.",
        ) from None


def _resolve_job_file(
    settings: Settings,
    job_id: str,
    file_name: str,
) -> Path:
    if Path(file_name).name != file_name:
        raise HTTPException(status_code=400, detail="Invalid file name")
    job_dir = (settings.exports_dir / job_id).resolve()
    candidate = (job_dir / file_name).resolve()
    if settings.exports_dir.resolve() not in job_dir.parents:
        raise HTTPException(status_code=400, detail="Invalid job path")
    if job_dir not in candidate.parents:
        raise HTTPException(status_code=400, detail="Invalid file path")
    return candidate


def _media_type(path: Path) -> str:
    explicit = {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".flac": "audio/flac",
        ".m4a": "audio/mp4",
        ".aac": "audio/aac",
        ".ogg": "audio/ogg",
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
        ".json": "application/json",
    }
    return (
        explicit.get(path.suffix.lower())
        or mimetypes.guess_type(path.name)[0]
        or "application/octet-stream"
    )


def _safe_download_name(value: str) -> str:
    name = (
        Path(value.replace("\\", "/"))
        .name.replace("\r", "")
        .replace("\n", "")
    )
    return name or "source-media"


app = create_app()


def _cleanup_score_artifacts(settings: Settings, job_id: str) -> None:
    """Remove score files that are neither durable nor owned by an active attempt."""
    try:
        remove_unowned_score_artifacts(
            job_id,
            settings,
            lambda: db.score_cleanup_lease(settings.database_path, job_id),
        )
    except (ScoreArtifactError, ValueError, OSError):
        logging.warning("Could not clean superseded score files for job %s", job_id)


def _fail_score_attempt_safely(
    settings: Settings,
    job_id: str,
    attempt_id: str,
    error: str,
) -> None:
    """Record an attempt failure; a database error is logged, never raised."""
    try:
        db.fail_score_attempt(
            settings.database_path,
            job_id,
            attempt_id=attempt_id,
            error=error,
        )
    except (ValueError, sqlite3.Error):
        logging.exception("Could not record score failure for job %s", job_id)


def _score_attempt_is_active(record: dict[str, Any] | None, attempt_id: str) -> bool:
    return (
        record is not None
        and record.get("score_status") == "processing"
        and record.get("score_attempt_id") == attempt_id
    )


def _run_score_job(
    job_id: str,
    settings: Settings,
    processor: ScoreProcessor,
    attempt_id: str,
) -> None:
    try:
        expected_artifact_file_name = score_attempt_artifact_file_name(attempt_id)
        started = db.start_score_attempt(
            settings.database_path,
            job_id,
            attempt_id=attempt_id,
        )
    except (ScoreArtifactError, ValueError):
        logging.error("Score worker received an invalid attempt for job %s", job_id)
        return
    except sqlite3.Error:
        logging.exception("Score worker could not start for job %s", job_id)
        _fail_score_attempt_safely(
            settings, job_id, attempt_id, "Score construction could not start."
        )
        return
    if not started:
        return
    record = db.get_job(settings.database_path, job_id)
    if not _score_attempt_is_active(record, attempt_id):
        return
    expected_fingerprint = record.get("score_attempt_fingerprint")
    _cleanup_score_artifacts(settings, job_id)
    last_progress = 2.0

    def update_stage(stage: str, message: str, progress: float) -> None:
        nonlocal last_progress
        next_progress = round(max(last_progress, min(99.0, float(progress))), 1)
        if not db.update_score_progress(
            settings.database_path,
            job_id,
            attempt_id=attempt_id,
            stage=stage,
            progress=next_progress,
            message=message,
        ):
            raise ScorePipelineError("This score attempt is no longer active.")
        last_progress = next_progress

    def fail(error: str) -> None:
        _fail_score_attempt_safely(settings, job_id, attempt_id, error)
        _cleanup_score_artifacts(settings, job_id)

    try:
        result = processor(
            job_id,
            settings,
            record,
            update_stage,
            attempt_id=attempt_id,
            expected_fingerprint=expected_fingerprint,
        )
    except ScorePipelineError as exc:
        fail(_safe_score_error(str(exc), settings))
        return
    except Exception:
        logging.exception("Unexpected score-construction failure for job %s", job_id)
        fail("Unexpected score-construction failure. Check server logs.")
        return

    if not _validate_score_result(
        job_id,
        settings,
        result,
        expected_artifact_file_name=expected_artifact_file_name,
        expected_fingerprint=expected_fingerprint,
    ):
        logging.error("Score processor returned an invalid result for job %s", job_id)
        fail("Score construction returned an invalid result.")
        return
    try:
        completion = db.complete_score_attempt(
            settings.database_path,
            job_id,
            attempt_id=attempt_id,
            score_version=result.pipeline_version,
            artifact_file_name=result.artifact_file_name,
            scored_at=result.created_at,
            source_fingerprint=result.source_fingerprint,
            measure_count=result.measure_count,
            note_count=result.note_count,
            chord_symbol_count=result.chord_symbol_count,
            warning_count=result.warning_count,
            key_name=score_key_text(result.payload),
            section_form=score_section_form(result.payload),
            time_signature=score_time_signature(result.payload),
            tempo_bpm=score_beat_tempo(result.payload),
        )
    except (ValueError, sqlite3.Error):
        logging.exception("Score completion failed for job %s", job_id)
        fail("The draft score could not be saved safely.")
        return
    if not completion.completed:
        logging.warning("Discarded stale score result for job %s", job_id)
        fail(
            "Score evidence changed while the score was being built; "
            "build the score again."
        )
        return
    _cleanup_score_artifacts(settings, job_id)


def _validate_score_result(
    job_id: str,
    settings: Settings,
    result: object,
    *,
    expected_artifact_file_name: str,
    expected_fingerprint: object,
) -> bool:
    if not isinstance(result, ScorePipelineResult):
        return False
    counts = (
        result.measure_count,
        result.note_count,
        result.chord_symbol_count,
        result.warning_count,
    )
    if (
        result.artifact_file_name != expected_artifact_file_name
        or result.source_fingerprint != expected_fingerprint
        or result.pipeline_version != SCORE_PIPELINE_VERSION
        or any(isinstance(value, bool) or not isinstance(value, int) for value in counts)
    ):
        return False
    try:
        document = load_score_artifact(
            job_id,
            settings,
            artifact_file_name=result.artifact_file_name,
        )
    except ScoreArtifactError:
        return False
    return (
        document is not None
        and document == result.payload
        and _score_document_matches(
            document,
            version=result.pipeline_version,
            created_at=result.created_at,
            fingerprint=result.source_fingerprint,
            counts=counts,
        )
    )


def _score_document_matches(
    document: dict[str, Any],
    *,
    version: object,
    created_at: object,
    fingerprint: object,
    counts: tuple[object, ...],
) -> bool:
    document_counts = document["counts"]
    return (
        document["pipelineVersion"] == version
        and document["createdAt"] == created_at
        and document["sourceFingerprint"] == fingerprint
        and (
            document_counts["measures"],
            document_counts["notes"],
            document_counts["chordSymbols"],
            len(document["warnings"]),
        )
        == counts
    )


def _safe_score_error(value: str, settings: Settings) -> str:
    try:
        cleaned = friendly_error(str(value), settings=settings)
    except (OSError, RuntimeError, ValueError):
        return "Score construction failed."
    cleaned = " ".join(cleaned.replace("\x00", "").split()).strip()
    return cleaned[:500] if cleaned else "Score construction failed."


_UNREADABLE_DRAFT = (
    "This draft cannot be read. Your recording and your corrections are kept: press Draft again to make a new one."
)


def _load_saved_score_for_http(
    job_id: str,
    settings: Settings,
    record: dict,
) -> dict[str, Any]:
    pointer = record.get("score_artifact_file_name")
    if not is_score_artifact_file_name(pointer):
        raise HTTPException(status_code=404, detail="No saved draft score is available.")
    try:
        document = load_score_artifact(job_id, settings, artifact_file_name=pointer)
    except ScoreArtifactError:
        logging.exception("Saved draft score failed validation for job %s", job_id)
        raise HTTPException(
            status_code=500,
            detail=_UNREADABLE_DRAFT,
        ) from None
    if document is None:
        raise HTTPException(status_code=404, detail="The saved draft score is unavailable.")
    if not _score_document_matches(
        document,
        version=record.get("score_version"),
        created_at=record.get("scored_at"),
        fingerprint=record.get("score_source_fingerprint"),
        counts=(
            record.get("score_measure_count"),
            record.get("score_note_count"),
            record.get("score_chord_symbol_count"),
            record.get("score_warning_count"),
        ),
    ):
        logging.error("Saved draft score metadata mismatch for job %s", job_id)
        raise HTTPException(
            status_code=500,
            detail=_UNREADABLE_DRAFT,
        )
    return document


def _public_score_sources(sources: dict[str, Any]) -> dict[str, Any]:
    """Expose layer versions and times without internal artifact names."""
    return {
        name: (
            None
            if sources.get(name) is None
            else {
                "version": sources[name]["version"],
                "createdAt": sources[name]["createdAt"],
            }
        )
        for name in ("analysis", "transcription", "interpretation", "harmony")
    }


def _public_score_document_bytes(document: dict[str, Any]) -> bytes:
    public = {key: value for key, value in document.items() if key != "sources"}
    public["sources"] = _public_score_sources(document["sources"])
    return json.dumps(
        public,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        indent=2,
    ).encode("utf-8")


def _score_view(value: str | None) -> str:
    if value is None:
        return "corrected"
    if value not in {"corrected", "original"}:
        raise HTTPException(
            status_code=422,
            detail="Query parameter 'view' must be 'corrected' or 'original'.",
        )
    return value


def _load_correction_log(settings: Settings, job_id: str) -> dict[str, Any]:
    raw = db.get_score_corrections(settings.database_path, job_id)
    if raw is None:
        return empty_log()
    try:
        return validate_log(json.loads(raw))
    except (CorrectionError, ValueError, TypeError):
        logging.exception("Saved score corrections failed validation for job %s", job_id)
        raise HTTPException(
            status_code=500,
            detail="The saved score corrections could not be validated.",
        ) from None


def _corrections_state(
    job_id: str,
    log: dict[str, Any],
    report: dict[str, Any],
) -> dict[str, Any]:
    active = active_operations(log["operations"])
    base = f"/api/jobs/{job_id}/score/corrections"
    return {
        "schemaVersion": log["schemaVersion"],
        "revision": log["revision"],
        "activeCount": sum(1 for operation in active if operation["op"] != "reset_all"),
        "appliedCount": len(report["applied"]),
        "notApplicable": report["notApplicable"],
        "undoCount": len(steps(log["operations"])),
        "redoCount": len(steps(log["redo"])),
        "canUndo": bool(log["operations"]),
        "canRedo": bool(log["redo"]),
        "canReset": bool(active),
        "recent": [
            {key: value for key, value in operation.items() if key not in {"anchor", "step"}} for operation in active[-20:]
        ],
        "review": {
            "notes": report["notes"],
            "checkedNotes": report["checkedNotes"],
            "checkedBars": report["checkedBars"],
            "chords": report["chords"],
            "hits": report["hits"],
            "hitTiming": report["hitTiming"],
            "deletedNotes": report["deletedNotes"],
            "deletedHits": report["deletedHits"],
            "sections": report["sections"],
            "sectionStarts": report["sectionStarts"],
            "keys": report["keys"],
            "addedNotes": report["addedNotes"],
            "addedHits": report["addedHits"],
        },
        "urls": {
            "add": base,
            "again": f"{base}/again",
            "together": f"{base}/together",
            "tune": f"{base}/tune",
            "undo": f"{base}/undo",
            "redo": f"{base}/redo",
            "reset": f"{base}/reset",
        },
    }


def _same_music(
    document: dict[str, Any],
    earlier: list[dict[str, Any]],
    operation: dict[str, Any],
    review: dict[str, Any],
) -> dict[str, Any] | None:
    """Where the bar whose chords were just corrected comes again with the chords it had, or ``None``."""
    bar = operation["target"]["measureIndex"]
    before, _report = apply_corrections(document, earlier)
    after, _report = apply_corrections(document, [*earlier, operation])
    if chord_text(before["measures"][bar]) == chord_text(after["measures"][bar]):
        return None
    seen = {int(index) for index in review["chords"]} | set(review["checkedBars"])
    bars = bars_with_the_same_chords(before, bar, but=seen)
    return {"measureIndex": bar, "bars": bars} if bars else None


def _score_view_document(
    settings: Settings,
    job_id: str,
    document: dict[str, Any],
    view: str,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Return the document for a view, spelled for its key, plus the corrections state, if any."""
    log = _load_correction_log(settings, job_id)
    corrected, report = apply_corrections(document, log["operations"])
    state = _corrections_state(job_id, log, report)
    predicted = spell_document(document)
    _spell_review(state["review"], predicted)
    if view == "original" or not report["applied"]:
        return predicted, state
    typed = _typed_chords(report)
    try:
        validate_score_artifact(corrected, typed_chords=typed)
    except ScoreArtifactError:
        logging.exception("Saved corrections no longer fit the score for job %s", job_id)
        state["unusable"] = True
        return predicted, state
    # A chord the musician typed keeps its spelling.
    return spell_document(corrected, typed_chords=typed), state


def _score_facts(settings: Settings, recording: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """The key and sections the library says for a drafted version: those of the corrected score.

    A corrected score is read once per change and the reading kept beside its corrections; the
    predicted ones stay on the recording. Where the corrections cannot be read, those are said.
    """
    predicted = recording["score_key_name"], recording["score_section_form"]
    if not recording["corrections_revision"]:
        return predicted
    if recording["corrected_known"]:
        return recording["corrected_key_name"], recording["corrected_section_form"]
    job_id, artifact = recording["id"], recording["score_artifact_file_name"]
    try:
        saved = load_score_artifact(job_id, settings, artifact_file_name=artifact)
        if saved is None:
            return predicted
        document, state = _score_view_document(settings, job_id, saved, "corrected")
    except (ScoreArtifactError, HTTPException):
        logging.exception("The library could not read the corrected score for job %s", job_id)
        return predicted
    facts = score_key_text(document), score_section_form(document)
    db.record_corrected_score_facts(
        settings.database_path, job_id, revision=state["revision"], artifact_file_name=artifact,
        key_name=facts[0], section_form=facts[1],
    )
    return facts


def _typed_chords(report: dict[str, Any]) -> frozenset[int]:
    return frozenset(int(index) for index in report["chords"])


def _spell_review(review: dict[str, Any], predicted: dict[str, Any]) -> None:
    """Name what the corrections replaced the way the original view names it."""
    names = {note["id"]: note["noteName"] for measure in predicted["measures"] for note in measure["notes"]}
    review["notes"] = {
        note_id: {**note, "noteName": names.get(note_id, note["noteName"])} for note_id, note in review["notes"].items()
    }
    review["deletedNotes"] = [
        {**note, "noteName": names.get(note.get("id"), note["noteName"])} for note in review["deletedNotes"]
    ]
    review["chords"] = {
        index: chord_text(predicted["measures"][int(index)]) for index in review["chords"]
    }


def _export_parts(job_id: str, document: dict[str, Any], *, stems: bool = False) -> list[dict[str, Any]]:
    """List the parts a MusicXML export contains, each with a part download."""
    base = f"/api/jobs/{job_id}/score/saved/download?format=musicxml&part="
    parts: list[dict[str, Any]] = []
    if "scoreParts" in document:
        parts += [
            {"id": item["id"], "name": plain_part_name(item["id"]), "kind": "pitched", "clef": item["clef"],
             "noteCount": item["noteCount"],
             "instruments": item["id"] in WRITABLE_PARTS}
            for item in document["scoreParts"]
        ]
    else:
        notes = sum(
            1 for measure in document["measures"] for note in measure["notes"]
            if note.get("tab") is None
        )
        parts.append({"id": "combined", "name": plain_part_name("other-lines" if any(item["noteCount"] for item in (document.get("tablature") or {}).get("instruments", ())) else "pitched-lines"), "kind": "pitched",
                      "clef": "treble", "noteCount": notes})
    for instrument in (document.get("tablature") or {}).get("instruments", ()):
        if instrument["noteCount"]:
            parts.append({"id": f"{instrument['instrument']}-tab", "name": f"{instrument['label']} with TAB",
                          "kind": "tablature", "clef": "tab", "noteCount": instrument["noteCount"],
                          "instruments": f"{instrument['instrument']}-tab" in WRITABLE_PARTS})
    counts = document["counts"]
    if counts.get("notatedPercussionHits"):
        parts.append({"id": "drums", "name": "Drum kit", "kind": "percussion", "clef": "percussion",
                      "noteCount": counts["notatedPercussionHits"]})
    for item in parts:
        item["downloadUrl"] = base + item["id"]
        # The separated stem the part can be heard in.
        item["stem"] = stem_of_part(document, item["id"]) if stems else None
    return parts


def _tab_tunings(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """For every tablature in the score its tunings, the notes without a place on the strings, and a tuning that has one for them."""
    tablature = document.get("tablature") or {}
    choice, strung = tablature.get("request") or {}, request_tab_instruments(tablature.get("request"))
    found = []
    for item in tablature.get("instruments", ()):
        kind = item["instrument"]
        if not item["noteCount"]:
            continue
        better = better_tuning(document["measures"], item, strung[kind]) if item["outOfRangeCount"] else None
        names = {name: tuning_id for tuning_id, (name, _strings) in TAB_TUNINGS[kind].items()}
        found.append({
            "part": f"{kind}-tab", "instrument": kind, "label": item["label"],
            "tuning": (choice.get("tunings") or {}).get(kind, "standard"),
            "tunings": [{"id": tuning_id, "name": name} for name, tuning_id in names.items()],
            "withoutPlace": item["outOfRangeCount"],
            "better": {"id": names[better[0]], "name": better[0], "withoutPlace": better[1]} if better and better[0] in names else None,
        })
    return found


def _midi_recording_start(document: Mapping[str, Any]) -> float | None:
    """How far into the MIDI file the recording starts; negative when the file starts later."""
    try:
        starts, _ends, _beats = bar_times(document["measures"], document["timing"]["beatsPerMeasure"])
    except (KeyError, ValueError):
        return None
    return round(-starts[0], 2) + 0.0 if starts else None


def _count_may_be_wrong(document: dict[str, Any], record: dict) -> bool:
    """Whether the bar lines are off often enough to check them before anything else.

    Of ordinary songs whose tempo moves and whose beat 1 nothing confirmed, about one in four has bar lines that are
    clearly off, and hardly any of the others (docs/beat-grid.md). A musician who has set the count has checked it.
    """
    grid = document["timing"].get("beatGrid")
    if not grid or grid.get("mode") != "following" or grid.get("barPhaseSource") != "none":
        return False
    return not any(
        stored(record) for stored in (
            stored_meter_request, stored_tempo_request, stored_bar_line_request, stored_short_bars_request, stored_tapped_beats_request,
        )
    )


def _saved_score_payload(
    job_id: str,
    document: dict[str, Any],
    record: dict,
    *,
    include_measures: bool,
) -> dict[str, Any]:
    evidence_changed = current_score_fingerprint(record) != document["sourceFingerprint"]
    outdated = score_outdated_reason(record)
    stale = evidence_changed or outdated is not None
    warnings = list(document["warnings"])
    counts = document["counts"]
    if document["timing"].get("beatGrid") and counts.get("unplacedPercussionHits"):
        # Scores up to Cycle 163 counted here the hits that an earlier step could not place
        # on beats of its own, whatever their place in the bars of the score.
        warnings = [text for text in warnings if "no clear place in the rhythm" not in text]
        counts = {**counts, "unplacedPercussionHits": 0}
    if outdated == "drum-notation":
        warnings.insert(
            0,
            "This score was built before drum notation was available; rebuild it "
            "to add the percussion part.",
        )
    elif outdated == "tablature":
        warnings.insert(
            0,
            "This score was built before tablature was available; rebuild it "
            "to add bass tablature for the separated bass line.",
        )
    elif outdated == "parts":
        warnings.insert(
            0,
            "This score was built before separate instrument parts were available; "
            "rebuild it to split lead vocal, accompaniment reduction and bass line.",
        )
    elif outdated == "tonal-context":
        warnings.insert(
            0,
            "This score was built before the modal tonal context was available; "
            "rebuild it to add mode candidates and a key signature where supported.",
        )
    elif outdated == "beat-grid":
        warnings.insert(
            0,
            "This score was built with one constant tempo, so its bar lines can "
            "drift away from the recording; rebuild it so bars follow the tracked beats.",
        )
    elif outdated == "sections":
        warnings.insert(
            0,
            "This score was built before song sections were available; draft it "
            "again to mark where the sections change and which ones repeat.",
        )
    elif outdated == "rhythm-grid":
        warnings.insert(
            0,
            "This score was built before sixteenth-note rhythms were supported; "
            "rebuild it so lines whose onsets show sixteenths use a sixteenth-note grid.",
        )
    elif outdated == "key-signature-notes":
        warnings.insert(
            0,
            "This score was built before the key signature followed every clearly heard note; "
            "draft it again so a song that sounds F natural around G, for example, is not "
            "written with an F sharp.",
        )
    elif outdated == "joined-notes":
        warnings.insert(
            0,
            "This score was built before a held note the transcription heard as two pieces "
            "was written as one note; draft it again to remove doubled noteheads on one line.",
        )
    elif outdated == "bar-start":
        warnings.insert(
            0,
            "This score was built before chord and bass changes helped find beat 1; draft it "
            "again if its bars start on the wrong beat.",
        )
    elif outdated == "drum-voices":
        warnings.insert(
            0,
            "This score was built before hi-hats, snares and kicks sounding together were told "
            "apart; draft it again to hear the drums anew. Corrections carry over where the note "
            "or hit is still there.",
        )
    elif outdated == "drum-sixteenths":
        warnings.insert(
            0,
            "This score was built before drums could be written on sixteenths; draft it again if "
            "the hi-hats play faster than eighths.",
        )
    elif outdated == "beat-level":
        warnings.insert(
            0,
            "This score was built before a slow song counted twice as fast was recognised; draft it "
            "again if it shows twice the tempo you count.",
        )
    elif outdated == "legato-lines":
        warnings.insert(
            0,
            "This score was built when a vocal or bass note could be lost because the one before it "
            "still rang; draft it again to hear those notes. Corrections carry over where the note is "
            "still there.",
        )
    elif outdated == "note-attacks":
        warnings.insert(
            0,
            "This score was built before notes started exactly where they are struck; draft it again "
            "for truer rhythms, above all in the bass. Corrections carry over where the note is still there.",
        )
    elif outdated == "held-notes":
        warnings.insert(
            0,
            "This score was built when a held note with vibrato could be written as several short ones; "
            "draft it again for a cleaner melody. Corrections carry over where the note is still there.",
        )
    elif outdated == "leaked-notes":
        warnings.insert(
            0,
            "This score was built when notes of other instruments could leak into a resting vocal or bass line; "
            "draft it again to leave them out. Corrections carry over where the note is still there.",
        )
    elif outdated == "note-metre":
        warnings.insert(
            0,
            "This score was built before the notes could show how many beats make a bar in music without "
            "drums; draft it again if its bars or its tempo look wrong. Corrections carry over where the "
            "note is still there.",
        )
    elif outdated == "few-sixteenths":
        warnings.insert(
            0,
            "This score was built when a line with only a few sixteenths was rounded to eighths; draft it "
            "again for truer rhythms. Corrections carry over where the note is still there.",
        )
    elif outdated == "signature-share":
        warnings.insert(
            0,
            "This score was built before the key signature was taken from the notes that are heard most; "
            "draft it again if its sharps or flats look wrong. Corrections carry over where the note is still there.",
        )
    elif outdated == "struck-notes":
        warnings.insert(
            0,
            "This score was built when loud piano or guitar notes could be heard as drums, and quiet drums could "
            "be missed; draft it again for a truer drum part. Corrections carry over where the note is still there.",
        )
    elif outdated == "mix-melody":
        warnings.insert(
            0,
            "This score was built when the melody of a full mix was always its highest note, so accompaniment "
            "above the tune could be written as the melody; draft it again for a truer tune. Corrections carry "
            "over where the note is still there.",
        )
    elif outdated == "beat-rhythm":
        warnings.insert(
            0,
            "This score was built when the rhythm was told by fixed limits, not by how the notes are played; draft it "
            "again for a truer rhythm. Corrections carry over where the note is still there.",
        )
    elif outdated == "low-voice":
        warnings.insert(
            0,
            "This score was built when a low voice singing alone could be taken for a bass; draft it again if this is "
            "one. Corrections carry over where the note is still there.",
        )
    elif outdated == "band-as-line":
        warnings.insert(
            0,
            "This score was built when a dense recording could be taken for one instrument alone and written as one line; "
            "draft it again if more than one plays. Corrections carry over where the note is still there.",
        )
    elif outdated == "fast-sixteenths":
        warnings.insert(
            0,
            "This score was built when a song this fast could not have sixteenths; draft it again to have them written "
            "where they are played. Corrections carry over where the note is still there.",
        )
    elif outdated == "quick-notes":
        warnings.insert(
            0,
            "This score was built when a sung line or a bass in eighths left out notes played quicker than that; "
            "draft it again to have them written. Corrections carry over where the note is still there.",
        )
    elif outdated == "doubtful-chords":
        warnings.insert(
            0,
            "This score was built before the chords that may be wrong were marked; draft it again to see which they "
            "are and what else they could be. Corrections carry over where the note is still there.",
        )
    elif outdated == "doubtful-notes":
        warnings.insert(
            0,
            "This score marks every note that was heard faintly, though most of them are right; draft it again to see "
            "which notes really are doubtful. Corrections carry over where the note is still there.",
        )
    elif outdated == "note-limit":
        warnings.insert(
            0,
            "This score was built when PopEx kept at most 2400 notes of a line, so a long or dense song could lose "
            "its softest ones; draft it again to get them all. Corrections carry over where the note is still there.",
        )
    elif outdated == "full-lines":
        warnings.insert(
            0,
            "This score was built when PopEx heard less of what is sung and played; "
            "draft it again for fuller and truer lines. Corrections carry over where the note is still there.",
        )
    elif outdated == "slash-chords":
        warnings.insert(
            0,
            "This score was built before chord symbols could name another bass than the root, as in C/E; draft it again "
            "for truer chords. Corrections carry over where the note is still there.",
        )
    elif outdated == "learned-sevenths":
        warnings.insert(
            0,
            "This score was built when most seventh chords were written as plain ones and some plain ones as sevenths; "
            "draft it again for truer chord symbols. Corrections carry over where the note is still there.",
        )
    elif outdated == "guitar-reach":
        warnings.insert(
            0,
            "This score was built when guitar tablature could send the hand up the neck and back within a beat for a single note; "
            "draft it again for frets the hand can reach in time. Corrections carry over where the note is still there.",
        )
    elif outdated == "ringing-notes":
        warnings.insert(
            0,
            "This score was built when guitar tablature could put a note on a string where another one still sounds; "
            "draft it again for chords that can ring. Corrections carry over where the note is still there.",
        )
    elif outdated == "short-rests":
        warnings.insert(
            0,
            "This score was built when the short gap a player leaves before the next note was written as a rest; "
            "draft it again if it is full of short rests. Corrections carry over where the note is still there.",
        )
    elif outdated == "chord-signature":
        warnings.insert(
            0,
            "This score was built before the chords could help to choose the key signature; draft it again if it has none, "
            "or if one of its sharps or flats is wrong. Corrections carry over where the note is still there.",
        )
    elif outdated == "open-meter":
        warnings.insert(
            0,
            "This score was built before the notes could say how many beats a bar has where the drums do not; draft it "
            "again if its bars have the wrong number of beats. Corrections carry over where the note is still there.",
        )
    elif outdated == "first-bar":
        warnings.insert(
            0,
            "This score was built when silence before the music could get a bar of its own; draft it again if it opens "
            "with an empty bar. Corrections carry over where the note is still there.",
        )
    elif outdated == "groove-bars":
        warnings.insert(
            0,
            "This score was built before the tempo and bars held for drums that play more than a plain beat; draft it "
            "again if its bar lines are off. Corrections carry over where the note is still there.",
        )
    elif outdated == "moved-bars":
        warnings.insert(
            0,
            "This score was built when bars around the bar line you moved could go back or change their length; "
            "draft it again so that all of them move. Corrections carry over where the note is still there.",
        )
    elif outdated == "drum-rhythm":
        warnings.insert(
            0,
            "This score was built when kicks and hi-hats that other instruments cover were often left out of a full mix; "
            "draft it again for a fuller drum part. Corrections carry over where the note is still there.",
        )
    elif outdated == "home-note":
        warnings.insert(
            0,
            "This score was built before the order of the chords said which note of the key is home, so a song in C major "
            "could be called G Mixolydian; draft it again for a truer key name. Corrections carry over where the note is still there.",
        )
    elif outdated == "bass-strikes":
        warnings.insert(
            0,
            "This score was built when a repeated bass note of a full mix was often written as one long note; "
            "draft it again for a truer bass rhythm. Corrections carry over where the note is still there.",
        )
    elif outdated == "melody-tone":
        warnings.insert(
            0,
            "This score was built before the tone of a voice or instrument helped to find the melody of a full mix; "
            "draft it again for a truer tune. Corrections carry over where the note is still there.",
        )
    elif outdated == "echo-notes":
        warnings.insert(
            0,
            "This score was built when overtones and echoes were written as chord notes of their own; "
            "draft it again for a cleaner accompaniment. Corrections carry over where the note is still there.",
        )
    elif outdated == "free-bars":
        warnings.insert(
            0,
            "This score was built with an older way of finding the bars of music without drums; draft it again if its "
            "bar lines drift from the music, fall between the beats or are off after half a bar. Corrections carry over where the note is still there.",
        )
    elif outdated == "beat-chords":
        warnings.insert(
            0,
            "This score was built before a bar could change chord on any beat; draft it again "
            "to show chords that last one beat, such as a push on beat 4.",
        )
    elif outdated == "compound-chords":
        warnings.insert(
            0,
            "This 6/8 score was built before a bar could change chord on its second "
            "dotted quarter; draft it again to show both chords where the harmony changes mid-bar.",
        )
    elif outdated == "bass-fifth":
        warnings.insert(
            0,
            "This score was built before a bass line moving to the chord's fifth stopped "
            "reading as a chord change; draft it again for steadier chord symbols.",
        )
    elif outdated == "seventh-chords":
        warnings.insert(
            0,
            "This score was built before seventh chords could be heard; draft it "
            "again to name 7, maj7 and m7 chords where the accompaniment clearly sounds them.",
        )
    elif outdated == "key-signature":
        warnings.insert(
            0,
            "This score was built before a key signature could be written when only the "
            "tonal centre was uncertain; draft it again to reduce written accidentals.",
        )
    elif outdated == "meter":
        warnings.insert(
            0,
            "This score was built before the drums and bass could set the bar length; "
            "draft it again so a song in 3/4 gets bars of three beats.",
        )
    elif outdated == "half-bar-chords":
        warnings.insert(
            0,
            "This score was built before bars could show two chords; draft it again "
            "to add half-bar chord symbols where the harmony clearly changes mid-bar.",
        )
    if evidence_changed:
        warnings.insert(
            0,
            "Something this score is made from has changed since it was written; "
            "draft it again to use it.",
        )
    range_checks = instrument_range_checks(document["measures"], include_notes=include_measures)
    warnings.extend(range_check_warnings(range_checks))
    tonality = document.get("tonality") or {}
    signature = tonality.get("keySignature")
    unsure = [
        doubtful_chords(measure, measure_beats(measure, document["timing"]["beatsPerMeasure"]))
        for measure in document["measures"]
    ]
    shapes = capo_shapes(
        [{**measure, "doubtfulChords": doubts} for measure, doubts in zip(document["measures"], unsure)],
        (document.get("tablature") or {}).get("request"),
        key_fifths=signature["fifths"] if signature else None,
        key_changes=tonality.get("keyChanges"),
    )
    payload: dict[str, Any] = {
        "available": True,
        "status": record.get("score_status") or "not_started",
        "stale": stale,
        "version": document["pipelineVersion"],
        "builderVersion": document["builderVersion"],
        "createdAt": document["createdAt"],
        "sources": _public_score_sources(document["sources"]),
        "layers": document["layers"],
        "timing": {**document["timing"], "timeSignature": score_time_signature(document)},
        "parts": document["parts"],
        "percussion": document.get("percussion"),
        "tablature": document.get("tablature"),
        "tonality": document.get("tonality"),
        "rhythmGrids": document.get("rhythmGrids", []),
        "openLines": open_lines(document),
        "takesTriplets": takes_triplets(document),
        "scoreParts": document.get("scoreParts"),
        "sections": public_sections(document),
        "rangeChecks": range_checks,
        "capoShapes": shapes,
        "hasShapeChords": has_shape_chords(document["measures"]),
        "exportParts": _export_parts(job_id, document, stems=bool(record.get("stem_manifest_file_name"))),
        "tabTunings": _tab_tunings(document),
        "instruments": [{"id": key, "name": item.name} for key, item in INSTRUMENTS.items()],
        "midiRecordingStartSeconds": _midi_recording_start(document),
        "counts": counts,
        "warnings": warnings,
        "everyDraftNotes": of_every_draft(warnings),
        "notesToActOn": to_act_on(warnings),
        "checkCountFirst": _count_may_be_wrong(document, record),
        "exports": document["exports"],
        "downloadUrls": {
            name: f"/api/jobs/{job_id}/score/saved/download?format={name}"
            for name in _SCORE_DOWNLOADS
        },
        "originalDownloadUrls": {
            name: f"/api/jobs/{job_id}/score/saved/download?format={name}&view=original"
            for name in _SCORE_DOWNLOADS
        },
    }
    if include_measures:
        payload["measures"] = [
            {
                **measure,
                "notes": [{**note, "doubtful": _is_marked(note, document)} for note in measure["notes"]],
                "doubtfulChords": doubts,
            }
            for measure, doubts in zip(document["measures"], unsure)
        ]
    return payload


def _doubtful_notes(document: dict[str, Any], corrections: dict[str, Any] | None, view: str) -> frozenset[str]:
    """The notes to check first. Whoever changed a note or said that it is right has checked it."""
    checked = (
        {*corrections["review"]["checkedNotes"], *corrections["review"]["notes"]}
        if corrections and view != "original" else set()
    )
    return frozenset(
        note["id"] for measure in document["measures"] for note in measure["notes"]
        if note["id"] not in checked and _is_marked(note, document)
    )


def _doubtful_chords(document: dict[str, Any], corrections: dict[str, Any] | None, view: str) -> dict[int, list[dict[str, Any]]]:
    """The chords to check first, by bar. Whoever wrote the chords of a bar or said that they are right has checked them."""
    settled = (
        {*corrections["review"]["checkedBars"], *(int(index) for index in corrections["review"]["chords"])}
        if corrections and view != "original" else set()
    )
    beats = document["timing"]["beatsPerMeasure"]
    found = {
        measure["measureIndex"]: doubtful_chords(measure, measure_beats(measure, beats))
        for measure in document["measures"] if measure["measureIndex"] not in settled
    }
    return {index: chords for index, chords in found.items() if chords}


def _is_marked(note: dict[str, Any], document: dict[str, Any]) -> bool:
    """Whether a note is shown as one to check first."""
    if document["pipelineVersion"] in PRE_DOUBT_PIPELINE_VERSIONS:
        return note["confidence"] < 0.5
    return DOUBT_WARNING in note.get("sourceWarnings", ())


def _serialize_score(job: dict) -> dict[str, Any] | None:
    status_value = job.get("score_status")
    status = (
        status_value
        if isinstance(status_value, str)
        and status_value in {"not_started", "processing", "completed", "failed"}
        else "not_started"
    )
    available = is_score_artifact_file_name(job.get("score_artifact_file_name"))
    if (
        job.get("transcription_status") != "completed"
        and status == "not_started"
        and not available
    ):
        return None
    job_id = job["id"]
    current = current_score_fingerprint(job)
    ready = current is not None
    tab_request, tab_origin = effective_tablature_request(job)
    stale_reason = None
    if available and current != job.get("score_source_fingerprint"):
        stale_reason = "evidence"
    elif available:
        stale_reason = score_outdated_reason(job)
    return {
        "enabled": True,
        "status": status,
        "stage": job.get("score_stage") or "not_started",
        "progress": _safe_progress(job.get("score_progress")),
        "message": job.get("score_message"),
        "available": available,
        "stale": stale_reason is not None,
        "staleReason": stale_reason,
        # Not a fault of the draft, but drafting again may write it better.
        "olderVersion": available
        and (job.get("score_version") != SCORE_PIPELINE_VERSION or job.get("transcription_version") != TRANSCRIPTION_VERSION),
        "version": job.get("score_version") if available else None,
        "createdAt": job.get("scored_at") if available else None,
        "counts": {
            "measures": _safe_count(job.get("score_measure_count")),
            "notes": _safe_count(job.get("score_note_count")),
            "chordSymbols": _safe_count(job.get("score_chord_symbol_count")),
            "warnings": _safe_count(job.get("score_warning_count")),
        },
        "canStart": ready and status in {"not_started", "failed"},
        "canRebuild": ready and status == "completed",
        "startUrl": f"/api/jobs/{job_id}/score/construct",
        "detailsUrl": f"/api/jobs/{job_id}/score/saved?includeMeasures=false",
        "fullDetailsUrl": f"/api/jobs/{job_id}/score/saved?includeMeasures=true",
        "downloadUrls": (
            {
                name: f"/api/jobs/{job_id}/score/saved/download?format={name}"
                for name in _SCORE_DOWNLOADS
            }
            if available
            else None
        ),
        "error": job.get("score_error") if status == "failed" else None,
        "tablature": {
            "request": tab_request,
            "origin": tab_origin,
            "settingsUrl": f"/api/jobs/{job_id}/score/tablature",
        },
        "meterChoice": _meter_choice(job_id, job),
        "tempoChoice": _tempo_choice(job_id, job),
        "barLineChoice": _bar_line_choice(job_id, job),
        "shortBarChoice": _short_bar_choice(job_id, job),
        "partChoice": _part_choice(job_id, job),
    }
