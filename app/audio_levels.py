"""How loud a recording or stem usually is."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

_WINDOW_SECONDS = 0.1
# The level reached in the loudest twentieth, so silences do not count.
_USUAL_PERCENTILE = 95


def usual_level(path: Path) -> float:
    """Return the usual level of an audio file in dB relative to full scale."""
    energies: list[np.ndarray] = []
    with sf.SoundFile(path) as audio:
        window = max(1, round(audio.samplerate * _WINDOW_SECONDS))
        for block in audio.blocks(blocksize=window * 100, dtype="float32", always_2d=True):
            mono = np.nan_to_num(block.mean(axis=1, dtype=np.float64))
            whole = np.pad(mono, (0, -len(mono) % window))
            energies.append(np.square(whole).reshape(-1, window).mean(axis=1))
    if not energies:
        return -140.0
    return float(10.0 * np.log10(np.percentile(np.concatenate(energies), _USUAL_PERCENTILE) + 1e-14))


__all__ = ["usual_level"]
