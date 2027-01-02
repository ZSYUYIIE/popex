"""Train the further look at the tune of a full mix (``app/tune_again.py``). Contributor tool.

    python scripts/train_tune_again.py --pop909 ~/POP909-Dataset --soundfont FluidR3_GM.sf2

Plays songs of POP909 (MIT) as ``scripts/train_melody_line.py`` does, some of them sung by a made-up singer, and pieces
composed on the spot in the styles of ``scripts/measure_styles.py`` and ``scripts/more_styles.py``. The note model listens
to each, and the trees learn which notes, heard surely or softly, are the tune. The songs PopEx is tested on are left out,
and so are the style pieces with numbers below ``--first``. With ``--without`` some styles are left out, to measure on them.
Needs ``fluidsynth`` on PATH and scikit-learn. Nothing is kept and nothing leaves the computer.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import pickle
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import note_model, tune_again  # noqa: E402
from app.bass_line import likeliest_bass  # noqa: E402
from app.melody_line import MIN_CANDIDATES  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import measure_pop_songs as pop  # noqa: E402
import measure_styles as styles  # noqa: E402
import more_styles  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402
import workers  # noqa: E402

FOLDS = 3
more_styles.add_styles()


def _played(job: tuple[str, int, str, str]) -> tuple[np.ndarray, list[tuple[float, int]]] | None:
    """One song as the app reads it, and the start and pitch of every note of its tune."""
    kind, number, source, soundfont = job
    if kind != "style":
        song = songs.played_song(job)
        return song and (song[0], [(start, pitch) for start, _end, pitch, _velocity in song[1][0] if start < songs.SECONDS - 1])
    piece = styles.composed(source, number, 45.0)
    with tempfile.TemporaryDirectory() as folder:
        audio = note_model.mix_as_heard(pop.recording(piece, f"{source}{number}", soundfont, Path(folder), finished=True))
    return audio, [(start, pitch) for start, _end, pitch, _velocity in piece["melody"]]


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """What is known of every note of a song before this look, and which are the tune."""
    played = _played(job)
    if played is None or len(played[1]) < 12:
        return None
    audio, tune = played
    _activations, notes, struck, tones, chances, soft = note_model.notes_of_a_mix(audio)
    everything, both = [*notes, *soft.notes], np.vstack([tones, soft.tones])
    candidates = note_model.melody_candidates(everything)
    if len(candidates) < MIN_CANDIDATES:
        return None
    likely = np.array([*(chances.get((note[0], note[2]), 1.0) for note in notes), *soft.chances])
    places = {(note[0], note[2]): chance for note, chance in zip(everything, likely)}
    bass = likeliest_bass(everything, struck, both, places, len(notes)) or []
    alone, before = tune_again.signs_alone(
        everything, candidates, struck, both, note_model.MIX_MELODY_MIN_MIDI, likely, len(notes), bass
    )
    return {
        "job": job, "notes": everything, "candidates": candidates, "tones": both, "alone": alone, "before": before, "bass": bass,
        "truth": songs.in_tune(everything, candidates, sorted(tune)), "count": len(tune),
    }


def train(heard: list[dict[str, Any]]) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=250, max_leaf_nodes=15, learning_rate=0.06, l2_regularization=20.0, min_samples_leaf=40, random_state=0
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    def fold(song: dict[str, Any]) -> int:  # a song of POP909 is in one fold, however it is played
        return sum(song["job"][2].encode()) % FOLDS if song["job"][0] != "style" else song["job"][1] % FOLDS

    # The second look learns from first impressions of songs their model did not know.
    later = []
    for left_out in range(FOLDS):
        rest = [song for song in heard if fold(song) != left_out]
        first = load_trees(fit([song["alone"] for song in rest], [song["truth"] for song in rest]))
        for song in heard:
            if fold(song) == left_out:
                chances = probabilities(first, song["alone"])
                rows = tune_again.signs_together(song["notes"], song["candidates"], song["tones"], song["alone"], chances)
                later.append((rows.astype(np.float32), song["truth"]))
    return {
        "version": tune_again.TUNE_AGAIN_VERSION, "songs": len(heard),
        "alone": fit([song["alone"] for song in heard], [song["truth"] for song in heard]),
        "together": fit([rows for rows, _truth in later], [truth for _rows, truth in later]),
    }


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
    parser.add_argument("--output", type=Path, default=tune_again._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        jobs = [job for job in basses.jobs(None, options.pop909, options.soundfont, options.songs) if job[0] != "lied"]
        jobs += [
            ("style", number, style, options.soundfont[number % len(options.soundfont)])
            for number in range(options.first, options.first + options.pieces) for style in styles.STYLES
        ]
        with workers.pool() as pool:
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    heard = [song for song in heard if song["job"][2] not in options.without]
    options.output.write_text(json.dumps(train(heard), separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", sum(len(song["candidates"]) for song in heard), "notes;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
