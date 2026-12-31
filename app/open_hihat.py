"""Which hi-hats are open, told from how they ring until the next stroke and from what the drummer usually does.

An open hi-hat rings until the foot or the next stroke closes it. A closed one is gone after a tenth of a second, a
ride pings, a crash goes on for seconds. How long and how bright each of them rings differs between drum kits as much
as between these sounds, so every onset is also compared with the other hi-hats and cymbals of the same recording.

First four sets of small trees give each onset a chance of being an open hi-hat, a closed one, a ride and a crash. Then
one more set weighs these against the strokes before and after, half a beat, a beat and a bar away: drummers open the
hi-hat at the same place of every bar.

The trees are made by ``scripts/train_open_hihat.py`` from generated clips. No recording of music is part of them.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from app.drum_voices import KINDS, levelled
from app.second_view import without_drums
from app.small_trees import Trees, load_trees, probabilities

OPEN_HIHAT_VERSION = "open-hihat-v1"
SOUNDS: tuple[str, ...] = ("open", "closed", "ride", "crash")

_MODEL = Path(__file__).with_name("models") / f"{OPEN_HIHAT_VERSION}.json"
_SAMPLE_RATE, _FFT, _HOP = 44_100, 1_024, 441
_BLOCK = 6_000  # frames at a time, one minute, so that a long recording needs little memory
_EDGES = np.geomspace(700, 18_000, 13)
_GROUPS = ((0, 3), (3, 5), (5, 7), (7, 9), (9, 12), (5, 12))  # of the twelve bands between these edges
_HIGHS = 5  # the last group: everything above 3,600 Hz
# How far a stroke has faded so many hundredths of a second after it, or just before the next one if that comes sooner.
_RINGS = (4, 6, 8, 10, 13, 16, 20, 25, 30, 40, 55, 75, 100)
_RUNG_GROUPS = ((_HIGHS, 2, 4), (_HIGHS,))  # looked at in the recording, and in what is left without its lasting tones
_LONGEST = 200
#: Where the fading of the highs after 80 to 250 ms stands among the signs.
_FADED = (12, 14, 16, 17, 19)
#: An onset this likely to hold a hi-hat or cymbal is one of those that are compared.
_HIHAT_LIKE = 0.33
#: With fewer hi-hats and cymbals there is nothing to compare with.
_FEWEST = 9
_REPEATS = ((22, 60), (60, 130), (140, 460))  # hundredths of a second: about half a beat, a beat, a bar
_LONGEST_REPEAT = 500


def open_hihats(mono: np.ndarray, sample_rate: int, times: np.ndarray, strengths: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """The chance of each onset to be an open hi-hat; ``chances`` are those of ``drum_probabilities``."""
    result = np.zeros(len(times))
    if np.count_nonzero(_hihat(chances) >= _HIHAT_LIKE) < _FEWEST:
        return result
    signs, places = ring_signs(envelopes(levelled(mono, sample_rate)), times, strengths, chances)
    model = _model()
    first = np.stack([probabilities(model[sound], signs[places]) for sound in SOUNDS], axis=1)
    result[places] = probabilities(model["together"], np.hstack([habit_signs(times[places], first), signs[places]]))
    return result


def envelopes(audio: np.ndarray) -> np.ndarray:
    """The loudness in dB of twelve high bands every 10 ms, in the recording and in what is left without lasting tones."""
    return np.stack([_bands(audio), _bands(audio - without_drums(audio))])


def _bands(audio: np.ndarray) -> np.ndarray:
    padded = np.pad(np.asarray(audio, dtype=np.float32), (_FFT // 2, _FFT // 2 + _FFT))
    count = 1 + (len(padded) - _FFT) // _HOP
    window = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(_FFT) / _FFT)
    frequencies = np.fft.rfftfreq(_FFT, 1 / _SAMPLE_RATE)
    inside = [(frequencies >= low) & (frequencies < high) for low, high in zip(_EDGES, _EDGES[1:])]
    pieces = []
    for first in range(0, count, _BLOCK):
        starts = np.arange(first, min(count, first + _BLOCK)) * _HOP
        frames = np.lib.stride_tricks.sliding_window_view(padded, _FFT)[starts]
        power = np.abs(np.fft.rfft(frames * window, axis=1)) ** 2
        pieces.append(np.stack([10 * np.log10(power[:, band].mean(axis=1) + 1e-10) for band in inside]))
    return np.concatenate(pieces, axis=1)


def ring_signs(bands: np.ndarray, times: np.ndarray, strengths: np.ndarray, chances: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Describe how each onset rings, by itself and beside the others, and say which hold a hi-hat or cymbal."""
    count, last = len(times), bands.shape[2] - 1
    frames = np.clip(np.rint(times * 100).astype(int) + 1, 0, last)
    places = np.flatnonzero(_hihat(chances) >= _HIHAT_LIKE)
    strokes = frames[places]
    # The next and the last hi-hat or cymbal, at least 40 ms away.
    after, before = np.searchsorted(strokes, frames + 4), np.searchsorted(strokes, frames - 3) - 1
    follows = np.where(after < len(strokes), strokes[np.minimum(after, len(strokes) - 1)], frames + _LONGEST)
    came = np.where(before >= 0, strokes[np.maximum(before, 0)], frames - _LONGEST)
    end = np.maximum(follows - 3, frames + 3)

    signs: list[np.ndarray] = []
    for view, rung in zip(bands.astype(float), _RUNG_GROUPS):
        power = 10 ** (view / 10)
        levels = np.stack([10 * np.log10(power[low:high].mean(axis=0) + 1e-10) for low, high in _GROUPS])
        smooth = np.stack([np.convolve(level, np.ones(3) / 3, "same") for level in levels])

        def at(lines: np.ndarray, moments: np.ndarray) -> np.ndarray:
            return lines[..., np.clip(moments, 0, last)]

        peak = np.max([at(levels, frames + step) for step in range(-1, 4)], axis=0)
        quiet = np.mean([at(levels, frames - step) for step in (3, 4, 5)], axis=0)
        signs += [*np.clip(peak[:_HIGHS] - peak[_HIGHS], -40, 20), *np.clip(peak - quiet, -5, 50)]
        signs += [np.clip(at(smooth[group], np.minimum(frames + ring, end)) - peak[group], -50, 5) for group in rung for ring in _RINGS]
        for group in rung:
            held = at(smooth[group], end)
            closed = np.min([at(smooth[group], follows + step) for step in (6, 8, 10, 12)], axis=0)
            signs += [
                np.clip(closed - held, -40, 30),  # an open hi-hat is cut off by the stroke that closes it
                np.clip(held - peak[group], -50, 5),
                np.clip(at(smooth[group], frames + 8) - quiet[group], -40, 40),  # what this stroke adds to what rang before
            ]
    own = np.array(signs).T
    surely_closed = np.where(chances[:, KINDS.index("closed_hihat")] > 0.5, chances[:, KINDS.index("closed_hihat")], 0)
    surely_closed = surely_closed * (surely_closed > chances[:, KINDS.index("cymbal")]) + 1e-6
    usual = np.array([_weighted_middle(column, surely_closed) for column in own.T])
    compared = places if len(places) > 3 else np.arange(count)
    ranks = [np.searchsorted(np.sort(own[compared, sign]), own[:, sign]) / max(1, len(compared)) for sign in _FADED[:4]]
    short, _middle, long = np.percentile(own[np.ix_(compared, _FADED)], (15, 50, 85), axis=0)
    beside = [own[:, sign] - edge for sign, *edges in zip(_FADED, short, long) for edge in edges]
    until, since = np.minimum(follows - frames, _LONGEST) / 100, np.minimum(frames - came, _LONGEST) / 100
    next_onset = np.minimum(np.append(frames[1:], last + 1 + _LONGEST)[:count] - frames, _LONGEST) / 100
    return np.hstack([
        own, own - usual, np.array(ranks).T, np.array(beside).T, np.tile(long - short, (count, 1)),
        until[:, None], since[:, None], next_onset[:, None],
        np.log2(np.maximum(until, 0.03) / np.maximum(since, 0.03))[:, None],
        chances, strengths[:, None], np.full((count, 1), (surely_closed > 0.1).sum() / max(1, len(places))),
    ]), places  # fmt: skip


