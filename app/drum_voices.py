"""Which drums sound at each onset, told from how the spectrum jumps there.

A drum hit lifts most frequencies of a band at once, while a note lifts only
its own partials. That holds under a full band too, which the balance of the
bands in the mix does not. Notes last and hits do not, so onsets are looked for in
what is left of the recording without its lasting tones (:mod:`app.second_view`),
where a soft hit still shows. Each onset is described by how nine bands jump and
ring, there and in the whole recording, and by a close view of the lows, where a
kick thumps and a bass note hums.
Small decision trees give one probability per drum, so a hi-hat is found together
with the kick under it.

A second look asks whether the same drum sounds half a beat, a beat, a bar and
two bars away, and whether the onset sounds like the drums of this recording.
Drummers repeat themselves and keep their drums, so a covered kick is known by
the clear ones around it.

The trees are made by ``scripts/train_drum_voices.py`` from generated clips.
No recording is part of them.
"""

from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path

import librosa
import numpy as np

from app.second_view import without_drums
from app.small_trees import Trees, load_trees, probabilities


DRUM_VOICES_VERSION = "drum-voices-v8"
#: The same trees, taught by phone recordings, halls and poor copies as well.
WORN_DRUM_VOICES_VERSION = "drum-voices-worn-v4"
KINDS: tuple[str, ...] = ("kick", "snare", "tom", "closed_hihat", "cymbal")

_MODELS = Path(__file__).with_name("models")
_SAMPLE_RATE = 44_100
_FFT = 2_048
_HOP = 441
_EDGES = (30, 70, 130, 250, 500, 1_000, 2_000, 4_000, 8_000, 16_000)
_LAG = 3
_RINGS = (3, 8, 20)
# One minute at a time, so a long recording does not need gigabytes.
_BLOCK = 6_000
_LOUDNESS = 0.1
# Never amplify by more than this: a nearly silent drums stem is not a drum kit.
_MAX_GAIN = 100.0
_FLOOR = 1e-5
_MIN_NOVELTY = 0.13
# The jump is seen one frame before the window is centred on the hit.
_OFFSET_SECONDS = 0.010
_LEVEL_BLOCK = 1 << 20  # so that a long recording needs little memory
# The close view of the lows: 32 to 248 Hz in steps of 11 Hz, before the hit, on it and while it rings.
_LOW_FFT, _LOW_BINS, _LOW_MOMENTS = 4_096, slice(3, 23), (-0.050, 0.045, 0.110, 0.200)
FEATURE_COUNT = 2 * (5 + len(_RINGS)) * (len(_EDGES) - 1) + 4 * (_LOW_BINS.stop - _LOW_BINS.start)
# The second look: a grid of 10 ms, half a block at a time so a changing tempo does no harm.
_STEP, _REPEATS_BLOCK, _LONGEST_REPEAT = 0.01, 24.0, 500
_REPEATS = ((0.22, 0.6), (0.6, 1.3), (1.4, 4.6))  # seconds: about half a beat, a beat, a bar
_NEARBY = 4.0
# How far the sound of this recording's drums is trusted over their average.
_RIDGE, _FEWEST_ONSETS = 30.0, 8
_CLEAR_ALONE = 0.8
SECOND_COUNT = 34 + 6


