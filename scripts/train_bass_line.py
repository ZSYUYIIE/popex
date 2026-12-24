"""Make app/models/bass-line-v1.json from songs with a known bass. Contributor tool.

    python scripts/train_bass_line.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

Pop songs of POP909 (MIT) get the made-up bass lines of ``train_bass_strikes.py``, in sixteen patterns,
and in the art songs of the OpenScore Lieder Corpus (CC0) the lowest notes of the piano are the bass. Each
is played for 42 seconds by FluidSynth with random instruments and volumes, the app's note model hears it,
and the trees learn which low notes are the bass. Neither the songs nor their audio are kept or shipped. The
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

from app import bass_line, note_model  # noqa: E402
from app.melody_line import MIN_CANDIDATES, first_signs, second_signs  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_played_notes import LEFT_OUT  # noqa: E402


def lowest_notes(played: songs.Played) -> songs.Played:
    """The notes up to E3 with nothing sounding below them when they start."""
    low = [note for note in played if note[2] <= note_model.MIX_BASS_MAX_MIDI]
    return [
        note for note in low
        if not any(other[2] < note[2] and other[0] <= note[0] + 0.05 and other[1] > note[0] + 0.05 for other in low)
    ]


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """Play one song and return what the note model hears, and the true bass."""
    kind, index, path, soundfont = job
    pick = random.Random(f"low{kind}{index}")
    if kind == "lied":
        song = songs.lied(Path(path), pick)
        if song is None:
            return None
        bass = lowest_notes(song[1])
        events = songs.arranged(song, kind, pick, alike=index % 3 == 0)
    else:
        song = songs.pop_song(Path(path), pick)
        bass = basses.bass_line(Path(path), pick)
        sound, volume, channel = pick.choice(basses.BASS_SOUNDS), pick.randint(80, 112), basses.BASS_CHANNEL
        events = [
            (time, bytes((0xC0 | channel, sound)) if message[0] == 0xC0 | channel
             else bytes((0xB0 | channel, 7, volume)) if message[0] == 0xB0 | channel else message)
            for time, message in songs.arranged((song[0], song[1], bass, song[3]), kind, pick)
        ]
    if len(bass) < 12:
        return None
    with tempfile.TemporaryDirectory() as folder:
        audio = note_model._read_audio(songs.play(events, soundfont, Path(folder)))
    _activations, notes, struck = note_model.hear_chords(audio)
    truth = sorted((start, pitch) for start, _end, pitch, _velocity in bass if start < songs.SECONDS - 1)
    return {"notes": notes, "struck": struck, "tones": note_tones(audio, notes), "bass": truth}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=320, help="pop songs; half as many art songs")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=bass_line._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        lieder = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
        pop = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
        jobs = [
            (kind, i, str(paths[(i * stride) % len(paths)]), options.soundfont[i % len(options.soundfont)])
            for kind, count, paths, stride in (("pop", options.songs, pop, 61), ("lied", options.songs // 2, lieder, 127))
            for i in range(count)
        ]
        with ProcessPoolExecutor() as pool:
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=250, max_leaf_nodes=12, learning_rate=0.07, l2_regularization=5.0, random_state=0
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
