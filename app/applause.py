"""Where the music of a live recording starts and ends, between the applause of its audience.

Applause holds no pitches: averaged over a second its spectrum is smooth, where
that of music has peaks. A drum kit alone has few peaks too, but its kick is
heard far below the hands of an audience. Only the two ends of a recording are
looked at, and only an audience that is heard for some seconds counts, so a
quiet passage or a shaker in the middle of a song is never touched. See
docs/note-model.md.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

import numpy as np

_LOGGER = logging.getLogger(__name__)
_WINDOW_SECONDS, _STEP_SECONDS = 1.0, 0.5
_FRAME_SECONDS, _HOP_SECONDS = 0.0929, 0.0232
# Of the pitches of music, and of its lowest sounds, in hertz.
_PITCHED, _LOW, _HANDS = (150.0, 4000.0), (35.0, 130.0), (600.0, 4000.0)
_NEIGHBOURS = 31
#: So much below the usual level of the recording nothing is heard.
_QUIET_DB = 30.0
#: Steps of an audience that count, about three seconds.
_LEAST_STEPS = 5
#: A step holds half of the second before it, so the music starts and ends a little inside the outermost one.
_MARGIN_SECONDS = 0.25
#: What is left has to be most of a song.
_LEAST_SHARE = 1.0 / 3.0
_NOTE_END = "hold applause or background noise and no music, so nothing was written there."
# As transcriptions made before said it.
_OLD_NOTE_END = "sound like an audience, so nothing was written there."


class MusicSpan(NamedTuple):
    """When the music starts and ends, and how long the whole recording is, in seconds."""

    start: float
    end: float
    length: float


def _is_applause(peaks_db: float, low_db: float, change_db: float) -> bool:
    """Whether a second without silence is an audience.

    ``peaks_db`` is how far the highest pitches stand above their neighbours,
    ``low_db`` the lowest sounds against those of clapping hands, and
    ``change_db`` how much the level moves: a drum alone leaves gaps.
    """
    return change_db < 18.0 and (
        (peaks_db < 5.5 and low_db < 8.0) or (peaks_db < 6.5 and low_db < -10.0) or (peaks_db < 5.0 and low_db < 14.0)
    )


def _measure(second: np.ndarray, rate: int) -> tuple[float, float, float]:
    from scipy.ndimage import median_filter

    size, hop = round(_FRAME_SECONDS * rate), round(_HOP_SECONDS * rate)
    frames = np.lib.stride_tricks.sliding_window_view(second, size)[::hop]
    power = np.abs(np.fft.rfft(frames * np.hanning(size), axis=1)) ** 2
    band = lambda edges: power[:, int(edges[0] * size / rate) : int(edges[1] * size / rate)]  # noqa: E731
    pitched = band(_PITCHED)
    spectrum = 10.0 * np.log10(pitched.mean(axis=0) + 1e-14)
    peaks = float(np.percentile(spectrum - median_filter(spectrum, _NEIGHBOURS), 97))
    low = float(10.0 * np.log10((band(_LOW).mean() + 1e-14) / (band(_HANDS).mean() + 1e-14)))
    levels = 10.0 * np.log10(pitched.sum(axis=1) + 1e-14)
    return peaks, low, float(np.percentile(levels, 90) - np.percentile(levels, 10))


def music_span(mono: np.ndarray, rate: int) -> tuple[float, float]:
    """The seconds at which the music starts and ends; all of ``mono`` where no audience is heard around it."""
    mono = np.nan_to_num(np.asarray(mono, dtype=np.float64))
    length = len(mono) / rate
    window, step = round(_WINDOW_SECONDS * rate), round(_STEP_SECONDS * rate)
    count = (len(mono) - window) // step + 1
    if count < 2 * _LEAST_STEPS:
        return 0.0, length
    seconds = [mono[index * step : index * step + window] for index in range(count)]
    levels = np.array([10.0 * math.log10(float(np.mean(np.square(second))) + 1e-14) for second in seconds])
    quiet = levels < np.percentile(levels, 95) - _QUIET_DB
    kinds: dict[int, str] = {}

    def kind(index: int) -> str:
        if index not in kinds:
            kinds[index] = "quiet" if quiet[index] else "applause" if _is_applause(*_measure(seconds[index], rate)) else "music"
        return kinds[index]

    def steps_before_music(order: range) -> int:
        """How many steps come before the music, or 0 where they are no audience."""
        clapped = 0
        for place, index in enumerate(order):
            if kind(index) == "music" and sum(kind(later) == "music" for later in order[place : place + 4]) >= 3:
                return place if clapped >= _LEAST_STEPS else 0
            clapped += kind(index) == "applause"
        return 0

    before, after = steps_before_music(range(count)), steps_before_music(range(count - 1, -1, -1))
    start = max(0.0, before * _STEP_SECONDS - _MARGIN_SECONDS) if before else 0.0
    end = (count - 1 - after) * _STEP_SECONDS + _WINDOW_SECONDS - _MARGIN_SECONDS if after else length
    if end - start < _LEAST_SHARE * length:
        return 0.0, length
    return start, end


def recording_music_span(path: Path | str) -> MusicSpan | None:
    """:func:`music_span` of an audio file, or ``None`` when no audience is heard or it cannot be read."""
    try:
        import soundfile as sf

        samples, rate = sf.read(str(path), dtype="float32", always_2d=True)
        length = len(samples) / rate
        start, end = music_span(samples.mean(axis=1), rate)
    except Exception:  # the notes stand; only this check is missing
        _LOGGER.warning("The ends of a recording could not be searched for applause.", exc_info=True)
        return None
    return MusicSpan(start, end, length) if start > 0.0 or end < length else None


def within(span: MusicSpan, moments: Iterable[float]) -> list[bool]:
    """Which of the moments (seconds) lie in the music."""
    return [span.start <= moment <= span.end for moment in moments]


def applause_note(span: MusicSpan) -> str:
    """What a musician needs to know about what was left out."""
    parts = []
    if span.start > 0.0:
        parts.append(f"the first {round(span.start)} seconds")
    if span.end < span.length:
        parts.append(f"the last {max(1, round(span.length - span.end))} seconds")
    ends = " and ".join(parts)
    return f"{ends[0].upper()}{ends[1:]} {_NOTE_END}"


def applause_note_of(warnings: Iterable[object]) -> str | None:
    """The :func:`applause_note` among the warnings of a transcription."""
    return next((text for text in warnings if isinstance(text, str) and text.endswith((_NOTE_END, _OLD_NOTE_END))), None)


__all__ = ["MusicSpan", "applause_note", "applause_note_of", "music_span", "recording_music_span", "within"]
