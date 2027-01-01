from __future__ import annotations

import json
import math
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import librosa
import numpy as np
import soundfile as sf

from app.config import Settings
from app.media import MediaProcessingError, secure_job_dir


ANALYSIS_JSON_RELATIVE_PATH = "analysis/audio-analysis.json"
KEY_NAMES = (
    "C",
    "C#",
    "D",
    "D#",
    "E",
    "F",
    "F#",
    "G",
    "G#",
    "A",
    "A#",
    "B",
)
MAJOR_PROFILE = np.asarray(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
    dtype=np.float64,
)
MINOR_PROFILE = np.asarray(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    dtype=np.float64,
)
BASELINE_COLLECTIONS = (
    ("ionian", "major", MAJOR_PROFILE),
    ("aeolian", "minor", MINOR_PROFILE),
)
StageCallback = Callable[[str, str, float], None]


# Saved with the recording. The one failure that no second try can mend.
SILENT_AUDIO = "Analysis audio is silent or too quiet to analyze reliably."


class AudioAnalysisError(RuntimeError):
    """Raised when normalized audio cannot be analyzed reliably."""


@dataclass(frozen=True)
class AudioAnalysisResult:
    analysis_version: str
    tempo_bpm: float | None
    tempo_confidence: float | None
    key_symbol: str | None
    key_confidence: float | None
    analysis_json_file_name: str
    analyzed_at: str
    payload: dict[str, Any]


def analyze_audio(
    job_id: str,
    settings: Settings,
    stage_callback: StageCallback,
) -> AudioAnalysisResult:
    started = time.monotonic()
    job_dir = secure_job_dir(settings, job_id)
    wav_path = job_dir / "analysis.wav"
    if not wav_path.is_file():
        raise AudioAnalysisError(
            "Analysis audio is missing. Prepare analysis.wav before running "
            "audio analysis."
        )

    stage_callback(
        "analyzing_audio",
        "Analyzing audio level and signal quality.",
        66,
    )
    audio, sample_rate = _read_wav(wav_path)
    _check_timeout(started, settings)
    channels = int(audio.shape[1])
    duration_seconds = float(audio.shape[0] / sample_rate)
    if duration_seconds <= 0 or duration_seconds > settings.max_duration_seconds + 1:
        raise AudioAnalysisError(
            "Analysis audio has an invalid or unsupported duration."
        )

    mono = np.mean(audio, axis=1, dtype=np.float64)
    peak = float(max(np.max(audio), -np.min(audio))) if audio.size else 0.0
    del audio  # half a gigabyte for half an hour
    rms = (
        float(np.sqrt(np.mean(np.square(mono), dtype=np.float64)))
        if mono.size
        else 0.0
    )
    if not math.isfinite(peak) or not math.isfinite(rms):
        raise AudioAnalysisError(
            "Analysis audio contains invalid numerical samples."
        )
    if rms <= settings.audio_silence_rms_threshold:
        raise AudioAnalysisError(SILENT_AUDIO)

    warnings: list[str] = []
    if rms <= settings.audio_silence_rms_threshold * 10:
        warnings.append(
            "The signal is very quiet; timing and tonal estimates may be unreliable."
        )
    rms_dbfs = float(
        20.0 * math.log10(max(rms, np.finfo(np.float64).tiny))
    )

    stage_callback(
        "detecting_beats",
        "Analyzing timing and estimating beats.",
        74,
    )
    timing = _analyze_timing(mono, sample_rate)
    _check_timeout(started, settings)
    if timing["tempoBpm"] is None:
        warnings.append("A reliable global tempo could not be estimated.")

    stage_callback(
        "estimating_key",
        "Estimating tuning and tonal center.",
        84,
    )
    tonality = _analyze_tonality(mono, sample_rate)
    _check_timeout(started, settings)
    if tonality["symbol"] is None:
        warnings.append("A reliable global tonal center could not be estimated.")

    created_at = datetime.now(timezone.utc).isoformat()
    payload: dict[str, Any] = {
        "schemaVersion": 1,
        "analysisVersion": settings.audio_analysis_version,
        "createdAt": created_at,
        "sourceAsset": "analysis.wav",
        "libraries": {
            "librosa": librosa.__version__,
            "numpy": np.__version__,
            "soundfile": sf.__version__,
        },
        "audio": {
            "durationSeconds": duration_seconds,
            "sampleRate": int(sample_rate),
            "channels": channels,
            "peakAmplitude": peak,
            "rms": rms,
            "rmsDbfs": rms_dbfs,
            "silent": False,
        },
        "timing": timing,
        "tonality": tonality,
        "warnings": warnings,
    }
    _validate_json_numbers(payload)

    stage_callback(
        "saving_analysis",
        "Saving versioned audio analysis.",
        94,
    )
    analysis_dir = job_dir / "analysis"
    try:
        analysis_dir.mkdir(parents=True, exist_ok=True)
        destination = analysis_dir / "audio-analysis.json"
        temporary = analysis_dir / ".audio-analysis.json.tmp"
        temporary.write_text(
            json.dumps(
                payload,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            ),
            encoding="utf-8",
        )
        os.replace(temporary, destination)
    except OSError as exc:
        raise AudioAnalysisError(
            "Audio analysis completed but its JSON result could not be saved."
        ) from exc
    _check_timeout(started, settings)

    return AudioAnalysisResult(
        analysis_version=settings.audio_analysis_version,
        tempo_bpm=timing["tempoBpm"],
        tempo_confidence=timing["tempoConfidence"],
        key_symbol=tonality["symbol"],
        key_confidence=tonality["confidence"],
        analysis_json_file_name=ANALYSIS_JSON_RELATIVE_PATH,
        analyzed_at=created_at,
        payload=payload,
    )


