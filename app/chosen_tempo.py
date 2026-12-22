"""The beat followed again at the tempo a musician chose.

A tracker that hears a wrong tempo (half, double, or four thirds of the real
one) puts every bar in the wrong place, and no later step can repair that. When
the musician says how fast the song goes, the same tracker runs again on the
saved analysis audio with that tempo. The saved analysis is never changed: the
new timing is worked out from it whenever a score or its chords are built.
"""

from __future__ import annotations

import copy
import functools
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np

from app.analysis import AudioAnalysisError, _analyze_timing, _read_wav
from app.config import Settings
from app.score_sources import COMPOUND_METER_REQUESTS, stored_meter_request, stored_tempo_request

TEMPO_SOURCE_MUSICIAN = "musician"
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


@functools.lru_cache(maxsize=8)
def _timing_at(path: str, _modified: int, _size: int, bpm: float) -> dict[str, Any]:
    audio, sample_rate = _read_wav(Path(path))
    mono = np.mean(audio, axis=1, dtype=np.float64)
    timing = _analyze_timing(mono, sample_rate, bpm=bpm)
    beats = timing["beatsSeconds"]
    if len(beats) < _MIN_BEATS_TO_REFINE:
        return timing
    # A tapped tempo is a little off. The beats found with it give the real one.
    return _analyze_timing(mono, sample_rate, bpm=60.0 * (len(beats) - 1) / (beats[-1] - beats[0]))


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


__all__ = ["ChosenTempoError", "TEMPO_SOURCE_MUSICIAN", "chosen_timing", "quarter_tempo"]
