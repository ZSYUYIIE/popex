"""Make app/models/drum-voices-v1.json from generated clips. Contributor tool.

    python scripts/train_drum_voices.py --soundfont /usr/share/sounds/sf2/FluidR3_GM.sf2

Every clip is made here: random parts and drum patterns, played by FluidSynth
from a General MIDI sound font or, for a third of the drum kits, by the small
synthesiser below. A third of the clips have no drums, and some are drums alone.
No recording is used, and neither the clips nor the sound font are kept. Needs
``fluidsynth`` on PATH; PopEx itself needs neither it nor this script.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.drum_voices import DRUM_VOICES_VERSION, FEATURE_COUNT, KINDS, drum_onsets  # noqa: E402

RATE = 44_100
SECONDS = 24.0
KITS = (0, 8, 16, 24, 25, 32, 40)
KIND_OF = {
    **dict.fromkeys((35, 36), "kick"),
    **dict.fromkeys((37, 38, 39, 40), "snare"),
    **dict.fromkeys((41, 43, 45, 47, 48, 50), "tom"),
    **dict.fromkeys((42, 44, 54, 70), "closed_hihat"),
    **dict.fromkeys((46, 49, 51, 53, 57), "cymbal"),
}
CHORD_PARTS = (0, 1, 4, 5, 6, 7, 11, 16, 19, 21, 24, 25, 26, 27, 28, 29, 30, 45, 46, 48, 50, 61, 88, 89, 105, 107)
# Struck and plucked parts sound most like drums, so clips without drums use them more.
STRUCK_PARTS = (0, 1, 4, 11, 24, 25, 26, 27, 46, 105)
BASS_PARTS = (32, 33, 34, 35, 36, 37, 38, 39, None)
LEAD_PARTS = (11, 12, 26, 27, 40, 42, 52, 53, 54, 56, 60, 64, 65, 66, 68, 71, 73, 75, 79, 80, 81, None)


def pattern(pick: random.Random, beats: int) -> list[tuple[float, int, int]]:
    """Return one bar of drums as (beat, General MIDI note, velocity)."""
    grid = pick.choice((1, 1, 2)) if beats == 6 else pick.choice((1, 2, 2, 2, 3, 4))
    style = pick.choice(("all", "all", "all", "off", "none", "ride", "shaker"))
    cymbal = {"ride": 51, "shaker": pick.choice((54, 70))}.get(style, 42)
    hits = []
    for step in range(beats * grid) if style != "none" else ():
        if (style == "off" and step % grid == 0) or pick.random() > 0.94:
            continue
        note = 46 if cymbal == 42 and pick.random() < 0.06 else cymbal
        hits.append((step / grid, note, pick.randint(50, 95) if step % grid == 0 else pick.randint(38, 80)))
    hits.append((0, pick.choice((35, 36)), pick.randint(85, 120)))
    hits += [(half / 2, 36, pick.randint(75, 115)) for half in range(1, beats * 2) if pick.random() < 0.22]
    snare = pick.choice((37, 38, 38, 38, 39, 40))
    hits += [(beat, snare, pick.randint(75, 120)) for beat in {4: (1, 3), 3: (2,), 6: (3,)}[beats]]
    hits += [(step / 4, snare, pick.randint(35, 60)) for step in range(beats * 4) if pick.random() < 0.02]
    return hits


def clip(index: int, soundfont: str) -> tuple[np.ndarray, list[tuple[float, str]]]:
    """Return one generated clip and its true drum hits."""
    pick = random.Random(9_000 + index)
    beats = pick.choice((4, 4, 4, 3, 6))
    beat = 60 / pick.uniform(66, 176)
    start = pick.uniform(0.2, 0.8)
    drums = index % 3 != 0
    # A separated drums stem has nothing under the drums.
    alone = drums and pick.random() < 0.3
    parts = (None, None, None) if alone else (
        pick.choice(CHORD_PARTS if drums or pick.random() < 0.5 else STRUCK_PARTS),
        pick.choice(BASS_PARTS),
        pick.choice(LEAD_PARTS),
    )
    events: list[tuple[float, bytes]] = []
    for channel, part in enumerate(parts):
        if part is not None:
            level = pick.randint(60, 105) if channel == 0 else pick.randint(80, 112)
            events += [
                (0, bytes((0xC0 | channel, part))),
                (0, bytes((0xB0 | channel, 7, level))),
                (0, bytes((0xB0 | channel, 10, pick.randint(30, 98)))),
            ]

    def note(channel: int, time: float, length: float, pitch: int, velocity: int) -> None:
        time = max(0, time + pick.gauss(0, 0.006))
        events.append((time, bytes((0x90 | channel, pitch, velocity))))
        events.append((time + length, bytes((0x80 | channel, pitch, 0))))

    root = pick.randrange(12)
    steps = [pick.choice((0, 2, 4, 5, 7, 9)) for _ in range(4)]
    grid = pick.choice((1, 2, 2, 4))
    strum = pick.choice((0, 0, 0.008, 0.014))
    strokes = [k / grid for k in range(beats * grid) if pick.random() < (0.5 if grid == 4 else 0.75)] or [0]
    bass_line = [0] + [k / 2 for k in range(1, beats * 2) if pick.random() < 0.35]
    looseness = pick.choice((0.004, 0.004, 0.008, 0.014))
    bar_hits = pattern(pick, beats)
    hits: list[tuple[float, int, int]] = []
    for bar in range(int((SECONDS - start) / (beats * beat))):
        bar_start = start + bar * beats * beat
        chord = (root + steps[bar % 4]) % 12
        tones = (0, 7, 12 + pick.choice((3, 4)), 12, 19)
        for stroke in strokes if parts[0] is not None else ():
            for order, tone in enumerate(tones[: pick.choice((3, 4, 5))]):
                note(0, bar_start + stroke * beat + order * strum, beat / grid * 0.9, 44 + chord + tone, pick.randint(55, 100))
        for at in bass_line if parts[1] is not None else ():
            pitch = 28 + (chord - 4) % 12 + pick.choice((0, 0, 7, 12))
            note(1, bar_start + at * beat, beat * 0.45, pitch, pick.randint(75, 112))
        at = 0.0
        while parts[2] is not None and at < beats:
            length = pick.choice((0.5, 0.5, 1, 1.5))
            if pick.random() < 0.8:
                pitch = 64 + (root + pick.choice((0, 2, 4, 5, 7, 9, 11))) % 12 + pick.choice((0, 12))
                note(2, bar_start + at * beat, length * beat * 0.9, pitch, pick.randint(75, 112))
            at += length
        if not drums:
            continue
        bar_now = list(bar_hits)
        if bar % 4 == 3 and pick.random() < 0.7:
            fill = beats - pick.choice((1, 1, 2))
            bar_now = [hit for hit in bar_now if hit[0] < fill] + [
                (fill + step / 4, pick.choice((38, 41, 43, 45, 47, 48, 50)), pick.randint(80, 118))
                for step in range((beats - fill) * 4)
                if pick.random() < 0.8
            ]
        if bar % 4 == 0 and pick.random() < 0.6:
            bar_now = [hit for hit in bar_now if hit[0] or hit[1] not in (42, 46, 51)]
            bar_now.append((0, pick.choice((49, 57)), pick.randint(85, 115)))
        hits += [(max(0, bar_start + at * beat + pick.gauss(0, looseness)), pitch, v) for at, pitch, v in bar_now]

    synthetic = drums and pick.random() < 0.35
    if not synthetic:
        events += [(0, bytes((0xC9, pick.choice(KITS)))), (0, bytes((0xB9, 7, pick.randint(62, 115))))]
        for time, pitch, velocity in hits:
            events += [(time, bytes((0x99, pitch, velocity))), (time + 0.1, bytes((0x89, pitch, 0)))]
    audio = render(events, soundfont)
    if synthetic:
        audio = audio / max(1e-6, np.abs(audio).max()) * pick.uniform(0.2, 0.9)
        play_synthetic_kit(audio, hits, np.random.default_rng(index))
    return master(audio, pick, np.random.default_rng(index)), [(time, KIND_OF[pitch]) for time, pitch, _ in hits]


def play_synthetic_kit(audio: np.ndarray, hits: list[tuple[float, int, int]], noise: np.random.Generator) -> None:
    """Add drum-machine sounds: falling sines and filtered noise."""
    low, drop = noise.uniform(42, 75), noise.uniform(60, 220)
    body, hiss = noise.uniform(150, 260), noise.uniform(900, 3_000)
    bright, short, long = noise.uniform(6_000, 9_000), noise.uniform(0.015, 0.05), noise.uniform(0.12, 0.5)
    loud = {"kick": 1.0, "snare": noise.uniform(0.5, 1), "tom": 0.8, "closed_hihat": noise.uniform(0.12, 0.4)}
    for time, pitch, velocity in hits:
        kind = KIND_OF[pitch]
        t = np.arange(int(0.6 * RATE)) / RATE
        rough = noise.standard_normal(len(t))
        if kind == "kick":
            sound = np.sin(2 * np.pi * (low * t + drop * 0.02 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.12)
            sound[:200] += 0.15 * rough[:200]
        elif kind == "tom":
            base = 70 + (pitch - 41) * 14
            sound = np.sin(2 * np.pi * (base * t + 1.5 * (1 - np.exp(-t / 0.05)))) * np.exp(-t / 0.15)
            sound[:300] += 0.1 * rough[:300]
        elif kind == "snare":
            band = sosfilt(butter(2, hiss, "highpass", fs=RATE, output="sos"), rough)
            sound = 0.5 * np.sin(2 * np.pi * body * t) * np.exp(-t / 0.05) + 0.5 * band * np.exp(-t / 0.08)
        else:
            band = sosfilt(butter(4, bright, "highpass", fs=RATE, output="sos"), rough)
            sound = band * np.exp(-t / (long if kind == "cymbal" else short))
        first = int(time * RATE)
        sound = sound[: max(0, len(audio) - first)] * loud.get(kind, 0.3) * (velocity / 127) ** 1.5
        audio[first : first + len(sound)] += sound


def master(audio: np.ndarray, pick: random.Random, noise: np.random.Generator) -> np.ndarray:
    """Make the clip as dull, loud or noisy as recordings are."""
    cutoff = pick.choice((None, None, None, 16_000, 15_000, 11_000))
    if cutoff:
        audio = sosfilt(butter(10, cutoff, fs=RATE, output="sos"), audio)
    peak = max(1e-6, float(np.abs(audio).max()))
    if pick.random() < 0.35:
        audio, peak = np.tanh(pick.uniform(2, 8) * audio / peak), 1.0
    return audio / peak * 0.8 + noise.normal(0, 10 ** (pick.uniform(-100, -62) / 20), len(audio))


def render(events: list[tuple[float, bytes]], soundfont: str) -> np.ndarray:
    def length(value: int) -> bytes:
        out = bytes((value & 0x7F,))
        while value := value >> 7:
            out = bytes((value & 0x7F | 0x80,)) + out
        return out

    data, last = b"\x00\xff\x51\x03" + (1_000_000).to_bytes(3, "big"), 0
    for time, message in sorted(events, key=lambda event: (round(event[0] * 1_000), event[1][0] & 0xF0 != 0x80)):
        tick = round(time * 1_000)
        data, last = data + length(tick - last) + message, tick
    data += length(1_000) + b"\xff\x2f\x00"
    with tempfile.TemporaryDirectory() as folder:
        midi, wav = Path(folder) / "clip.mid", Path(folder) / "clip.wav"
        midi.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 1_000) + b"MTrk" + struct.pack(">I", len(data)) + data)
        command = ["fluidsynth", "-ni", "-g", "0.5", "-r", str(RATE), "-F", str(wav), soundfont, str(midi)]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio, _ = sf.read(wav, dtype="float64", always_2d=True)
    return np.resize(np.pad(audio.mean(axis=1), (0, int(25 * RATE))), int(25 * RATE))


def examples(job: tuple[int, str]) -> tuple[np.ndarray, np.ndarray]:
    audio, hits = clip(*job)
    times, _, features = drum_onsets(audio, RATE)
    truth = np.zeros((len(times), len(KINDS)), dtype=bool)
    for column, kind in enumerate(KINDS):
        of_kind = np.array([time for time, name in hits if name == kind])
        if len(of_kind):
            truth[:, column] = [np.abs(of_kind - time).min() < 0.035 for time in times]
    return features, truth


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--soundfont", required=True)
    parser.add_argument("--clips", type=int, default=960)
    parser.add_argument("--trees", type=int, default=120)
    parser.add_argument("--leaves", type=int, default=12)
    parser.add_argument("--save-examples", type=Path)
    parser.add_argument("--load-examples", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{DRUM_VOICES_VERSION}.json")
    options = parser.parse_args()
    if options.load_examples:
        saved = np.load(options.load_examples)
        features, truth = saved["features"], saved["truth"]
    else:
        with ProcessPoolExecutor() as pool:
            jobs = [(index, options.soundfont) for index in range(options.clips)]
            made = list(pool.map(examples, jobs, chunksize=4))
        features, truth = (np.concatenate(columns) for columns in zip(*made))
        if options.save_examples:
            np.savez(options.save_examples, features=features, truth=truth)

    from sklearn.ensemble import HistGradientBoostingClassifier

    voices = {}
    for column, kind in enumerate(KINDS):
        model = HistGradientBoostingClassifier(
            max_iter=options.trees,
            max_leaf_nodes=options.leaves,
            learning_rate=0.1,
            min_samples_leaf=30,
            l2_regularization=5.0,
            max_features=0.3,
            random_state=0,
        ).fit(features, truth[:, column])
        trees = []
        for (tree,) in model._predictors:
            nodes = tree.nodes
            leaf = nodes["is_leaf"].astype(bool)
            trees.append(
                [
                    np.where(leaf, 0, nodes["feature_idx"]).tolist(),
                    [round(float(value), 5) for value in np.where(leaf, 0, nodes["num_threshold"])],
                    np.where(leaf, -1, nodes["left"].astype(int)).tolist(),
                    np.where(leaf, -1, nodes["right"].astype(int)).tolist(),
                    [round(float(value), 5) for value in np.where(leaf, nodes["value"], 0)],
                ]
            )
        voices[kind] = {"base": round(float(model._baseline_prediction.item()), 5), "trees": trees}
        print(kind, int(truth[:, column].sum()), "hits in", len(truth), "onsets")
    model = {"version": DRUM_VOICES_VERSION, "featureCount": FEATURE_COUNT, "clips": options.clips, "voices": voices}
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(options.output, options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
