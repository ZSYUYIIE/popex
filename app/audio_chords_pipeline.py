"""Hear chords in a job's audio and save them beside its harmony result.

This runs as the last step of the harmony stage. It is best effort: when the
audio, the beats, or the audio libraries are unavailable it saves nothing and
the score falls back to chords named from transcribed notes. A failure here
never fails the harmony stage.
"""

from __future__ import annotations

import logging
import math
import stat
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app import db
from app.audio_chords import (
    ANALYSIS_SAMPLE_RATE,
    AudioChordsError,
    build_audio_chords_artifact,
    load_audio,
    recognize_chords,
    write_audio_chords_artifact,
)
from app.chord_sevenths import HeardNote
from app.config import Settings
from app.faint_notes import SOFT_WARNING
from app.note_model import ECHO_WARNING, MISSED_CHANCE, PLAYED_CHANCE
from app.recording_tuning import recording_tuning
from app.separation import STEM_MANIFEST_RELATIVE_PATH, load_stem_manifest
from app.separation_artifacts import resolve_stem_artifact

_LOGGER = logging.getLogger(__name__)
_MIN_AUDIO_SECONDS = 4.0


def _regular_file(path: Path) -> Path | None:
    try:
        info = path.lstat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
        return None
    return path


def _constant_beats(timing: Mapping[str, Any], duration: float) -> list[float] | None:
    tempo = timing.get("tempoBpm")
    if isinstance(tempo, bool) or not isinstance(tempo, (int, float)):
        return None
    tempo = float(tempo)
    if not math.isfinite(tempo) or not 20.0 <= tempo <= 300.0:
        return None
    beat = 60.0 / tempo
    count = int(duration / beat) + 2
    return [index * beat for index in range(count)]


def _chord_notes(raw_transcription: Mapping[str, Any]) -> list[tuple[float, float, int, float, str]]:
    """The transcribed notes as start, end, MIDI note, how much they count, and source kind.

    A note counts as much as it is likely to have been played, also a soft one. Where no chance is
    known, as in some stems, its confidence counts instead, and soft notes are left out.
    """
    notes = []
    for note, event in _whole_notes(raw_transcription):
        chance = (event.get("rawFeatureSummary") or {}).get(PLAYED_CHANCE)
        if isinstance(chance, (int, float)) and not isinstance(chance, bool) and math.isfinite(chance):
            notes.append((*note[:3], float(chance), note[4]))
        elif SOFT_WARNING not in (event.get("warnings") or ()):
            notes.append(note)
    return notes


def _whole_notes(raw_transcription: Mapping[str, Any]) -> list[tuple[tuple[float, float, int, float, str], Mapping[str, Any]]]:
    """Every note that is stored completely, with its confidence, and the event it comes from.

    A note that was missed and is only known from the strikes around its own (:mod:`app.missing_notes`) says nothing of the
    chord that is played there. It is left out, and the same note before it goes on as it was heard.
    """
    notes: list[tuple[tuple[float, float, int, float, str], Mapping[str, Any]]] = []
    missed = {}
    for event in raw_transcription.get("pitchedNoteEvents", ()):
        if not isinstance(event, Mapping) or not isinstance(event.get("sourceKind"), str):
            continue
        values = [event.get(key) for key in ("startSeconds", "endSeconds", "midiNote", "confidence")]
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in values):
            continue
        start, end, midi, confidence = values
        if end <= start:
            continue
        if _is_missed(event) and SOFT_WARNING in (event.get("warnings") or ()):
            missed[event["sourceKind"], int(midi), float(start)] = float(end)
        else:
            notes.append(((float(start), float(end), int(midi), float(confidence), event["sourceKind"]), event))
    return [
        ((note[0], missed.get((note[4], note[2], note[1]), note[1]), *note[2:]), event) for note, event in notes
    ] if missed else notes


def _is_missed(event: Mapping[str, Any]) -> bool:
    """Whether only the strikes around its own tell that a note is played."""
    return MISSED_CHANCE in (event.get("rawFeatureSummary") or {})


def _heard_notes(raw_transcription: Mapping[str, Any]) -> list[HeardNote]:
    """Every transcribed note, also the soft ones and the probable echoes, each marked as such."""
    return [
        HeardNote(*note, echo=_is_missed(event) or ECHO_WARNING in (event.get("warnings") or ()), soft=SOFT_WARNING in (event.get("warnings") or ()))
        for note, event in _whole_notes(raw_transcription)
    ]


