"""Make app/models/bass-strikes-v3.json from songs with a known bass. Contributor tool.

    python scripts/train_bass_strikes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

Pop songs of POP909 (MIT) get a made-up bass in one to three of sixteen patterns,
from one note per bar to sixteenths, short or held, with drums in most songs. Each
kind of mix gets as many: as a synthesizer plays it, with all parts about equally
loud, and finished as in a studio (``studio.py``). In the art songs of the OpenScore
Lieder Corpus (CC0) the lowest notes of the piano are the bass. The app's note model
hears the whole mix, and the trees learn which moments inside its held bass notes are
new strikes. Make the model of ``train_bass_line.py`` first, which picks these notes.
Neither the songs nor their audio are kept or shipped. The songs PopEx is tested on are
left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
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

from app import bass_strikes, note_model  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import studio  # noqa: E402
import train_melody_line as songs  # noqa: E402
import workers  # noqa: E402

Job = tuple[str, int, str, str]  # kind, number, song, soundfont
NEAR_SECONDS = 0.07
BASS_CHANNEL = 1
BASS_SOUNDS = (32, 33, 33, 33, 34, 34, 35, 36, 38, 39, 43)
ROOT_NOTE, FIFTH, OCTAVE, LEADING = 0, 1, 2, 3
# Place in a bar of four beats, length in beats, and what is played; with how often a song uses the pattern.
PATTERNS: tuple[tuple[float, tuple[tuple[float, float, int], ...]], ...] = (
    (2, ((0, 4, 0),)),
    (2, ((0, 2, 0), (2, 2, 0))),
    (2, ((0, 2, 0), (2, 2, 1))),
    (3, tuple((beat, 1, 0) for beat in range(4))),
    (3, tuple((step / 2, 0.5, 0) for step in range(8))),
    (2, ((0, 1.5, 0), (1.5, 0.5, 0), (2, 2, 0))),
    (2, ((0, 1.5, 0), (1.5, 2.5, 0))),
    (2, ((0, 1, 0), (1.5, 0.5, 0), (2, 1, 0), (3.5, 0.5, 1))),
    (1, ((0, 0.75, 0), (0.75, 0.25, 0), (1, 1, 0), (2, 0.75, 0), (2.75, 0.25, 0), (3, 1, 1))),
    (1, tuple((step / 2, 0.5, OCTAVE * (step % 2)) for step in range(8))),
    (2, ((0, 3, 0), (3, 1, 0))),
    (1, ((0, 1, 0), (2, 1, 0))),
    (1, ((0, 0.5, 0), (0.5, 0.5, 0), (1.5, 0.5, 0), (2.5, 0.5, 0), (3, 1, 0))),
    (1, tuple((beat, 1, (ROOT_NOTE, ROOT_NOTE, FIFTH, LEADING)[beat]) for beat in range(4))),
    (1, ((0, 2.5, 0), (2.5, 0.5, 0), (3, 1, 0))),
    (0.5, tuple((step / 4, 0.25, 0) for step in range(16))),
)


def bass_line(folder: Path, pick: random.Random, lowest_string: int | None = None) -> songs.Played:
    """A bass for the 42 seconds of the song that :func:`train_melody_line.pop_song` plays."""
    tune = sorted(songs.read_midi(folder / f"{folder.name}.mid")["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    beats = [time for row in lines("beat_midi.txt") if -4 <= (time := float(row[0]) - origin) < songs.SECONDS + 3]
    chords = lines("chord_midi.txt")
    chosen = pick.choices([bars for _often, bars in PATTERNS], weights=[often for often, _bars in PATTERNS], k=pick.choice((1, 2, 2, 3)))
    ring, lowest, stay = pick.choice((0.98, 0.95, 0.9, 0.75, 0.5)), pick.choice((28, 28, 33)), pick.choice((4, 8, 8))
    lowest = lowest if lowest_string is None else lowest_string
    played = []
    for first in range(0, len(beats) - 4, 4):
        for place, length, tone in chosen[(first // 4 // stay) % len(chosen)]:
            at = lambda beat: float(np.interp(first + beat, range(len(beats)), beats))  # noqa: E731, B023
            start, end = at(place), at(min(place + length, len(beats) - 1 - first))
            name = next((row[2] for row in chords if float(row[0]) - origin <= start + 0.05 < float(row[1]) - origin), "N")
            if name == "N" or not 0.3 <= start <= songs.SECONDS - 1:
                continue
            root = name.split(":")[0]
            pitch = lowest + ((songs.STEPS[root[0]] + root.count("#") - root[1:].count("b")) % 12 - lowest) % 12
            pitch += (0, 7 if pitch < 40 else -5, 12, -1)[tone]
            late = pick.gauss(0, 0.008)
            until = max(start + 0.06, start + (end - start) * ring)
            played.append((max(0.05, start + late), until, pitch, int(pick.gauss(90 if place == 0 else 82, 7))))
    return played


def lowest_notes(played: songs.Played) -> songs.Played:
    """The notes up to E3 with nothing sounding below them when they start."""
    low = [note for note in played if note[2] <= note_model.MIX_BASS_MAX_MIDI]
    return [
        note for note in low
        if not any(other[2] < note[2] and other[0] <= note[0] + 0.05 and other[1] > note[0] + 0.05 for other in low)
    ]


def played_song(job: Job) -> tuple[np.ndarray, songs.Played] | None:
    """Play one song; return it as the app reads it, and its bass.

    A ``band`` is a pop song with its parts about equally loud, and a ``studio`` song is a band finished as recordings are.
    """
    kind, index, path, soundfont = job
    pick, desk = random.Random(f"low{kind}{index}"), np.random.default_rng([index, 79])
    if kind == "lied":
        song = songs.lied(Path(path), pick)
        if song is None:
            return None
        bass = lowest_notes(song[1])
        events = songs.arranged(song, kind, pick, alike=index % 3 == 0)
    else:
        song = songs.pop_song(Path(path), pick)
        bass = bass_line(Path(path), pick)
        sound, volume = pick.choice(BASS_SOUNDS), pick.randint(80, 112)
        events = [
            (time, bytes((0xC0 | BASS_CHANNEL, sound)) if message[0] == 0xC0 | BASS_CHANNEL
             else bytes((0xB0 | BASS_CHANNEL, 7, volume)) if message[0] == 0xB0 | BASS_CHANNEL else message)
            for time, message in songs.arranged((song[0], song[1], bass, song[3]), "pop", pick)
        ]
    if len(bass) < 12:
        return None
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


def jobs(lieder: Path | None, pop909: Path, soundfonts: list[str], count: int) -> list[Job]:
    """``count`` songs of every kind, and half as many art songs, without those PopEx is tested on."""
    from train_played_notes import LEFT_OUT

    art = [] if lieder is None else [p for p in sorted(lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    pop = [p for p in sorted((pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    return [
        (kind, i, str(paths[(i * stride) % len(paths)]), soundfonts[i % len(soundfonts)])
        for i in range(count)
        for kind, paths, stride in (("pop", pop, 61), ("band", pop, 67), ("studio", pop, 71), ("lied", art, 127))
        if kind != "lied" or (paths and i % 2 == 0)
    ]


def hear(job: Job) -> dict[str, Any] | None:
    """Play one song and return the held bass notes, their conceivable strikes and which are real."""
    song = played_song(job)
    if song is None:
        return None
    audio, bass = song
    activations, notes, struck = note_model.hear_chords(audio)
    held = bass_strikes.held_notes(note_model.split_mix_lines(notes, struck=struck, tones=note_tones(audio, notes))["mix_bass"])
    times = note_model._frame_times(len(activations["onset"]))
    moments, signs = bass_strikes.first_signs(held, notes, activations, times, audio)
    if not moments:
        return None
    real = [any(abs(note[0] - time) < NEAR_SECONDS and note[2] == held[number][2] for note in bass) for number, time in moments]
    truth = sorted((start, pitch) for start, _end, pitch, _velocity in bass if start < songs.SECONDS - 1)
    return {"job": job, "held": held, "moments": moments, "signs": signs, "real": np.array(real, dtype=float), "bass": truth}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=180, help="pop songs in each kind of mix; half as many art songs")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{bass_strikes.BASS_STRIKES_VERSION}.json")
    options = parser.parse_args()
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        with workers.pool() as pool:
            heard = [song for song in pool.map(hear, jobs(options.lieder, options.pop909, options.soundfont, options.songs), chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=300, max_leaf_nodes=31, learning_rate=0.07, l2_regularization=5.0, random_state=0
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    # The second look learns from first impressions of songs its model did not know.
    second = []
    for fold in range(4):
        rest = [song for number, song in enumerate(heard) if number % 4 != fold]
        first = load_trees(fit([song["signs"] for song in rest], [song["real"] for song in rest]))
        for song in heard[fold::4]:
            around = bass_strikes.second_signs(song["held"], song["moments"], probabilities(first, song["signs"]))
            second.append((np.hstack([song["signs"], around]), song["real"]))
    model = {
        "version": bass_strikes.BASS_STRIKES_VERSION,
        "features": [bass_strikes.FIRST_COUNT, bass_strikes.SECOND_COUNT],
        "songs": len(heard),
        "alone": fit([song["signs"] for song in heard], [song["real"] for song in heard]),
        "together": fit([rows for rows, _truth in second], [truth for _rows, truth in second]),
    }
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", sum(len(song["real"]) for song in heard), "moments;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
