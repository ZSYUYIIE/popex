"""Train which notes of a chord were missed in one strike (``app/missing_notes.py``). Contributor tool.

    python scripts/train_missing_notes.py --pop909 ~/POP909-Dataset --soundfont FluidR3_GM.sf2

Listens to the pieces of ``scripts/train_played_again.py`` as the app does, and lets the trees learn which notes of the
strikes around a strike are played in it too. The songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH and
scikit-learn. Nothing is kept and nothing leaves the computer.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import pickle
import random
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import missing_notes, note_model  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import measure_styles as styles  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_played_again as pieces  # noqa: E402
import workers  # noqa: E402


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """Every note that may be missing in one piece, and whether it is played there."""
    played = pieces._played(job)
    if played is None or len(played[1]) < 24:
        return None
    audio, truth = played
    activations, notes, struck, tones, chances, soft = note_model.notes_of_a_mix(audio)
    lines = note_model.split_mix_lines(notes, struck=struck, tones=tones, played=chances, soft=soft)
    chances, soft = note_model._judged_beside(lines, notes, struck, tones, chances, soft)
    everything = [*notes, *soft.notes]
    likely = np.array([*(chances.get((note[0], note[2]), 1.0) for note in notes), *soft.chances])
    place = {(note[0], note[2]): index for index, note in enumerate(everything)}
    taken = [place[note[0], note[2]] for kind in ("mix_melody", "mix_bass") for note in lines[kind]]
    found = missing_notes.possibly_missing(
        everything, missing_notes.counts_as_played(likely, len(notes)), likely, taken, activations,
        note_model._frame_times(activations["onset"].shape[0]),
    )
    if found is None:
        return None
    times: dict[int, list[float]] = {}
    for start, pitch in truth:
        times.setdefault(pitch, []).append(start)
    return {
        "job": job, "signs": found.signs.astype(np.float32),
        "truth": np.array([
            any(abs(time - at) < pieces.NEAR_SECONDS for time in times.get(int(pitch), ())) for at, pitch in zip(found.times, found.pitches)
        ], dtype=float),
    }


def train(heard: list[dict[str, Any]]) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=200, max_leaf_nodes=15, learning_rate=0.07, l2_regularization=20.0, min_samples_leaf=40, random_state=0
    )
    rows, truth = (np.concatenate([song[name] for song in heard]) for name in ("signs", "truth"))
    return {"version": missing_notes.MISSING_NOTES_VERSION, "songs": len(heard), **dump_trees(model.fit(rows, truth))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=180, help="pop songs in each kind of mix")
    parser.add_argument("--pieces", type=int, default=12, help="pieces in each style")
    parser.add_argument("--first", type=int, default=2000, help="number of the first piece of a style")
    parser.add_argument("--most", type=int, default=400, help="how many of all these are heard, chosen at random")
    parser.add_argument("--without", nargs="*", default=[], choices=sorted(styles.STYLES))
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=missing_notes._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        jobs = [job for job in basses.jobs(None, options.pop909, options.soundfont, options.songs) if job[0] != "lied"]
        jobs += [
            ("style", number, style, options.soundfont[number % len(options.soundfont)])
            for number in range(options.first, options.first + options.pieces) for style in styles.STYLES
        ]
        random.Random(0).shuffle(jobs)
        with workers.pool() as pool:
            heard = [song for song in pool.map(hear, jobs[: options.most], chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    heard = [song for song in heard if song["job"][2] not in options.without]
    options.output.write_text(json.dumps(train(heard), separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", sum(len(song["truth"]) for song in heard), "places;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
