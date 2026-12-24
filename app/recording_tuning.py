"""How far a recording lies from standard tuning, in cents (hundredths of a semitone).

Tape speed, a guitar tuned by ear, or an upload that was sped up move every note
of a recording by the same part of a semitone. The note model and the chord
recogniser listen at the pitches of A = 440 Hz: 35 cents beside them a third of
the accompaniment is lost, and halfway between two semitones nearly all of it.

The spectral peaks of the whole recording say where its semitones lie. Each peak
votes with its place between two semitones, taken around a circle, since 49 cents
above one and 51 cents below the next are neighbours. See docs/note-model.md.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
import threading
from typing import Any

import numpy as np

_LOGGER = logging.getLogger(__name__)
#: Less than this is left alone: it costs no notes, and is near what the measuring gets wrong.
LEAST_CENTS = 8.0
#: From here on a musician who plays along hears the difference.
AUDIBLE_CENTS = 15.0
_RATE = 22050
_WINDOW, _HOP = 8192, 4096
_LOWEST_HZ, _HIGHEST_HZ = 100.0, 1800.0
_FAINT = 0.05
#: Peaks that lie anywhere (drums, noise, speech) do not agree on a tuning.
_LEAST_AGREEMENT = 0.12
_LONGEST_SECONDS = 600
_cache: dict[tuple[str, int, int], float] = {}
_lock = threading.Lock()


def measure_tuning(mono: np.ndarray, rate: int = _RATE) -> float:
    """Cents between -50 and 50 that the sounds of ``mono`` lie above A = 440 Hz; 0 when they do not say."""
    mono = np.asarray(mono, dtype=np.float32)[: _LONGEST_SECONDS * rate]
    if mono.size < _WINDOW or not np.all(np.isfinite(mono)):
        return 0.0
    window = np.hanning(_WINDOW).astype(np.float32)
    low, high = int(_LOWEST_HZ * _WINDOW / rate), int(_HIGHEST_HZ * _WINDOW / rate)
    votes, weight = 0j, 0.0
    frames = np.lib.stride_tricks.sliding_window_view(mono, _WINDOW)[::_HOP]
    for first in range(0, len(frames), 256):
        heard = np.abs(np.fft.rfft(frames[first : first + 256] * window, axis=1))
        loudest = heard.max(axis=1, keepdims=True)
        middle = heard[:, low:high]
        before, at, after = (np.log(part + 1e-9) for part in (heard[:, low - 1 : high - 1], middle, heard[:, low + 1 : high + 1]))
        peaks = (at > before) & (at >= after) & (middle > _FAINT * loudest) & (loudest > 1e-4)
        if not peaks.any():
            continue
        between = np.clip((before - after)[peaks] / (2 * (before - 2 * at + after)[peaks] - 1e-12), -0.5, 0.5)
        frequency = (np.nonzero(peaks)[1] + low + between) * rate / _WINDOW
        place = 12 * np.log2(frequency / 440.0)
        loud = np.sqrt(middle[peaks])
        votes += np.sum(loud * np.exp(2j * np.pi * place))
        weight += float(loud.sum())
    if weight <= 0.0 or abs(votes) / weight < _LEAST_AGREEMENT:
        return 0.0
    return float(100.0 * np.angle(votes) / (2.0 * math.pi))


def recording_tuning(path: Path | str) -> float:
    """The tuning of an audio file in cents, or 0 where it is close to standard, unclear or unreadable."""
    path = Path(path)
    try:
        info = path.stat()
        key = (str(path.resolve()), info.st_mtime_ns, info.st_size)
        with _lock:
            if key in _cache:
                return _cache[key]
        import librosa
        import soundfile as sf

        samples, rate = sf.read(str(path), dtype="float32", always_2d=True)
        mono = samples.mean(axis=1)
        if rate != _RATE:
            mono = librosa.resample(mono, orig_sr=rate, target_sr=_RATE)
        cents = measure_tuning(mono)
    except Exception:  # standard tuning is a safe assumption
        _LOGGER.warning("The tuning of a recording could not be measured.", exc_info=True)
        return 0.0
    cents = round(cents, 1) if abs(cents) >= LEAST_CENTS else 0.0
    with _lock:
        if len(_cache) >= 64:
            _cache.clear()
        _cache[key] = cents
    return cents


def at_standard_pitch(mono: np.ndarray, rate: int, target: int, cents: float) -> np.ndarray:
    """``mono`` at the sample rate ``target``, played so much slower or faster that it is in standard tuning.

    A moment of the result at ``t`` seconds is ``t * pace(cents)`` seconds into the recording.
    """
    import librosa

    asked: Any = target if not cents else target / pace(cents)
    return mono if asked == rate else librosa.resample(mono, orig_sr=rate, target_sr=asked)


def pace(cents: float) -> float:
    """Seconds of the recording for each second of it at standard pitch."""
    return 2.0 ** (-cents / 1200.0)


def tuning_note(cents: float) -> str | None:
    """What a musician who plays along needs to know, or ``None`` when nothing."""
    if abs(cents) < AUDIBLE_CENTS:
        return None
    return (
        f"The recording sounds about {abs(round(cents))} cents {'higher' if cents > 0 else 'lower'} than standard tuning "
        "(100 cents are a semitone). The score is written at the nearest pitch; tune to the recording to play along with it."
    )


__all__ = ["AUDIBLE_CENTS", "LEAST_CENTS", "at_standard_pitch", "measure_tuning", "pace", "recording_tuning", "tuning_note"]
