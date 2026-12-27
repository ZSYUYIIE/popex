"""Make app/models/deep-bass-v1.json from songs with a known bass. Contributor tool.

    python scripts/train_deep_bass.py --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

Pop songs of POP909 (MIT) get the made-up bass lines of ``train_bass_strikes.py``, more than half of them for a
bass that goes down to B0, C1, Db1 or D1. In a third a distorted guitar plays the bass line an octave above, alone
or in fifths. FluidSynth plays 42 seconds of each, as a mix in three kinds or the bass alone, and the trees learn
where a deep note is played. Neither the songs nor their audio are kept or shipped. The songs PopEx is tested on
are left out. Needs ``fluidsynth`` on PATH and scikit-learn.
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

from app import bass_strikes, deep_bass, note_model  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import studio  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402

KINDS = ("pop", "band", "studio", "alone")
NEAR_SECONDS = 0.07
GUITAR_CHANNEL = 3
FOLDS = 5


def played_song(job: basses.Job) -> tuple[np.ndarray, songs.Played] | None:
    """Play one song; return it as the app reads it, and its bass."""
    kind, index, path, soundfont = job
    pick, desk = random.Random(f"deep{kind}{index}"), np.random.default_rng([index, 83])
    song = songs.pop_song(Path(path), pick)
    bass = basses.bass_line(Path(path), pick, pick.choice((23, 23, 24, 24, 25, 26, None, None, None)))
    if len(bass) < 12:
        return None
    sound, volume = pick.choice(basses.BASS_SOUNDS), pick.randint(80, 112)
    parts = ([], [], bass, []) if kind == "alone" else (song[0], song[1], bass, song[3])
    events = [
        (time, bytes((0xC0 | basses.BASS_CHANNEL, sound)) if message[0] == 0xC0 | basses.BASS_CHANNEL
         else bytes((0xB0 | basses.BASS_CHANNEL, 7, volume)) if message[0] == 0xB0 | basses.BASS_CHANNEL else message)
        for time, message in songs.arranged(parts, "pop", pick)
    ]
    if kind != "alone" and pick.random() < 0.35:
        above = pick.choice(((12,), (12, 19), (12, 19, 24), (12, 19, 24)))
        events += [(0, bytes((0xC0 | GUITAR_CHANNEL, pick.choice((25, 27, 29, 30))))), (0, bytes((0xB0 | GUITAR_CHANNEL, 7, pick.randint(60, 100))))]
        for start, end, pitch, velocity in bass:
            for step in above:
                events += [(start, bytes((0x90 | GUITAR_CHANNEL, pitch + step, velocity))), (end, bytes((0x80 | GUITAR_CHANNEL, pitch + step, 0)))]
    finish = (lambda part, rate, drums: studio.part(part, rate, desk, drums=drums)) if kind == "studio" else None
    with tempfile.TemporaryDirectory() as folder:
        if kind in ("band", "studio"):
            wav = songs.play_even(events, soundfont, Path(folder), pick, finish=finish)
        else:
            wav = songs.play(events, soundfont, Path(folder))
        audio = note_model._read_audio(wav)
    if finish:
        audio = studio.master(audio, note_model.SAMPLE_RATE, desk).astype(np.float32)
    return audio, bass


def hear(job: basses.Job) -> dict[str, Any] | None:
    """Play one song and return its line as heard so far, where deep notes may be, and which are played."""
    song = played_song(job)
    if song is None:
        return None
    audio, bass = song
    if job[0] == "alone":
        settings = note_model._SOURCE_SETTINGS["bass"]
        activations = note_model.model_activations(audio)
        notes = note_model._decoded(activations, settings, audio)
        whole = note_model.join_held_notes(notes, note_model.struck_strengths(notes, activations), settings["struck_again"])
        line = note_model.one_line(whole)
    else:
        audio = note_model._loud_enough(audio)
        activations, notes, struck = note_model.hear_chords(audio)
        line = note_model.split_mix_lines(notes, struck=struck, tones=note_tones(audio, notes))["mix_bass"]
        line = bass_strikes.struck_line(line, notes, activations, note_model._frame_times(len(activations["onset"])), audio)
    places = deep_bass.deep_places(notes)
    truth = sorted((start, end, pitch) for start, end, pitch, _velocity in bass if start < songs.SECONDS - 1)
    real = [any(abs(start - note[0]) < NEAR_SECONDS and midi == note[2] for note in truth) for start, _end, midi in places]
    return {
        "job": job, "line": line, "places": places, "signs": deep_bass.first_signs(places, notes, audio),
        "real": np.array(real, dtype=float), "bass": truth,
    }


def right(line: list[Any], bass: list[Any]) -> tuple[int, int, int]:
    """Right notes, written notes and played notes."""
    left = list(line)
    found = 0
    for start, _end, pitch in bass:
        match = next((note for note in left if abs(note[0] - start) < NEAR_SECONDS and note[2] == pitch), None)
        if match is not None:
            left.remove(match)
            found += 1
    return found, len(line), len(bass)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=120, help="songs of each kind")
    parser.add_argument("--workers", type=int, help="songs played at once; one per processor when left out")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=deep_bass._MODEL_PATH)
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        from train_played_notes import LEFT_OUT

        paths = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
        jobs = [
            (kind, i, str(paths[(i * 73 + 11 * place) % len(paths)]), options.soundfont[(i + place) % len(options.soundfont)])
            for i in range(options.songs)
            for place, kind in enumerate(KINDS)
        ]
        with ProcessPoolExecutor(options.workers) as pool:
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=120, max_leaf_nodes=12, learning_rate=0.08, l2_regularization=5.0, min_samples_leaf=40, random_state=0
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    heard = [song for song in heard if song["places"]]
    group = {path: number % FOLDS for number, path in enumerate(sorted({song["job"][2] for song in heard}))}
    folds = [group[song["job"][2]] for song in heard]
    first = [np.empty(0)] * len(heard)
    for fold in range(FOLDS):
        learn = [song for song, where in zip(heard, folds) if where != fold]
        trees = load_trees(fit([song["signs"] for song in learn], [song["real"] for song in learn]))
        for index, song in enumerate(heard):
            if folds[index] == fold:
                first[index] = probabilities(trees, song["signs"])
    second = [deep_bass.second_signs(song["places"], song["signs"], chances) for song, chances in zip(heard, first)]
    totals: dict[tuple[str, bool, float], list[int]] = {}
    for fold in range(FOLDS):
        learn = [index for index, where in enumerate(folds) if where != fold]
        trees = load_trees(fit([second[index] for index in learn], [heard[index]["real"] for index in learn]))
        for index, song in enumerate(heard):
            if folds[index] != fold:
                continue
            chances = probabilities(trees, second[index])
            deep = min(note[2] for note in song["bass"]) <= deep_bass.HIGHEST_MIDI
            for least in (2.0, 0.5, 0.6, 0.7, 0.8, 0.9):
                line, _removed = deep_bass.placed(song["line"], song["places"], chances, least=least)
                total = totals.setdefault((song["job"][0], deep, least), [0, 0, 0])
                for place, count in enumerate(right(line, song["bass"])):
                    total[place] += count
    for (kind, deep, least), (found, written, played) in sorted(totals.items()):
        name = "as heard" if least > 1 else f"from {least}"
        print(f"{kind:7} {'deep' if deep else 'usual':6} {name:9} right {found / written:.3f} found {found / played:.3f} F {2 * found / (written + played):.3f}")
    options.output.write_text(
        json.dumps({
            "version": deep_bass.DEEP_BASS_VERSION, "features": [deep_bass.SIGN_COUNT, deep_bass.CONTEXT_COUNT],
            "alone": fit([song["signs"] for song in heard], [song["real"] for song in heard]),
            "together": fit(second, [song["real"] for song in heard]),
        }, separators=(",", ":")) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
