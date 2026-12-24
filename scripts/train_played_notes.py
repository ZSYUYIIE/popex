"""Make app/models/played-notes-v1.json from songs whose notes are known. Contributor tool.

    python scripts/train_played_notes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs are art songs of the OpenScore Lieder Corpus (CC0) and pop songs of POP909
(MIT), each played for 42 seconds by FluidSynth with random instruments and volumes. The
app's note model hears them twice, the second time with a lower limit, and the trees
learn which of its notes were played. The second look learns from chances given by trees
that did not know the song. Neither the songs nor their audio are kept or shipped. The
songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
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

from app import faint_notes, note_model, played_notes  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
from app.struck_notes import MIN_NOTES  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_struck_notes import WHOLE_SONGS_FOR_TESTS, were_played  # noqa: E402
from train_tune_beats import KEPT  # noqa: E402

MORE_SONGS_FOR_TESTS = """
064 067 071 076 081 148 155 160 169 187 191 222 235 310 311 352 371 380 385 398 399 483 484 507 530 539 575 590 591
636 664 676 680 689 717 754 778 853
""".split()
LEFT_OUT = {*songs.POP_KEPT_FOR_TESTS, *WHOLE_SONGS_FOR_TESTS, *KEPT, *MORE_SONGS_FOR_TESTS}


FOLDS = 5


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """Play one song; its sure and soft notes, their signs at the first look, and whether they were played."""
    kind, index, path, soundfont = job
    pick = random.Random(f"{kind}{index}")
    song = songs.lied(Path(path), pick) if kind == "lied" else songs.pop_song(Path(path), pick)
    if song is None:
        return None
    with tempfile.TemporaryDirectory() as folder:
        audio = note_model._read_audio(songs.play(songs.arranged(song, kind, pick), soundfont, Path(folder)))
    activations, notes, struck = note_model.hear_chords(audio)
    if len(notes) < MIN_NOTES:
        return None
    soft = faint_notes.not_heard_before(note_model._decoded(activations, faint_notes.FAINT_SETTINGS, audio), notes)
    struck = {**struck, **note_model.struck_strengths(soft, activations)}
    times = note_model._frame_times(len(activations["onset"]))
    signs = played_notes.first_signs(notes, soft, struck, activations, times, audio)
    return {
        "notes": notes, "soft": soft, "signs": tuple(part.astype(np.float32) for part in signs),
        "played": (were_played(notes, song[:3]) > 0, were_played(soft, song[:3]) > 0),
    }


def trees(heard: list[dict[str, Any]], key: str, part: int) -> Any:
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=350, max_leaf_nodes=24, learning_rate=0.06, l2_regularization=10.0, min_samples_leaf=40, random_state=0
    )
    return model.fit(np.concatenate([song[key][part] for song in heard]), np.concatenate([song["played"][part] for song in heard]))


def chance(model: Any, rows: np.ndarray) -> np.ndarray:
    return model.predict_proba(rows)[:, 1] if len(rows) else np.zeros(0)


def look_again(heard: list[dict[str, Any]]) -> None:
    """The signs of the second look, from chances given by trees that did not know the song."""
    for fold in range(FOLDS):
        others = [song for index, song in enumerate(heard) if index % FOLDS != fold]
        first = [trees(others, "signs", part) for part in (0, 1)]
        for song in heard[fold::FOLDS]:
            chances = tuple(chance(first[part], song["signs"][part]) for part in (0, 1))
            again = played_notes.second_signs(song["notes"], song["soft"], song["signs"], chances)
            song["again"] = tuple(part.astype(np.float32) for part in again)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=400, help="pop songs; half as many art songs are added")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=played_notes._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        lieder = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
        pop = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
        jobs = [
            (kind, i, str(paths[(i * stride) % len(paths)]), options.soundfont[i % len(options.soundfont)])
            for i in range(options.songs)
            for kind, paths, stride in (("lied", lieder, 127), ("pop", pop, 61))
            if kind == "pop" or i % 2 == 0
        ]
        with ProcessPoolExecutor() as pool:
            heard = [item for item in pool.map(hear, jobs, chunksize=2) if item]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    look_again(heard)
    fitted = {
        look: trees(heard, "signs" if index < 2 else "again", index % 2) for index, look in enumerate(played_notes.LOOKS)
    }
    saved = {
        "version": played_notes.PLAYED_NOTES_VERSION, "signs": [played_notes.FIRST_COUNT, played_notes.SECOND_COUNT],
        "songs": len(heard), **{look: dump_trees(model) for look, model in fitted.items()},
    }
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    counts = [sum(len(song["played"][part]) for song in heard) for part in (0, 1)]
    print(len(heard), "songs,", counts[0], "sure and", counts[1], "soft notes;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
