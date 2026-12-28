"""What the note model hears in a full mix, with and without the drums.

A snare or a cymbal covers the moment at which a note of the tune begins, so the note model often hears the note but not
its start, and the note is joined to the one before or starts late. So a full mix is heard twice: as it is, and with
everything that is short and noisy taken out. Both views are averaged. For the start of a note the surer of the two
counts half, because a drum can only hide a start from one of them.

Drums are told from notes by their shape in the spectrum: a note is a line that lasts, a hit is a column (Fitzgerald,
"Harmonic/percussive separation using median filtering", 2010). It is not a separation to listen to.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

import numpy as np

SECOND_VIEW_VERSION = "second-view-v1"

_WINDOW, _HOP = 2048, 512
#: How many neighbours in time (0.7 s) and in pitch (330 Hz) a place in the spectrum is compared with, itself included.
_WIDTH = 31
#: The audio is worked on in pieces, so that a long recording needs no more memory than a short one.
_PIECE_FRAMES, _MARGIN_FRAMES = 2048, 32


def without_drums(audio: np.ndarray) -> np.ndarray:
    """The audio without what is short and noisy."""
    import librosa

    audio = np.asarray(audio, dtype=np.float32)
    kept = np.zeros_like(audio)
    piece, margin = _PIECE_FRAMES * _HOP, _MARGIN_FRAMES * _HOP
    for start in range(0, len(audio), piece):
        before, until = max(0, start - margin), min(len(audio), start + piece)
        part = audio[before : min(len(audio), until + margin)]
        if len(part) < _WINDOW:
            kept[start:until] = part[start - before : until - before]
            continue
        spectrum = librosa.stft(part, n_fft=_WINDOW, hop_length=_HOP)
        quiet = librosa.istft(spectrum * _share_of_lines(np.abs(spectrum)), hop_length=_HOP, n_fft=_WINDOW, length=len(part))
        kept[start:until] = quiet[start - before : until - before]
    return kept


def _share_of_lines(levels: np.ndarray) -> np.ndarray:
    """How much of each place in the spectrum belongs to a line in time rather than to a column."""
    lines, columns = _middle(levels) ** 2, _middle(levels.T).T ** 2
    both = lines + columns
    return np.divide(lines, both, out=np.full_like(both, 0.5), where=both > np.finfo(both.dtype).tiny)


def _middle(rows: np.ndarray) -> np.ndarray:
    """The median of the neighbours along each row. The rows are laid end to end, for which SciPy is ten times as fast."""
    from scipy.ndimage import median_filter

    side = _WIDTH // 2
    padded = np.pad(rows, ((0, 0), (side, side)), mode="symmetric")
    return median_filter(padded.ravel(), size=_WIDTH).reshape(padded.shape)[:, side:-side]


def heard_twice(audio: np.ndarray, hear: Callable[[np.ndarray], Mapping[str, np.ndarray]]) -> dict[str, np.ndarray]:
    """The activations of both views together, in the form in which ``hear`` gives them."""
    plain, quiet = hear(audio), hear(without_drums(audio))
    both = {name: (plain[name] + quiet[name]) / 2 for name in plain}
    both["onset"] = (both["onset"] + np.maximum(plain["onset"], quiet["onset"])) / 2
    return both


__all__ = ["SECOND_VIEW_VERSION", "heard_twice", "without_drums"]
