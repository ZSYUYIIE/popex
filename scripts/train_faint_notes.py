"""Make app/models/faint-notes-v1.json from songs whose notes are known. Contributor tool.

    python scripts/train_faint_notes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs are those of ``train_struck_notes.py``: art songs of the OpenScore Lieder
Corpus (CC0) and pop songs of POP909 (MIT), each played for 42 seconds by FluidSynth
with random instruments and volumes. The app's note model hears them twice, the second
time with a lower limit, and the trees learn which of the notes heard only then were
played. Neither the songs nor their audio are kept or shipped. The songs PopEx is tested
on are left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import faint_notes, note_model, struck_notes  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_struck_notes import WHOLE_SONGS_FOR_TESTS, were_played  # noqa: E402
from train_tune_beats import KEPT  # noqa: E402

MORE_SONGS_FOR_TESTS = """
064 067 071 076 081 148 155 160 169 187 191 222 235 310 311 352 371 380 385 398 399 483 484 507 530 539 575 590 591
636 664 676 680 689 717 754 778 853
""".split()
LEFT_OUT = {*songs.POP_KEPT_FOR_TESTS, *WHOLE_SONGS_FOR_TESTS, *KEPT, *MORE_SONGS_FOR_TESTS}


def hear(job: tuple[str, int, str, str]) -> tuple[np.ndarray, np.ndarray] | None:
    """Play one song; the signs of every faint note, and whether it was played."""
    kind, index, path, soundfont = job
    pick = random.Random(f"{kind}{index}")
    song = songs.lied(Path(path), pick) if kind == "lied" else songs.pop_song(Path(path), pick)
    if song is None:
        return None
    with tempfile.TemporaryDirectory() as folder:
        audio = note_model._read_audio(songs.play(songs.arranged(song, kind, pick), soundfont, Path(folder)))
    activations, notes, struck = note_model.hear_chords(audio)
    if len(notes) < struck_notes.MIN_NOTES:
        return None
    faint = note_model._decoded(activations, faint_notes.FAINT_SETTINGS, audio)
    faint = faint_notes.not_heard_before(faint, notes)
    struck = {**struck, **note_model.struck_strengths(faint, activations)}
    times = note_model._frame_times(len(activations["onset"]))
    return faint_notes.faint_signs(faint, notes, struck, activations, times, audio), were_played(faint, song[:3])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", required=True, help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=240, help="songs of each kind")
    parser.add_argument("--output", type=Path, default=faint_notes._MODEL_PATH)
    options = parser.parse_args()
    lieder = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    pop = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    jobs = [
        (kind, i, str(paths[(i * stride) % len(paths)]), options.soundfont[i % len(options.soundfont)])
        for i in range(options.songs)
        for kind, paths, stride in (("lied", lieder, 127), ("pop", pop, 61))
    ]
    with ProcessPoolExecutor() as pool:
        heard = [item for item in pool.map(hear, jobs, chunksize=2) if item]

    from sklearn.ensemble import HistGradientBoostingClassifier

    rows, truth = (np.concatenate(part) for part in zip(*heard))
    model = HistGradientBoostingClassifier(
        max_iter=250, max_leaf_nodes=20, learning_rate=0.06, l2_regularization=5.0, random_state=0
    )
    saved = {
        "version": faint_notes.FAINT_NOTES_VERSION, "features": faint_notes.FEATURE_COUNT, "songs": len(heard),
        "mix": dump_trees(model.fit(rows, truth)),
    }
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", len(truth), f"faint notes, {truth.mean():.0%} played;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
