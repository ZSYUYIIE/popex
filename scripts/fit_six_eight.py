"""Fit the weights of app/six_eight.py on published scores in 3/4 and 6/8. Contributor tool.

    python scripts/fit_six_eight.py --lieder ~/Lieder

Prints ``WEIGHTS`` and ``LEAN``, and how often each time signature is told right on songs that are left out
of the fit. Uses the songs of the OpenScore Lieder Corpus (CC0) that PopEx is not tested on. Every song
is shown six times, with bars that start on each eighth, and again with notes lost and added, as when they
are heard in a recording. No song is part of PopEx.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app.six_eight import EIGHTHS, SURE, eighth_counts, signs  # noqa: E402
from train_melody_line import KEPT_FOR_TESTS, read_musicxml  # noqa: E402

LEAST_BARS = 12


def counted(path: Path) -> tuple[bool, np.ndarray] | None:
    """Whether a song is in 6/8, and how often each eighth of its bars is played."""
    try:
        parts, signature, bars = read_musicxml(path)
    except (KeyError, StopIteration, ValueError, TypeError):
        return None
    if signature not in ((3, 4), (6, 8)) or len(bars) < LEAST_BARS:
        return None
    usual = Counter(round(b - a, 3) for a, b in zip(bars, bars[1:])).most_common(1)[0][0]
    notes, low = [], set()
    for start, _length, midi in sorted(note for part in parts for note in part):
        bar = bisect_right(bars, start + 1e-6) - 1
        if 0 <= bar < len(bars) - 1 and abs(bars[bar + 1] - bars[bar] - usual) < 0.01:
            beat = (start - bars[bar]) / usual * 3
            place = bar, round(2 * beat)
            # Of low notes struck together one counts, as in a bass line.
            notes.append((beat, midi if place not in low or midi > 52 else 53))
            if midi <= 52:
                low.add(place)
    counts = eighth_counts(notes)
    on_halves = counts[0][[0, 3]].sum()
    if signature == (3, 4) and on_halves > 0.8 * counts[0].sum() and counts[0][3] >= counts[0][[2, 4]].max():
        return None  # two notes to a bar: published in 3/4, but it could be either
    return signature == (6, 8), counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    options = parser.parse_args()
    paths = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in KEPT_FOR_TESTS)]
    with ProcessPoolExecutor() as pool:
        songs = [song for song in pool.map(counted, paths, chunksize=16) if song]

    from sklearn.linear_model import LogisticRegression

    random = np.random.default_rng(0)
    rows, truth, number = [], [], []
    for index, (six, counts) in enumerate(songs):
        for heard in range(2):
            for start in range(EIGHTHS):
                seen = counts
                if heard:
                    seen = random.binomial(counts.astype(int), random.uniform(0.6, 1.0))
                    seen = seen + random.poisson(random.uniform(0, 0.12) * counts.sum(axis=1, keepdims=True) / EIGHTHS, counts.shape)
                rows.append(signs(np.roll(seen, -start, axis=1)))
                truth.append(six and start in (0, 3))
                number.append((index, heard, start))
    data, right, number = np.array(rows), np.array(truth), np.array(number)
    fit = lambda chosen: LogisticRegression(C=1.0, max_iter=1000).fit(data[chosen], right[chosen])  # noqa: E731
    chances = np.zeros(len(right))
    for fold in range(5):
        left_out = number[:, 0] % 5 == fold
        chances[left_out] = fit(~left_out).predict_proba(data[left_out])[:, 1]
    for six, name in ((True, "6/8"), (False, "3/4")):
        ones = np.array([song[0] == six for song in songs])[number[:, 0]] & (number[:, 1] == 0) & (number[:, 2] == 0)
        print(f"{ones.sum()} songs in {name}: {np.mean(chances[ones] >= SURE):.1%} written in 6/8")
    model = fit(np.ones(len(right), dtype=bool))
    print("WEIGHTS =", tuple(round(float(value), 2) for value in model.coef_[0]))
    print("LEAN =", round(float(model.intercept_[0]), 2))


if __name__ == "__main__":
    main()
