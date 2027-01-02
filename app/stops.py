"""Silences inside a song, after which the beat goes on where it likes.

A song that stops for a few seconds hardly ever stops for a whole number of beats. Everything that looks for an even beat
or for whole bars would bend the music on both sides to make up for it. So a silence is made a little shorter or longer
before the beats and bars are looked at, and gets its real length back afterwards. Nothing that sounds changes its length.

How long it has to be, the music says: a song goes on with much the same groove. What is played just before and just after
is compared, voice by voice, at every distance within two bars. Where that says nothing clear, the beats followed on either
side are only put in one even row. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
import math
from typing import Any

import numpy as np

from app.beat_grid import BeatGrid
from app.tempo_changes import stretched, unstretched

#: So long nothing may sound in a silence that counts, in seconds.
LEAST_STOP_SECONDS = 1.5
#: So many beats on each side say how long a beat is, and so many are needed.
_BEATS_BESIDE, _FEWEST_BEATS = 24, 4
_BEFORE_IT_SOUNDS = 0.25  # a beat may be tracked so much, in beats, before the first sound after the silence
_IN_A_ROW = 0.02  # beats that lie so near to an even row, in beats, stay
_LEAST_LEFT_SECONDS = 0.5  # of a silence that is made shorter
#: The groove is compared over so many seconds on each side, and strokes so near count as together.
_COMPARED_SECONDS, _TOGETHER_SECONDS = 12.0, 0.03
_FEWEST_STROKES = 3
_EDGE_SECONDS = 0.05  # a stroke may lie so much inside the silence
_THE_SAME_SECONDS = 0.05  # silences whose lengths differ less are as good as alike
_STEPS = 48  # places that are tried in a beat
#: The groove is compared in stretches of so many beats: two bars, since the beats may still be eighths.
_BARS, _RATHER_FOUR = (8, 6), 1.2
#: Beats that lie aside on one side of a silence can only be told by a groove that goes on so much better without them.
_SURELY = 1.5
_BEAT_MAY_BE_OFF = np.linspace(-0.012, 0.012, 9)
_CLEARLY = 1.2  # the best distance must be so much better than the one the beats say


class Joined:
    """Times of a song whose silences have another length, and which keeps the tempo of its start."""

    def __init__(
        self, spans: Sequence[tuple[float, float, float]] = (), changes: Sequence[tuple[float, float]] = ()
    ) -> None:
        """``spans`` say from when to when it is silent, and by how many seconds that is made shorter.

        ``changes`` are those of :func:`app.tempo_changes.tempo_changes`. The spans are meant at the tempo of the start.
        """
        self.changes = tuple((float(place), float(speed)) for place, speed in changes)
        self.spans = tuple((float(start), float(end), float(shorter)) for start, end, shorter in spans)
        real, joined, less = [], [], 0.0
        for start, end, shorter in spans:
            real += [start, end]
            joined += [start - less, end - less - shorter]
            less += shorter
        self._real, self._joined = np.array(real), np.array(joined)
        self.silences = list(zip(joined[::2], joined[1::2]))

    def _moved(self, seconds: float, known: np.ndarray, wanted: np.ndarray) -> float:
        if not len(known) or seconds <= known[0]:
            return float(seconds)
        if seconds >= known[-1]:
            return float(seconds + wanted[-1] - known[-1])
        return float(np.interp(seconds, known, wanted))

    @property
    def made(self) -> tuple[tuple[tuple[float, float, float], ...], tuple[tuple[float, float], ...]]:
        """What it takes to make it again."""
        return self.spans, self.changes

    @property
    def goes_on_at(self) -> list[float]:
        """When the music goes on after each silence, in the recording."""
        return [float(unstretched(end, self.changes)) for _start, end, _shorter in self.spans]

    def closed(self, seconds: float) -> float:
        return self._moved(float(stretched(seconds, self.changes)), self._real, self._joined)

    def opened(self, seconds: float) -> float:
        return float(unstretched(self._moved(seconds, self._joined, self._real), self.changes))

    def like(self, other: Joined, bar: float) -> bool:
        """Whether every silence has the same length in both, but for whole bars and a few hundredths of a second."""
        return self.changes == other.changes and len(self.spans) == len(other.spans) and all(
            abs(math.remainder(a[2] - b[2], bar)) < _THE_SAME_SECONDS for a, b in zip(self.spans, other.spans)
        )

    def with_bars(self, bar: float, *, full: bool) -> Joined:
        """The same song with other whole bars in its silences: as many as they last, or only what is needed.

        With next to nothing between them, the music on one side says where the beat is on the other.
        """
        spans = []
        for start, end, shorter in self.spans:
            most = math.floor((end - start - shorter - _LEAST_LEFT_SECONDS) / bar)  # bars that could still go
            more = min(most, -round(shorter / bar)) if full else most
            spans.append((start, end, shorter + more * bar))
        return Joined(spans, self.changes)

    def envelope(self, envelope: np.ndarray, frame_seconds: float) -> np.ndarray:
        """How strongly something begins in every frame, with the silences cut or stretched in the middle."""
        if self.changes:
            size = int(stretched((envelope.size - 1) * frame_seconds, self.changes) / frame_seconds) + 1
            real = unstretched(np.arange(size) * frame_seconds, self.changes) / frame_seconds
            envelope = np.interp(real, np.arange(envelope.size), envelope).astype(envelope.dtype)
        pieces, done = [], 0
        for start, end, shorter in self.spans:
            frames, middle = round(shorter / frame_seconds), round((start + end) / 2 / frame_seconds)
            first = middle - max(0, frames) // 2
            pieces += [envelope[done:first], np.zeros(max(0, -frames), envelope.dtype)]
            done = first + max(0, frames)
        return np.concatenate([*pieces, envelope[done:]])

    def raw(self, raw_transcription: Mapping[str, Any]) -> dict[str, Any]:
        """The same events at their new times."""
        return {
            **raw_transcription,
            "pitchedNoteEvents": [_at(event, self.closed) for event in raw_transcription.get("pitchedNoteEvents", ())],
            "percussionEvents": [_at(event, self.closed) for event in raw_transcription.get("percussionEvents", ())],
        }

    def timing(self, timing: Mapping[str, Any]) -> dict[str, Any]:
        """The same timing, with as many beats in a silence as fit now."""
        found = _timing_at(timing, self.closed)
        usual = float(np.median(np.diff(timing["beatsSeconds"])))
        for start, end in self.silences:
            beats = found["beatsSeconds"]
            before = [beat for beat in beats if beat <= start]
            after = [beat for beat in beats if beat >= end - _BEFORE_IT_SOUNDS * usual]
            if before and after:
                count = max(1, round((after[0] - before[-1]) / usual))
                step = (after[0] - before[-1]) / count
                found["beatsSeconds"] = [*before, *(before[-1] + step * number for number in range(1, count)), *after]
        return found

    def opened_timing(self, timing: Mapping[str, Any]) -> dict[str, Any]:
        return _timing_at(timing, self.opened)

    def opened_grid(self, grid: BeatGrid) -> BeatGrid:
        found = copy.copy(grid)
        found.times = tuple(self.opened(time) for time in grid.times)
        if self.changes:
            found.mode = "following"
        return found


def silences(onsets: Sequence[float], notes: Sequence[tuple[float, float, int, float]]) -> list[tuple[float, float]]:
    """From when to when nothing sounds for :data:`LEAST_STOP_SECONDS` or longer, between the first and the last sound."""
    found, silent_from = [], None
    for start, end in sorted([*((time, time) for time in onsets), *((note[0], note[1]) for note in notes)]):
        if silent_from is not None and start - silent_from >= LEAST_STOP_SECONDS:
            found.append((silent_from, start))
        silent_from = end if silent_from is None else max(silent_from, end)
    return found


def joined_at_stops(
    beats: Any, silent: Sequence[tuple[float, float]], voices: Sequence[Sequence[float]] = (), *, beats_fit: bool = True
) -> Joined | None:
    """The song with its beats in an even row through every silence, or ``None`` where it has none or they lie so.

    ``voices`` are the times at which something is played, each kind by itself. Where the ``beats`` do not fit what is
    played on both sides (``beats_fit``), only their tempo counts.
    """
    if not silent or not isinstance(beats, Sequence) or len(beats) < 2 * _FEWEST_BEATS:
        return None
    times, spans = np.sort(np.asarray(beats, dtype=float)), []
    usual = float(np.median(np.diff(times)))
    for start, end in silent:
        last = int(np.searchsorted(times, start, side="right")) - 1
        first = int(np.searchsorted(times, end - _BEFORE_IT_SOUNDS * usual))
        before, after = times[max(0, last - _BEATS_BESIDE) : last + 1], times[first : first + _BEATS_BESIDE + 1]
        shorter = 0.0
        if min(len(before), len(after)) >= _FEWEST_BEATS and first > last:
            # Tracked beats lie on a coarse raster: only many of them together say how long one is.
            beat = float((before[-1] - before[0] + after[-1] - after[0]) / (len(before) + len(after) - 2))
            shorter = float(times[first] - times[last] - (first - last) * beat)
            shorter = _as_the_groove_goes(voices, start, end, beat, shorter, beats_fit)
            shorter = shorter if abs(shorter) > _IN_A_ROW * beat else 0.0
        spans.append((start, end, shorter))
    return Joined(spans) if any(shorter for _start, _end, shorter in spans) else None


def _as_the_groove_goes(
    voices: Sequence[Sequence[float]], start: float, end: float, beat: float, shorter: float, beats_fit: bool
) -> float:
    """How much shorter the silence has to be, near ``shorter``, for the groove to go on in its bars."""
    apart = _all_apart(voices, start, end)
    if not apart:
        return shorter
    best = None
    for bar in _BARS:
        # A beat that is taken a little too long or too short adds up over the bars compared.
        found = None
        for length in beat * (1.0 + _BEAT_MAY_BE_OFF):
            tried = shorter + np.arange(-bar * _STEPS // 2, bar * _STEPS // 2) * length / _STEPS
            alike = _alike(apart, shorter, length, bar)
            if found is None or alike.max() > found[3].max():
                found = alike.max() - alike.mean(), bar, tried, alike
        if best is None or found[0] > _RATHER_FOUR * best[0]:
            best = found
    _clear, bar, tried, alike = best
    found = float(tried[int(np.argmax(alike))])
    as_tracked = alike[bar * _STEPS // 2]
    if not beats_fit and alike.max() < _CLEARLY * as_tracked:
        return shorter
    if beats_fit:
        whole = slice(0, None, _STEPS)  # with the beats on either side in one row
        in_a_row = alike[whole].max()
        if alike.max() < _SURELY * in_a_row:
            if in_a_row < _CLEARLY * as_tracked:
                return shorter
            found = float(tried[whole][int(np.argmax(alike[whole]))])
    return found


def _all_apart(voices: Sequence[Sequence[float]], start: float, end: float) -> list[tuple[np.ndarray, float]]:
    """For each voice, how long after every stroke before the silence each one behind it comes, and what one pair counts."""
    found = []
    for voice in voices:
        times = np.asarray(voice, dtype=float)
        before = times[(times <= start + _EDGE_SECONDS) & (times > start - _COMPARED_SECONDS)]
        after = times[(times >= end - _EDGE_SECONDS) & (times < end + _COMPARED_SECONDS)]
        if min(len(before), len(after)) >= _FEWEST_STROKES:
            found.append(((after[:, None] - before[None, :]).ravel(), 1.0 / math.sqrt(len(before) * len(after))))
    return found


def _alike(apart: Sequence[tuple[np.ndarray, float]], shorter: float, beat: float, bar: int) -> np.ndarray:
    """How often the same is played at the same place on both sides, in stretches of ``bar`` beats and of half as many.

    The silence is made shorter by ``shorter`` and up to half a stretch less or more, in steps of a part of a beat.
    """
    places = bar * _STEPS
    counted = np.zeros(places)
    for times, worth in apart:
        steps = np.round((times - shorter) * _STEPS / beat).astype(int) % places
        counted += worth * np.bincount(steps, minlength=places)
    counted = 2 * counted + np.roll(counted, places // 2)
    reach = math.ceil(3 * _TOGETHER_SECONDS * _STEPS / beat)
    near = np.exp(-0.5 * (np.arange(-reach, reach + 1) * beat / _STEPS / _TOGETHER_SECONDS) ** 2)
    alike = np.convolve(np.pad(counted, reach, mode="wrap"), near, mode="valid")
    return np.roll(alike, places // 2)  # the least shortening first


def _at(event: Any, moved: Any) -> Any:
    if not isinstance(event, Mapping):
        return event
    times = {
        key: moved(event[key]) for key in ("startSeconds", "endSeconds", "timeSeconds")
        if isinstance(event.get(key), (int, float)) and not isinstance(event[key], bool)
    }
    return {**event, **times}


def _timing_at(timing: Mapping[str, Any], moved: Any) -> dict[str, Any]:
    found = dict(timing)
    for key in ("beatsSeconds", "downbeatsSeconds"):
        if isinstance(timing.get(key), list):
            found[key] = [moved(seconds) for seconds in timing[key]]
    if timing.get("barLineSeconds") is not None:
        found["barLineSeconds"] = moved(timing["barLineSeconds"])
    if timing.get("sections"):
        found["sections"] = [(moved(seconds), beats) for seconds, beats in timing["sections"]]
    if timing.get("shortBars"):
        found["shortBars"] = [{**bar, "seconds": moved(bar["seconds"])} for bar in timing["shortBars"]]
    for key in ("markedInParts", "setParts"):
        if timing.get(key):
            found[key] = [{**bar, "seconds": moved(bar["seconds"])} for bar in timing[key]]
    return found


__all__ = ["LEAST_STOP_SECONDS", "Joined", "joined_at_stops", "silences"]
