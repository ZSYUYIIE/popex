"""Make app/models/bass-strikes-v1.json from pop songs with a known bass. Contributor tool.

    python scripts/train_bass_strikes.py --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs come from POP909 (MIT). Their chords and beats get a made-up bass in one
to three of sixteen patterns, from one note per bar to sixteenths, short or held,
with drums in most songs. The app's note model hears the whole mix, and the trees
learn which moments inside its held bass notes are new strikes. Neither the songs
nor their audio are kept or shipped. The famous pop songs that PopEx is tested on
are left out. Needs ``fluidsynth`` on PATH and scikit-learn.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import bass_strikes, note_model  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import train_melody_line as songs  # noqa: E402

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


def bass_line(folder: Path, pick: random.Random) -> songs.Played:
    """A bass for the 42 seconds of the song that :func:`train_melody_line.pop_song` plays."""
    tune = sorted(songs.read_midi(folder / f"{folder.name}.mid")["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    beats = [time for row in lines("beat_midi.txt") if -4 <= (time := float(row[0]) - origin) < songs.SECONDS + 3]
    chords = lines("chord_midi.txt")
    chosen = pick.choices([bars for _often, bars in PATTERNS], weights=[often for often, _bars in PATTERNS], k=pick.choice((1, 2, 2, 3)))
    ring, lowest, stay = pick.choice((0.98, 0.95, 0.9, 0.75, 0.5)), pick.choice((28, 28, 33)), pick.choice((4, 8, 8))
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


def hear(job: tuple[int, str, str]) -> dict[str, Any] | None:
    """Play one song and return the held bass notes, their conceivable strikes and which are real."""
    index, path, soundfont = job
    pick = random.Random(f"bass{index}")
    song = songs.pop_song(Path(path), pick)
    bass = bass_line(Path(path), pick)
    if len(bass) < 12:
        return None
    events = songs.arranged((song[0], song[1], bass, song[3]), "pop", pick)
    sound, volume = pick.choice(BASS_SOUNDS), pick.randint(80, 112)
    events = [
        (time, bytes((0xC0 | BASS_CHANNEL, sound)) if message[0] == 0xC0 | BASS_CHANNEL
         else bytes((0xB0 | BASS_CHANNEL, 7, volume)) if message[0] == 0xB0 | BASS_CHANNEL else message)
        for time, message in events
    ]
    with tempfile.TemporaryDirectory() as folder:
        audio = note_model._read_audio(songs.play(events, soundfont, Path(folder)))
    activations, notes, _struck = note_model.hear_chords(audio)
    held = bass_strikes.held_notes(note_model.split_mix_lines(notes)["mix_bass"])
    times = note_model._frame_times(len(activations["onset"]))
    moments, signs = bass_strikes.first_signs(held, notes, activations, times, audio)
    if not moments:
        return None
    real = [any(abs(note[0] - time) < NEAR_SECONDS and note[2] == held[number][2] for note in bass) for number, time in moments]
    return {"held": held, "moments": moments, "signs": signs, "real": np.array(real, dtype=float)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", required=True, help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=240)
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{bass_strikes.BASS_STRIKES_VERSION}.json")
    options = parser.parse_args()
    pop = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in songs.POP_KEPT_FOR_TESTS]
    jobs = [(i, str(pop[(i * 61) % len(pop)]), options.soundfont[i % len(options.soundfont)]) for i in range(options.songs)]
    with ProcessPoolExecutor() as pool:
        heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=200, max_leaf_nodes=12, learning_rate=0.07, l2_regularization=5.0, random_state=0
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
