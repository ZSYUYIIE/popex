"""Make app/models/chord-chances-v2.json from songs with known chords. Contributor tool.

    python scripts/train_chord_chances.py --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

Songs of POP909 (MIT) are played for 42 seconds by FluidSynth with random instruments, volumes and drums, and
with a made-up bass in the patterns of ``train_bass_strikes.py`` that plays the bass note of each annotated chord,
also where it is not the root. The app hears the notes and measures the sound, and a small network learns the
chord of every beat. How chords follow each other is counted in the annotations. Neither the songs nor their
audio are kept or shipped. The songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH.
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
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import audio_chords, chord_chances, note_model  # noqa: E402
from app.audio_chords_pipeline import _chord_notes  # noqa: E402
from app.chord_chances import QUALITIES, SIGN_COUNT, SILENCE_COUNT, STATES, beat_signs, network, silence_signs  # noqa: E402
import studio  # noqa: E402
import train_bass_strikes as basses  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_played_notes import LEFT_OUT  # noqa: E402

MAJOR, MINOR, DIMINISHED, OPEN = 0, 1, 2, 3  # suspended, augmented and power chords have a root and no third to learn
Chord = tuple[int, int, int]  # root, kind, bass
HIDDEN, EPOCHS, BATCH, RATE, DECAY = 64, 30, 256, 5e-3, 1e-4
#: A beat whose bass is not the root counts this much, since there are few of them.
OTHER_BASS = 2.0
JITTER_SECONDS = 0.012


def pitch_class(name: str) -> int:
    return (songs.STEPS[name[0]] + name.count("#") - name[1:].count("b")) % 12


def chord(name: str) -> Chord | None:
    """``C:min7/b7`` as root, kind and bass; ``None`` for no chord."""
    if name in ("N", "X"):
        return None
    root_name, _, rest = name.partition(":")
    quality, _, over = rest.partition("/")
    root, quality = pitch_class(root_name), quality or "maj"
    kind = DIMINISHED if quality.startswith(("dim", "hdim")) else MINOR if quality.startswith("min") else MAJOR
    if quality.startswith(("sus", "aug", "5")):
        kind = OPEN
    seventh = 11 if quality.startswith("maj") else 10
    steps = {"3": 4, "b3": 3, "5": 7, "b5": 6, "7": seventh, "b7": 10, "2": 2, "4": 5, "6": 9, "#5": 8, "b6": 8, "9": 2}
    return root, kind, (root + steps.get(over, 0)) % 12


def rows(path: Path) -> list[list[str]]:
    return [line.split() for line in path.read_text().split("\n") if line.strip()]


def bass_line(chords: list[tuple[float, float, Chord | None]], beats: list[float], pick: random.Random) -> songs.Played:
    chosen = pick.choices([bars for _often, bars in basses.PATTERNS], weights=[often for often, _bars in basses.PATTERNS], k=pick.choice((1, 2, 2, 3)))
    ring, lowest, stay = pick.choice((0.98, 0.95, 0.9, 0.75, 0.5)), pick.choice((28, 28, 33)), pick.choice((4, 8, 8))
    played = []
    at = lambda beat: float(np.interp(beat, range(len(beats)), beats))  # noqa: E731
    for first in range(0, len(beats) - 4, 4):
        for place, length, tone in chosen[(first // 4 // stay) % len(chosen)]:
            start, end = at(first + place), at(min(first + place + length, len(beats) - 1))
            here = next((entry[2] for entry in chords if entry[0] <= start + 0.05 < entry[1]), None)
            if here is None or not 0.3 <= start <= songs.SECONDS - 1:
                continue
            root, _kind, low = here
            pitch = lowest + (low - lowest) % 12
            pitch += (0, (7 if pitch < 40 else -5) if low == root else 0, 12, -1)[tone]
            until = max(start + 0.06, start + (end - start) * ring)
            played.append((max(0.05, start + pick.gauss(0, 0.008)), until, pitch, int(pick.gauss(90 if place == 0 else 82, 7))))
    return played


def played_third(named: Chord | None, sounding: set[int]) -> Chord | None:
    """The chord with the third that is played: the names were found by a program, and some say the wrong one."""
    if named is None or named[1] not in (MAJOR, MINOR):
        return named
    minor, major = (named[0] + 3) % 12 in sounding, (named[0] + 4) % 12 in sounding
    return named if minor == major else (named[0], MINOR if minor else MAJOR, named[2])


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """Play one song and return what is heard, and the true chord of every beat.

    In a ``pop`` song the tune stands out, in a ``band`` all parts are about equally loud, and a
    ``studio`` song is a band finished as recordings are.
    """
    kind, index, path, soundfont = job
    folder, pick, desk = Path(path), random.Random(f"chord{index}"), np.random.default_rng([index, 78])
    song = songs.pop_song(folder, pick)
    if song is None:
        return None
    tune = sorted(songs.read_midi(folder / f"{folder.name}.mid")["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    marks = [(float(row[0]) - origin, float(row[2])) for row in rows(folder / "beat_midi.txt")]
    first = next((number for number, (time, down) in enumerate(marks) if time >= 0.2 and down == 1), len(marks))
    beats = [time for time, _down in marks[first:] if time < songs.SECONDS - 1]
    if len(beats) < 24:
        return None
    chords = [(float(a) - origin, float(b) - origin, chord(name)) for a, b, name in rows(folder / "chord_midi.txt")]
    bass = bass_line(chords, beats, pick) if pick.random() < 0.9 else []
    sound, volume, channel = pick.choice(basses.BASS_SOUNDS), pick.randint(76, 112), basses.BASS_CHANNEL
    events = [
        (time, bytes((0xC0 | channel, sound)) if message[0] == 0xC0 | channel
         else bytes((0xB0 | channel, 7, volume)) if message[0] == 0xB0 | channel else message)
        for time, message in songs.arranged((song[0], song[1], bass, song[3]), "pop", pick)
    ]
    with tempfile.TemporaryDirectory() as scratch:
        if kind == "pop":
            wav = songs.play(events, soundfont, Path(scratch))
        else:
            finish = (lambda part, rate, drums: studio.part(part, rate, desk, drums=drums)) if kind == "studio" else None
            wav = songs.play_even(events, soundfont, Path(scratch), pick, finish=finish)
        if kind == "studio":
            audio, rate = sf.read(wav, always_2d=True)
            sf.write(wav, studio.master(audio.mean(axis=1), rate, desk), rate)
        lines = note_model.transcribe_mix_lines(wav)
        mix = audio_chords.load_audio(wav)
    random_beats = np.random.default_rng(index).normal(0, JITTER_SECONDS, len(beats)) + beats
    edges = [(max(0.0, a), max(a + 1e-3, b)) for a, b in zip(random_beats, random_beats[1:])]
    middle, low, loudness = audio_chords.mix_sound(mix, edges)
    played = [note for part in (song[0], song[1], bass) for note in part]
    truth = []
    for a, b in zip(beats, beats[1:]):
        start, end, named = next((entry for entry in chords if entry[0] <= (a + b) / 2 < entry[1]), (a, b, None))
        truth.append(played_third(named, {note[2] % 12 for note in played if min(note[1], end) - max(note[0], start) > 0.05}))
    return {
        "job": job, "events": [event for line in lines for event in line["events"]], "edges": edges, "chords": truth,
        "middle": middle.astype(np.float32), "low": low.astype(np.float32), "loudness": loudness.astype(np.float32),
    }


def with_witnesses(song: dict[str, Any]) -> dict[str, Any]:
    notes = _chord_notes({"pitchedNoteEvents": song["events"]})
    seen = audio_chords.note_witnesses(song["middle"], song["low"], notes, song["edges"])
    return {"witnesses": seen.astype(np.float32), "loudness": song["loudness"], "chords": song["chords"]}


def order_of_chords(folders: list[Path]) -> np.ndarray:
    """How often each kind of chord is followed by each other one, by the step between their roots."""
    following = np.zeros((len(QUALITIES), 12, len(QUALITIES)))
    for folder in folders:
        named = [(float(a), float(b), chord(name)) for a, b, name in rows(folder / "chord_midi.txt")]
        for (_a, _b, before), (_c, _d, after) in zip(named, named[1:]):
            if before is None or after is None or OPEN in (before[1], after[1]) or before[:2] == after[:2]:
                continue
            following[before[1], (after[0] - before[0]) % 12, after[1]] += 1
    return following


def fit(heard: list[dict[str, Any]]) -> dict[str, np.ndarray]:
    """Adam on the chance of the true chord of every beat."""
    signs = np.concatenate([beat_signs(song["witnesses"]) for song in heard]).astype(np.float32)
    silence = np.concatenate([silence_signs(song["witnesses"], song["loudness"]) for song in heard]).astype(np.float32)
    truth, weights = [], []
    for song in heard:
        for named in song["chords"]:
            right = np.zeros(STATES + 1, np.float32)
            if named is None:
                right[STATES] = 1
            else:
                root, kind, _bass = named
                right[[root * 3 + each for each in ((MAJOR, MINOR) if kind == OPEN else (kind,))]] = 1
            truth.append(right)
            weights.append(OTHER_BASS if named is not None and named[0] != named[2] else 1.0)
    right, weight = np.array(truth), np.array(weights, np.float32)
    weight /= weight.mean()
    pick = np.random.default_rng(0)
    kinds = len(QUALITIES)
    numbers = {
        "into": pick.normal(0, 1 / np.sqrt(SIGN_COUNT), (SIGN_COUNT, HIDDEN)), "bias": np.zeros(HIDDEN),
        "out": pick.normal(0, 0.1, (HIDDEN, kinds)), "straight": np.zeros((SIGN_COUNT, kinds)),
        "kind": np.array([0.0, 0.0, -2.0]), "silence": np.zeros(SILENCE_COUNT),
    }
    mean, square = ({name: np.zeros_like(value) for name, value in numbers.items()} for _ in range(2))
    step = 0
    for epoch in range(EPOCHS):
        rate = RATE * (0.5 * (1 + np.cos(np.pi * epoch / EPOCHS)) + 0.02)
        order = pick.permutation(len(signs))
        for start in range(0, len(order), BATCH):
            batch = order[start : start + BATCH]
            here = signs[batch]
            chances = np.exp(network(numbers, here, silence[batch]))
            true = chances * right[batch]
            wrong = (chances - true / (true.sum(axis=1, keepdims=True) + 1e-12)) * weight[batch][:, None] / len(batch)
            by_root = wrong[:, :STATES].reshape(len(batch), 12, kinds)
            hidden = np.tanh(here @ numbers["into"] + numbers["bias"])
            back = (by_root @ numbers["out"].T) * (1 - hidden**2)
            slopes = {
                "into": np.einsum("brs,brh->sh", here, back), "bias": back.sum(axis=(0, 1)),
                "out": np.einsum("brh,brk->hk", hidden, by_root), "straight": np.einsum("brs,brk->sk", here, by_root),
                "kind": by_root.sum(axis=(0, 1)), "silence": silence[batch].T @ wrong[:, STATES],
            }
            step += 1
            for name, slope in slopes.items():
                slope = slope + (DECAY * numbers[name] if name in ("into", "out", "straight") else 0)
                mean[name] = 0.9 * mean[name] + 0.1 * slope
                square[name] = 0.999 * square[name] + 0.001 * slope**2
                size = np.sqrt(square[name] / (1 - 0.999**step)) + 1e-8
                numbers[name] = numbers[name] - rate * mean[name] / (1 - 0.9**step) / size
    return numbers


def roots_right(numbers: dict[str, np.ndarray], heard: list[dict[str, Any]]) -> dict[str, float]:
    """The share of beats whose root is right, for a bass on the root and for another."""
    found: dict[str, list[bool]] = {"bass on the root": [], "another bass": []}
    for song in heard:
        best = network(numbers, beat_signs(song["witnesses"]), silence_signs(song["witnesses"], song["loudness"])).argmax(axis=1)
        for state, named in zip(best, song["chords"]):
            if named is not None:
                found["bass on the root" if named[0] == named[2] else "another bass"].append(state < STATES and state // 3 == named[0])
    return {name: round(float(np.mean(values)), 3) for name, values in found.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=300, help="songs of each kind")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=chord_chances._MODEL_PATH)
    options = parser.parse_args()
    folders = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    if options.load_songs:
        heard = pickle.loads(options.load_songs.read_bytes())
    else:
        jobs = [
            (kind, index, str(folders[(index * 61) % len(folders)]), options.soundfont[index // 3 % len(options.soundfont)])
            for index, kind in enumerate(("pop", "band", "studio") * options.songs)
        ]
        with ProcessPoolExecutor() as pool:
            heard = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard))
    heard = [with_witnesses(song) for song in heard]
    held_out = heard[::8]
    print("left out of a first fit:", roots_right(fit([song for i, song in enumerate(heard) if i % 8]), held_out), flush=True)
    model = {
        "version": chord_chances.CHORD_CHANCES_VERSION, "signs": [SIGN_COUNT, SILENCE_COUNT], "songs": len(heard),
        "numbers": {name: np.round(value, 4).tolist() for name, value in fit(heard).items()},
        "following": order_of_chords(folders).astype(int).tolist(),
    }
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(heard), "songs,", sum(len(song["chords"]) for song in heard), "beats;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
