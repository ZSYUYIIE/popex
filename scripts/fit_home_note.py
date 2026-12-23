"""Fit the weights of app/home_note.py on published chords, keys and melodies. Contributor tool.

    python scripts/fit_home_note.py --pop909 ~/POP909-Dataset

Prints ``WEIGHTS`` and the minor entry of ``BIAS`` for app/home_note.py, and how often
the home note is right on a quarter of the songs that is left out of a second fit. Uses
the songs of POP909 (MIT) that PopEx is not tested on. No song is part of PopEx.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sys

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app.home_note import BIAS, home_signs  # noqa: E402
from train_melody_line import POP_KEPT_FOR_TESTS, STEPS, read_midi  # noqa: E402

MAJOR, MINOR = 0, 5  # the degrees of a signature that the published keys name
SMALL = 1e-4


def pitch_class(name: str) -> int:
    return (STEPS[name[0]] + name.count("#") - name[1:].count("b")) % 12


def song(folder: Path) -> tuple[np.ndarray, int]:
    """The signs of one song's main key signature, and its home."""
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    keys = []
    for start, end, name in lines("key_audio.txt"):
        root, mode = name.split(":")
        major = mode.startswith("maj")
        keys.append((float(start), float(end), (pitch_class(root) + (0 if major else 3)) % 12, MAJOR if major else MINOR))
    lasting: Counter[tuple[int, int]] = Counter()
    for start, end, tonic, degree in keys:
        lasting[tonic, degree] += end - start
    (tonic, degree), _seconds = lasting.most_common(1)[0]
    inside = lambda time: any(start - 1 <= time < end for start, end, at, _degree in keys if at == tonic)  # noqa: E731
    chords: list[tuple[float, int, bool]] = []
    for start, end, name in (row[:3] for row in lines("chord_midi.txt")):
        match = re.match(r"([A-G][#b]*):(\w+)", name)
        if match is None or not inside(float(start)):
            continue
        root, small = (pitch_class(match[1]) - tonic) % 12, match[2].startswith(("min", "dim", "hdim"))
        length = float(end) - float(start)
        if chords and chords[-1][1:] == (root, small):
            chords[-1] = (chords[-1][0] + length, root, small)
        else:
            chords.append((length, root, small))
    tune = [
        (start, end - start, (pitch - tonic) % 12)
        for start, end, pitch, _velocity in sorted(read_midi(folder / f"{folder.name}.mid")["MELODY"]) if inside(start)
    ]
    return home_signs(chords, tune), degree


def scores(weights: np.ndarray, signs: np.ndarray) -> np.ndarray:
    bias = BIAS.copy()
    bias[MINOR] = weights[-1]
    return signs @ weights[:-1] + bias


def fit(signs: np.ndarray, homes: np.ndarray) -> np.ndarray:
    def loss(weights: np.ndarray) -> float:
        values = scores(weights, signs)
        values = values - values.max(axis=1, keepdims=True)
        logs = values - np.log(np.exp(values).sum(axis=1, keepdims=True))
        return float(-logs[np.arange(len(homes)), homes].mean() + SMALL * (weights[:-1] ** 2).mean())

    return minimize(loss, np.zeros(signs.shape[2] + 1)).x


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--leave-out", nargs="*", default=[], help="more song numbers to keep for tests")
    options = parser.parse_args()
    kept = POP_KEPT_FOR_TESTS | set(options.leave_out)
    songs = [song(path) for path in sorted((options.pop909 / "POP909").iterdir()) if path.is_dir() and path.name not in kept]
    signs, homes = np.array([item[0] for item in songs]), np.array([item[1] for item in songs])
    order = np.random.default_rng(0).permutation(len(homes))
    first, rest = order[: len(order) * 3 // 4], order[len(order) * 3 // 4 :]
    right = scores(fit(signs[first], homes[first]), signs[rest]).argmax(axis=1) == homes[rest]
    weights = fit(signs, homes)
    print(len(songs), "songs; right on the quarter left out:", round(float(right.mean()), 3))
    print("WEIGHTS", weights[:-1].round(2).tolist(), "minor BIAS", round(float(weights[-1]), 2))


if __name__ == "__main__":
    main()
