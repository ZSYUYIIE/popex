"""Make app/models/bar-starts-v1.json from songs with known bars. Contributor tool.

    python scripts/train_bar_starts.py --lieder ~/Lieder

The songs come from the OpenScore Lieder Corpus (CC0). Their notes are read at the
quarter and at the eighth note, loosened, thinned and given false overtones the
way a transcription is, and in half of the passages the pulse slips now and then
as a beat tracker's does. Small decision trees learn which pulses start a bar.
No song is kept or shipped. The ten songs PopEx is tested on are left out. Needs
scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import bar_path  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
from train_melody_line import KEPT_FOR_TESTS, read_musicxml  # noqa: E402

LONGEST = 140  # pulses in a passage
Passage = tuple[np.ndarray, np.ndarray]


def slipping_pulses(count: int, pick: random.Random) -> np.ndarray:
    """Pulse times, in true pulses, of a tracker that now and then adds or loses one."""
    extra, lost, at = [], set(), pick.uniform(8, 30)
    while at < count - 4:
        if pick.random() < 0.5:
            extra.append(int(at) + 0.5)
        else:
            lost.add(int(at))
        at += pick.uniform(15, 45)
    times = np.array(sorted([float(pulse) for pulse in range(count + 1) if pulse not in lost] + extra))
    # The tracker evens the gap out over the pulses around it.
    even = np.arange(len(times)) * times[-1] / (len(times) - 1)
    smooth = np.convolve(np.pad(times - even, 2, mode="edge"), np.ones(5) / 5, "valid") + even
    return np.maximum.accumulate(smooth) + np.arange(len(times)) * 1e-6


def passages(path: str) -> list[Passage]:
    try:
        parts, (beats, unit), bars = read_musicxml(Path(path))
    except Exception:  # a few files are not readable as MusicXML
        return []
    full = 4 * beats / unit
    whole = sum(abs(b - a - full) < 1e-6 for a, b in zip(bars[1:], bars[2:]))
    notes = [(q, q + d, midi) for part in parts for q, d, midi in part if d > 0]
    if whole < 0.9 * (len(bars) - 2) or len(notes) < 150 or len(bars) < 20:
        return []  # the time signature changes
    pick = random.Random(path.rsplit("/scores/", 1)[-1])
    made = []
    for pulse in (0.5,) if unit == 8 else (0.5, 1.0) if unit in (2, 4) else (1.0,):
        length = full / pulse
        if length != int(length) or not 2 <= length <= 16:
            continue
        origin = bars[1] - pick.randrange(int(length)) * pulse
        count = int(min(LONGEST, (bars[-1] - origin) / pulse))
        if count < 40:
            continue
        times = slipping_pulses(count, pick) if pick.random() < 0.5 else np.arange(count + 1, dtype=float)
        place = lambda quarter: float(np.interp((quarter - origin) / pulse, times, np.arange(len(times))))  # noqa: B023, E731
        heard = [
            (place(a + pick.gauss(0, 0.04) * pulse), place(b), midi, 0.7 * pick.uniform(0.6, 1.3))
            for a, b, midi in notes
            if origin - 0.1 <= a < origin + count * pulse and pick.random() > 0.15
        ]
        heard += [(a, b, midi + pick.choice((12, 19)), w * 0.5) for a, b, midi, w in heard if pick.random() < 0.12]
        pulses = len(times) - 1
        truth = np.zeros(pulses, dtype=int)
        for bar in bars:
            if 0 <= round((bar - origin) / pulse) < count and round(place(bar)) < pulses:
                truth[round(place(bar))] = 1
        made.append((bar_path.bar_signs(heard, pulses), truth))
    return made


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{bar_path.BAR_PATH_VERSION}.json")
    options = parser.parse_args()
    songs = [str(p) for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in KEPT_FOR_TESTS)]
    with ProcessPoolExecutor() as pool:
        found = [passage for group in pool.map(passages, songs, chunksize=8) for passage in group]

    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=200, max_leaf_nodes=16, learning_rate=0.08, l2_regularization=5.0, random_state=0
    ).fit(np.vstack([rows for rows, _truth in found]), np.concatenate([truth for _rows, truth in found]))
    saved = {
        "version": bar_path.BAR_PATH_VERSION, "features": bar_path.FEATURE_COUNT, "passages": len(found), **dump_trees(model),
    }
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(found), "passages of", len(songs), "songs;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
