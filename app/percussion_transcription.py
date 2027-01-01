from __future__ import annotations

import math
import os
import re
import stat
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import librosa
import numpy as np
import soundfile as sf

from app.drum_voices import DRUM_VOICES_VERSION, KINDS, WORN_DRUM_VOICES_VERSION, drum_onsets, drum_probabilities
from app.open_hihat import OPEN_HIHAT_VERSION, open_hihats
from app.mono_audio import read_mono
from app.score_limits import MAX_DRUM_EVENTS


DEFAULT_ALGORITHM_VERSION = DRUM_VOICES_VERSION
DULL_DRUMS = "The drums sound far away or dull, as in a phone recording, a hall or a poor copy; some of their hits are missing."
#: Files with so few samples per second end at 5,500 hertz or below. At 4,000 a third of the drum parts are missed.
_TELEPHONE_RATE = 11_025

_SAFE_SLUG_RE = re.compile(r"^[a-z][a-z0-9]*(?:[_-][a-z0-9]+)*$")
_MIN_SAMPLE_RATE = 8_000
_MAX_SAMPLE_RATE = 192_000
_MAX_CHANNELS = 2
_MAX_DURATION_SECONDS = 1_800.0
_MAX_EVENTS = MAX_DRUM_EVENTS
_MIN_EVENT_CAP = 24
_MAX_EVENTS_PER_SECOND = 14.0
# The evidence a kick, a snare or tom, and a hi-hat need. Under a full band the
# drums are partly hidden, and a steady drum part has to show as well (see below).
_MIN_IN_STEM = (0.45, 0.45, 0.50)
_MIN_IN_MIX = (0.34, 0.40, 0.33)
#: The trees for phone recordings, halls and poor copies are asked twice: whether there is a drum part, which has to be
#: clear, and then for its hits, where less is enough. Both were chosen on 240 recordings, half of them phone memos.
_MIN_IN_WORN = (0.35, 0.45, 0.35)
_MIN_AMONG_WORN = (0.15, 0.20, 0.15)
# A kick under a sure snare, or a snare over a sure kick, needs evidence of its own. A bass note that starts with the
# snare sounds much like a kick there.
_SURE = 0.80
_MIN_KICK_UNDER_SURE = 0.80
_MIN_BODY_OVER_SURE = 0.50
# Where the trees for phone recordings hear no drum part, the usual ones are believed by how many of their hits are sure,
# how many are clear, and how many are a clear snare or tom. Of 110 bands with loud guitars and no drums, false parts had
# clear snares in at most 1.3% of their hits where most hits were clear. Drums behind such guitars have few sure hits.
_ENOUGH_SURE, _LEAST_SURE_SHARE, _MOSTLY_CLEAR, _LEAST_SNARES = 0.2, 1 / 12, 0.6, 0.025
# A hit just above what it needs is a possible one, not a likely one.
_LEAST_CONFIDENCE = 0.35
# In a full mix, single clicks and plucks can pass for a drum. A drum part
# keeps coming back, in more than one voice.
_PART_HITS = 5
# Only clear hits show a drum part. The stormy chords of a piano sonata pass for
# kicks and now and then for a faint tom, never clearly for two kinds of drum.
_CLEAR_CONFIDENCE = 0.5
_PART_SECONDS = 12.0
# Once a song has a drum part of this many onsets, one drum alone counts too, where so many clear hits
# of it are near: many songs begin with a hi-hat, or have verses with nothing else.
_SURE_PART, _ALONE_HITS, _ALONE_SECONDS = 24, 8, 6.0
# The usual trees miss a drum part when they hear less than this share of its onsets, and it is
# one when it sounds in this share of the recording. Of 160 pop arrangements without drums, played
# clean and as a phone memo, two had a false part, in up to 22% of them; of 22 classical pieces two, in up
# to 14%. In 16 phone memos of bands with drums the part went through 51% or more.
_WORN_SHARE, _WORN_COVERAGE, _WORN_STRETCH_SECONDS = 0.6, 0.4, 4.0
# The chance of being an open hi-hat that takes one out of the cymbals, and out of the closed hi-hats, which most hi-hats
# are. Both were chosen on made-up clips with drum kits the trees had not heard.
_OPEN_AMONG_CYMBALS, _OPEN_AMONG_CLOSED = 0.6, 0.8
_HIHATS = frozenset({"closed_hihat", "open_hihat", "cymbal"})
_UNKNOWN_CONFIDENCE = 0.49
_EPSILON = float(np.finfo(np.float64).tiny)