def habit_signs(times: np.ndarray, first: np.ndarray) -> np.ndarray:
    """What the hi-hats and cymbals around each one are, by their ``first`` chances: the nearest, and those a repeat away."""
    count, kinds = first.shape
    padded = np.vstack([np.zeros((2, kinds)), first, np.zeros((2, kinds))])
    nearest = np.hstack([padded[step : step + count] for step in (0, 1, 3, 4)])
    at = np.rint(times * 100).astype(int)
    lines = np.zeros((kinds + 1, int(times[-1] * 100) + 1_300))
    for line, values in zip(lines, (*first.T, np.ones(count))):
        np.maximum.at(line, at, values)
    blur = np.exp(-0.5 * (np.arange(-5, 6) / 2) ** 2)
    pulse = np.convolve(lines[-1], blur, "same") + 2 * np.convolve(lines[0], blur, "same")
    alike = np.fft.irfft(np.abs(np.fft.rfft(pulse - pulse.mean(), 2 * len(pulse))) ** 2)[:_LONGEST_REPEAT]
    alike = alike / (alike[0] + 1e-9)
    repeats = [low + int(np.argmax(alike[low:high])) for low, high in _REPEATS]
    near = np.stack([np.lib.stride_tricks.sliding_window_view(np.pad(line, 4), 9).max(axis=1) for line in lines])

    def there(line: int, moments: np.ndarray) -> np.ndarray:
        inside = (moments >= 0) & (moments < near.shape[1])
        return np.where(inside, near[line][np.clip(moments, 0, near.shape[1] - 1)], 0)

    watched = (SOUNDS.index("open"), SOUNDS.index("closed"), kinds)
    away = [(there(line, at - repeat) + there(line, at + repeat)) / 2 for repeat in repeats for line in watched]
    away += [sum(there(line, at + bars * repeats[-1]) for bars in (-2, -1, 1, 2)) / 4 for line in watched]
    ranked = np.sort(first[:, 0])
    whole = np.concatenate([first.mean(axis=0), ranked[-min(4, count)][None]])
    return np.hstack([
        first, nearest, np.array(away).T, np.tile(whole, (count, 1)), np.searchsorted(ranked, first[:, 0])[:, None] / count,
        np.tile(alike[repeats], (count, 1)),
    ])  # fmt: skip


def _hihat(chances: np.ndarray) -> np.ndarray:
    return 1 - (1 - chances[:, KINDS.index("closed_hihat")]) * (1 - chances[:, KINDS.index("cymbal")])


def _weighted_middle(values: np.ndarray, weights: np.ndarray) -> float:
    order = np.argsort(values)
    total = np.cumsum(weights[order])
    return float(values[order][min(len(values) - 1, np.searchsorted(total, total[-1] / 2))])


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved = json.loads(_MODEL.read_text(encoding="utf-8"))
    if saved["version"] != OPEN_HIHAT_VERSION:
        raise RuntimeError("The open hi-hat model does not match this version of PopEx.")
    return {name: load_trees(saved[name]) for name in (*SOUNDS, "together")}


__all__ = ["OPEN_HIHAT_VERSION", "SOUNDS", "envelopes", "habit_signs", "open_hihats", "ring_signs"]
