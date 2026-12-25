"""Make app/models/bass-line-v2.json from songs with a known bass. Contributor tool.

    python scripts/train_bass_line.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

Pop songs of POP909 (MIT) get the made-up bass lines of ``train_bass_strikes.py``, in sixteen patterns,
and in the art songs of the OpenScore Lieder Corpus (CC0) the lowest notes of the piano are the bass. Each
is played for 42 seconds by FluidSynth with random instruments, the pop songs in three kinds of mix: as it
plays them, with all parts about equally loud, and finished as in a studio. The app's note model hears it,
and the trees learn which low notes are the bass. Neither the songs nor their audio are kept or shipped. The
songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import pickle
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import bass_line, note_model  # noqa: E402
from app.melody_line import MIN_CANDIDATES, first_signs, second_signs  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402


def hear(job: basses.Job) -> dict[str, Any] | None:
    """Play one song and return what the note model hears, and the true bass."""
    song = basses.played_song(job)
    if song is None:
        return None
    audio, bass = song
    _activations, notes, struck = note_model.hear_chords(audio)
    truth = sorted((start, pitch) for start, _end, pitch, _velocity in bass if start < songs.SECONDS - 1)
    return {"job": job, "notes": notes, "struck": struck, "tones": note_tones(audio, notes), "bass": truth}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=180, help="pop songs in each kind of mix; half as many art songs")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=bass_line._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        jobs = basses.jobs(options.lieder, options.pop909, options.soundfont, options.songs)
        with ProcessPoolExecutor() as pool:
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=500, max_leaf_nodes=31, learning_rate=0.07, l2_regularization=5.0, random_state=0
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    ready = []
    for song in heard:
        candidates = bass_line.bass_candidates(song["notes"])
        if len(candidates) >= MIN_CANDIDATES:
            signs = first_signs(song["notes"], candidates, song["struck"], song["tones"], 0)
            ready.append((song["notes"], candidates, signs, songs.in_tune(song["notes"], candidates, song["bass"]), song["tones"]))
    # The second look learns from first impressions of songs its model did not know.
    second = []
    for fold in range(4):
        rest = [item for number, item in enumerate(ready) if number % 4 != fold]
        first = load_trees(fit([item[2] for item in rest], [item[3] for item in rest]))
        for number, (notes, candidates, signs, truth, tones) in enumerate(ready):
            if number % 4 == fold:
                second.append((second_signs(notes, candidates, tones, signs, probabilities(first, signs)), truth))
    model = {
        "version": bass_line.BASS_LINE_VERSION, "features": [ready[0][2].shape[1], second[0][0].shape[1]], "songs": len(ready),
        "alone": fit([item[2] for item in ready], [item[3] for item in ready]),
        "together": fit([rows for rows, _truth in second], [truth for _rows, truth in second]),
    }
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(ready), "songs,", sum(len(item[1]) for item in ready), "notes;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
