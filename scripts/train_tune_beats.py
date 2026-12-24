"""Make app/models/tune-beats-v1.json from melodies with known beats. Contributor tool.

    python scripts/train_tune_beats.py --pop909 ~/POP909-Dataset

POP909 (MIT) has the melodies and beats of 909 pop songs. Each melody is
loosened the way a transcription and a singer do it: notes start a little early
or late, some are missed, some are added, and the tempo drifts. The table then
counts how often a note starts at each place of a beat with the next one so many
beats later. No song is kept or shipped, and the songs PopEx is tested on are
left out. Needs only NumPy.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import tune_beats  # noqa: E402
from app.tune_beats import LENGTHS, LONGEST, PLACES, SHORTEST  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_groove_bars import KEPT_FOR_TESTS  # noqa: E402

KEPT = KEPT_FOR_TESTS | {
    "015", "050", "051", "123", "128", "182", "223", "241", "297", "351", "364", "372",
    "424", "454", "496", "521", "534", "553", "569", "619", "752", "785", "866", "868",
}
TAKES = 4
LOOSE_SECONDS, MISSED, ADDED, DRIFT = 0.025, 0.12, 0.04, 0.004
LONGEST_SECONDS, LEAST_NOTES = 70.0, 60


def melody(folder: Path) -> tuple[np.ndarray, np.ndarray] | None:
    """The note starts and the beats of one song, over at most seventy seconds."""
    try:
        tracks = songs.read_midi(folder / f"{folder.name}.mid")
        rows = [line.split() for line in (folder / "beat_midi.txt").read_text().split("\n") if line.strip()]
    except (OSError, ValueError, IndexError):
        return None
    starts = np.array(sorted(note[0] for note in tracks.get("MELODY", ())))
    if len(starts) < LEAST_NOTES:
        return None
    starts = starts[starts < starts[0] + LONGEST_SECONDS]
    beats = np.array([float(row[0]) for row in rows])
    return starts, beats[(beats > starts[0] - 4) & (beats < starts[-1] + 4)]


def as_heard(starts: np.ndarray, beats: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """The melody as a transcription has it, and the beats of the singer who drifts."""
    drifting = np.r_[beats[0], beats[0] + np.cumsum(np.diff(beats) * np.exp(np.cumsum(rng.normal(0, DRIFT, len(beats) - 1))))]
    notes = np.interp(starts, beats, drifting) + rng.normal(0, LOOSE_SECONDS, len(starts))
    notes = notes[rng.random(len(notes)) > MISSED]
    return np.sort(np.r_[notes, rng.uniform(notes[0], notes[-1], int(ADDED * len(notes)))]), drifting


def counted(notes: np.ndarray, beats: np.ndarray) -> np.ndarray:
    notes = notes[(notes > beats[0]) & (notes < beats[-1])]
    index = np.clip(np.searchsorted(beats, notes) - 1, 0, len(beats) - 2)
    length = beats[index + 1] - beats[index]
    place = np.minimum(((notes - beats[index]) / length * PLACES).astype(int), PLACES - 1)[:-1]
    gap = np.log2(np.maximum(np.diff(notes), 0.01) / length[:-1])
    table = np.zeros((PLACES, LENGTHS))
    np.add.at(table, (place, np.clip(((gap - SHORTEST) / (LONGEST - SHORTEST) * LENGTHS).astype(int), 0, LENGTHS - 1)), 1)
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pop909", type=Path, required=True)
    folder = parser.parse_args().pop909
    folder = folder / "POP909" if (folder / "POP909").is_dir() else folder
    table, used = np.zeros((PLACES, LENGTHS)), 0
    for song in sorted(path for path in folder.iterdir() if path.is_dir() and path.name not in KEPT):
        found = melody(song)
        if found is None or len(found[1]) < 16:
            continue
        used += 1
        for take in range(TAKES):
            table += counted(*as_heard(*found, np.random.default_rng([int(song.name), take])))
    share = table / table.sum()
    apart = share.sum(axis=1, keepdims=True) * share.sum(axis=0, keepdims=True)
    share = 0.98 * (0.9 * share + 0.1 * apart) + 0.02 / share.size
    model = {"version": tune_beats.TUNE_BEATS_VERSION, "songs": used, "logOdds": np.round(np.log(share * share.size), 3).tolist()}
    path = ROOT / "app" / "models" / "tune-beats-v1.json"
    path.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{used} melodies, {int(table.sum())} notes, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
