"""Make app/models/three-or-six-v1.json from songs with written bars. Contributor tool.

    python scripts/train_three_or_six.py --lieder ~/Lieder

The trees tell from the notes alone whether music in threes is in 3/4 or in 6/8, and whether a beat tracker counted
the quarters of 3/4 or its eighths. The songs for voice and piano come from the OpenScore Lieder Corpus (CC0). Notes
are lost, added and moved the way a transcription does it. Every metre is taken to be tracked at the same tempos, so
the tempo alone decides nothing. The songs PopEx is tested on are left out, and no song is part of PopEx. Needs
scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import three_or_six  # noqa: E402
from app.bar_path import bar_start_odds  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
from app.three_or_six import EIGHTHS, KINDS, QUARTERS, SIX_EIGHT, three_signs  # noqa: E402
import train_melody_line as songs  # noqa: E402

# How a tracker may count each metre: how often, quarter notes per pulse, and what the pulses are. When it counts
# the quarters of 6/8, three of them are a bar as in 3/4, and app/six_eight.py tells the two apart.
COUNTED = {
    (3, 4): ((0.6, 1.0, QUARTERS), (0.4, 0.5, EIGHTHS)), (3, 2): ((0.6, 2.0, QUARTERS), (0.4, 1.0, EIGHTHS)),
    (3, 8): ((1.0, 0.5, QUARTERS),), (9, 8): ((1.0, 0.5, QUARTERS),),
    (6, 8): ((0.8, 0.5, SIX_EIGHT), (0.2, 1.0, QUARTERS)), (12, 8): ((1.0, 0.5, SIX_EIGHT),),
    (6, 4): ((0.8, 1.0, SIX_EIGHT), (0.2, 2.0, QUARTERS)),
}  # fmt: skip
USUAL_BPM, SPREAD, FOLLOWED_BPM = 122.0, 0.28, (75.0, 200.0)  # pulses a minute
TAKES, PULSES, LEAST_PULSES = 4, (60, 200), 40
LEAST_BARS, LEAST_NOTES, SAME_BARS = 20, 150, 0.9
OVERTONES, OVERTONE_SHARE = (12, 19), 0.12

Passage = tuple[str, list[bool], np.ndarray]  # of a song: which way to count it is right, and the signs of every way


def passages(path: str) -> list[Passage]:
    """Parts of one art song in threes, with noisy notes."""
    try:
        parts, (beats, unit), bars = songs.read_musicxml(Path(path))
    except Exception:  # a few files are damaged
        return []
    counted, whole = COUNTED.get((beats, unit)), 4 * beats / unit
    written = [(quarter, quarter + long, midi) for part in parts for quarter, long, midi in part if long > 0]
    if counted is None or len(bars) < LEAST_BARS or len(written) < LEAST_NOTES:
        return []
    if sum(abs(b - a - whole) < 1e-6 for a, b in zip(bars[1:], bars[2:])) < SAME_BARS * (len(bars) - 2):
        return []  # the metre changes on the way
    made = []
    for take in range(TAKES):
        pick = random.Random(f"{Path(path).parent.name}{Path(path).name}{take}")
        _share, quarters, kind = pick.choices(counted, [share for share, _quarters, _kind in counted])[0]
        first = pick.randrange(KINDS[kind])
        start = bars[1] - first * quarters
        pulses = int(min(pick.randint(*PULSES), (bars[-1] - start) / quarters))
        found, loose, ring = pick.uniform(0.5, 0.95), pick.uniform(0.01, 0.06), pick.uniform(0.5, 1)
        notes = []
        for a, b, midi in written:
            at = (a - start) / quarters
            if -0.1 <= at < pulses - 0.5 and pick.random() < found:
                at += pick.gauss(0, loose)
                notes.append((at, at + (b - a) / quarters * ring, midi, 0.7 * pick.uniform(0.6, 1.3)))
        notes += [
            (a, b, midi + pick.choice(OVERTONES), weight / 2) for a, b, midi, weight in notes if pick.random() < OVERTONE_SHARE
        ]
        if pulses < LEAST_PULSES or len(notes) < LEAST_PULSES:
            continue
        bpm = 0.0
        while not FOLLOWED_BPM[0] <= bpm <= FOLLOWED_BPM[1]:
            bpm = USUAL_BPM * math.exp(pick.gauss(0, SPREAD))
        ways, signs = three_signs(notes, pulses, 60 / bpm, bar_start_odds(notes, pulses))
        made.append((path, [way == (kind, first) for way in ways], signs))
    return made


def fitted(made: list[Passage]) -> dict:
    """The trees of these passages, as they are saved."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=300, max_leaf_nodes=12, learning_rate=0.05, l2_regularization=5.0, min_samples_leaf=30, max_features=0.3, random_state=0
    ).fit(np.vstack([passage[2] for passage in made]), np.concatenate([passage[1] for passage in made]))
    return {
        "version": three_or_six.THREE_OR_SIX_VERSION, "features": three_or_six.FEATURE_COUNT, "passages": len(made), **dump_trees(model),
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{three_or_six.THREE_OR_SIX_VERSION}.json")
    options = parser.parse_args()
    paths = [str(p) for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    with ProcessPoolExecutor() as pool:
        made = [passage for group in pool.map(passages, paths, chunksize=8) for passage in group]
    options.output.write_text(json.dumps(fitted(made), separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(made), "passages of", len({passage[0] for passage in made}), "songs;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