class PercussionTranscriptionError(RuntimeError):
    """A percussion transcription request could not be completed safely."""


def transcribe_percussion_audio(
    audio_path: Path,
    *,
    source_kind: str,
    algorithm_version: str = DEFAULT_ALGORITHM_VERSION,
) -> dict[str, Any]:
    """Return deterministic raw percussion-event candidates for one local WAV."""
    safe_source_kind = _safe_slug(source_kind, "source kind", limit=64)
    safe_algorithm_version = _safe_slug(
        algorithm_version,
        "algorithm version",
        limit=128,
        allow_period=True,
    )
    mono, sample_rate, channels, duration_seconds = _read_mono(audio_path)
    warnings: list[str] = []
    if safe_source_kind == "full_mix":
        warnings.append(
            "Full-mix transcription may include non-percussion transients; "
            "a drums stem is preferred."
        )

    event_cap = min(
        _MAX_EVENTS,
        max(
            _MIN_EVENT_CAP,
            int(math.ceil(duration_seconds * _MAX_EVENTS_PER_SECOND)),
        ),
    )
    diagnostics: dict[str, Any] = {
        "sampleRate": sample_rate,
        "channels": channels,
        "durationSeconds": _round_seconds(duration_seconds),
        "timeResolutionSeconds": 0.01,
        "onsetsHeard": 0,
        "onsetCandidatesBeforeCap": 0,
        "eventCap": event_cap,
        "eventsReturned": 0,
        "strengthScale": "relative_onset_energy",
        "labelsAreBroad": True,
    }

    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    rms = (
        float(np.sqrt(np.mean(np.square(mono), dtype=np.float64)))
        if mono.size
        else 0.0
    )
    if peak <= 1e-7 or rms <= 1e-8:
        warnings.append("No reliable percussion onsets were detected.")
        result = {
            "algorithmVersion": safe_algorithm_version,
            "sourceKind": safe_source_kind,
            "events": [],
            "warnings": warnings,
            "diagnostics": diagnostics,
        }
        _validate_json_result(result)
        return result

    try:
        times, strengths, features = drum_onsets(mono, sample_rate)
        probabilities = drum_probabilities(times, strengths, features)
    except (FloatingPointError, RuntimeError, TypeError, ValueError) as exc:
        raise PercussionTranscriptionError(
            "Percussion onset analysis could not be completed."
        ) from exc

    full_mix = safe_source_kind == "full_mix"
    diagnostics["onsetsHeard"] = len(times)
    found = _hits_per_onset(times, strengths, probabilities, full_mix=full_mix)
    worn = _worn_part(times, strengths, features, found, duration_seconds) if full_mix else None
    if worn:
        found = worn
        diagnostics["drumVoices"] = WORN_DRUM_VOICES_VERSION
        warnings.append(DULL_DRUMS)
    if full_mix and found:
        in_part = set() if worn == {} else _with_one_drum(_timed(times, found), _found_in_part(times, found))
        if not in_part:
            warnings.append(
                "Some short noises were heard, but no steady drum part, so no drums were written."
            )
        found = {index: hits for index, hits in found.items() if index in in_part}
    if not worn and any(_kinds(hits) & _HIHATS for hits, _ in found.values()):
        # A phone or a hall blurs how a hi-hat rings, so there the broad voice stays.
        try:
            found = _with_open_hihats(found, open_hihats(mono, sample_rate, times, strengths, probabilities))
        except (FloatingPointError, OSError, RuntimeError, TypeError, ValueError):
            pass  # the hits are heard; the broad voices stay
        else:
            diagnostics["openHihats"] = OPEN_HIHAT_VERSION

    diagnostics["onsetCandidatesBeforeCap"] = len(found)
    if len(found) > event_cap:
        strongest = sorted(found, key=lambda index: (-strengths[index], index))[:event_cap]
        found = {index: found[index] for index in sorted(strongest)}
        warnings.append(
            "Event density exceeded the baseline limit; weaker onset candidates "
            "were omitted."
        )
    if not found:
        warnings.append("No reliable percussion onsets were detected.")

    events: list[dict[str, Any]] = []
    for number, (index, (hits, event_warnings)) in enumerate(found.items(), start=1):
        strength = _unit_interval(strengths[index])
        raw_time = min(duration_seconds, float(times[index]))
        feature = _spectral_features(mono, int(round(raw_time * sample_rate)), sample_rate)
        events.append(
            {
                "id": f"r{number:06d}",
                "sourceKind": safe_source_kind,
                "timeSeconds": _round_seconds(raw_time),
                "strength": round(strength, 3),
                "hits": hits,
                "rawFeatureSummary": {
                    "lowBandRatio": round(feature["lowBandRatio"], 3),
                    "midBandRatio": round(feature["midBandRatio"], 3),
                    "highBandRatio": round(feature["highBandRatio"], 3),
                    "spectralCentroidHz": _round_hz(feature["spectralCentroidHz"]),
                    "spectralRolloffHz": _round_hz(feature["spectralRolloffHz"]),
                    "transientStrength": round(strength, 3),
                },
                "warnings": event_warnings,
            }
        )

    diagnostics["eventsReturned"] = len(events)
    result = {
        "algorithmVersion": safe_algorithm_version,
        "sourceKind": safe_source_kind,
        "events": events,
        "warnings": warnings,
        "diagnostics": diagnostics,
    }
    _validate_json_result(result)
    return result


