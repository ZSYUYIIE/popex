"""How likely each chord is on every beat, learned from songs with known chords.

:mod:`app.audio_chords` compares what sounds on a beat with the shape of each triad and adds a bass on its
root. That names a chord after its bass where the bass plays another of its notes, and weighs a strong
overtone like a note. Here a small network looks at the beat and its two neighbours from the root of each
possible chord: what sounds in the middle and in the bass, and which notes are heard in the accompaniment, the
melody and the bass. It gives twelve roots times three kinds of chord a chance, with the same weights for every
root, so it knows no key better than another. How chords follow each other is counted in annotated songs.

``scripts/train_chord_chances.py`` makes the numbers; see docs/audio-chords.md.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

CHORD_CHANCES_VERSION = "chord-chances-v1"
QUALITIES = ("maj", "min", "dim")
STATES = 12 * len(QUALITIES)  # root 0 major, root 0 minor, root 0 diminished, root 1 major, ...; then no chord
#: What sounds (middle, bass) and what is heard (accompaniment, melody, bass), each by pitch class.
WITNESSES = 5
_AROUND = (-1, 0, 1)
SIGN_COUNT = 12 * WITNESSES * len(_AROUND)
SILENCE_COUNT = 7
_MODEL_PATH = Path(__file__).with_name("models") / f"{CHORD_CHANCES_VERSION}.json"
#: How much the usual order of chords counts against the price of a change.
_ORDER_WEIGHT = 0.5


def beat_signs(witnesses: np.ndarray) -> np.ndarray:
    """``witnesses`` (beats, 5, 12) seen from each of the twelve roots, with the beats before and after."""
    heard = np.array(witnesses, dtype=float)
    heard[:, 2:] = np.sqrt(np.maximum(0.0, heard[:, 2:]))
    heard[:, 2:] /= np.linalg.norm(heard[:, 2:], axis=2, keepdims=True) + 1e-3
    count = len(heard)
    from_root = np.stack([np.roll(heard, -root, axis=2).reshape(count, -1) for root in range(12)], axis=1)
    return np.concatenate([from_root[np.clip(np.arange(count) + step, 0, count - 1)] for step in _AROUND], axis=2)


def silence_signs(witnesses: np.ndarray, loudness: np.ndarray) -> np.ndarray:
    """What tells whether there is a chord at all, whatever its root."""
    sound = np.asarray(witnesses, dtype=float)
    level = np.asarray(loudness, dtype=float)
    usual = float(np.median(level[level > 0])) if (level > 0).any() else 1.0
    return np.stack(
        [
            sound[:, 0].max(axis=1), sound[:, 0].std(axis=1), sound[:, 1].max(axis=1),
            sound[:, 2].sum(axis=1) > 0, sound[:, 4].sum(axis=1) > 0,
            np.clip(np.log((level + 1e-5) / (usual + 1e-5)), -5, 2), np.ones(len(level)),
        ],
        axis=1,
    )


def network(numbers: dict[str, np.ndarray], signs: np.ndarray, silence: np.ndarray) -> np.ndarray:
    """Logs of the chances of every state and of no chord, for every beat."""
    hidden = np.tanh(signs @ numbers["into"] + numbers["bias"])
    chords = hidden @ numbers["out"] + signs @ numbers["straight"] + numbers["kind"]
    scores = np.concatenate([chords.reshape(len(signs), STATES), (silence @ numbers["silence"])[:, None]], axis=1)
    return scores - np.logaddexp.reduce(scores, axis=1, keepdims=True)


def chord_log_chances(witnesses: np.ndarray, loudness: np.ndarray) -> np.ndarray:
    """Logs of the chances of the 36 chords and of no chord, for every beat."""
    return network(_model()["numbers"], beat_signs(witnesses), silence_signs(witnesses, loudness))


def order_gains() -> np.ndarray:
    """What each chord gains after each other one by the usual order of chords; nothing for staying and for no chord."""
    following = _model()["following"] + 1.0
    usual = np.log(following / following.sum(axis=(1, 2), keepdims=True)) - np.log(1 / (STATES * 2 / 3))
    gains = np.zeros((STATES + 1, STATES + 1))
    kinds = len(QUALITIES)
    for before in range(STATES):
        for after in range(STATES):
            if before != after:
                gains[before, after] = _ORDER_WEIGHT * usual[before % kinds, (after // kinds - before // kinds) % 12, after % kinds]
    return gains


@lru_cache(maxsize=1)
def _model() -> dict[str, Any]:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != CHORD_CHANCES_VERSION or saved["signs"] != [SIGN_COUNT, SILENCE_COUNT]:
        raise RuntimeError("The chord model does not match this version of PopEx.")
    return {
        "numbers": {name: np.array(values, dtype=float) for name, values in saved["numbers"].items()},
        "following": np.array(saved["following"], dtype=float),
    }


__all__ = ["CHORD_CHANCES_VERSION", "QUALITIES", "STATES", "beat_signs", "chord_log_chances", "network", "order_gains", "silence_signs"]