def publish_audio_chords(
    job_id: str,
    settings: Settings,
    *,
    raw_transcription: Mapping[str, Any],
    timing: Mapping[str, Any] | None,
    analysis_version: str,
    harmony_created_at: str,
) -> str | None:
    """Recognize and save chords for one harmony result.

    Returns the job-relative file name, or ``None`` when nothing was saved.
    Never raises.
    """
    try:
        return _publish(
            job_id,
            settings,
            raw_transcription=raw_transcription,
            timing=timing,
            analysis_version=analysis_version,
            harmony_created_at=harmony_created_at,
        )
    except AudioChordsError:
        _LOGGER.warning("Audio chord recognition was skipped for a job.", exc_info=True)
    except Exception:  # a best-effort step must never fail the harmony stage
        _LOGGER.warning("Audio chord recognition failed for a job.", exc_info=True)
    return None


def _publish(
    job_id: str,
    settings: Settings,
    *,
    raw_transcription: Mapping[str, Any],
    timing: Mapping[str, Any] | None,
    analysis_version: str,
    harmony_created_at: str,
) -> str | None:
    if not isinstance(timing, Mapping):
        return None
    job = db.get_job(settings.database_path, job_id)
    if job is None:
        return None
    job_dir = Path(settings.exports_dir) / job_id
    mix_path = _regular_file(job_dir / "analysis.wav")
    if mix_path is None:
        return None
    mix = load_audio(mix_path)
    duration = len(mix) / ANALYSIS_SAMPLE_RATE
    if duration < _MIN_AUDIO_SECONDS:
        return None

    accompaniment = bass = None
    if (
        job.get("separation_status") == "completed"
        and job.get("stem_manifest_file_name") == STEM_MANIFEST_RELATIVE_PATH
    ):
        try:
            if load_stem_manifest(job_id, settings) is not None:
                accompaniment = load_audio(resolve_stem_artifact(job_id, "other", settings, job).path)
                bass = load_audio(resolve_stem_artifact(job_id, "bass", settings, job).path)
        except Exception:  # stems are optional evidence
            _LOGGER.warning("Stems were not usable for chord recognition.", exc_info=True)
            accompaniment = bass = None

    # Imported here so the harmony stage does not import the score layer at load.
    from app.score_api import chord_grid_version, score_beat_grid, score_compound, score_meter, score_timing
    from app.score_sources import (
        stored_bar_line_request,
        stored_meter_request,
        stored_short_bars_request,
        stored_tapped_beats_request,
        stored_tempo_request,
    )

    # The same meter decision as the score, so chord changes and bars agree.
    request = stored_meter_request(job)
    tempo = stored_tempo_request(job)
    bar_line = stored_bar_line_request(job)
    shorter, taps = stored_short_bars_request(job), stored_tapped_beats_request(job)
    timing = score_timing(job_id, settings, job, timing, raw_transcription)
    meter, source, _confidence = score_meter({"timing": timing}, raw_transcription, request)
    compound = score_compound(
        {"timing": timing}, raw_transcription, beats_per_measure=meter, meter_source=source, request=request
    )
    grid = score_beat_grid({"timing": timing}, raw_transcription, beats_per_measure=meter, compound=compound)
    if grid is not None:
        beats, places = grid.real_beats()
        grid_version: str | None = chord_grid_version(request, tempo, bar_line, shorter, taps)
    else:
        beats, places = _constant_beats(timing, duration), None
        grid_version = chord_grid_version(request, tempo, bar_line, shorter, taps, tracked=False)
        if beats is None:
            return None
    beats = [value for value in beats if value <= duration + 1.0]
    if len(beats) < 6:
        return None

    result = recognize_chords(
        beats,
        meter=meter,
        places=places,
        mix=mix,
        accompaniment=accompaniment,
        bass=bass,
        compound=compound is not None and meter in (3, 6),
        notes=_chord_notes(raw_transcription),
        every_note=_heard_notes(raw_transcription),
        cents=recording_tuning(mix_path),
    )
    artifact = build_audio_chords_artifact(
        result,
        job_id=job_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        harmony_created_at=harmony_created_at,
        analysis_version=analysis_version,
        grid_version=grid_version,
    )
    return write_audio_chords_artifact(settings, artifact)


__all__ = ["publish_audio_chords"]
