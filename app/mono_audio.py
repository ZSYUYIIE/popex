"""An audio file with its channels together, read a stretch at a time, so that half an hour needs little memory."""

from __future__ import annotations

from pathlib import Path

import numpy as np

READ_BLOCK = 1 << 20  # samples


def read_mono(path: Path | str, *, precise: bool = False) -> tuple[np.ndarray, int]:
    """The mean of the channels and the sample rate; ``precise`` takes the mean in double precision."""
    import soundfile as sf

    with sf.SoundFile(str(path)) as file:
        blocks = file.blocks(blocksize=READ_BLOCK, dtype="float32", always_2d=True)
        means = (block.mean(axis=1, dtype=np.float64 if precise else None).astype(np.float32, copy=False) for block in blocks)
        return np.concatenate([np.zeros(0, np.float32), *means]), int(file.samplerate)


__all__ = ["READ_BLOCK", "read_mono"]
