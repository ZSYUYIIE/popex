"""Make app/models/melody-line-v8.json from songs with a known tune. Contributor tool.

    python scripts/train_melody_line.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs come from the OpenScore Lieder Corpus (CC0) and POP909 (MIT). Each is
played for 42 seconds by FluidSynth with a random lead instrument, volumes and,
for pop songs, drums and bass; two in five tunes are sung instead by a made-up
singer (``made_up_singer.py``), and one in five is played on the instrument of the
chords, as on a piano; the app's note model hears it; and the trees learn
which of the heard notes are the tune. Neither the songs nor their audio are kept
or shipped. Ten well-known songs and sixteen famous pop songs that PopEx is tested
on are left out. Needs ``fluidsynth`` on PATH, scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
import bisect
from collections.abc import Callable
import json
import math
from pathlib import Path
import pickle
import random
import struct
import subprocess
import sys
import tempfile
from typing import Any
import zipfile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import melody_line, note_model, played_notes  # noqa: E402
from app.faint_notes import FAINT_IN_A_MIX, not_heard_before  # noqa: E402
from app.note_tones import note_tones  # noqa: E402
from app.small_trees import dump_trees, load_trees, probabilities  # noqa: E402
from app.struck_notes import MIN_NOTES  # noqa: E402
from made_up_singer import with_singer  # noqa: E402
import studio  # noqa: E402
from train_drum_voices import pattern  # noqa: E402
import workers  # noqa: E402

SECONDS = 42.0
DRUMS = 9  # the channel
LEADS = (52, 53, 53, 53, 54, 73, 68, 71, 65, 66, 40, 56, 26, 80, 81, 85)
KEPT_FOR_TESTS = (
    "Ellens_Gesang", "Heidenr", "Erlk", "Lindenbaum", "Gute_Nacht", "Die_Forelle", "4_Wiegenlied",
    "Après_un_r", "Im_wundersch", "05_Mondnacht",
)
POP_KEPT_FOR_TESTS = {
    "074", "227", "281", "292", "346", "386", "457", "516", "641", "687", "743", "761", "823", "886", "891", "905",
}
#: In a ``band`` the tune, chords, bass and drums are about equally loud, give or take this much (dB).
LOUDER_DB = 5.0
#: How many trees and how many leaves each, for each look.
SIZES = {"alone": (500, 63), "together": (900, 63), "again": (900, 63)}
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
Played = list[tuple[float, float, int, int]]  # start, end, pitch, velocity
#: The middle of a tune that a low voice sings is below D4, and it does not sing below E2.
LOW_MIDDLE, LOWEST_SUNG = 62, 40


def read_musicxml(path: Path) -> tuple[list[list[tuple[float, float, int]]], tuple[int, int], list[float]]:
    """Return (start, length, pitch) in quarters per part, the time signature and the bar starts."""
    from lxml import etree

    with zipfile.ZipFile(path) as archive:
        name = next(n for n in archive.namelist() if n.endswith((".xml", ".musicxml")) and "META" not in n)
        root = etree.fromstring(archive.read(name), etree.XMLParser(resolve_entities=False, no_network=True, recover=True))
    parts, bars, signature = [], [], (4, 4)
    for number, part in enumerate(root.iter("part")):
        divisions, at = 1, 0.0
        notes: list[list[float]] = []
        tied: dict[tuple[Any, ...], int] = {}
        for measure in part.iter("measure"):
            position = longest = last = 0.0
            if number == 0:
                bars.append(at)
            for item in measure:
                if item.tag == "attributes":
                    divisions = int(item.findtext("divisions") or divisions)
                    if item.findtext("time/beats") and number == 0 and len(bars) < 3:
                        signature = int(item.findtext("time/beats")), int(item.findtext("time/beat-type"))
                elif item.tag in ("backup", "forward"):
                    step = float(item.findtext("duration")) / divisions
                    position += step if item.tag == "forward" else -step
                    longest = max(longest, position)
                elif item.tag == "note" and item.find("grace") is None:
                    length = float(item.findtext("duration") or 0) / divisions
                    start = last if item.find("chord") is not None else position
                    if item.find("chord") is None:
                        last, position = position, position + length
                        longest = max(longest, position)  # a bar may end in rests
                    pitch = item.find("pitch")
                    if pitch is None or item.find("cue") is not None:
                        continue
                    midi = 12 * (int(pitch.findtext("octave")) + 1) + STEPS[pitch.findtext("step")]
                    midi += int(float(pitch.findtext("alter") or 0))
                    ties = {tie.get("type") for tie in item.findall("tie")}
                    key = (item.findtext("voice"), item.findtext("staff"), midi)
                    if "stop" in ties and key in tied:
                        notes[tied[key]][1] = at + start + length - notes[tied[key]][0]
                        index = tied[key]
                    else:
                        notes.append([at + start, length, midi])
                        index = len(notes) - 1
                    tied[key] = index
                    if "start" not in ties:
                        del tied[key]
            at += longest or 4 * signature[0] / signature[1]
        parts.append([(start, length, int(midi)) for start, length, midi in notes])
    return parts, signature, bars


def read_midi(path: Path) -> dict[str, Played]:
    """Return the notes of every named track in seconds."""
    data = path.read_bytes()
    tracks, division = struct.unpack(">HH", data[10:14])
    offset, tempi, raw = 14, [(0, 500_000)], []
    for _ in range(tracks):
        size = struct.unpack(">I", data[offset + 4 : offset + 8])[0]
        body, offset = data[offset + 8 : offset + 8 + size], offset + 8 + size
        at = tick = status = 0
        name, sounding, notes = "", {}, []

        def number() -> int:
            nonlocal at
            value = 0
            while True:
                byte = body[at]
                at += 1
                value = value << 7 | byte & 127
                if byte < 128:
                    return value

        while at < len(body):
            tick += number()
            if body[at] & 128:
                status, at = body[at], at + 1
            if status in (0xFF, 0xF0, 0xF7):
                kind = body[at] if status == 0xFF else -1
                at += status == 0xFF
                length = number()
                text, at = body[at : at + length], at + length
                if kind == 3:
                    name = text.decode("latin1")
                elif kind == 0x51:
                    tempi.append((tick, int.from_bytes(text, "big")))
                continue
            message = status & 0xF0
            pitch = body[at]
            velocity = 0 if message in (0xC0, 0xD0) else body[at + 1]
            at += 1 if message in (0xC0, 0xD0) else 2
            if message == 0x90 and velocity:
                sounding.setdefault(pitch, []).append((tick, velocity))
            elif message in (0x80, 0x90) and sounding.get(pitch):
                start, struck = sounding[pitch].pop(0)
                notes.append((start, tick, pitch, struck))
        raw.append((name, notes))
    marks = [(0, 0.0, 500_000)]
    for tick, tempo in sorted(tempi, key=lambda change: change[0]):  # of two at one place the later one counts
        before, seconds, speed = marks[-1]
        marks.append((tick, seconds + (tick - before) * speed / division / 1e6, tempo))
    places = [mark[0] for mark in marks]

    def seconds_at(tick: int) -> float:
        before, seconds, speed = marks[bisect.bisect(places, tick) - 1]
        return seconds + (tick - before) * speed / division / 1e6

    return {name: [(seconds_at(a), seconds_at(b), p, v) for a, b, p, v in notes] for name, notes in raw if notes}


def lied_clock(parts: list[Played], unit: int, bars: list[float], pick: random.Random) -> tuple[float, Callable[[float], float]]:
    """The quarter note an art song is played from, and the second at which each quarter sounds."""
    speed = 60 / pick.uniform(56, 120) * {2: 2, 8: 1.3}.get(unit, 1)
    first = max(bar for bar in bars if bar <= parts[0][0][0])
    return first, lambda quarter: 0.5 + (quarter - first) * speed * (1 + 0.01 * math.sin(quarter / 5))


def lied(path: Path, pick: random.Random) -> tuple[Played, Played, Played, list[tuple[float, int, int]]] | None:
    parts, (beats, unit), bars = read_musicxml(path)
    if len(parts) < 2 or len(parts[0]) < 30 or beats < 1:
        return None
    first, at = lied_clock(parts, unit, bars, pick)
    loose = lambda time: max(0.0, time + pick.gauss(0, 0.008))  # noqa: E731
    play = lambda notes, level: [  # noqa: E731
        (loose(at(q)), at(q + d * 0.95), p, int(pick.gauss(level(), 8))) for q, d, p in notes if q >= first and d > 0
    ]
    return play(parts[0], lambda: 94), play([n for part in parts[1:] for n in part], lambda: pick.choice((62, 72))), [], []


def pop_song(folder: Path, pick: random.Random) -> tuple[Played, Played, Played, list[tuple[float, int, int]]]:
    tracks = read_midi(folder / f"{folder.name}.mid")
    tune = sorted(tracks["MELODY"])
    origin = tune[len(tune) // 3][0] - 0.5
    moved = lambda notes, extra: [  # noqa: E731
        (a - origin, b - origin, p, max(30, min(120, v + extra))) for a, b, p, v in notes if a >= origin + 0.5
    ]
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    beats = [time for row in lines("beat_midi.txt") if 0 <= (time := float(row[0]) - origin) < SECONDS]
    drums, bass = [], []
    if pick.random() < 0.8:
        bar = pattern(pick, 4)
        drums = [
            (a + (place % 1) * (b - a), pitch, velocity)
            for number, (a, b) in enumerate(zip(beats, beats[1:]))
            for place, pitch, velocity in bar
            if int(place) == number % 4
        ]
    if pick.random() < 0.8:
        chords = lines("chord_midi.txt")
        for a, b in zip(beats, beats[1:]):
            name = next((row[2] for row in chords if float(row[0]) - origin <= a + 0.05 < float(row[1]) - origin), "N")
            if name != "N":
                root = name.split(":")[0]
                tone = (STEPS[root[0]] + root.count("#") - root[1:].count("b")) % 12
                bass.append((a, b - 0.03, 28 + (tone - 4) % 12, 88))
    others = [note for name, notes in tracks.items() if name != "MELODY" for note in notes]
    return moved(tune, 8), moved(others, 0), bass, drums


def play(ev: list[tuple[float, bytes]], soundfont: str, folder: Path) -> Path:
    def length(value: int) -> bytes:
        out = bytes((value & 0x7F,))
        while value := value >> 7:
            out = bytes((value & 0x7F | 0x80,)) + out
        return out

    data, last = b"\x00\xff\x51\x03" + (1_000_000).to_bytes(3, "big"), 0
    for time, message in sorted(ev, key=lambda event: (round(event[0] * 1_000), event[1][0] & 0xF0 != 0x80)):
        tick = round(time * 1_000)
        data, last = data + length(tick - last) + message, tick
    data += length(800) + b"\xff\x2f\x00"
    midi, wav = folder / "song.mid", folder / "song.wav"
    midi.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 1_000) + b"MTrk" + struct.pack(">I", len(data)) + data)
    command = ["fluidsynth", "-ni", "-o", "synth.dynamic-sample-loading=1", "-g", "0.5", "-r", "44100", "-F", str(wav), soundfont, str(midi)]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return wav


def play_even(
    ev: list[tuple[float, bytes]], soundfont: str, folder: Path, pick: random.Random, louder: float = LOUDER_DB,
    finish: Callable[[np.ndarray, int, bool], np.ndarray] | None = None,
) -> Path:
    """Play every part by itself and mix them about equally loud, as a band is recorded.

    A soundfont played as it is has its drums far behind the rest. Each part is up to ``louder`` dB louder or softer.
    ``finish`` treats each part first, as :func:`studio.part` does, and is told which are drums; the mix is mono then.
    """
    parts = []
    for channel in sorted({message[0] & 0x0F for _time, message in ev}):
        audio, rate = sf.read(play([event for event in ev if event[1][0] & 0x0F == channel], soundfont, folder), always_2d=True)
        if finish is not None:
            audio = np.repeat(finish(audio.mean(axis=1), rate, channel == DRUMS)[:, None], 2, axis=1)
        level = float(np.sqrt(np.mean(np.square(audio[: round(SECONDS * rate)]))))
        gain = 10 ** (pick.uniform(-louder, louder) / 20)
        if level > 0:
            parts.append(audio * gain / level)
    mix = np.zeros((max(map(len, parts)), 2))
    for part in parts:
        mix[: len(part)] += part
    wav = folder / "mix.wav"
    sf.write(wav, 0.9 * mix / np.abs(mix).max(), rate, subtype="PCM_16")
    return wav


def arranged(
    song: tuple[Played, Played, Played, list[tuple[float, int, int]]], kind: str, pick: random.Random, *, alike: bool = False
) -> list[tuple[float, bytes]]:
    """The song as MIDI messages, with random instruments and volumes; ``alike`` plays tune and chords on one instrument."""
    lead, others, bass, drums = song
    chords = 0 if kind == "lied" else pick.choice((0, 0, 0, 0, 1, 4, 24, 25, 48))
    first = pick.choice(LEADS)
    level = lambda channel, low, high: (0, bytes((0xB0 | channel, 7, pick.randint(low, high))))  # noqa: E731
    events = [
        (0, bytes((0xC2, chords if alike else first))), level(2, 88, 120), (0, bytes((0xC0, chords))), level(0, 72, 100),
        (0, bytes((0xC1, pick.choice((32, 33, 34))))), level(1, 85, 105), level(9, 62, 100),
    ]
    for channel, notes in ((2, lead), (0, others), (1, bass)):
        for start, end, pitch, velocity in notes:
            if start < SECONDS - 1:
                events.append((start, bytes((0x90 | channel, pitch, max(25, min(124, velocity))))))
                events.append((max(start + 0.05, min(end, SECONDS)), bytes((0x80 | channel, pitch, 0))))
    for time, pitch, velocity in drums:
        events += [(max(0.0, time), bytes((0x99, pitch, velocity))), (max(0.0, time) + 0.1, bytes((0x89, pitch, 0)))]
    return events


def for_low_voice(tune: Played) -> Played:
    """The tune as a low voice sings it: as many octaves below what is notated as bring its middle into reach."""
    pitches = sorted(pitch for _start, _end, pitch, _velocity in tune)
    down = 0
    while pitches and pitches[len(pitches) // 2] - down >= LOW_MIDDLE and pitches[0] - down - 12 >= LOWEST_SUNG:
        down += 12
    return [(start, end, pitch - down, velocity) for start, end, pitch, velocity in tune]


def played_song(job: tuple[str, int, str, str]) -> tuple[np.ndarray, tuple[Played, Played, Played]] | None:
    """The audio of one song and the notes of its tune, its other instruments and its bass.

    A ``band`` is a pop song with even levels, and a ``studio`` song is a band finished as recordings are.
    """
    kind, index, path, soundfont = job
    band, finished, pick = kind in ("band", "studio"), kind == "studio", random.Random(f"{kind}{index}")
    desk = np.random.default_rng([index, 77])
    kind = "pop" if band else kind
    song = lied(Path(path), pick) if kind == "lied" else pop_song(Path(path), pick)
    if song is None:
        return None
    lead = song[0]
    # Two tunes in five are sung, one of them by a low voice, and one is played on the instrument of the chords, as on a piano.
    sung = index % 5 < 2
    if index % 5 == 1:
        lead = for_low_voice(lead)
        song = lead, *song[1:]
    events = arranged(([], *song[1:]) if sung else song, kind, pick, alike=index % 5 == 4)
    with tempfile.TemporaryDirectory() as folder:
        finish = (lambda part, rate, drums: studio.part(part, rate, desk, drums=drums)) if finished else None
        wav = play_even(events, soundfont, Path(folder), pick, finish=finish) if band else play(events, soundfont, Path(folder))
        audio = note_model._read_audio(wav)
    if sung:
        audio = with_singer(audio, lead, np.random.default_rng([index, len(kind)]), SECONDS)
    if finished:
        audio = studio.master(audio, note_model.SAMPLE_RATE, desk).astype(np.float32)
    return audio, song[:3]


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    """Play one song and return what the note model hears, and the true tune."""
    made = played_song(job)
    if made is None:
        return None
    audio, (lead, *_rest) = made
    activations, notes, struck = note_model.hear_chords(audio)
    if len(notes) < MIN_NOTES:
        return None
    soft = not_heard_before(note_model._decoded(activations, FAINT_IN_A_MIX, audio), notes)
    struck = {**struck, **note_model.struck_strengths(soft, activations)}
    times, tones = note_model._frame_times(len(activations["onset"])), note_tones(audio, notes)
    sure, likely = played_notes.played_chances(notes, soft, struck, activations, times, audio, tones=tones)
    possible = [index for index, chance in enumerate(likely) if chance >= played_notes.POSSIBLE_CHANCE]
    soft = [soft[index] for index in possible]
    everything = [*notes, *soft]
    return {
        "notes": everything, "sure": len(notes), "struck": {(note[0], note[2]): struck.get((note[0], note[2]), 0.5) for note in everything},
        "tones": np.vstack([tones, note_tones(audio, soft)]),
        "played": np.array([*(sure[(note[0], note[2])] for note in notes), *likely[possible]]),
        "tune": sorted((s, p) for s, _e, p, _v in lead if s < SECONDS - 1),
    }


def in_tune(notes: list[melody_line.Note], candidates: list[int], tune: list[tuple[float, int]]) -> np.ndarray:
    truth = np.zeros(len(candidates))
    times, used = [time for time, _pitch in tune], set()
    for place in sorted(range(len(candidates)), key=lambda item: notes[candidates[item]][0]):
        start, _end, midi, _strength = notes[candidates[place]]
        near = range(bisect.bisect_left(times, start - 0.06), bisect.bisect_right(times, start + 0.06))
        fits = [(abs(times[i] - start), i) for i in near if tune[i][1] == midi and i not in used]
        if fits:
            used.add(min(fits)[1])
            truth[place] = 1
    return truth


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=500, help="songs of each kind")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{melody_line.MELODY_LINE_VERSION}.json")
    options = parser.parse_args()
    if options.load_songs:
        songs = pickle.loads(options.load_songs.read_bytes())
    else:
        lieder = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in KEPT_FOR_TESTS)]
        from train_played_notes import LEFT_OUT  # every song PopEx is tested on by now

        pop = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
        jobs = [
            (kind, i, str(paths[(i * stride) % len(paths)]), options.soundfont[i % len(options.soundfont)])
            # Other renderings than those of train_played_notes.py, whose trees judge the notes here.
            for i in range(1_000, 1_000 + options.songs)
            for kind, paths, stride in (("lied", lieder, 127), ("pop", pop, 61), ("band", pop, 67), ("studio", pop, 71))
        ]
        with workers.pool() as pool:
            songs = [song for song in pool.map(hear, jobs, chunksize=2) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(songs))

    from sklearn.ensemble import HistGradientBoostingClassifier

    def fit(rows: list[np.ndarray], truth: list[np.ndarray], size: tuple[int, int]) -> dict[str, Any]:
        model = HistGradientBoostingClassifier(
            max_iter=size[0], max_leaf_nodes=size[1], learning_rate=0.06, l2_regularization=10.0, min_samples_leaf=40, random_state=0
        )
        return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))

    ready = []
    for song in songs:
        candidates = note_model.melody_candidates(song["notes"])
        if len(candidates) >= melody_line.MIN_CANDIDATES:
            signs = melody_line.first_tune_signs(
                song["notes"], candidates, song["struck"], song["tones"], note_model.MIX_MELODY_MIN_MIDI, song["played"], song["sure"]
            )
            ready.append((song["notes"], candidates, signs, in_tune(song["notes"], candidates, song["tune"]), song["tones"]))
    signs, truth = [item[2] for item in ready], [item[3] for item in ready]
    model = {"version": melody_line.MELODY_LINE_VERSION, "features": list(melody_line.TUNE_COUNTS), "songs": len(ready)}
    for look, size in SIZES.items():
        model[look] = fit(signs, truth, size)
        if look == list(SIZES)[-1]:
            break
        # The next look learns from impressions of songs that the trees of this one did not know.
        unknown: list[np.ndarray] = [np.empty(0)] * len(ready)
        for fold in range(4):
            rest = [number for number in range(len(ready)) if number % 4 != fold]
            trees = load_trees(fit([signs[number] for number in rest], [truth[number] for number in rest], size))
            for number in range(fold, len(ready), 4):
                unknown[number] = probabilities(trees, signs[number])
        signs = [
            melody_line.second_tune_signs(notes, candidates, tones, first, chances)
            for (notes, candidates, first, _truth, tones), chances in zip(ready, unknown)
        ]
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(ready), "songs,", sum(len(item[1]) for item in ready), "notes;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