def drum_onsets(mono: np.ndarray, sample_rate: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return onset times, their strengths (0 to 1) and their descriptions."""
    nothing = np.zeros(0), np.zeros(0), np.zeros((0, FEATURE_COUNT))
    audio = levelled(mono, sample_rate)
    if not audio.any():
        return nothing
    # What lasts hides soft hits, so they are looked for without it.
    _rise, share, _power = struck = _bands(audio - without_drums(audio))
    novelty = share.mean(axis=0) + 0.5 * share[-1]
    peaks = np.array(
        [
            frame
            for frame in range(_LAG, len(novelty))
            if novelty[frame] > _MIN_NOVELTY
            and novelty[frame] == novelty[max(0, frame - 3) : frame + 4].max()
            and novelty[frame] > novelty[frame - 1]
        ],
        dtype=int,
    )
    if not peaks.size:
        return nothing
    whole, jump = _described(_bands(audio), peaks)
    apart, _jump = _described(struck, peaks)
    total = _decibels(jump)
    strengths = np.clip(1.0 + (total - np.percentile(total, 95)) / 40.0, 0.0, 1.0)
    times = np.maximum(0.0, peaks * _HOP / _SAMPLE_RATE - _OFFSET_SECONDS)
    return times, strengths, np.hstack([whole, _lows(audio, peaks), apart])


def levelled(mono: np.ndarray, sample_rate: int) -> np.ndarray:
    """The recording at 44.1 kHz and at the loudness the trees know, or silence where it holds next to nothing."""
    audio = np.nan_to_num(np.asarray(mono, dtype=np.float32))
    if sample_rate != _SAMPLE_RATE:
        audio = librosa.resample(audio, orig_sr=sample_rate, target_sr=_SAMPLE_RATE)
    power = sum(float(np.square(audio[at : at + _LEVEL_BLOCK], dtype=np.float64).sum()) for at in range(0, audio.size, _LEVEL_BLOCK))
    level = math.sqrt(power / max(1, audio.size))
    return audio * min(_MAX_GAIN, _LOUDNESS / level) if level > 1e-7 else np.zeros_like(audio)


def _described(bands: tuple[np.ndarray, np.ndarray, np.ndarray], peaks: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How the nine bands jump and ring at each onset, and how much power each onset adds."""
    rise, share, power = bands
    frames = power.shape[1]
    jump = np.zeros_like(power)
    jump[:, _LAG:] = np.maximum(0.0, power[:, _LAG:] - power[:, :-_LAG])
    near = np.stack([np.clip(peaks + step, 0, frames - 1) for step in (-1, 0, 1)])
    added = jump[:, near].max(axis=1)
    jumps = _decibels(added).T
    loudest = np.stack([power[:, np.clip(peaks + step, 0, frames - 1)] for step in range(-1, 4)]).max(axis=0)
    rings = [
        np.clip(_decibels(power[:, np.clip(peaks + after, 0, frames - 1)]) - _decibels(loudest), -30, 0).T / 10
        for after in _RINGS
    ]
    signs = np.concatenate(
        [
            np.clip(rise[:, near].max(axis=1).T, -6, 30) / 10,
            share[:, near].max(axis=1).T,
            np.clip(jumps - np.percentile(jumps, 95, axis=0), -40, 3) / 10,
            np.clip(jumps - jumps.max(axis=1, keepdims=True), -60, 0) / 20,
            *rings,
            np.clip(jumps, -90, 0) / 20,
        ],
        axis=1,
    )
    return signs, added.sum(axis=0)


def drum_probabilities(
    times: np.ndarray, strengths: np.ndarray, features: np.ndarray, *, worn: bool = False
) -> np.ndarray:
    """Return one probability per onset and kind, in the order of ``KINDS``.

    ``worn`` asks the trees that also know phone recordings, halls and poor copies.
    """
    model = _model(WORN_DRUM_VOICES_VERSION if worn else DRUM_VOICES_VERSION)
    alone = _each_kind(model["alone"], np.asarray(features, dtype=np.float64).reshape(-1, FEATURE_COUNT))
    if len(alone) < _FEWEST_ONSETS:
        return alone
    together = _each_kind(model["together"], second_signs(times, strengths, features, alone))
    # A clear hit needs no others around it: a single snare in a drums stem is one.
    return np.where(alone >= _CLEAR_ALONE, np.maximum(alone, together), together)


def second_signs(times: np.ndarray, strengths: np.ndarray, features: np.ndarray, alone: np.ndarray) -> np.ndarray:
    """Describe each onset by the rest of the recording. ``alone`` is what each onset sounds like by itself."""
    if not len(times):
        return np.zeros((0, SECOND_COUNT))
    voices = np.stack([alone[:, 0], alone[:, 1:3].max(axis=1), 1 - (1 - alone[:, 3]) * (1 - alone[:, 4])], axis=1)
    return np.hstack([_rhythm(times, strengths, voices), voices, alone[:, [2, 4]], _own_sound(features, voices)])


def _own_sound(features: np.ndarray, voices: np.ndarray) -> np.ndarray:
    """How much each onset sounds like this recording's kicks, snares or toms, and hi-hats.

    A ridge regression from the sound of all onsets to their chances. Every onset
    is judged by the others only, so it does not vouch for itself.
    """
    if len(features) < _FEWEST_ONSETS:
        return np.zeros((len(features), 6))
    sound = (features - features.mean(axis=0)) / (features.std(axis=0) + 0.05)
    usual, spread = voices.mean(axis=0), voices.std(axis=0) + 0.03
    left, sizes, _right = np.linalg.svd(sound, full_matrices=False)
    kept = sizes**2 / (sizes**2 + _RIDGE)
    fitted = (left * kept) @ (left.T @ (voices - usual))
    itself = ((left**2) @ kept)[:, None]
    others = (fitted - itself * (voices - usual)) / np.maximum(0.05, 1 - itself)
    return np.hstack([others + usual, others / spread])


def _rhythm(times: np.ndarray, strengths: np.ndarray, voices: np.ndarray) -> np.ndarray:
    """What the drums do half a beat, a beat, a bar and two bars away, and close by."""
    places = np.rint(times / _STEP).astype(int)
    lines = np.zeros((4, int(times[-1] / _STEP) + 1_200))
    for line, values in zip(lines, (*voices.T, strengths)):
        np.maximum.at(line, places, values)
    blur = np.exp(-0.5 * (np.arange(-6, 7) / 2.5) ** 2)
    lines = np.stack([np.minimum(1.2, np.convolve(line, blur, "same")) for line in lines])

    def there(line: np.ndarray, moments: np.ndarray) -> np.ndarray:
        return np.array([line[max(0, at - 3) : at + 4].max(initial=0) if at >= 0 else 0.0 for at in moments])

    repeats = np.zeros((len(times), 18))
    for start in np.arange(0, times[-1] + 1e-6, _REPEATS_BLOCK / 2):
        mine = np.flatnonzero((times >= start) & (times < start + _REPEATS_BLOCK / 2))
        if not len(mine):
            continue
        around = lines[:, int(max(0, start - _REPEATS_BLOCK / 4) / _STEP) : int((start + _REPEATS_BLOCK * 0.75) / _STEP)]
        spectrum = np.fft.rfft(around - around.mean(axis=1, keepdims=True), 2 * around.shape[1], axis=1)
        alike = np.fft.irfft((spectrum * np.conj(spectrum)).sum(axis=0))[:_LONGEST_REPEAT]
        alike = alike / (alike[0] + 1e-9)
        lags = [int(low * 100) + int(np.argmax(alike[int(low * 100) : int(high * 100)])) for low, high in _REPEATS]
        at, columns = places[mine], []
        for line in lines[:3]:
            columns += [(there(line, at - lag) + there(line, at + lag)) / 2 for lag in lags]
            bars = np.stack([there(line, at + bar * lags[-1]) for bar in (-2, -1, 1, 2)])
            columns += [bars.mean(axis=0), bars[1:3].min(axis=0)]
        columns += [np.full(len(mine), alike[lag]) for lag in lags]
        repeats[mine] = np.stack(columns, axis=1)
    first, last = np.searchsorted(times, times - _NEARBY), np.searchsorted(times, times + _NEARBY, side="right")
    total = np.vstack([np.zeros(3), np.cumsum(voices, axis=0)])
    clearest = np.stack([np.sort(voices[low:high], axis=0)[-min(4, high - low)] for low, high in zip(first, last)])
    beside = np.vstack([np.zeros(3), voices, np.zeros(3)])
    return np.hstack([
        repeats, (total[last] - total[first]) / (2 * _NEARBY), clearest, beside[:-2, [0, 2]], beside[2:, [0, 2]],
        strengths[:, None],
    ])  # fmt: skip


def _each_kind(trees: dict[str, Trees], rows: np.ndarray) -> np.ndarray:
    return np.stack([probabilities(trees[kind], rows) for kind in KINDS], axis=1) if len(rows) else np.zeros((0, len(KINDS)))


@lru_cache(maxsize=2)
def _model(version: str) -> dict[str, dict[str, Trees]]:
    saved = json.loads((_MODELS / f"{version}.json").read_text(encoding="utf-8"))
    if saved["version"] != version or saved["featureCounts"] != [FEATURE_COUNT, SECOND_COUNT]:
        raise RuntimeError("The drum voice model does not match this version of PopEx.")
    return {look: {kind: load_trees(saved[look][kind]) for kind in KINDS} for look in ("alone", "together")}


def _bands(audio: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the median rise (dB), share of rising bins and power per band and frame."""
    padded = np.pad(audio, _FFT // 2)
    count = 1 + (len(padded) - _FFT) // _HOP
    blocks = []
    for first in range(0, count, _BLOCK):
        lead = min(first, _LAG)
        start = (first - lead) * _HOP
        frames = min(count - first, _BLOCK) + lead
        spectrum = librosa.stft(
            padded[start : start + _FFT + (frames - 1) * _HOP], n_fft=_FFT, hop_length=_HOP, center=False
        )
        blocks.append([part[:, lead:] for part in _block_bands(np.abs(spectrum))])
    rises, shares, powers = (np.concatenate(parts, axis=1) for parts in zip(*blocks))
    return rises, shares, powers


def _block_bands(spectrum: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    levels = 20.0 * np.log10(spectrum * (4.0 / _FFT) + _FLOOR)
    frequencies = librosa.fft_frequencies(sr=_SAMPLE_RATE, n_fft=_FFT)
    rises, shares, powers = [], [], []
    for low, high in zip(_EDGES, _EDGES[1:]):
        band = levels[(frequencies >= low) & (frequencies < high)]
        before = band
        if len(band) > 4:
            # A gliding or vibrating note moves to a neighbouring bin; that is no new sound.
            padded = np.pad(band, ((1, 1), (0, 0)), mode="edge")
            before = np.maximum(np.maximum(padded[:-2], band), padded[2:])
        rise = np.zeros_like(band)
        rise[:, _LAG:] = band[:, _LAG:] - before[:, :-_LAG]
        rises.append(np.median(rise, axis=0))
        shares.append((rise > 6.0).mean(axis=0))
        powers.append(np.power(10.0, band / 10.0).sum(axis=0, dtype=np.float64))
    return np.array(rises), np.array(shares), np.array(powers)


def _lows(audio: np.ndarray, peaks: np.ndarray) -> np.ndarray:
    """Describe the lows of each onset: their shape, how far they rise, and how they ring on."""
    padded, window = np.pad(audio, _LOW_FFT), np.hanning(_LOW_FFT + 1)[:-1].astype(np.float32)
    parts = []
    for some in np.split(peaks, range(1_000, len(peaks), 1_000)):  # so that a long recording needs little memory
        levels = []
        for moment in _LOW_MOMENTS:
            first = np.clip(some * _HOP + int(moment * _SAMPLE_RATE) + _LOW_FFT // 2, 0, len(padded) - _LOW_FFT)
            spectrum = np.abs(np.fft.rfft(padded[first[:, None] + np.arange(_LOW_FFT)] * window, axis=1))[:, _LOW_BINS]
            levels.append(20.0 * np.log10(spectrum * (4.0 / _LOW_FFT) + _FLOOR))
        before, hit, soon, later = levels
        parts.append(np.hstack([
            np.clip(hit - hit.max(axis=1, keepdims=True), -40, 0), np.clip(hit - before, -10, 40),
            np.clip(soon - hit, -30, 10), np.clip(later - hit, -30, 10),
        ]) / 10)  # fmt: skip
    return np.concatenate(parts)


def _decibels(power: np.ndarray) -> np.ndarray:
    return 10.0 * np.log10(power + 1e-9)


__all__ = [
    "DRUM_VOICES_VERSION", "FEATURE_COUNT", "KINDS", "SECOND_COUNT", "WORN_DRUM_VOICES_VERSION", "drum_onsets",
    "drum_probabilities", "levelled", "second_signs",
]  # fmt: skip
