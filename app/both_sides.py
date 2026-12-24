"""Both sides of a stereo recording in one channel, without losing what stands wide.

Adding left and right weakens what the two sides hold in opposite phase: a
guitar or a piano recorded with two microphones, a chorus or a reverb. Here each
small patch of time and pitch is looked at by itself. Where the sides work
against each other, one is turned before they are added. See docs/note-model.md.
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
import os

import numpy as np

_FRAME_SECONDS = 0.0929
_OVERLAP = 4
#: Patches of about 30 hertz and a fifth of a second, over which the sides are compared.
_PATCH = (3, 9)
#: From this much agreement (-1 to 1) down a side is turned, fully so a little below it.
_TURNED_BELOW, _SOFTNESS = -0.45, 0.15
#: Of what the right side holds. In songs it is mostly below 0.1. More of it is an instrument that is wide as a whole:
#: turned, it drowns the rest, as a synthesizer made of two opposite sides (above 0.8) does.
_MOST_TURNED = 0.25
_BLOCK_FRAMES, _CONTEXT_FRAMES = 1024, 16


def _joined(left: np.ndarray, right: np.ndarray, size: int) -> tuple[np.ndarray, float, float]:
    """Half the sum of both sides, how much of the right one was turned, and all it holds."""
    from scipy.ndimage import uniform_filter
    from scipy.signal import istft, stft

    options = {"nperseg": size, "noverlap": size - size // _OVERLAP}
    a, b = (stft(side, **options)[2] for side in (left, right))
    smooth = lambda values: uniform_filter(values, _PATCH)  # noqa: E731
    agreement = smooth((a * b.conj()).real) / np.sqrt(smooth(np.abs(a) ** 2) * smooth(np.abs(b) ** 2) + 1e-12)
    turn = np.clip((agreement - _TURNED_BELOW) / _SOFTNESS, -1.0, 1.0)
    held = np.abs(b) ** 2
    joined = istft((a + turn * b) / 2, **options)[1]
    return joined[: len(left)], float(held[turn < 0].sum()), float(held.sum())


def one_channel(samples: np.ndarray, rate: int) -> np.ndarray:
    """``samples`` (frames by channels) as one channel; the plain mean where that loses nothing or cannot be helped."""
    plain = samples.mean(axis=1)
    if samples.shape[1] != 2 or not np.all(np.isfinite(plain)) or np.array_equal(samples[:, 0], samples[:, 1]):
        return plain
    size = _OVERLAP * max(1, round(_FRAME_SECONDS * rate / _OVERLAP))
    if len(samples) < 2 * size:
        return plain
    step, context = _BLOCK_FRAMES * size // _OVERLAP, _CONTEXT_FRAMES * size // _OVERLAP

    def block(start: int) -> tuple[np.ndarray, float, float]:
        first, last = max(0, start - context), min(len(samples), start + step + context)
        joined, turned, held = _joined(samples[first:last, 0], samples[first:last, 1], size)
        return joined[start - first : start - first + step], turned, held

    starts = range(0, max(1, len(samples) - size), step)
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        blocks = list(pool.map(block, starts))
    turned, held = math.fsum(item[1] for item in blocks), math.fsum(item[2] for item in blocks)
    if turned <= 0.0 or turned > _MOST_TURNED * held:
        return plain
    whole = np.concatenate([item[0] for item in blocks])
    return np.concatenate([whole, plain[len(whole) :]])[: len(plain)].astype(samples.dtype, copy=False)


__all__ = ["one_channel"]
