"""Make app/models/drum-voices-v5.json from generated clips. Contributor tool.

    python scripts/train_drum_voices.py --soundfont FluidR3_GM.sf2 MuseScore_General.sf3

With ``--worn`` it makes app/models/drum-voices-worn-v2.json, for phone recordings,
halls and poor copies: 4,500 more clips are played back in rooms and through small
microphones.

The first sound font plays four clips in five, the next ones the rest.
Every clip is made here: random parts and drum patterns, played by FluidSynth
from a General MIDI sound font or, for a third of the drum kits, by the small
synthesiser below. A third of the clips have no drums, some are drums alone, and
one drummer in eight plays no hi-hat.
Another quarter as many hold one struck or plucked instrument playing alone, as in
a piano piece: loud low octaves, broken chords and short chords, and no drums.
Three quarters as many again are finished as recordings are, every part and then the whole
(``studio.py``): amplifiers, rooms, tone controls, compression.
In as many clips again a made-up singer (``made_up_singer.py``) has the tune, with the hisses and stops of speech, so
that an s is not taken for a hi-hat. One in six of them sings alone. So that a
hi-hat alone stays one, a tenth as many clips have a drummer alone who plays little else.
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
from scipy.signal import butter, fftconvolve, sosfilt
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app.drum_voices import (  # noqa: E402
    DRUM_VOICES_VERSION, FEATURE_COUNT, KINDS, SECOND_COUNT, WORN_DRUM_VOICES_VERSION, drum_onsets, second_signs,
)  # fmt: skip
from app.small_trees import dump_trees  # noqa: E402
from made_up_singer import sing  # noqa: E402
import studio  # noqa: E402

RATE = 44_100
SECONDS = 24.0
FOLDS = 5
KITS = (0, 8, 16, 24, 25, 32, 40)
KIND_OF = {
    **dict.fromkeys((35, 36), "kick"),
    **dict.fromkeys((37, 38, 39, 40), "snare"),
    **dict.fromkeys((41, 43, 45, 47, 48, 50), "tom"),
    **dict.fromkeys((42, 44, 54, 70), "closed_hihat"),
    **dict.fromkeys((46, 49, 51, 53, 57), "cymbal"),
}
# What keeps the time: hi-hats, tambourine, shaker and ride.
HELD_TIME = (42, 44, 46, 51, 53, 54, 70)
CHORD_PARTS = (0, 1, 4, 5, 6, 7, 11, 16, 19, 21, 24, 25, 26, 27, 28, 29, 30, 45, 46, 48, 50, 61, 88, 89, 105, 107)
# Struck and plucked parts sound most like drums, so clips without drums use them more.
STRUCK_PARTS = (0, 1, 4, 11, 24, 25, 26, 27, 46, 105)
# Instruments that play whole pieces alone, the piano most of all.
SOLO_PARTS = (0, 0, 0, 0, 1, 1, 2, 3, 4, 6, 11, 24, 25, 25, 25, 26, 46)
BASS_PARTS = (32, 33, 34, 35, 36, 37, 38, 39, None)
LEAD_PARTS = (11, 12, 26, 27, 40, 42, 52, 53, 54, 56, 60, 64, 65, 66, 68, 71, 73, 75, 79, 80, 81, None)


def pattern(pick: random.Random, beats: int) -> list[tuple[float, int, int]]:
    """Return one bar of drums as (beat, General MIDI note, velocity)."""
    grid = pick.choice((1, 1, 2)) if beats == 6 else pick.choice((1, 1, 2, 2, 2, 3, 4))
    style = pick.choice(("all", "all", "all", "off", "none", "ride", "shaker"))
    cymbal = {"ride": 51, "shaker": pick.choice((54, 70))}.get(style, 42)
    # Some drummers only touch the hi-hat.
    softer = pick.choice((0, 0, 15))
    hits = []
    for step in range(beats * grid) if style != "none" else ():
        if (style == "off" and step % grid == 0) or pick.random() > 0.94:
            continue
        note = 46 if cymbal == 42 and pick.random() < 0.06 else cymbal
        hits.append((step / grid, note, (pick.randint(50, 95) if step % grid == 0 else pick.randint(38, 80)) - softer))
    hits.append((0, pick.choice((35, 36)), pick.randint(85, 120)))
    if beats == 4 and pick.random() < 0.3:
        hits += [(beat, 36, pick.randint(80, 118)) for beat in pick.choice(((2,), (1, 2, 3), (1.5, 2), (2, 2.5), (1.5, 2.5)))]
    else:
        hits += [(half / 2, 36, pick.randint(75, 115)) for half in range(1, beats * 2) if pick.random() < 0.22]
    if pick.random() < 0.4:  # a syncopated kick
        hits += [(step / 4, 36, pick.randint(65, 105)) for step in range(1, beats * 4, 2) if pick.random() < 0.15]
    snare = pick.choice((37, 38, 38, 38, 39, 40))
    hits += [(beat, snare, pick.randint(75, 120)) for beat in {4: (1, 3), 3: (2,), 6: (3,)}[beats]]
    ghosts = pick.choice((0.02, 0.02, 0.15))
    hits += [(step / 4, snare, pick.randint(30, 60)) for step in range(beats * 4) if pick.random() < ghosts]
    return hits


def varied(pick: random.Random, bar: list[tuple[float, int, int]], beats: int, freedom: float) -> list[tuple[float, int, int]]:
    """Play one bar of a pattern as a drummer does: a kick or hi-hat more or less than last time."""
    kept = [hit for hit in bar if hit[0] == 0 or hit[1] in (37, 38, 39, 40) or pick.random() >= freedom]
    added = [(step / 4, 36, pick.randint(65, 110)) for step in range(1, beats * 4) if pick.random() < freedom / 8]
    return kept + [hit for hit in added if (hit[0], 36) not in {(at, note) for at, note, _ in kept}]


def clip(index: int, soundfont: str, finished: bool = False, sung: bool = False, sparse: bool = False) -> tuple[np.ndarray, list[tuple[float, str]]]:
    """Return one generated clip and its true drum hits.

    ``finished`` treats it as in a studio, ``sung`` has a singer, and ``sparse`` is a drummer alone who only keeps the
    time, adds a kick to that, or begins with it, as in an intro.
    """
    pick = random.Random(9_000 + index)
    beats = pick.choice((4, 4, 4, 3, 6))
    beat = 60 / pick.uniform(66, 176)
    start = pick.uniform(0.2, 0.8)
    drums = index % 3 != 0 or sparse
    # A separated drums stem has nothing under the drums.
    alone = (drums and pick.random() < 0.3 and not sung) or sparse
    parts = (None, None, None) if alone else (
        pick.choice(CHORD_PARTS if drums or pick.random() < 0.5 else STRUCK_PARTS),
        pick.choice(BASS_PARTS),
        pick.choice(LEAD_PARTS),
    )
    if sung:
        parts = (None, None, 0) if index % 6 == 0 else (*parts[:2], 0)
    lower, tune = 12 * pick.randrange(2) if sung else 0, []
    events: list[tuple[float, bytes]] = []
    for channel, part in enumerate(parts):
        if part is not None and not (sung and channel == 2):
            level = pick.randint(60, 105) if channel == 0 else pick.randint(80, 112)
            events += [
                (0, bytes((0xC0 | channel, part))),
                (0, bytes((0xB0 | channel, 7, level))),
                (0, bytes((0xB0 | channel, 10, pick.randint(30, 98)))),
            ]

    def note(channel: int, time: float, length: float, pitch: int, velocity: int) -> None:
        time = max(0, time + pick.gauss(0, 0.006))
        if sung and channel == 2:
            tune.append((time, time + length, pitch - lower, velocity))
            return
        events.append((time, bytes((0x90 | channel, pitch, velocity))))
        events.append((time + length, bytes((0x80 | channel, pitch, 0))))

    root = pick.randrange(12)
    steps = [pick.choice((0, 2, 4, 5, 7, 9)) for _ in range(4)]
    grid = pick.choice((1, 2, 2, 4))
    strum = pick.choice((0, 0, 0.008, 0.014))
    strokes = [k / grid for k in range(beats * grid) if pick.random() < (0.5 if grid == 4 else 0.75)] or [0]
    bass_line = [0] + [k / 2 for k in range(1, beats * 2) if pick.random() < 0.35]
    looseness = pick.choice((0.004, 0.004, 0.008, 0.014))
    verse, chorus = pattern(pick, beats), pattern(pick, beats)
    while sparse and not all(any(hit[1] in HELD_TIME for hit in bar) for bar in (verse, chorus)):
        verse, chorus = pattern(pick, beats), pattern(pick, beats)
    freedom = pick.choice((0, 0.03, 0.08, 0.2))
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
        bar_now = varied(pick, chorus if bar % 8 >= 4 else verse, beats, freedom)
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

    if index % 12 == 1:  # one drummer in eight leaves the hi-hats and the ride alone, and half of them the crash too
        hits = [hit for hit in hits if hit[1] not in HELD_TIME and (index % 24 == 1 or KIND_OF[hit[1]] != "cymbal")]
    if sparse:
        only = {0: 0.0, 1: 0.0, 2: 0.0, 3: pick.uniform(8, 16)}[index % 4]  # the rest of the kit comes in here, or never
        with_kick = index % 4 == 2
        hits = [
            hit for hit in hits
            if hit[1] in HELD_TIME or (with_kick and KIND_OF[hit[1]] == "kick") or (only and hit[0] >= only)
        ]
    synthetic = drums and pick.random() < 0.35
    if not synthetic:
        events += [(0, bytes((0xC9, pick.choice(KITS)))), (0, bytes((0xB9, 7, pick.randint(62, 115))))]
        for time, pitch, velocity in hits:
            events += [(time, bytes((0x99, pitch, velocity))), (time + 0.1, bytes((0x89, pitch, 0)))]
    truth = [(time, KIND_OF[pitch]) for time, pitch, _ in hits]
    voice = np.zeros(0)
    if sung:
        singer = np.random.default_rng([index, 11])
        voice = np.resize(sing(tune, singer, 24.0, rate=RATE, words=True).astype(float), int(25 * RATE))
    if finished:
        noise = np.random.default_rng(index)
        parts = [([event for event in events if event[1][0] & 0x0F == channel], channel == 9) for channel in range(10)]
        sounds = [(render(part, soundfont), drums) for part, drums in parts if part]
        if synthetic:
            kit = np.zeros(int(25 * RATE))
            play_synthetic_kit(kit, hits, noise)
            sounds.append((kit, True))
        if sung:
            sounds.append((voice, False))
        return finish(sounds, noise), truth
    audio = render(events, soundfont)
    if synthetic:
        audio = audio / max(1e-6, np.abs(audio).max()) * pick.uniform(0.2, 0.9)
        play_synthetic_kit(audio, hits, np.random.default_rng(index))
    if sung:
        level = np.sqrt(np.mean(audio**2)) if events else 0.1
        audio = audio + voice * level / np.sqrt(np.mean(voice**2)) * 10 ** (singer.uniform(-4, 8) / 20)
    return master(audio, pick, np.random.default_rng(index)), truth


def finish(sounds: list[tuple[np.ndarray, bool]], desk: np.random.Generator) -> np.ndarray:
    """Treat every part (and whether it is the drums) as in a studio, mix them about equally loud, and treat the whole."""
    mix = np.zeros(int(25 * RATE))
    for sound, drums in sounds:
        mix += studio.part(sound, RATE, desk, drums=drums) * 10 ** (desk.uniform(-7, 7) / 20)
    return studio.master(mix, RATE, desk) if mix.any() else mix  # a drummer may have nothing to play


def solo_clip(index: int, soundfont: str, finished: bool = False) -> tuple[np.ndarray, list[tuple[float, str]]]:
    """Return one generated clip of a single instrument playing a piece, without drums."""
    pick = random.Random(90_000 + index)
    beats = pick.choice((2, 3, 4, 4))
    beat = 60 / pick.uniform(56, 184)
    part = pick.choice(SOLO_PARTS)
    guitar = part in (24, 25, 26)
    events: list[tuple[float, bytes]] = [(0, bytes((0xC0, part))), (0, bytes((0xB0, 7, pick.randint(70, 118))))]
    # Pianists hold the pedal through a bar, or play dry.
    pedal = not guitar and pick.random() < 0.5
    loud, spread = pick.randint(50, 112), pick.randint(4, 14)
    # Sudden loud chords, as in a sonata's stormy movement.
    sforzando = pick.choice((0, 0, 15, 30))

    def note(time: float, length: float, pitch: int, accent: float = 0) -> None:
        time = max(0, time + pick.gauss(0, 0.007))
        velocity = int(min(127, max(20, pick.gauss(loud - sforzando / 2 + accent, spread))))
        events.append((time, bytes((0x90, pitch, velocity))))
        events.append((time + max(0.04, length), bytes((0x80, pitch, 0))))

    root = pick.randrange(12)
    minor = pick.random() < 0.4
    steps = [pick.choice((0, 2, 4, 5, 7, 9)) for _ in range(8)]
    left = pick.choice(("strum", "pick") if guitar else ("octaves", "waltz", "broken", "chords", "low chords"))
    right = "none" if guitar and pick.random() < 0.6 else pick.choice(("tune", "octave tune", "run", "chords", "chords"))
    grid = pick.choice((2, 2, 3, 4))
    short = pick.choice((0.25, 0.5, 0.95))
    bar = 0
    at_start = pick.uniform(0.2, 0.6)
    while at_start + (bar + 1) * beats * beat < SECONDS:
        start = at_start + bar * beats * beat
        chord = (root + steps[(bar // 2 if grid == 4 else bar) % 8]) % 12
        struck = {pick.randrange(beats) * grid} if sforzando and pick.random() < 0.6 else set()
        third = 3 if minor else 4
        low = 28 + (chord - 4) % 12
        if pedal:
            events += [(start + 0.02, bytes((0xB0, 64, 127))), (start + beats * beat - 0.02, bytes((0xB0, 64, 0)))]
        for step in range(beats * grid):
            time = start + step / grid * beat
            on_beat = step % grid == 0
            if step in struck:
                for tone in (0, 12, 24, 24 + third, 31, 36)[pick.randrange(2) :]:
                    note(time, beat / grid * pick.choice((0.5, 2)), low + tone, sforzando * 1.5)
            if left in ("octaves", "waltz", "low chords") and on_beat:
                if step == 0 or left == "octaves":
                    tones = (0, 12) if left != "low chords" else (0, 7, 12)
                else:
                    tones = (19, 24, 24 + third)
                for tone in tones:
                    note(time, beat * short, low + tone, 8 if step == 0 else 0)
            elif left in ("broken", "pick"):
                tone = pick.choice((0, 7, 12, 12 + third, 19, 24)) if step else 0
                note(time, beat / grid * 0.95, low + 12 + tone, 6 if on_beat else 0)
            elif left == "chords" and (on_beat or pick.random() < 0.3):
                for tone in (12, 19, 24 + third):
                    note(time, beat / grid * short, low + tone)
            elif left == "strum" and (on_beat or pick.random() < 0.55):
                gap = pick.uniform(0.003, 0.014)
                for order, tone in enumerate((12, 19, 24, 24 + third, 31, 36)):
                    note(time + order * gap, beat / grid * short * 2, low + tone, 6 if on_beat else -4)
            if right == "none" or (right != "run" and not on_beat and pick.random() < 0.55):
                continue
            pitch = 60 + (chord + pick.choice((0, 2, third, 5, 7, 7, 9, 11))) % 12 + pick.choice((0, 12, 12, 24))
            tones = {"octave tune": (0, 12), "chords": (0, -5, -8)}.get(right, (0,))
            for tone in tones:
                note(time, beat / grid * pick.choice((short, 0.95)), pitch + tone, 8)
        bar += 1
    noise = np.random.default_rng(90_000 + index)
    if finished:
        return finish([(render(events, soundfont), False)], noise), []
    return master(render(events, soundfont), pick, noise), []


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


def worn(audio: np.ndarray, index: int) -> np.ndarray:
    """The clip as a phone in the room, a hall or a poor copy gives it back."""
    noise = np.random.default_rng(70_000 + index)
    how = noise.choice(("phone", "phone", "room", "hall", "copy"))
    if how != "copy":
        # Sound comes back from the walls as noise that fades, the highs first.
        seconds = noise.uniform(0.2, 0.7) if how != "hall" else noise.uniform(0.9, 2.4)
        time = np.arange(int(seconds * RATE)) / RATE
        walls = noise.standard_normal(len(time)) * np.exp(-6.9 * time / seconds)
        dull = sosfilt(butter(1, noise.uniform(2_500, 15_000), fs=RATE, output="sos"), walls)
        dull[: int(noise.uniform(0, 0.02) * RATE)] = 0
        around = fftconvolve(audio, dull)[: len(audio)]
        audio = audio + around * noise.uniform(0.3, 2.0) * np.sqrt(np.mean(audio**2) / max(1e-12, np.mean(around**2)))
    if how in ("phone", "copy"):
        audio = sosfilt(butter(noise.choice((4, 10)), noise.uniform(4_500, 11_500), fs=RATE, output="sos"), audio)
    if how == "phone":
        audio = sosfilt(butter(noise.choice((2, 2, 4)), noise.uniform(60, 220), "highpass", fs=RATE, output="sos"), audio)
        # The microphone turns itself down when it gets loud.
        audio = np.tanh(noise.uniform(0.5, 4) * audio / max(1e-6, np.abs(audio).max()))
        audio = audio + noise.normal(0, 10 ** (noise.uniform(-65, -42) / 20), len(audio))
    return audio / max(1e-6, np.abs(audio).max()) * 0.8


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
        command = ["fluidsynth", "-ni", "-o", "synth.dynamic-sample-loading=1", "-g", "0.5", "-r", str(RATE), "-F", str(wav), soundfont, str(midi)]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio, _ = sf.read(wav, dtype="float64", always_2d=True)
    return np.resize(np.pad(audio.mean(axis=1), (0, int(25 * RATE))), int(25 * RATE))


def examples(job: tuple[str, int, str]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    kind, index, soundfont = job
    if kind.endswith("sparse"):
        audio, hits = clip(index, soundfont, kind.startswith("studio"), sparse=True)
    elif kind.endswith("sung"):
        audio, hits = clip(index, soundfont, kind.startswith("studio"), sung=True)
    else:
        audio, hits = (solo_clip if kind.endswith("solo") else clip)(index, soundfont, kind.startswith("studio"))
    if kind.startswith("worn"):
        audio = worn(audio, index)
    times, strengths, features = drum_onsets(audio, RATE)
    truth = np.zeros((len(times), len(KINDS)), dtype=bool)
    for column, kind in enumerate(KINDS):
        of_kind = np.array([time for time, name in hits if name == kind])
        if len(of_kind):
            truth[:, column] = [np.abs(of_kind - time).min() < 0.035 for time in times]
    return features, truth, times, strengths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--soundfont", nargs="+", required=True)
    parser.add_argument("--clips", type=int, default=1_200)
    parser.add_argument("--solo-clips", type=int, default=400)
    parser.add_argument("--studio-clips", type=int, default=900, help="clips finished as in a studio; a third as many solo ones")
    parser.add_argument("--sung-clips", type=int, default=600, help="clips with a singer; as many again are finished, or twice as many worn")
    parser.add_argument("--sparse-clips", type=int, default=300, help="clips of little but a hi-hat; half as many are finished")
    parser.add_argument("--worn", action="store_true")
    parser.add_argument("--worn-clips", type=int, default=2_400)
    parser.add_argument("--worn-solo-clips", type=int, default=900)
    parser.add_argument("--trees", type=int)
    parser.add_argument("--leaves", type=int)
    parser.add_argument("--second-trees", type=int)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    options.version = WORN_DRUM_VOICES_VERSION if options.worn else DRUM_VOICES_VERSION
    options.trees = options.trees or 240
    options.leaves = options.leaves or 16
    options.second_trees = options.second_trees or 120
    options.output = options.output or ROOT / "app" / "models" / f"{options.version}.json"

    def font(index: int) -> str:
        others = options.soundfont[1:]
        return others[index // 5 % len(others)] if others and index % 5 == 4 else options.soundfont[0]

    with ProcessPoolExecutor() as pool:
        jobs = [("band", index, font(index)) for index in range(options.clips)]
        jobs += [("solo", index, font(index)) for index in range(options.solo_clips)]
        jobs += [("sung", 60_000 + index, font(index)) for index in range(options.sung_clips)]
        if not options.worn:
            jobs += [("studio band", 40_000 + index, font(index)) for index in range(options.studio_clips)]
            jobs += [("studio solo", 40_000 + index, font(index)) for index in range(options.studio_clips // 3)]
            jobs += [("sparse", 90_000 + index, font(index)) for index in range(options.sparse_clips)]
            jobs += [("studio sparse", 95_000 + index, font(index)) for index in range(options.sparse_clips // 2)]
            jobs += [("studio sung", 70_000 + index, font(index)) for index in range(options.sung_clips)]
        if options.worn:  # others than those above, so that no clip counts twice
            jobs += [("worn band", 20_000 + index, font(index)) for index in range(options.worn_clips)]
            jobs += [("worn solo", 20_000 + index, font(index)) for index in range(options.worn_solo_clips)]
            jobs += [("worn sung", 80_000 + index, font(index)) for index in range(2 * options.sung_clips)]
        made = list(pool.map(examples, jobs, chunksize=4))
    learn(made, options)


def learn(made: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]], options: argparse.Namespace) -> None:
    """Fit the trees to the clips and write them down."""
    features, truth, _times, _strengths = (np.concatenate(columns) for columns in zip(*made))
    lengths = [len(times) for _, _, times, _ in made]
    fold = np.repeat(np.arange(len(made)) % FOLDS, lengths)

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: np.ndarray, answers: np.ndarray, trees: int) -> HistGradientBoostingClassifier:
        return HistGradientBoostingClassifier(
            max_iter=trees,
            max_leaf_nodes=options.leaves,
            learning_rate=0.1,
            min_samples_leaf=30,
            l2_regularization=5.0,
            max_features=0.3,
            random_state=0,
        ).fit(rows, answers)

    # The second look learns from chances given by trees that never saw the clip, as they never saw a user's song.
    alone = np.zeros(truth.shape)
    for column in range(len(KINDS)):
        for part in range(FOLDS):
            trees = fit(features[fold != part], truth[fold != part, column], options.trees)
            alone[fold == part, column] = trees.predict_proba(features[fold == part])[:, 1]
    ends = np.cumsum(lengths)
    together = np.concatenate([
        second_signs(times, strengths, sound, alone[end - len(times) : end])
        for (sound, _, times, strengths), end in zip(made, ends)
    ])  # fmt: skip
    model = {"version": options.version, "featureCounts": [FEATURE_COUNT, SECOND_COUNT], "clips": len(made)}
    model["alone"] = {kind: dump_trees(fit(features, truth[:, column], options.trees)) for column, kind in enumerate(KINDS)}
    model["together"] = {kind: dump_trees(fit(together, truth[:, column], options.second_trees)) for column, kind in enumerate(KINDS)}
    print(dict(zip(KINDS, truth.sum(axis=0).tolist())), "hits in", len(truth), "onsets")
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(options.output, options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