def load_analysis(job_id: str, settings: Settings) -> dict[str, Any] | None:
    job_dir = secure_job_dir(settings, job_id)
    path = job_dir / "analysis" / "audio-analysis.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AudioAnalysisError("Saved audio analysis is unreadable.") from exc
    if payload.get("schemaVersion") != 1:
        raise AudioAnalysisError(
            "Saved audio analysis uses an unsupported schema version."
        )
    return payload


def analysis_json_path(job_id: str, settings: Settings) -> Path:
    return secure_job_dir(settings, job_id) / "analysis" / "audio-analysis.json"


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    try:
        audio, sample_rate = sf.read(
            path,
            dtype="float32",
            always_2d=True,
        )
    except (RuntimeError, OSError, ValueError) as exc:
        raise AudioAnalysisError(
            "Analysis audio is unreadable or corrupted."
        ) from exc
    if (
        sample_rate <= 0
        or audio.ndim != 2
        or audio.shape[0] == 0
        or audio.shape[1] == 0
    ):
        raise AudioAnalysisError(
            "Analysis audio is empty or has unsupported sample data."
        )
    if not np.isfinite(audio).all():
        raise AudioAnalysisError(
            "Analysis audio contains invalid numerical samples."
        )
    return np.asarray(audio, dtype=np.float32), int(sample_rate)


_TIMING_HOP = 512
_TIMING_WINDOW = 2048
_TEMPO_WINDOW_SECONDS = 8.0
#: The music stops where for so long nothing begins that has this share of a strong onset.
_LEAST_STOP_SECONDS, _NOTHING_BEGINS = 1.5, 0.02
_LEAST_PIECE_SECONDS = 8.0
_STOP_MARGIN = 3  # frames that go with the music on either side
# So many frames are held at a time: the spectrum of half an hour takes 10 GB.
_BLOCK_FRAMES = 4096


def _magnitudes(mono: np.ndarray, n_fft: int, hop_length: int) -> Iterator[np.ndarray]:
    """``abs(librosa.stft(mono))`` in blocks of frames, one after the other."""
    before = n_fft // 2
    frames = 1 + mono.size // hop_length
    for first in range(0, frames, _BLOCK_FRAMES):
        start = first * hop_length - before
        stop = (min(first + _BLOCK_FRAMES, frames) - 1) * hop_length + n_fft - before
        piece = np.pad(mono[max(0, start) : stop], (max(0, -start), max(0, stop - mono.size)))
        yield np.abs(librosa.stft(piece, n_fft=n_fft, hop_length=hop_length, center=False))


def _onset_envelope(mono: np.ndarray, sample_rate: int) -> np.ndarray:
    """How strongly something begins, over time: what the beat is tracked on, at any tempo."""
    bands = librosa.filters.mel(sr=sample_rate, n_fft=_TIMING_WINDOW, fmax=0.5 * sample_rate)
    loudness = np.concatenate([bands @ block**2 for block in _magnitudes(mono, _TIMING_WINDOW, _TIMING_HOP)], axis=1)
    return librosa.onset.onset_strength(
        S=librosa.power_to_db(loudness), sr=sample_rate, n_fft=_TIMING_WINDOW, hop_length=_TIMING_HOP
    )


