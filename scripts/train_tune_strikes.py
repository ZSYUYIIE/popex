"""Make app/models/tune-strikes-v1.json from songs with a known tune. Contributor tool.

    python scripts/train_tune_strikes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs are those of ``train_melody_line.py`` in other renderings: pop songs of POP909
(MIT) as a synthesizer plays them, with all parts about equally loud, and finished as in a
studio (``studio.py``), and art songs of the OpenScore Lieder Corpus (CC0). Two tunes in
five are sung by a made-up singer. The app hears the whole mix and picks its tune, and the
trees learn which moments inside the held notes of it are new strikes. Make the models of
``train_played_notes.py`` and ``train_melody_line.py`` first, which pick these notes.
Neither the songs nor their audio are kept or shipped. The songs PopEx is tested on are
left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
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

from app import note_model, tune_strikes  # noqa: E402
from app.bass_strikes import FIRST_COUNT, SECOND_COUNT, held_notes, second_signs  # noqa: E402
from app.faint_notes import FAINT_IN_A_MIX, SoftNotes, not_heard_before  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.played_notes import POSSIBLE_CHANCE, played_chances  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402

NEAR_SECONDS = 0.07


def hear(job: basses.Job) -> dict[str, Any] | None:
    """Play one song and return the held notes of the tune PopEx hears, their conceivable strikes and which are real."""
    song = songs.played_song(job)
    if song is None:
        return None
    audio, (lead, *_rest) = song
    audio = note_model._loud_enough(audio)
    activations, notes, struck = note_model.hear_chords(audio)
    times, tones = note_model._frame_times(len(activations["onset"])), note_tones(audio, notes)
    faint = not_heard_before(note_model._decoded(activations, FAINT_IN_A_MIX, audio), notes)
    struck = {**struck, **note_model.struck_strengths(faint, activations)}
    chances, likely = played_chances(notes, faint, struck, activations, times, audio, tones=tones)
    possible = [index for index, chance in enumerate(likely) if chance >= POSSIBLE_CHANCE]
    faint = [faint[index] for index in possible]
    soft = SoftNotes(faint, likely[possible], note_tones(audio, faint))
    line = note_model.split_mix_lines(notes, struck=struck, tones=tones, played=chances, soft=soft)["mix_melody"]
    held = held_notes(line)
    moments, signs = tune_strikes.first_signs(held, notes, activations, times, audio)
    if not moments:
        return None
    real = [any(abs(note[0] - time) < NEAR_SECONDS and note[2] == held[number][2] for note in lead) for number, time in moments]
    truth = sorted((start, pitch) for start, _end, pitch, _velocity in lead if start < songs.SECONDS - 1)
    return {"job": job, "line": line, "held": held, "moments": moments, "signs": signs, "real": np.array(real, dtype=float), "tune": truth}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=180, help="pop songs in each kind of mix; half as many art songs")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{tune_strikes.TUNE_STRIKES_VERSION}.json")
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
            max_iter=250, max_leaf_nodes=12, learning_rate=0.06, l2_regularization=5.0, min_samples_leaf=30, max_features=0.4,
            random_state=0,
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    # The second look learns from first impressions of songs its model did not know.
    second = []
    for fold in range(4):
        rest = [song for song in heard if group_of(song) != fold]
        first = load_trees(fit([song["signs"] for song in rest], [song["real"] for song in rest]))
        for song in heard:
            if group_of(song) == fold:
                around = second_signs(song["held"], song["moments"], probabilities(first, song["signs"]))
                second.append((np.hstack([song["signs"], around]), song["real"]))
    model = {
        "version": tune_strikes.TUNE_STRIKES_VERSION,
        "features": [FIRST_COUNT, SECOND_COUNT],
        "songs": len(heard),
        "alone": fit([song["signs"] for song in heard], [song["real"] for song in heard]),
        "together": fit([rows for rows, _truth in second], [truth for _rows, truth in second]),
    }
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", sum(len(song["real"]) for song in heard), "moments;", options.output.stat().st_size, "bytes")


def group_of(song: dict[str, Any]) -> int:
    """One of four groups; every rendering of a song is in the same one."""
    return sum(Path(song["job"][2]).stem.encode()) % 4


if __name__ == "__main__":
    main()
