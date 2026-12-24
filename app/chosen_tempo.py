"""The beat followed again at a tempo a musician chose, or one the drums support.

A tracker that hears a wrong tempo (half, double, or four thirds of the real
one) puts every bar in the wrong place, and no later step can repair that. When
the musician says how fast the song goes, the same tracker runs again on the
saved analysis audio with that tempo. The saved analysis is never changed: the
new timing is worked out from it whenever a score or its chords are built.
"""

from __future__ import annotations

import copy
import functools
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from app.analysis import AudioAnalysisError, _onset_envelope, _read_wav, _track_beat
from app.beat_grid import RELATED_TEMPOS, is_better_tempo, is_misheard_tempo, tempo_fit
from app.config import Settings
from app.score_sources import COMPOUND_METER_REQUESTS, stored_meter_request, stored_tempo_request

TEMPO_SOURCE_MUSICIAN = "musician"
TEMPO_SOURCE_DRUMS = "drums"
TEMPO_SOURCE_NOTES = "notes"
_MIN_SUPPORTED_BPM = 55.0
_MAX_SUPPORTED_BPM = 185.0
_SAME_COUNT = 1.2  # tempos this close are the same count, followed a little differently
_MAX_QUARTER_BPM = 300.0
_MIN_BEATS_TO_REFINE = 8


class ChosenTempoError(RuntimeError):
    """The recording's beat could not be followed at the chosen tempo."""


def quarter_tempo(record: Mapping[str, Any] | None) -> float | None:
    """The chosen tempo in quarter notes per minute, or ``None`` when it is detected.

    In 6/8 and 12/8 the musician counts dotted quarters, one and a half
    quarter notes each.
    """
    tempo = stored_tempo_request(record)
    if tempo is None:
        return None
    if stored_meter_request(record) in COMPOUND_METER_REQUESTS:
        return min(_MAX_QUARTER_BPM, tempo * 1.5)
    return float(tempo)


@functools.lru_cache(maxsize=2)
def _envelope_of(path: str, _modified: int, _size: int) -> tuple[np.ndarray, int]:
    """What the beat is tracked on. It is the same at every tempo, and most of the work."""
    audio, sample_rate = _read_wav(Path(path))
    envelope = _onset_envelope(np.mean(audio, axis=1, dtype=np.float64), sample_rate)
    envelope.setflags(write=False)
    return envelope, sample_rate


@functools.lru_cache(maxsize=8)
def _timing_at(path: str, modified: int, size: int, bpm: float) -> dict[str, Any]:
    envelope, sample_rate = _envelope_of(path, modified, size)
    timing = _track_beat(envelope, sample_rate, bpm=bpm)
    beats = timing["beatsSeconds"]
    if len(beats) < _MIN_BEATS_TO_REFINE:
        return timing
    # A tapped tempo is a little off. The beats found with it give the real one.
    return _track_beat(envelope, sample_rate, bpm=60.0 * (len(beats) - 1) / (beats[-1] - beats[0]))


def chosen_timing(
    job_id: str, settings: Settings, record: Mapping[str, Any] | None, timing: Mapping[str, Any]
) -> dict[str, Any]:
    """``timing`` as analyzed, or followed again at the tempo the musician chose."""
    bpm = quarter_tempo(record)
    if bpm is None:
        return dict(timing)
    path = Path(settings.exports_dir) / job_id / "analysis.wav"
    try:
        state = path.lstat()
        found = _timing_at(str(path), state.st_mtime_ns, state.st_size, bpm)
    except (OSError, AudioAnalysisError) as exc:
        raise ChosenTempoError(
            "The prepared recording is needed to follow the tempo you chose. Prepare it again, "
            "or let the tempo be detected."
        ) from exc
    if len(found["beatsSeconds"]) < 2 or found["tempoBpm"] is None:
        raise ChosenTempoError("No beat could be followed at the tempo you chose. Check the number, or let it be detected.")
    dotted = stored_meter_request(record) in COMPOUND_METER_REQUESTS
    return {**copy.deepcopy(found), "tempoSource": TEMPO_SOURCE_MUSICIAN, "dottedBeat": dotted}


def timing_the_drums_support(
    job_id: str,
    settings: Settings,
    timing: Mapping[str, Any],
    *,
    drum_hits: Sequence[tuple[float, str]],
    starts: Sequence[float],
) -> dict[str, Any]:
    """``timing``, or the beat followed at a related tempo when the drums contradict it.

    Syncopated sixteenths can make a tracker count, say, four beats where three
    are played. Then the snare repeats nowhere and the notes fall on thirds of
    a beat. If at one related tempo both signs clear, that tempo is used.
    """
    fit = tempo_fit(timing.get("beatsSeconds"), drum_hits=drum_hits, starts=starts)
    if fit is None or not is_misheard_tempo(fit):
        return dict(timing)
    beats = timing["beatsSeconds"]
    tracked = 60.0 * (len(beats) - 1) / (beats[-1] - beats[0])
    path = Path(settings.exports_dir) / job_id / "analysis.wav"
    fitting = []
    for share in RELATED_TEMPOS:
        if not _MIN_SUPPORTED_BPM <= tracked * share <= _MAX_SUPPORTED_BPM:
            continue
        try:
            state = path.lstat()
            found = _timing_at(str(path), state.st_mtime_ns, state.st_size, tracked * share)
        except (OSError, AudioAnalysisError):
            return dict(timing)  # without the recording the tracked beats stand
        other = tempo_fit(found["beatsSeconds"], drum_hits=drum_hits, starts=starts)
        if other is not None and is_better_tempo(other, fit) and found["tempoBpm"] is not None:
            fitting.append((other[0], found))
    if not fitting:
        return dict(timing)
    # A backbeat also fits at twice the tempo; the slower one is how it is counted.
    slowest = min(found["tempoBpm"] for _backbeat, found in fitting)
    _backbeat, best = max(
        (item for item in fitting if item[1]["tempoBpm"] <= _SAME_COUNT * slowest), key=lambda item: item[0]
    )
    return {**copy.deepcopy(best), "tempoSource": TEMPO_SOURCE_DRUMS, "misheardBpm": round(tracked, 1)}


__all__ = [
    "ChosenTempoError",
    "TEMPO_SOURCE_DRUMS",
    "TEMPO_SOURCE_MUSICIAN",
    "TEMPO_SOURCE_NOTES",
    "chosen_timing",
    "quarter_tempo",
    "timing_the_drums_support",
]