def drums_note(warnings: Iterable[object], hits: int, sample_rate: object) -> str | None:
    """What a score says about drums that the sound of the recording hides.

    ``warnings`` are those of the transcription, ``hits`` the drum hits it found and
    ``sample_rate`` that of the file as it was added.
    """
    if hits:
        dull = any(isinstance(text, str) and text.endswith(DULL_DRUMS) for text in warnings)  # after "full_mix: "
        return DULL_DRUMS if dull else None
    if isinstance(sample_rate, int) and 0 < sample_rate <= _TELEPHONE_RATE:
        return (
            f"No drums were heard, but this file holds no sounds above {sample_rate // 2:,} hertz, like a phone call, "
            "and drums are often missed in such files. If somebody drums in the song, look for a better copy."
        )
    return None


_Found = dict[int, tuple[list[dict[str, Any]], list[str]]]
_Timed = Mapping[int, tuple[float, Sequence[Mapping[str, Any]]]]


def _timed(times: np.ndarray, found: _Found) -> _Timed:
    return {index: (float(times[index]), hits) for index, (hits, _) in found.items()}


def _found_in_part(times: np.ndarray, found: _Found) -> set[int]:
    return _in_drum_part(_timed(times, found))


def _worn_part(
    times: np.ndarray, strengths: np.ndarray, features: np.ndarray, found: _Found, duration_seconds: float
) -> _Found | None:
    """The drums of a phone recording, a hall or a poor copy, or ``None`` when ``found`` holds them already.

    Trees that know such recordings are believed only where the usual ones miss
    most of a drum part that goes through much of the recording. A recording
    without drums can hold a few bars that sound like some. Nothing at all is
    returned where these hear no drums and what the usual trees hear does not :func:`sound like some <_sounds_like_drums>`.
    """
    try:
        probabilities = drum_probabilities(times, strengths, features, worn=True)
    except (FloatingPointError, OSError, RuntimeError, TypeError, ValueError):
        return None  # the usual trees have answered
    strict = _hits_per_onset(times, strengths, probabilities, full_mix=True, needed=_MIN_IN_WORN)
    part = _found_in_part(times, strict)
    usual = _found_in_part(times, found)
    if usual and not part:
        return None if _sounds_like_drums([found[index][0] for index in usual]) else {}
    if len(usual) >= _WORN_SHARE * len(part):
        return None
    stretches = {int(times[index] // _WORN_STRETCH_SECONDS) for index in part}
    if len(stretches) * _WORN_STRETCH_SECONDS < _WORN_COVERAGE * duration_seconds:
        return None
    # Among steady drums, less evidence is enough for each hit.
    return _hits_per_onset(times, strengths, probabilities, full_mix=True, needed=_MIN_AMONG_WORN)


def _sounds_like_drums(part: Sequence[Sequence[Mapping[str, Any]]]) -> bool:
    """Whether the hits at each onset of a part are those of drums, when only the usual trees hear it."""
    surest = [max(hit["confidence"] for hit in hits) for hits in part]
    share = lambda true: sum(true) / len(part)  # noqa: E731
    sure = share(confidence >= _SURE for confidence in surest)
    if sure >= _ENOUGH_SURE:
        return True
    bodies = share(any(hit["kind"] in ("snare", "tom") and hit["confidence"] >= _CLEAR_CONFIDENCE for hit in hits) for hits in part)
    if bodies < _LEAST_SNARES:
        return False
    return sure >= _LEAST_SURE_SHARE or share(confidence >= _CLEAR_CONFIDENCE for confidence in surest) >= _MOSTLY_CLEAR


def _hits_per_onset(
    times: np.ndarray,
    strengths: np.ndarray,
    probabilities: np.ndarray,
    *,
    full_mix: bool,
    needed: tuple[float, ...] | None = None,
) -> _Found:
    """Decide which drums sound at each onset, in time order; ``needed`` is the evidence for a kick, a body and a hi-hat."""
    kick, snare, tom, closed, cymbal = (probabilities[:, KINDS.index(kind)] for kind in KINDS)
    body = np.maximum(snare, tom)
    hat = 1.0 - (1.0 - closed) * (1.0 - cymbal)
    min_kick, min_body, min_hat = needed or (_MIN_IN_MIX if full_mix else _MIN_IN_STEM)

    def confidence(evidence: float, least: float) -> float:
        if not full_mix:
            return max(evidence, _LEAST_CONFIDENCE)
        share = max(0.0, evidence - least) / (1.0 - least)
        return _LEAST_CONFIDENCE + (1.0 - _LEAST_CONFIDENCE) * share

    kicked = (kick >= min_kick) & ((body < _SURE) | (kick >= _MIN_KICK_UNDER_SURE))
    struck = (body >= min_body) & ((kick < _SURE) | (body >= _MIN_BODY_OVER_SURE))
    covered = kicked | struck
    found: dict[int, tuple[list[dict[str, Any]], list[str]]] = {}
    for index in range(len(times)):
        chosen: list[tuple[str, float]] = []
        warnings: list[str] = []
        if kicked[index]:
            chosen.append(("kick", confidence(kick[index], min_kick)))
        if struck[index]:
            chosen.append(("snare" if snare[index] >= tom[index] else "tom", confidence(body[index], min_body)))
        if hat[index] >= min_hat:
            kind = "closed_hihat" if closed[index] >= cymbal[index] else "cymbal"
            chosen.append((kind, confidence(hat[index], min_hat)))
            if covered[index] and hat[index] < _LEAST_CONFIDENCE:
                warnings.append("A high drum is mostly covered here; the hits around it suggest it.")
        if len(chosen) > 1:
            warnings.append("Independent evidence supports simultaneous broad hit candidates.")
        if not chosen:
            heard = 1.0 - float(np.prod(1.0 - probabilities[index]))
            # An isolated drum recording holds nothing but drums, so a strong
            # sound there is one even when none of the voices fits.
            if heard < 0.5 and (full_mix or strengths[index] < 0.5):
                continue
            chosen.append(("unknown_percussion", _UNKNOWN_CONFIDENCE))
            warnings.append(
                "Spectral evidence was ambiguous; only a broad percussion candidate "
                "is reported."
            )
        found[index] = (
            [{"kind": kind, "confidence": round(_unit_interval(value), 3)} for kind, value in chosen],
            warnings,
        )
    return found


def _with_open_hihats(found: _Found, chances: np.ndarray) -> _Found:
    """Name the hi-hats that clearly ring open. No hit is added or left out, and its confidence stays."""
    least = {"cymbal": _OPEN_AMONG_CYMBALS, "closed_hihat": _OPEN_AMONG_CLOSED}
    return {
        index: (
            [{**hit, "kind": "open_hihat"} if chances[index] >= least.get(hit["kind"], math.inf) else hit for hit in hits],
            warnings,
        )
        for index, (hits, warnings) in found.items()
    }


def _kinds(hits: Sequence[Mapping[str, Any]]) -> set[str]:
    return {hit["kind"] for hit in hits}


def events_in_drum_part(events: Sequence[Mapping[str, Any]]) -> list[bool]:
    """Say for every percussion event whether a steady drum part plays around it."""
    found = {index: (float(event["timeSeconds"]), event["hits"]) for index, event in enumerate(events)}
    kept = _with_one_drum(found, _in_drum_part(found))
    return [index in kept for index in range(len(events))]


def _in_drum_part(found: _Timed) -> set[int]:
    """Return the onsets, given as ``(seconds, hits)`` in time order, with a steady drum part around them.

    That is several clear snares or toms, or several clear hi-hats of their own, next to
    several clear hits of another voice.
    """
    voices = _clear_hits(found)
    return {
        index
        for index, (time, _hits) in found.items()
        if sum(_near(own, time, _PART_SECONDS) >= _PART_HITS for own in voices) >= 2
    }


def _with_one_drum(found: _Timed, part: set[int]) -> set[int]:
    """Add the stretches in which one drum alone goes on to the drum part of a song that surely has one."""
    if len(part) < _SURE_PART:
        return part
    voices = _clear_hits(found)
    return part | {
        index
        for index, (time, _hits) in found.items()
        if any(_near(own, time, _ALONE_SECONDS) >= _ALONE_HITS for own in voices)
    }


def _clear_hits(found: _Timed) -> list[list[float]]:
    """When the kick, the snare or toms, and a hi-hat or cymbal of its own are clearly heard."""
    kick: list[float] = []
    body: list[float] = []
    hat: list[float] = []
    for time, hits in found.values():
        clear = _kinds([hit for hit in hits if hit["confidence"] >= _CLEAR_CONFIDENCE])
        if "kick" in clear:
            kick.append(time)
        if clear & {"snare", "tom"}:
            body.append(time)
        if clear and _kinds(hits) <= _HIHATS:
            hat.append(time)
    return [kick, body, hat]


def _near(moments: Sequence[float], time: float, seconds: float) -> int:
    return int(np.searchsorted(moments, time + seconds) - np.searchsorted(moments, time - seconds))


def _safe_slug(
    value: object,
    label: str,
    *,
    limit: int,
    allow_period: bool = False,
) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
        or "\x00" in value
    ):
        raise PercussionTranscriptionError(f"The {label} is invalid.")
    pattern = (
        re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")
        if allow_period
        else _SAFE_SLUG_RE
    )
    if pattern.fullmatch(value) is None:
        raise PercussionTranscriptionError(f"The {label} is invalid.")
    return value


def _read_mono(path: Path) -> tuple[np.ndarray, int, int, float]:
    """The channels together, read a stretch at a time, so that a long recording needs little memory."""
    if not isinstance(path, Path) or "\x00" in os.fspath(path):
        raise PercussionTranscriptionError(
            "The percussion audio input is invalid."
        )
    try:
        path_info = path.lstat()
    except (FileNotFoundError, NotADirectoryError, OSError) as exc:
        raise PercussionTranscriptionError(
            "The percussion audio input is missing or unavailable."
        ) from exc
    if stat.S_ISLNK(path_info.st_mode) or not stat.S_ISREG(path_info.st_mode):
        raise PercussionTranscriptionError(
            "The percussion audio input must be a regular non-symlink file."
        )
    try:
        descriptor = sf.info(path)
    except (RuntimeError, OSError, ValueError) as exc:
        raise PercussionTranscriptionError(
            "The percussion audio input is unreadable or corrupted."
        ) from exc
    if str(descriptor.format).upper() not in {"WAV", "WAVEX"}:
        raise PercussionTranscriptionError(
            "The percussion audio input must be a readable WAV file."
        )
    sample_rate = int(descriptor.samplerate)
    channels = int(descriptor.channels)
    frames = int(descriptor.frames)
    if sample_rate < _MIN_SAMPLE_RATE or sample_rate > _MAX_SAMPLE_RATE:
        raise PercussionTranscriptionError(
            "The percussion audio sample rate is unsupported."
        )
    if channels < 1 or channels > _MAX_CHANNELS:
        raise PercussionTranscriptionError(
            "The percussion audio channel count is unsupported."
        )
    if frames <= 0:
        raise PercussionTranscriptionError(
            "The percussion audio input is empty."
        )
    duration_seconds = float(frames / sample_rate)
    if (
        not math.isfinite(duration_seconds)
        or duration_seconds <= 0
        or duration_seconds > _MAX_DURATION_SECONDS
    ):
        raise PercussionTranscriptionError(
            "The percussion audio duration is unsupported."
        )
    try:
        mono, decoded_rate = read_mono(path, precise=True)
    except (RuntimeError, OSError, ValueError) as exc:
        raise PercussionTranscriptionError(
            "The percussion audio input is unreadable or corrupted."
        ) from exc
    if decoded_rate != sample_rate or mono.shape != (frames,):
        raise PercussionTranscriptionError(
            "The percussion audio input has unsupported sample data."
        )
    if not np.isfinite(mono).all():
        raise PercussionTranscriptionError(
            "The percussion audio input contains invalid numerical samples."
        )
    return mono, sample_rate, channels, duration_seconds


def _spectral_features(
    mono: np.ndarray,
    onset_sample: int,
    sample_rate: int,
) -> dict[str, float]:
    start = max(0, onset_sample - int(round(0.020 * sample_rate)))
    end = min(
        mono.size,
        onset_sample + int(round(0.160 * sample_rate)),
    )
    segment = np.asarray(mono[start:end], dtype=np.float32)
    if segment.size < 64:
        segment = np.pad(segment, (0, 64 - segment.size))
    segment = np.asarray(segment, dtype=np.float64)
    segment -= float(np.mean(segment))
    n_fft = 2_048 if sample_rate >= 16_000 else 1_024
    if segment.size < n_fft:
        segment = np.pad(segment, (0, n_fft - segment.size))
    magnitude = np.abs(
        librosa.stft(
            segment.astype(np.float32),
            n_fft=n_fft,
            hop_length=max(64, n_fft // 8),
            window="hann",
            center=False,
        )
    )
    power = np.sum(
        np.square(magnitude, dtype=np.float64),
        axis=1,
    )
    frequencies = librosa.fft_frequencies(
        sr=sample_rate,
        n_fft=n_fft,
    )
    valid = frequencies >= 30.0
    total_energy = max(
        float(np.sum(power[valid], dtype=np.float64)),
        _EPSILON,
    )
    masks = (
        (frequencies >= 30.0) & (frequencies < 250.0),
        (frequencies >= 250.0) & (frequencies < 4_000.0),
        frequencies >= 4_000.0,
    )
    energies = tuple(
        max(0.0, float(np.sum(power[mask], dtype=np.float64)))
        for mask in masks
    )
    ratios = tuple(
        _unit_interval(energy / total_energy)
        for energy in energies
    )
    aggregate_magnitude = np.sqrt(
        power,
        dtype=np.float64,
    )[:, np.newaxis]
    centroid = float(
        np.asarray(
            librosa.feature.spectral_centroid(
                S=aggregate_magnitude,
                freq=frequencies[:, np.newaxis],
            )
        ).reshape(-1)[0]
    )
    rolloff = float(
        np.asarray(
            librosa.feature.spectral_rolloff(
                S=aggregate_magnitude,
                freq=frequencies[:, np.newaxis],
                roll_percent=0.85,
            )
        ).reshape(-1)[0]
    )
    values = (*ratios, centroid, rolloff)
    if not all(math.isfinite(float(value)) for value in values):
        raise PercussionTranscriptionError(
            "Percussion spectral analysis produced invalid numerical data."
        )
    return {
        "lowBandRatio": ratios[0],
        "midBandRatio": ratios[1],
        "highBandRatio": ratios[2],
        "spectralCentroidHz": max(0.0, centroid),
        "spectralRolloffHz": max(0.0, rolloff),
    }


def _unit_interval(value: float) -> float:
    if not math.isfinite(float(value)):
        return 0.0
    return float(np.clip(float(value), 0.0, 1.0))


def _round_seconds(value: float) -> float:
    return round(max(0.0, float(value)), 3)


def _round_hz(value: float) -> int:
    return max(0, int(round(float(value) / 10.0) * 10))


def _validate_json_result(value: object) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise PercussionTranscriptionError(
                    "Percussion transcription produced an invalid result."
                )
            _validate_json_result(item)
        return
    if isinstance(value, list):
        for item in value:
            _validate_json_result(item)
        return
    if (
        isinstance(value, bool)
        or value is None
        or isinstance(value, str)
    ):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float) and math.isfinite(value):
        return
    raise PercussionTranscriptionError(
        "Percussion transcription produced an invalid result."
    )
