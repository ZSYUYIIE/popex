"""Train the second opinion on which notes of a mix are played (``app/played_again.py``). Contributor tool.

    python scripts/train_played_again.py --pop909 ~/POP909-Dataset --soundfont FluidR3_GM.sf2

Listens to the pieces of ``scripts/train_tune_again.py``, splits what is heard into tune, bass and the rest as the app does,
and lets the trees learn which notes of the rest some instrument plays. The songs PopEx is tested on are left out. Needs
``fluidsynth`` on PATH and scikit-learn. Nothing is kept and nothing leaves the computer.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import pickle
import random
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import note_model, played_again  # noqa: E402
from app.melody_line import first_tune_signs  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import measure_pop_songs as pop  # noqa: E402
import measure_styles as styles  # noqa: E402
import more_styles  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402
import workers  # noqa: E402

NEAR_SECONDS = 0.08
more_styles.add_styles()


def _played(job: tuple[str, int, str, str]) -> tuple[np.ndarray, list[tuple[float, int]]] | None:
    """One song as the app reads it, and the start and pitch of every note that any instrument plays."""
    kind, number, source, soundfont = job
    if kind != "style":
        song = songs.played_song(job)
        return song and (song[0], [(note[0], note[2]) for part in song[1] for note in part if note[0] < songs.SECONDS - 1])
    piece = styles.composed(source, number, 45.0)
    with tempfile.TemporaryDirectory() as folder:
        audio = note_model.mix_as_heard(pop.recording(piece, f"{source}{number}", soundfont, Path(folder), finished=True))
    return audio, [(note[0], note[2]) for part in ("melody", "accompaniment", "bass") for note in piece[part]]


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """What is known of every note before this opinion, which are played, and which are in neither line."""
    played = _played(job)
    if played is None or len(played[1]) < 24:
        return None
    audio, truth = played
    _activations, notes, struck, tones, chances, soft = note_model.notes_of_a_mix(audio)
    lines = note_model.split_mix_lines(notes, struck=struck, tones=tones, played=chances, soft=soft)
    everything, both = [*notes, *soft.notes], np.vstack([tones, soft.tones])
    likely = np.array([*(chances.get((note[0], note[2]), 1.0) for note in notes), *soft.chances])
    place = {(note[0], note[2]): index for index, note in enumerate(everything)}
    tune, bass = ([place[note[0], note[2]] for note in lines[kind]] for kind in ("mix_melody", "mix_bass"))
    candidates = note_model.melody_candidates(everything)
    looks = first_tune_signs(everything, candidates, struck, both, note_model.MIX_MELODY_MIN_MIDI, likely, len(notes))
    times: dict[int, list[float]] = {}
    for start, pitch in truth:
        times.setdefault(pitch, []).append(start)
    free = np.ones(len(everything), dtype=bool)
    free[[*tune, *bass]] = False
    return {
        "job": job, "signs": played_again.all_signs(everything, len(notes), likely, tune, bass, candidates, looks).astype(np.float32),
        "truth": np.array([any(abs(time - note[0]) < NEAR_SECONDS for time in times.get(note[2], ())) for note in everything], dtype=float),
        "free": free, "played": likely, "sure": len(notes),
    }


def train(heard: list[dict[str, Any]]) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=250, max_leaf_nodes=15, learning_rate=0.06, l2_regularization=20.0, min_samples_leaf=40, random_state=0
    )
    rows, truth = (np.concatenate([song[name][song["free"]] for song in heard]) for name in ("signs", "truth"))
    return {"version": played_again.PLAYED_AGAIN_VERSION, "songs": len(heard), **dump_trees(model.fit(rows, truth))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=180, help="pop songs in each kind of mix")
    parser.add_argument("--pieces", type=int, default=12, help="pieces in each style")
    parser.add_argument("--first", type=int, default=2000, help="number of the first piece of a style")
    parser.add_argument("--without", nargs="*", default=[], choices=sorted(styles.STYLES))
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=played_again._MODEL_PATH)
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
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    heard = [song for song in heard if song["job"][2] not in options.without]
    options.output.write_text(json.dumps(train(heard), separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", sum(int(song["free"].sum()) for song in heard), "notes;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
