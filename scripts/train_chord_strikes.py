"""Make app/models/chord-strikes-v1.json from songs whose notes are known. Contributor tool.

    python scripts/train_chord_strikes.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs, how they are played and which are left out for tests are those of
``train_struck_notes.py``: art songs of the OpenScore Lieder Corpus (CC0) and pop
songs of POP909 (MIT), each as a full mix and as an accompaniment stem. POP909's
piano mostly breaks its chords, so every pop song is also played with its chords
in one to three made-up patterns, from one chord per bar to hammered eighths and
strummed guitars. The app's note model hears them all, and the trees learn which moments inside its held chord
notes are new strikes. Neither the songs nor their audio are kept or shipped.
Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import chord_strikes, note_model  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_struck_notes import CHORDS_CHANNEL, as_mix_and_stem, performed, training_jobs  # noqa: E402

NEAR_SECONDS = 0.06
FEWEST_NOTES = 20
FOLDS = 5
CHORD_SOUNDS = (0, 0, 0, 1, 2, 4, 5, 6, 16, 18, 21, 24, 25, 25, 26, 27, 27, 28, 29, 30, 48, 50, 61, 81, 88)
SHAPES = {"maj": (0, 4, 7), "min": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "sus4": (0, 5, 7), "sus2": (0, 2, 7)}
# Place in a bar of four beats and length in beats, with how often a song uses the pattern.
PATTERNS: tuple[tuple[float, tuple[tuple[float, float], ...]], ...] = (
    (1, ((0, 4),)),
    (2, ((0, 2), (2, 2))),
    (4, tuple((beat, 1) for beat in range(4))),
    (4, tuple((step / 2, 0.5) for step in range(8))),
    (2, tuple((beat + 0.5, 0.5) for beat in range(4))),
    (2, ((1, 1), (3, 1))),
    (2, ((0, 1.5), (1.5, 1.5), (3, 1))),
    (2, ((0, 1), (1, 0.5), (1.5, 1), (2.5, 0.5), (3, 0.5), (3.5, 0.5))),
    (2, ((0, 0.75), (0.75, 0.75), (1.5, 0.5), (2, 0.75), (2.75, 0.75), (3.5, 0.5))),
    (1, tuple((step / 4, 0.25) for step in range(16))),
    (1, ((0, 0.5), (0.75, 0.25), (1.5, 0.5), (2.5, 0.5), (3, 1))),
    (1, ((0, 1), (2.5, 0.5), (3, 1))),
)


def rhythmic_chords(folder: Path, pick: random.Random) -> songs.Played:
    """The chords of the 42 seconds that :func:`train_melody_line.pop_song` plays, struck in patterns."""
    tune = sorted(songs.read_midi(folder / f"{folder.name}.mid")["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    beats = [time for row in lines("beat_midi.txt") if -4 <= (time := float(row[0]) - origin) < songs.SECONDS + 3]
    named = [(float(row[0]) - origin, float(row[1]) - origin, row[2]) for row in lines("chord_midi.txt")]
    chosen = pick.choices([bars for _often, bars in PATTERNS], weights=[often for often, _bars in PATTERNS], k=pick.choice((1, 2, 2, 3)))
    stay, lowest, voices = pick.choice((4, 8, 8)), pick.randint(47, 60), pick.choice((3, 3, 4, 4, 5))
    ring, strum = pick.choice((1.0, 1.0, 0.95, 0.85, 0.6, 0.35)), pick.choice((0.0, 0.0, 0.004, 0.012, 0.022))
    loud, accent = pick.randint(62, 96), pick.choice((0, 6, 14))
    played = []
    for first in range(0, len(beats) - 4, 4):
        for place, length in chosen[(first // 4 // stay) % len(chosen)]:
            at = lambda beat: float(np.interp(first + beat, range(len(beats)), beats))  # noqa: E731, B023
            start, end = at(place), at(min(place + length, len(beats) - 1 - first))
            name = next((chord for begin, stop, chord in named if begin <= start + 0.05 < stop), "N")
            if name == "N" or not 0.3 <= start <= songs.SECONDS - 1:
                continue
            root, _colon, quality = name.partition(":")
            tone = songs.STEPS[root[0]] + root.count("#") - root[1:].count("b")
            shape = next((steps for key, steps in SHAPES.items() if quality.startswith(key)), SHAPES["maj"])
            if "7" in quality:
                shape = (*shape, 11 if quality.startswith("maj7") else 10)
            classes = {(tone + step) % 12 for step in shape}
            pitches = [pitch for pitch in range(lowest, lowest + 30) if pitch % 12 in classes][:voices]
            late, down = pick.gauss(0, 0.007), place % 1 == 0
            for order, pitch in enumerate(pitches if down else pitches[::-1]):
                begin = max(0.05, start + late + order * strum)
                strength = int(pick.gauss(loud + (accent if place in (1, 3) else 0) - (0 if down else 5), 4))
                played.append((begin, max(begin + 0.06, start + (end - start) * ring), pitch, max(30, min(118, strength))))
    return played


def performed_with_rhythm(job: tuple[str, int, str, str]) -> list[tuple[str, np.ndarray, Sequence[songs.Played]]]:
    _kind, index, path, soundfont = job
    pick = random.Random(f"rhythm{index}")
    tune, _broken, bass, drums = songs.pop_song(Path(path), pick)
    song = (tune, rhythmic_chords(Path(path), pick), bass, drums)
    program = bytes((0xC0 | CHORDS_CHANNEL, pick.choice(CHORD_SOUNDS)))
    events = [(time, program if message[0] == 0xC0 | CHORDS_CHANNEL else message) for time, message in songs.arranged(song, "pop", pick)]
    return as_mix_and_stem(song, events, f"rhythm{index}", index, soundfont)


def with_rhythm(jobs: Sequence[tuple[str, int, str, str]]) -> list[tuple[str, int, str, str]]:
    """The jobs, and every pop song once more with its chords in a rhythm."""
    return [*jobs, *(("rhythm", *job[1:]) for job in jobs if job[0] == "pop")]


def hear(job: tuple[str, int, str, str]) -> dict[str, dict[str, Any]] | None:
    """The held chord notes of one song, their conceivable strikes, and which are real."""
    performances = performed_with_rhythm(job) if job[0] == "rhythm" else performed(job)
    if performances is None:
        return None
    heard = {}
    for sound, audio, parts in performances:
        activations, notes, struck = note_model.hear_chords(audio, sound)
        if len(notes) < FEWEST_NOTES:
            return None
        chords = notes if sound == "stem" else note_model.split_mix_lines(
            notes, struck=struck, tones=note_tones(audio, notes)
        )["mix_chords"]
        held = chord_strikes.held_chords(chords)
        times = note_model._frame_times(len(activations["onset"]))
        moments, signs = chord_strikes.first_signs(held, notes, activations, times, audio)
        heard[sound] = {"held": held, "moments": moments, "signs": signs, "real": were_struck(held, moments, parts)}
    return heard


def were_struck(held: Sequence[chord_strikes.Held], moments: Sequence[chord_strikes.Moment], parts: Sequence[songs.Played]) -> np.ndarray:
    """Whether a note of the held pitch really starts at each moment."""
    played: dict[int, list[float]] = {}
    for part in parts:
        for start, _end, pitch, _velocity in part:
            played.setdefault(pitch, []).append(start)
    starts = {pitch: np.array(times) for pitch, times in played.items()}
    return np.array([
        held[number][2] in starts and np.abs(starts[held[number][2]] - time).min() < NEAR_SECONDS for number, time in moments
    ], dtype=float)


def learn(heard: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Both looks at one sound. The second learns from first impressions of songs its model did not know."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=140, max_leaf_nodes=14, learning_rate=0.09, l2_regularization=5.0, random_state=0, early_stopping=False
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    songs_heard = [song for song in heard if song["moments"]]
    second = []
    for fold in range(FOLDS):
        rest = [song for number, song in enumerate(songs_heard) if number % FOLDS != fold]
        first = load_trees(fit([song["signs"] for song in rest], [song["real"] for song in rest]))
        for song in songs_heard[fold::FOLDS]:
            others = chord_strikes.second_signs(song["held"], song["moments"], probabilities(first, song["signs"]))
            second.append((np.hstack([song["signs"], others]), song["real"]))
    return {
        "alone": fit([song["signs"] for song in songs_heard], [song["real"] for song in songs_heard]),
        "together": fit([rows for rows, _truth in second], [truth for _rows, truth in second]),
    }


def save(heard: Sequence[dict[str, dict[str, Any]]], output: Path) -> None:
    model = {
        "version": chord_strikes.CHORD_STRIKES_VERSION,
        "features": [chord_strikes.FIRST_COUNT, chord_strikes.SECOND_COUNT],
        "songs": len(heard),
        **{sound: learn([song[sound] for song in heard]) for sound in chord_strikes.SOUNDS},
    }
    output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs;", output.stat().st_size, "bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", required=True, help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=200, help="songs of each kind")
    parser.add_argument("--output", type=Path, default=chord_strikes._MODEL_PATH)
    options = parser.parse_args()
    jobs = with_rhythm(training_jobs(options.lieder, options.pop909, options.soundfont, options.songs))
    with ProcessPoolExecutor() as pool:
        heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
    save(heard, options.output)


if __name__ == "__main__":
    main()
