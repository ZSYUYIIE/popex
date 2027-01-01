"""Measure whole drafts of made-up music in other styles than pop. Contributor tool.

    python scripts/measure_styles.py --soundfont FluidR3_GM.sf2 [--styles swing metal] [--songs 6]

scripts/measure_pop_songs.py knows pop songs only. Here a made-up band plays pieces that are composed on the spot, from
chords, rhythms and instruments that are common in a style: swing, fusion, rock, metal, fast clean guitar over a drum
kit, and a piano alone. The pieces are rules and chance, not music anyone wrote, so they say where PopEx breaks in a
style and not how good a draft of a real recording is. They are played with sampled instruments, finished as in a
studio, drafted from the full mix and compared with what was played. Nothing is kept and nothing leaves the computer.
Needs ``fluidsynth`` and FFmpeg on PATH.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import random
import statistics
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import measure_pop_songs as pop  # noqa: E402
import workers  # noqa: E402

NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
#: The notes of a chord above its root. A bass plays the root, so a pianist may leave it out.
CHORDS = {
    "maj": (0, 4, 7), "min": (0, 3, 7), "5": (0, 7, 12), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "min7": (0, 3, 7, 10),
    "hdim7": (0, 3, 6, 10), "maj9": (4, 7, 11, 14), "min9": (3, 7, 10, 14), "9": (4, 7, 10, 14), "13": (4, 10, 14, 21),
}
MAJOR, MINOR, PHRYGIAN = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10), (0, 1, 3, 5, 7, 8, 10)
KICK, SNARE, CLOSED, OPEN, RIDE, CRASH, PEDAL = 36, 38, 42, 46, 51, 49, 44

# One bar per entry, or a list of two half bars. Steps are semitones above the keynote.
STYLES: dict[str, dict[str, Any]] = {
    "swing": {
        "tempo": (120, 200), "scale": MAJOR, "swing": 2 / 3, "lead": (65, 66, 56, 26, 11), "chords": (0, 26), "bass": (32,),
        "progressions": (
            ((2, "min9"), (7, "13"), (0, "maj9"), (9, "7"), (2, "min7"), (7, "9"), (0, "maj9"), (0, "maj9")),
            ((0, "maj7"), [(11, "hdim7"), (4, "7")], (9, "min7"), [(7, "min7"), (0, "7")], (5, "maj7"), [(5, "min7"), (10, "9")],
             [(0, "maj7"), (9, "7")], [(2, "min9"), (7, "13")]),
        ),
        "tune": (((0, .5), (.5, .5), (1, .5), (1.5, .5), (2, .5), (2.5, 1)), ((.5, .5), (1, 1), (2.5, .5), (3, .5), (3.5, .5)), ((0, 1.5), (1.5, 2)),
                 ((0, .5), (.5, .5), (1, .5), (1.5, .5), (2, .5), (2.5, .5), (3, .5), (3.5, .5))),
        "comp": (((0, 1.4), (1.5, .4)), ((.5, .4), (2.5, 1)), ((1, .4), (2.5, .4))),
        "line": "walking",
        "drums": ((0, RIDE), (1, RIDE), (1.5, RIDE), (2, RIDE), (3, RIDE), (3.5, RIDE), (1, PEDAL), (3, PEDAL)),
    },
    "fusion": {
        "tempo": (92, 118), "scale": MINOR, "lead": (81, 65, 27, 26), "chords": (4, 5, 27), "bass": (33, 36),
        "progressions": (
            ((0, "min9"), (5, "13"), (0, "min9"), (5, "13"), (8, "maj9"), (7, "min7"), (1, "maj9"), (7, "7")),
            ((8, "maj9"), (7, "min9"), (0, "min9"), (10, "13"), (8, "maj9"), (10, "9"), (0, "min9"), [(2, "hdim7"), (7, "7")]),
        ),
        "tune": (((0, .25), (.25, .25), (.5, .5), (1.25, .25), (1.5, .5), (2.25, .75), (3.5, .25), (3.75, .25)),
                 ((.25, .25), (.5, .25), (.75, .75), (2, .25), (2.25, .25), (2.5, .25), (2.75, 1)), ((0, 1.5), (1.75, 1.75))),
        "comp": (((0, .75), (.75, .25), (2.25, .5)), ((.5, .25), (1.25, .75), (3.25, .5)), ((0, 1.5), (2.5, 1))),
        "line": ((0, .5, 0), (.75, .25, 0), (1.5, .25, 12), (1.75, .25, 7), (2.25, .5, 0), (3, .25, 7), (3.5, .25, 10), (3.75, .25, 12)),
        "drums": (*((number / 4, CLOSED) for number in range(16)), (0, KICK), (.75, KICK), (2.25, KICK), (2.5, KICK), (1, SNARE), (3, SNARE)),
    },
    "rock": {
        "tempo": (110, 155), "scale": MAJOR, "lead": (30, 29, 29), "chords": (29, 30), "bass": (34, 33),
        "progressions": (((0, "maj"), (7, "maj"), (9, "min"), (5, "maj")) * 2, ((0, "5"), (10, "5"), (5, "5"), (0, "5")) * 2),
        "tune": (((0, 1), (1, .5), (1.5, .5), (2, 2)), ((0, .5), (.5, .5), (1, 1), (2, .5), (2.5, 1.5)), ((.5, .5), (1, .5), (1.5, 2.5))),
        "comp": (tuple((number / 2, .48) for number in range(8)), ((0, 1.4), (1.5, .5), (2, 1.9))),
        "line": tuple((number / 2, .45, 0) for number in range(8)),
        "drums": (*((number / 2, CLOSED) for number in range(8)), (0, KICK), (2, KICK), (2.5, KICK), (1, SNARE), (3, SNARE)),
    },
    "metal": {
        "tempo": (130, 190), "scale": PHRYGIAN, "lead": (30,), "chords": (30,), "bass": (34,), "low": True,
        "progressions": (((0, "5"), (0, "5"), (1, "5"), (3, "5"), (0, "5"), (0, "5"), (8, "5"), (7, "5")),),
        "tune": (tuple((number / 4, .25) for number in range(16)), ((0, .5), (.5, .5), (1, 1), (2, 2)), ((0, 2), (2, 1), (3, 1))),
        "comp": (tuple((beat + step, .22) for beat in range(4) for step in (0, .5, .75)), tuple((number / 4, .2) for number in range(16)), ((0, 2), (2, 2))),
        "line": tuple((beat + step, .22, 0) for beat in range(4) for step in (0, .5, .75)),
        "drums": (*((number, CRASH if number == 0 else OPEN) for number in range(4)), *((number / 4, KICK) for number in range(16)), (1, SNARE), (3, SNARE)),
    },
    "guitar": {
        "tempo": (120, 155), "scale": MINOR, "lead": (27, 25, 24), "chords": (27, 25), "bass": (33, 38), "no_comp": True,
        "progressions": (((0, "min9"), (8, "maj7"), (3, "maj7"), (10, "7")) * 2, ((5, "min7"), (7, "min7"), (8, "maj9"), (7, "7")) * 2),
        "tune": (tuple((number / 4, .25) for number in range(16)),
                 ((0, .25), (.25, .25), (.75, .25), (1, .25), (1.5, .25), (1.75, .25), (2.25, .25), (2.5, .5), (3, .25), (3.25, .25), (3.5, .25), (3.75, .25)),
                 (*((number / 6, 1 / 6) for number in range(6)), (1, .5), (1.5, .5), (2, .25), (2.25, .25), (2.5, .25), (2.75, .25), (3, 1))),
        "comp": (), "line": ((0, 1.4, 0), (1.5, .4, 0), (2.75, .25, 7), (3, .9, 0)),
        "drums": (*((number / 4, CLOSED) for number in range(16)), (0, KICK), (1.5, KICK), (2.75, KICK), (2, SNARE)),
    },
    "piano": {
        "tempo": (70, 120), "scale": MAJOR, "lead": (0,), "chords": (0,), "bass": (0,), "drummer": False, "wander": 0.03,
        "progressions": (((0, "maj"), (7, "7"), (9, "min"), (5, "maj"), (2, "min7"), (7, "7"), (0, "maj"), [(5, "maj"), (7, "7")]),),
        "tune": (((0, 1), (1, 1), (2, 1.5), (3.5, .5)), ((0, .5), (.5, .5), (1, .5), (1.5, .5), (2, 2)), ((0, 3), (3, 1))),
        "comp": (tuple((number / 2, .5) for number in range(1, 8)),), "broken": True, "line": ((0, 3.8, 0),),
        "drums": (),
    },
}


def composed(style: str, number: int, seconds: float) -> dict[str, Any]:
    """A piece in a style, as :func:`measure_pop_songs.arrange` describes one: what is played and what is right."""
    how, pick = STYLES[style], random.Random(f"{style}{number}")
    keynote, tempo, feel = pick.randrange(12), pick.uniform(*how["tempo"]), how.get("swing", 0.5)
    bars = max(8, int(seconds * tempo / 240) // 8 * 8)
    beats, now, pace = [], 0.4, 1.0
    for _beat in range(4 * bars + 1):
        beats.append(now)
        pace += pick.uniform(-1, 1) * how.get("wander", 0.004) - 0.2 * (pace - 1)
        now += 60 / tempo * pace

    def at(place: float) -> float:
        beat, part = int(place), place - int(place)
        if feel != 0.5:  # the second eighth of a swung beat comes late
            part = part * 2 * feel if part <= 0.5 else feel + (part - 0.5) * 2 * (1 - feel)
        beat, part = (beat, part) if beat < len(beats) - 1 else (len(beats) - 2, 1.0)
        return beats[beat] + part * (beats[beat + 1] - beats[beat])

    def played(start: float, length: float, pitch: int, velocity: int) -> tuple[float, float, int, int]:
        late = pick.gauss(0, 0.005)
        return max(0.05, at(start) + late), max(at(start) + 0.07, at(start + length) + late - 0.01), pitch, velocity + pick.randint(-10, 10)

    tune, others, bass, drums, chords = [], [], [], [], []
    place_of_tune, scale = pick.choice((67, 72)), [(keynote + step) % 12 for step in how["scale"]]
    parts = [(pick.choice(how["progressions"]), pick.sample(how["tune"], 2), pick.choice(how["comp"] or ((),))) for _part in range(2)]
    for bar in range(bars):
        progression, motifs, comp = parts[(0, 0, 1, 0)[bar // 8 % 4]]
        written = progression[bar % 8]
        written = written if isinstance(written, list) else [written]
        spans = [(4 * bar + 4 * index / len(written), 4 * bar + 4 * (index + 1) / len(written), *chord) for index, chord in enumerate(written)]
        for start, end, step, kind in spans:
            chords.append((at(start), at(end), f"{NAMES[(keynote + step) % 12]}:{kind}"))
        chord_at = lambda place: next(span for span in spans if span[0] <= place < span[1])  # noqa: B023, E731

        for place, length in motifs[bar % 2]:
            start, end, step, kind = chord_at(4 * bar + place)
            tones = {(keynote + step + tone) % 12 for tone in CHORDS[kind]}
            wanted = tones if place % 1 == 0 or length >= 1 else tones | {tone for tone in scale if all((tone - other) % 12 not in (1, 11) for other in tones)}
            near = [pitch for pitch in range(place_of_tune - 7, place_of_tune + 8) if pitch % 12 in wanted and 62 <= pitch <= 86]
            near = [pitch for pitch in near if not tune or pitch != tune[-1][2]] or near or [place_of_tune]
            place_of_tune = pick.choice(near)
            tune.append(played(4 * bar + place, length, place_of_tune, 95))
        for index, (place, length) in enumerate(comp):
            _start, _end, step, kind = chord_at(4 * bar + place)
            lowest = 40 if how.get("low") else 41 if kind == "5" else 50
            root = lowest + (keynote + step - lowest) % 12
            voiced = [root + tone for tone in CHORDS[kind]]
            if how.get("broken"):
                voiced = [voiced[(0, 2, 1, 2)[index % 4] % len(voiced)]]
            elif kind != "5":
                voiced = [pitch - 12 if pitch > 67 else pitch for pitch in voiced]
            others += [played(4 * bar + place, length, pitch, 76) for pitch in sorted(set(voiced))]
        if how["line"] == "walking":
            for beat in range(4):
                _start, _end, step, kind = chord_at(4 * bar + beat)
                tones = [step] if beat in (0, 2) and (beat == 0 or len(spans) == 2) else [step + tone for tone in CHORDS[kind]]
                low = [pitch for pitch in range(28, 53) if (pitch - keynote) % 12 in {tone % 12 for tone in tones}]
                last = bass[-1][2] if bass else 36
                near = sorted((pitch for pitch in low if pitch != last), key=lambda pitch: abs(pitch - last))[:2]  # noqa: B023
                bass.append(played(4 * bar + beat, 0.95, pick.choice(near), 90))
        else:
            for place, length, tone in how["line"]:
                _start, _end, step, kind = chord_at(4 * bar + place)
                tone = {7: 6, 10: 10}.get(tone, tone) if kind == "hdim7" else tone
                bass.append(played(4 * bar + place, length, 28 + (keynote + step - 28) % 12 + tone, 90))
        for place, pitch in how["drums"]:
            if pitch in (KICK, SNARE) or pick.random() > 0.04:
                drums.append((max(0.0, at(4 * bar + place) + pick.gauss(0, 0.004)), pitch, (100 if pitch in (KICK, SNARE) else 78) + pick.randint(-12, 12)))
    return {
        "melody": tune, "accompaniment": others, "bass": bass, "drums": drums, "chords": chords, "beats": beats, "downbeats": beats[::4],
        "end": beats[-1], "key": f"{NAMES[keynote]}:{'maj' if how['scale'] is MAJOR else 'min'}",
        "instruments": {2: pick.choice(how["lead"]), 0: pick.choice(how["chords"]), 1: pick.choice(how["bass"])},
    }


def right_symbols(score: dict[str, Any], song: dict[str, Any]) -> dict[str, float]:
    """How much of the time the root is right, and how much of it the third and seventh are too, in percent."""
    sevenths = {"9": "7", "13": "7", "maj9": "maj7", "min9": "min7"}
    written = {"": "maj", "m": "min", "m7b5": "hdim7", "m7": "min7"}
    roots = whole = total = 0.0
    spans = pop._written_chords(score, symbols=True)
    for start, end, name in song["chords"]:
        root, kind = name.split(":")
        total += end - start
        for a, b, symbol in spans:
            shared = min(b, end) - max(a, start)
            if shared <= 0:
                continue
            symbol = symbol.split("/")[0]
            length = 2 if symbol[1:2] in ("b", "#") else 1
            if pop.parse_chord(symbol[:length])[0] == pop.parse_chord(root)[0]:
                roots += shared
                rest = symbol[length:]
                whole += shared * (written.get(rest, rest) == sevenths.get(kind, kind))
    return {"roots": 100 * roots / total, "symbols": 100 * whole / total}


def measured(job: tuple[str, int, str, float, bool]) -> tuple[str, int, dict[str, float]]:
    style, number, soundfont, seconds, finished = job
    song = composed(style, number, seconds)
    with tempfile.TemporaryDirectory(prefix="popex-measure-") as space:
        score = pop.draft(pop.recording(song, f"{style}{number}", soundfont, Path(space), finished=finished), Path(space) / "data")
    result = pop.compare(score, song) | right_symbols(score, song)
    for line, notes in (("drums", song["drums"]), ("accompaniment", song["accompaniment"])):
        if not notes:
            result = {name: value for name, value in result.items() if not name.startswith(line)}
    return style, number, {name: round(value, 1) for name, value in result.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--soundfont", required=True)
    parser.add_argument("--styles", nargs="+", choices=sorted(STYLES), default=list(STYLES))
    parser.add_argument("--songs", type=int, default=6, help="pieces of each style")
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--plain", action="store_true", help="leave out what a studio does to a recording")
    parser.add_argument("--save", type=Path, help="write the numbers of every piece to this JSON file")
    options = parser.parse_args()
    jobs = [(style, number, options.soundfont, options.seconds, not options.plain) for style in options.styles for number in range(options.songs)]
    results: dict[str, list[dict[str, float]]] = {}
    with workers.pool(options.workers, spawn=True) as pool:
        for style, number, result in pool.map(measured, jobs):
            results.setdefault(style, []).append(result)
            print(style, number, " ".join(f"{key} {value:.0f}" for key, value in result.items()), flush=True)
    for style, rows in results.items():
        print("average", style, " ".join(f"{key} {statistics.mean(row[key] for row in rows):.1f}" for key in rows[0]))
    if options.save:
        options.save.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
