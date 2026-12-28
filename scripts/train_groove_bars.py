"""Make app/models/groove-bars-v2.json from songs with known beats and made-up drums. Contributor tool.

    python scripts/train_groove_bars.py --pop909 ~/POP909-Dataset

POP909 (MIT) has the notes, chords, beats and bar lines of 909 pop songs, but no
bass and no drums. Every passage gets a bass from the patterns of
``train_bass_strikes.py`` and a drummer who is made up here: a snare on 2 and 4
or elsewhere, kicks on any sixteenth, hi-hats, fills, and bars that vary. Half
of the drummers are the livelier ones of ``train_drum_voices.py``, whose soft
strokes are found less often. Then notes and hits are lost, added and moved the way a transcription of a full mix
does it, and the beat is counted in quarters or eighths, from anywhere in the
bar, as a beat tracker does. Nothing is played or recorded, and no song is part
of PopEx. The songs PopEx is tested or measured on are left out.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import groove_bars  # noqa: E402
from app.groove_bars import Heard, groove_signs  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_bass_strikes import PATTERNS  # noqa: E402
from train_drum_voices import KIND_OF, LivelyDrummer  # noqa: E402
import workers  # noqa: E402

KEPT_FOR_TESTS = songs.POP_KEPT_FOR_TESTS | {
    "035", "170", "210", "220", "274", "330", "336", "412", "526", "640", "684", "714", "757",
}
SLOTS = 16  # sixteenths in a bar
SNARES = (
    (68, (4, 12)), (13, (8,)), (4, (4, 10, 12)), (5, (3, 6, 11, 14)), (4, (4, 12, 15)), (4, (4, 7, 12)), (2, ()),
)  # fmt: skip
HATS = (
    (45, tuple(range(0, 16, 2))), (24, tuple(range(16))), (14, (0, 4, 8, 12)), (7, (2, 6, 10, 14)), (6, ()),
    (3, (0, 4, 6, 8, 12, 14)), (3, (0, 3, 4, 7, 8, 11, 12, 15)),
)  # fmt: skip
KICKS = {
    1: 0.03, 2: 0.12, 3: 0.15, 4: 0.06, 5: 0.04, 6: 0.3, 7: 0.15, 8: 0.4, 9: 0.05, 10: 0.3, 11: 0.12, 12: 0.06, 13: 0.05,
    14: 0.15, 15: 0.06,
}  # fmt: skip
LIVELY = 0.5  # the share of passages with a drummer who varies touch and bars
Hits = dict[str, list[float]]


def one_of(pick: random.Random, choices: tuple) -> tuple[int, ...]:
    return pick.choices([value for _often, value in choices], weights=[often for often, _value in choices])[0]


def drummer(pick: random.Random, bars: int) -> Hits:
    """The hits of a made-up drummer that a transcription finds, in beats from the first bar line.

    ``others`` has the hi-hats and cymbals that sound without a kick or snare, as in the app.
    """
    hits = lively_drummer(pick, bars) if pick.random() < LIVELY else plain_drummer(pick, bars)
    covered = {round(at * 8) for voice in ("kicks", "snares") for at in hits[voice]}
    return {**hits, "others": [at for at in hits["others"] if round(at * 8) not in covered]}


def lively_drummer(pick: random.Random, bars: int) -> Hits:
    """What is found of a drummer who plays as people do. The softer a stroke, the more often it is missed."""
    player, enters = LivelyDrummer(pick, 4), pick.choice((0, 0, 0, 2, 4, 8))
    found = {"kicks": pick.uniform(0.6, 1), "snares": pick.uniform(0.7, 1), "others": pick.uniform(0.6, 1)}
    clear = pick.uniform(45, 100)  # the velocity from which nothing hides a stroke
    hits: Hits = {voice: [] for voice in found}
    for bar in range(enters, bars):
        for at, pitch, velocity in player.bar(bar):
            kind = KIND_OF[pitch]
            voice = "kicks" if kind == "kick" else "snares" if kind in ("snare", "tom") else "others"
            if pick.random() < found[voice] * min(1.0, velocity / clear):
                hits[voice].append(bar * 4 + at)
    return hits


def plain_drummer(pick: random.Random, bars: int) -> Hits:
    """What is found of a drummer who repeats a few bars evenly."""
    snares, hats, ghosts = one_of(pick, SNARES), one_of(pick, HATS), pick.random() < 0.2
    if pick.random() < 0.15:
        patterns = [{0, 4, 8, 12}] * 3
    else:
        busy = {slot: chance * pick.choice((0, 0, 1, 2)) for slot, chance in KICKS.items()}
        patterns = [
            {slot for slot, chance in busy.items() if pick.random() < chance} | ({0} if pick.random() < 0.96 else set())
            for _ in range(3)
        ]
    order, freedom = pick.choice(((0, 0, 0, 0), (0, 1, 0, 2), (0, 0, 0, 1))), pick.choice((0, 0.05, 0.12, 0.25))
    fills, enters = pick.choice((4, 8, 8, 16)), pick.choice((0, 0, 0, 2, 4, 8))
    found = {"kicks": pick.uniform(0.4, 0.97), "snares": pick.uniform(0.55, 0.98), "others": pick.uniform(0.4, 0.98)}
    hits: Hits = {voice: [] for voice in found}
    for bar in range(enters, bars):
        kicks = [slot for slot in patterns[order[bar % 4]] if slot == 0 or pick.random() > freedom]
        kicks += [pick.randrange(SLOTS)] if pick.random() < freedom else []
        struck = [*snares, *([pick.choice((2, 7, 9, 15))] if ghosts and pick.random() < 0.6 else [])]
        light = [slot for slot in hats if pick.random() > 0.05]
        if bar % fills == fills - 1:
            fill = pick.choice((8, 12, 12, 14))
            kicks, struck, light = ([slot for slot in slots if slot < fill] for slots in (kicks, struck, light))
            struck += [slot for slot in range(fill, SLOTS) if pick.random() < 0.75]
        for voice, slots in (("kicks", kicks), ("snares", struck), ("others", light)):
            hits[voice] += [bar * 4 + slot / 4 for slot in slots if pick.random() < found[voice]]
    return hits


def bass_line(pick: random.Random, beats: int, chord_at) -> list[tuple[float, float, int]]:
    """A bass in beats. ``chord_at`` names the chord at a beat."""
    chosen = pick.choices([bars for _often, bars in PATTERNS], weights=[often for often, _bars in PATTERNS], k=pick.choice((1, 2, 2, 3)))
    stay, found = pick.choice((4, 8, 8)), pick.uniform(0.4, 0.97)
    line = []
    for first in range(0, beats - 4, 4):
        for place, length, tone in chosen[(first // 4 // stay) % len(chosen)]:
            name = chord_at(first + place)
            if name == "N" or pick.random() > found:
                continue
            root = name.split(":")[0]
            pitch = 28 + (songs.STEPS[root[0]] + root.count("#") - root[1:].count("b") - 28) % 12 + (0, 7, 12, -1)[tone]
            line.append((first + place, first + min(4, place + 0.95 * length), pitch))
    return line


def counted(job: tuple[str, int], accompany=None, play=drummer) -> tuple[tuple[int, int], Heard] | None:
    """One stretch of a song as the app hears it: its pulses per bar, the first pulse of a bar, and what is heard.

    ``accompany`` can make up an accompaniment to play in place of the published one, from the number of beats
    and the chord at each of them. In some passages it plays without the tune. ``play`` makes up the drums.
    """
    folder, take = Path(job[0]), job[1]
    pick = random.Random(f"{folder.name}/{take}")
    tracks = songs.read_midi(folder / f"{folder.name}.mid")
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    rows = lines("beat_midi.txt")
    times, bar_lines = np.array([float(row[0]) for row in rows]), [index for index, row in enumerate(rows) if float(row[2]) == 1]
    origin, beats = pick.choice(bar_lines[: max(1, len(bar_lines) * 2 // 3)]), pick.randint(100, 200)
    inside = [index for index in bar_lines if origin <= index < origin + beats]
    beats = min(beats, len(times) - 1 - origin)
    if len(inside) < 16 or np.mean([(index - origin) % 4 == 0 for index in inside]) < 0.95:
        return None  # the published bars are not in four throughout
    seconds = float(np.median(np.diff(times[origin : origin + beats])))
    beat = lambda time: float(np.interp(time, times, np.arange(len(times)))) - origin  # noqa: E731
    loose, ring = pick.uniform(0.005, 0.03) / seconds, pick.uniform(0.4, 1)
    late = lambda: pick.gauss(0, loose)  # noqa: E731

    notes, tune_found, rest_found = [], pick.uniform(0.5, 0.95), pick.uniform(0.3, 0.95)
    chords = [(beat(float(row[0])), beat(float(row[1])), row[2]) for row in lines("chord_midi.txt")]
    chord_at = lambda at: next((name for start, end, name in chords if start <= at + 0.05 < end), "N")  # noqa: E731
    if accompany is not None:
        tracks = {"MELODY": tracks["MELODY"]} if pick.random() < 0.7 else {}
        for at, length, midi in accompany(pick, beats, chord_at):
            if pick.random() < rest_found:
                notes.append((at + late(), at + max(0.05, length * ring), midi, pick.uniform(0.4, 0.8)))
    for name, played in tracks.items():
        for start, end, midi, velocity in played:
            at = beat(start)
            if -0.1 <= at < beats and pick.random() < (tune_found if name == "MELODY" else rest_found):
                length = (beat(end) - at) * ring * pick.uniform(0.8, 1.1)
                notes.append((at + late(), at + max(0.05, length), midi, 0.3 + 0.6 * velocity / 127 * pick.uniform(0.7, 1.2)))
    false = pick.uniform(0, 0.25)
    for start, _end, midi, weight in list(notes):
        if pick.random() < false:
            at = (pick.randrange(beats * 4) / 4 if pick.random() < 0.6 else start) + late()
            notes.append((at, at + pick.uniform(0.1, 1), midi + pick.choice((1, 7, 12, 19, 24, -12)), 0.6 * weight))
    bass = [
        (start + late(), end, midi, 0.7)
        for start, end, midi in bass_line(pick, beats, chord_at)
    ]
    hits = {voice: [at + late() for at in places] for voice, places in play(pick, beats // 4).items()}
    # A bass note can pass for a kick, and a struck chord for a snare.
    like_kick, like_snare = pick.uniform(0, 0.12), pick.uniform(0, 0.015)
    hits["kicks"] += [note[0] + late() for note in bass if pick.random() < like_kick]
    hits["snares"] += [note[0] + late() for note in notes if pick.random() < like_snare]

    # Trackers like about 115 beats a minute, so they count slow songs in eighths.
    per_beat = min((1, 2), key=lambda count: abs(math.log(60 / seconds * count / 115)) + pick.gauss(0, 0.13))
    length = 4 * per_beat
    skipped = pick.randrange(length)
    pulse = lambda at: at * per_beat - skipped  # noqa: E731
    pulses = beats * per_beat - skipped
    kept = lambda places: [place for at in places if -0.4 < (place := pulse(at)) < pulses - 0.3]  # noqa: E731
    heard = Heard(
        pulses=pulses, pulse_seconds=seconds / per_beat, bass=kept([note[0] for note in bass]),
        notes=[(pulse(start), pulse(max(end, start + 0.05)), midi, weight) for start, end, midi, weight in notes + bass],
        **{voice: kept(places) for voice, places in hits.items()},
    )  # fmt: skip
    return (length, -skipped % length), heard


def passage(job: tuple[str, int]) -> tuple[list[bool], np.ndarray] | None:
    """One stretch of a song: which ways to count it are right, and their signs."""
    made = counted(job)
    if made is None:
        return None
    right, heard = made
    ways, signs = groove_signs(heard)
    return [way == right for way in ways], signs


def main() -> None:
    from train_played_notes import LEFT_OUT  # all songs PopEx is measured with; that script takes names from this one

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--takes", type=int, default=20, help="passages per song")
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{groove_bars.GROOVE_BARS_VERSION}.json")
    options = parser.parse_args()
    folders = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    jobs = [(str(folder), take) for folder in folders for take in range(options.takes)]
    with workers.pool() as pool:
        made = [found for found in pool.map(passage, jobs, chunksize=16) if found is not None]

    from sklearn.ensemble import HistGradientBoostingClassifier

    right, signs = np.concatenate([ways for ways, _signs in made]), np.vstack([signs for _ways, signs in made]).astype("f4")
    model = HistGradientBoostingClassifier(
        max_iter=120, max_leaf_nodes=6, learning_rate=0.08, l2_regularization=5.0, min_samples_leaf=30, max_features=0.3, random_state=0
    ).fit(signs, right)
    saved = {
        "version": groove_bars.GROOVE_BARS_VERSION, "features": groove_bars.FEATURE_COUNT, "passages": len(made), **dump_trees(model),
    }  # fmt: skip
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(made), "passages of", len(folders), "songs;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
