"""Leaves out notes that are only another instrument leaking into a stem.

A separated stem is never empty: where its own instrument rests, the others
remain faintly audible. The note model hears those leftovers as clearly as real
notes, because it judges the shape of a sound and not how loud it is. A note is
taken for a leak only when two things hold where it starts: its stem is far
below its own usual level, and another stem is clearly louder. A quiet passage
that the instrument plays by itself is kept.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

_HOP_SECONDS = 0.010
_WINDOW_HOPS = 9
# A stem's usual level is the level it reaches in its loudest twentieth.
_USUAL_PERCENTILE = 95
_ATTACK_SECONDS = 0.120
_BELOW_USUAL_DB = 15.0
_BELOW_OTHERS_DB = 12.0
# Nobody plays along with a sound this far below the recording's usual level.
_INAUDIBLE_DB = 40.0
_FLOOR = 1e-7


def level_envelope(path: Path) -> np.ndarray:
    """Return the level in dB every 10 ms, over windows of 90 ms."""
    energies: list[np.ndarray] = []
    with sf.SoundFile(path) as audio:
        hop = max(1, round(audio.samplerate * _HOP_SECONDS))
        for block in audio.blocks(blocksize=hop * 1_000, dtype="float32", always_2d=True):
            mono = block.mean(axis=1, dtype=np.float64)
            whole = np.pad(mono, (0, -len(mono) % hop))
            energies.append(np.square(whole).reshape(-1, hop).mean(axis=1))
    if not energies:
        return np.zeros(0)
    energy = np.nan_to_num(np.concatenate(energies))
    smooth = np.convolve(energy, np.ones(_WINDOW_HOPS) / _WINDOW_HOPS, "same")[: len(energy)]
    return 10.0 * np.log10(smooth + _FLOOR**2)


def audible_notes(
    events: Sequence[Mapping[str, Any]],
    own: np.ndarray,
    others: Sequence[np.ndarray] = (),
) -> list[bool]:
    """Say for every event whether its own stem really sounds where it starts."""
    if not len(own):
        return [True] * len(events)
    usual = float(np.percentile(own, _USUAL_PERCENTILE))
    result = []
    for event in events:
        first = int(float(event["startSeconds"]) / _HOP_SECONDS)
        level = _peak(own, first)
        if level is None:
            result.append(True)
            continue
        louder = max((peak for other in others if (peak := _peak(other, first)) is not None), default=None)
        leaked = (
            level < usual - _BELOW_USUAL_DB and louder is not None and louder > level + _BELOW_OTHERS_DB
        )
        result.append(not leaked and level >= usual - _INAUDIBLE_DB)
    return result


def _peak(levels: np.ndarray, first: int) -> float | None:
    attack = levels[max(0, first) : first + round(_ATTACK_SECONDS / _HOP_SECONDS) + 1]
    return float(attack.max()) if len(attack) else None


__all__ = ["audible_notes", "level_envelope"]