def _tuning(mono: np.ndarray, sample_rate: int, bins_per_octave: int = 12) -> float:
    """``librosa.estimate_tuning(y=mono)``: the louder half of all pitches says how far they lie from standard."""
    pitches, levels = [], []
    for block in _magnitudes(mono, _TIMING_WINDOW, _TIMING_WINDOW // 4):
        pitch, level = librosa.piptrack(S=block, sr=sample_rate, n_fft=_TIMING_WINDOW)
        pitches.append(pitch[pitch > 0])
        levels.append(level[pitch > 0])
    pitch, level = np.concatenate(pitches), np.concatenate(levels)
    loud = pitch[level >= np.median(level)] if level.size else pitch
    return librosa.pitch_tuning(loud, bins_per_octave=bins_per_octave)


def _likely_tempo(onset_envelope: np.ndarray, sample_rate: int) -> float:
    """``librosa.feature.tempo(onset_envelope=onset_envelope)``, a stretch of the recording at a time."""
    window = int(librosa.time_to_frames(_TEMPO_WINDOW_SECONDS, sr=sample_rate, hop_length=_TIMING_HOP))
    padded = np.pad(onset_envelope, window // 2, mode="linear_ramp", end_values=0)
    total = np.zeros(window)
    for first in range(0, onset_envelope.size, _BLOCK_FRAMES):
        stop = min(first + _BLOCK_FRAMES, onset_envelope.size)
        total += librosa.feature.tempogram(
            onset_envelope=padded[first : stop + window - 1], win_length=window, center=False
        ).sum(axis=1)
    tempo = librosa.feature.tempo(tg=total[:, None] / onset_envelope.size, sr=sample_rate, hop_length=_TIMING_HOP)
    return float(tempo[0])


def _analyze_timing(mono: np.ndarray, sample_rate: int) -> dict[str, Any]:
    """Track the beat at a tempo the tracker finds."""
    return _track_beat(_onset_envelope(mono, sample_rate), sample_rate)


def _stops(onset_envelope: np.ndarray, sample_rate: int) -> list[tuple[int, int]]:
    """The frames from and to which nothing begins for :data:`_LEAST_STOP_SECONDS`, inside the music.

    Only where the music goes on long enough on both sides to follow its beat; long notes are no stops.
    """
    begins = np.flatnonzero(onset_envelope > _NOTHING_BEGINS * np.percentile(onset_envelope, 90))
    long = np.flatnonzero(np.diff(begins) * _TIMING_HOP >= _LEAST_STOP_SECONDS * sample_rate)
    least = _LEAST_PIECE_SECONDS * sample_rate / _TIMING_HOP
    gaps = [(int(begins[at]), int(begins[at + 1])) for at in long]
    edges = [0, *(edge for gap in gaps for edge in gap), onset_envelope.size]
    # Before each gap and after it the music goes on to the next edge.
    return [
        gap for number, gap in enumerate(gaps)
        if gap[0] - edges[2 * number] >= least and edges[2 * number + 3] - gap[1] >= least
    ]


def _beats_around_stops(onset_envelope: np.ndarray, sample_rate: int, bpm: float, stops: list[tuple[int, int]]) -> np.ndarray:
    """The frames of the beats, followed anew after every stop, with even beats through the silence.

    The tracker wants an even beat all the way. Over a silence that is not a whole number of beats long it would bend the
    beats of the music beside it.
    """
    pieces, start = [], 0
    for last, first in [*stops, (onset_envelope.size, None)]:
        end = min(last + _STOP_MARGIN, onset_envelope.size)
        _tempo, found = librosa.beat.beat_track(
            onset_envelope=onset_envelope[start:end], sr=sample_rate, hop_length=_TIMING_HOP, trim=False, bpm=bpm
        )
        if len(found):
            pieces.append(np.asarray(found, dtype=int) + start)
        start = None if first is None else first - _STOP_MARGIN
    period = 60.0 * sample_rate / (_TIMING_HOP * bpm)
    beats = pieces[:1]
    for before, after in zip(pieces, pieces[1:]):
        count = max(1, round((after[0] - before[-1]) / period))
        beats += [np.round(np.linspace(before[-1], after[0], count + 1)[1:-1]).astype(int), after]
    return np.concatenate(beats) if beats else np.array([], dtype=int)


def _track_beat(
    onset_envelope: np.ndarray, sample_rate: int, bpm: float | None = None, *, through_stops: bool = False
) -> dict[str, Any]:
    """Track the beat, at a tempo the tracker finds or at about ``bpm`` beats per minute.

    Every stop starts it anew, unless the silences are known to last whole beats (``through_stops``).
    """
    hop_length = _TIMING_HOP
    if (
        onset_envelope.size < 2
        or float(np.max(onset_envelope)) <= np.finfo(float).eps
    ):
        return {
            "tempoBpm": None,
            "tempoConfidence": None,
            "tempoStable": None,
            "beatsSeconds": [],
            "beatConfidence": None,
            "downbeatsSeconds": [],
            "meter": None,
            "meterConfidence": None,
        }

    likely = _likely_tempo(onset_envelope, sample_rate) if bpm is None else bpm
    tempo = _finite_or_none(float(likely))
    beat_frames = _beats_around_stops(onset_envelope, sample_rate, likely, [] if through_stops else _stops(onset_envelope, sample_rate))
    beats = librosa.frames_to_time(
        beat_frames,
        sr=sample_rate,
        hop_length=hop_length,
    )
    beats = beats[np.isfinite(beats)]
    intervals = np.diff(beats)
    interval_cv = (
        float(np.std(intervals) / np.mean(intervals))
        if intervals.size >= 2 and np.mean(intervals) > 0
        else None
    )
    tempo_stable = bool(interval_cv <= 0.08) if interval_cv is not None else None

    if beat_frames.size:
        valid_frames = beat_frames[
            (beat_frames >= 0) & (beat_frames < onset_envelope.size)
        ]
        beat_strength = (
            float(np.mean(onset_envelope[valid_frames]))
            if valid_frames.size
            else 0.0
        )
        envelope_reference = float(np.percentile(onset_envelope, 90)) or 1.0
        strength_score = min(1.0, beat_strength / envelope_reference)
    else:
        strength_score = 0.0

    stability_score = (
        max(0.0, 1.0 - min(1.0, (interval_cv or 0.5) / 0.25))
        if intervals.size >= 2
        else 0.0
    )
    beat_confidence = (
        float(
            np.clip(
                0.55 * strength_score + 0.45 * stability_score,
                0.0,
                1.0,
            )
        )
        if beat_frames.size >= 2
        else None
    )
    meter, meter_confidence, downbeats = _estimate_meter(
        onset_envelope,
        beat_frames,
        beats,
    )
    return {
        "tempoBpm": tempo if tempo and tempo > 0 else None,
        "tempoConfidence": beat_confidence,
        "tempoStable": tempo_stable,
        "beatsSeconds": [float(value) for value in beats.tolist()],
        "beatConfidence": beat_confidence,
        "downbeatsSeconds": downbeats,
        "meter": meter,
        "meterConfidence": meter_confidence,
    }


def _estimate_meter(
    onset_envelope: np.ndarray,
    beat_frames: np.ndarray,
    beats: np.ndarray,
) -> tuple[int | None, float | None, list[float]]:
    if beat_frames.size < 12:
        return None, None, []

    strengths = np.asarray(
        [
            onset_envelope[frame]
            if 0 <= frame < onset_envelope.size
            else 0.0
            for frame in beat_frames
        ],
        dtype=np.float64,
    )
    candidates: list[tuple[float, int, int]] = []
    for meter in (3, 4):
        phase_means = np.asarray(
            [np.mean(strengths[phase::meter]) for phase in range(meter)]
        )
        order = np.argsort(phase_means)[::-1]
        best = float(phase_means[order[0]])
        second = float(phase_means[order[1]]) if meter > 1 else 0.0
        confidence = max(0.0, (best - second) / (abs(best) + 1e-9))
        candidates.append((confidence, meter, int(order[0])))

    confidence, meter, phase = max(candidates)
    if confidence < 0.12:
        return None, None, []
    downbeats = [float(value) for value in beats[phase::meter].tolist()]
    return meter, float(min(1.0, confidence)), downbeats


def _analyze_tonality(mono: np.ndarray, sample_rate: int) -> dict[str, Any]:
    tuning_bins = _tuning(mono, sample_rate)
    tuning_cents = _finite_or_none(float(tuning_bins) * 100.0)
    chroma = np.concatenate(
        [
            librosa.feature.chroma_stft(S=block**2, sr=sample_rate, tuning=tuning_bins, n_fft=4096)
            for block in _magnitudes(mono, 4096, 2048)
        ],
        axis=1,
    )
    chroma_mean = (
        np.mean(chroma, axis=1)
        if chroma.size
        else np.zeros(12, dtype=np.float64)
    )
    total = float(np.sum(chroma_mean))
    if total <= np.finfo(float).eps or not np.isfinite(chroma_mean).all():
        return {
            "tonalCenter": None,
            "primaryCandidate": None,
            "candidates": [],
            "localRegions": [],
            "chromaticismScore": None,
            "baselineCollections": ["ionian", "aeolian"],
            "key": None,
            "mode": None,
            "symbol": None,
            "confidence": None,
            "tuningOffsetCents": tuning_cents,
            "chromaMean": [0.0] * 12,
            "alternatives": [],
        }

    chroma_normalized = chroma_mean / total
    candidates: list[dict[str, Any]] = []

    # The current deterministic baseline evaluates only the Ionian/major and
    # Aeolian/minor key-profile families. Collection names remain open strings
    # so later models can add modal, mixed, or local tonal interpretations.
    for collection, legacy_mode, profile in BASELINE_COLLECTIONS:
        normalized_profile = profile / np.linalg.norm(profile)
        for root, name in enumerate(KEY_NAMES):
            rotated = np.roll(normalized_profile, root)
            score = float(
                np.dot(chroma_normalized, rotated)
                / (np.linalg.norm(chroma_normalized) + 1e-12)
            )
            candidates.append(
                {
                    "tonalCenter": name,
                    "collection": collection,
                    "displayName": f"{name} {legacy_mode}",
                    "legacyMode": legacy_mode,
                    "score": score,
                    "supportedByBaseline": True,
                }
            )

    candidates.sort(key=lambda item: item["score"], reverse=True)
    best = candidates[0]
    second = candidates[1]
    margin = max(0.0, float(best["score"] - second["score"]))
    confidence = float(np.clip(margin / 0.08, 0.0, 1.0))

    persisted_candidates = []
    for index, item in enumerate(candidates[:5]):
        candidate_confidence = (
            confidence
            if index == 0
            else float(
                np.clip(
                    confidence - (best["score"] - item["score"]) / 0.08,
                    0.0,
                    1.0,
                )
            )
        )
        persisted_candidates.append(
            {
                "tonalCenter": item["tonalCenter"],
                "collection": item["collection"],
                "displayName": item["displayName"],
                "confidence": candidate_confidence,
                "score": float(item["score"]),
                "supportedByBaseline": True,
            }
        )

    primary_candidate = {
        "tonalCenter": best["tonalCenter"],
        "collection": best["collection"],
        "displayName": best["displayName"],
        "confidence": confidence,
        "supportedByBaseline": True,
    }
    alternatives = [
        {
            "symbol": item["displayName"],
            "score": float(item["score"]),
        }
        for item in candidates[1:4]
    ]

    return {
        "tonalCenter": best["tonalCenter"],
        "primaryCandidate": primary_candidate,
        "candidates": persisted_candidates,
        "localRegions": [],
        "chromaticismScore": None,
        "baselineCollections": ["ionian", "aeolian"],
        # Compatibility fields retained until clients adopt primaryCandidate.
        "key": best["tonalCenter"],
        "mode": best["legacyMode"],
        "symbol": best["displayName"],
        "confidence": confidence,
        "scoreMargin": margin,
        "tuningOffsetCents": tuning_cents,
        "chromaMean": [
            float(value) for value in chroma_normalized.tolist()
        ],
        "alternatives": alternatives,
    }


def _finite_or_none(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _check_timeout(started: float, settings: Settings) -> None:
    if time.monotonic() - started > settings.audio_analysis_timeout_seconds:
        raise AudioAnalysisError("Audio analysis timed out.")


def _validate_json_numbers(value: Any) -> None:
    if isinstance(value, dict):
        for child in value.values():
            _validate_json_numbers(child)
    elif isinstance(value, list):
        for child in value:
            _validate_json_numbers(child)
    elif isinstance(value, float) and not math.isfinite(value):
        raise AudioAnalysisError(
            "Audio analysis produced an invalid numerical result."
        )
