"""Make app/models/drummed-bars-v1.json from songs with known bar lines and made-up drums. Contributor tool.

    python scripts/train_drummed_bars.py --pop909 ~/POP909-Dataset

POP909 (MIT) has the notes, chords, beats and bar lines of 909 pop songs. A third of them have a published bar of two
beats (or one of six, which is a whole bar and half a one), but in most of those the same music comes again after
whole bars, so that the published lines cannot all be right. Only songs whose repeats agree with their bar lines are
used, or that count in fours throughout by them. Bars of two are rare then, so more are made by cutting out half a bar.
Passages with and without one get the bass and the drummer of ``train_groove_bars.py``. Both start anew after half
a bar, sometimes with a fill in it. Then notes and hits are lost, added and moved the way a transcription of a full
mix does it. Nothing is played or recorded, and no song is part of PopEx. The songs PopEx is tested on are left out.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Sequence
from functools import lru_cache
import json
import math
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import drummed_bars  # noqa: E402
from app.drummed_bars import beat_signs  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_groove_bars import bass_line, drummer  # noqa: E402
from train_played_notes import LEFT_OUT  # noqa: E402
import workers  # noqa: E402

BAR, HALF = 4, 2
#: Four bars are the same music when they are so much alike, from 0 to 1.
ALIKE = 0.85
#: So many beats must be played again somewhere, and this share of them on the same place of the bar.
LEAST_REPEATS, AGREED = 60, 0.95


def _sound(notes: Sequence[tuple[float, float, int]], beats: int) -> np.ndarray:
    """The pitches of the highest note, of the lowest and of all, in every beat; three rows of length one."""
    sound = np.zeros((beats, 3, 12))
    sounding: list[list[tuple[int, float]]] = [[] for _ in range(beats)]
    for start, end, midi in notes:
        first = max(0, round(start))
        for beat in range(first, min(beats, max(first + 1, math.ceil(end - 0.25)))):
            sounding[beat].append((midi, max(0.05, min(end, beat + 1) - max(start, beat)) ** 0.5))
    for row, together in zip(sound, sounding):
        highest, lowest = (find((midi for midi, _long in together), default=0) for find in (max, min))
        for midi, long in together:
            row[2, midi % 12] += long
            row[0, midi % 12] += long * (midi >= highest - 1)
            row[1, midi % 12] += long * (midi <= lowest + 1 and midi < 55)
    return sound / np.maximum(np.linalg.norm(sound, axis=2, keepdims=True), 1e-9)


def repeats(notes: Sequence[tuple[float, float, int]], beats: int) -> list[tuple[int, int]]:
    """Beats around which the same music is played, four bars of it: for every beat the one that is most alike."""
    sound = _sound(notes, beats)
    alike = sum(weight * sound[:, row] @ sound[:, row].T for row, weight in enumerate((0.3, 0.2, 0.5)))
    best, partner = np.zeros(beats), np.zeros(beats, dtype=int)
    for apart in range(4 * BAR, beats - 4 * BAR):
        along = np.convolve(np.diagonal(alike, apart), np.full(4 * BAR, 1 / (4 * BAR)), "same")
        for one, other in ((np.arange(len(along)), apart), (np.arange(len(along)) + apart, -apart)):
            better = along > best[one]
            best[one[better]], partner[one[better]] = along[better], one[better] + other
    return [(beat, int(partner[beat])) for beat in np.flatnonzero(best >= ALIKE)]


def true_lines(notes: Sequence[tuple[float, float, int]], beats: int, lines: list[int]) -> list[int] | None:
    """The bar lines of a song that its own repeats agree with, or ``None`` when neither set does.

    The published lines were found by a program. In many songs they skip two beats somewhere although the same verse
    comes again after whole bars. Music that is played again starts its bars at the same places, so such a song is
    counted in fours throughout, from where most published lines are.
    """
    pairs = repeats(notes, beats)
    if len(pairs) < LEAST_REPEATS:
        return None
    place = np.full(beats, -1)
    for line, after in zip(lines, lines[1:]):
        place[line:after] = np.arange(after - line) % BAR
    known = [(place[one], place[other]) for one, other in pairs if place[one] >= 0 and place[other] >= 0]
    if known and np.mean([one == other for one, other in known]) >= AGREED:
        return lines
    if np.mean([(other - one) % BAR == 0 for one, other in pairs]) >= AGREED:
        first = Counter(line % BAR for line in lines).most_common(1)[0][0]
        return list(range(first, beats, BAR))
    return None


@lru_cache(maxsize=4)
def known_song(folder: Path) -> tuple[np.ndarray, list[int], list[tuple[float, float, str]], dict[str, songs.Played]] | None:
    """The time of every beat, the bar lines, the chords and the notes, in beats, of a song whose bars can be trusted."""
    rows = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    marks = rows("beat_midi.txt")
    times, lines = np.array([float(row[0]) for row in marks]), [index for index, row in enumerate(marks) if float(row[2]) == 1]
    beat_at = lambda time: float(np.interp(time, times, np.arange(len(times))))  # noqa: E731
    played = {
        name: [(beat_at(start), beat_at(end), midi, velocity) for start, end, midi, velocity in notes]
        for name, notes in songs.read_midi(folder / f"{folder.name}.mid").items()
    }
    lengths = Counter(after - before for before, after in zip(lines, lines[1:]))
    if lengths.total() < 20 or lengths.most_common(1)[0][0] != BAR or set(lengths) - {HALF, BAR, BAR + HALF}:
        return None
    settled = true_lines([note[:3] for notes in played.values() for note in notes], len(times), lines)
    chords = [(beat_at(float(row[0])), beat_at(float(row[1])), row[2]) for row in rows("chord_midi.txt")]
    return None if settled is None else (times, settled, chords, played)


def passage(job: tuple[str, int]) -> tuple[np.ndarray, np.ndarray] | None:
    """One stretch of a song as the app hears it: the signs of every beat, and whether a bar starts there.

    Every other stretch has a bar of two beats: one of the song itself, or a whole bar of which the second half is cut out.
    """
    folder, take = Path(job[0]), job[1]
    pick = random.Random(f"{folder.name}/{take}/half")
    song = known_song(folder)
    if song is None:
        return None
    times, lines, chords, tracks = song
    lengths = [after - before for before, after in zip(lines, lines[1:])]
    own = [bar for bar, length in enumerate(lengths) if length != BAR]
    long, cut = pick.randint(90, 200), None
    if own and take % 2 == 0:
        first = max(0, own[(take // 2) % len(own)] - pick.randint(5, 28))
    else:
        first = pick.randrange(max(1, len(lengths) * 2 // 3))
    while first < len(lengths) and lengths[first] != BAR:
        first += 1
    last = first
    while last < len(lengths) and lines[last + 1] - lines[first] <= long:
        last += 1
    if last - first < 12:
        return None
    if take % 2 == 0 and not any(first <= bar < last for bar in own):
        cut = pick.randrange(first + 5, last - 5)
    chosen = first, last
    origin, beats = lines[chosen[0]], lines[chosen[1]] - lines[chosen[0]]
    bars: list[tuple[int, int]] = []  # first beat, length
    for bar in range(*chosen):
        first = lines[bar] - origin
        if lengths[bar] == BAR + HALF:
            bars += [(first, BAR), (first + BAR, HALF)] if pick.random() < 0.75 else [(first, HALF), (first + HALF, BAR)]
        else:
            bars.append((first, lengths[bar]))
    gone = beats  # from this beat on, two are cut out
    if cut is not None:
        gone, beats = lines[cut] - origin + HALF, beats - HALF
        bars = [
            (first, HALF) if first == gone - HALF else (first - HALF * (first >= gone), length) for first, length in bars
        ]
    moved = lambda at: at if at < gone else max(float(gone), at - HALF)  # noqa: E731

    def placed(at: float) -> float | None:
        """Where a beat of the pattern, counted in whole bars, falls in the song."""
        bar, beat = int(at // BAR), at % BAR
        return None if bar >= len(bars) or beat >= bars[bar][1] - 1e-6 else bars[bar][0] + beat

    seconds = float(np.median(np.diff(times[origin : origin + beats])))
    loose, ring = pick.uniform(0.005, 0.03) / seconds, pick.uniform(0.4, 1)
    late = lambda: pick.gauss(0, loose)  # noqa: E731

    notes, tune_found, rest_found = [], pick.uniform(0.6, 0.97), pick.uniform(0.4, 0.95)
    for name, played in tracks.items():
        for start, end, midi, velocity in played:
            if gone - 0.03 <= start - origin < gone + HALF - 0.03 and cut is not None:
                continue
            at = moved(start - origin)
            if -0.1 <= at < beats and pick.random() < (tune_found if name == "MELODY" else rest_found):
                length = (moved(end - origin) - at) * ring * pick.uniform(0.8, 1.1)
                notes.append((at + late(), at + max(0.05, length), midi, 0.3 + 0.6 * velocity / 127 * pick.uniform(0.7, 1.2)))
    false = pick.uniform(0, 0.2)
    for start, _end, midi, weight in list(notes):
        if pick.random() < false:
            at = (pick.randrange(beats * 4) / 4 if pick.random() < 0.6 else start) + late()
            notes.append((at, at + pick.uniform(0.1, 1), midi + pick.choice((1, 7, 12, 19, 24, -12)), 0.6 * weight))
    named = [(moved(start - origin), moved(end - origin), name) for start, end, name in chords]

    def chord_at(at: float) -> str:
        real = placed(at)
        return "N" if real is None else next((name for start, end, name in named if start <= real + 0.05 < end), "N")

    bass = []
    if pick.random() < 0.85:
        for start, end, midi in bass_line(pick, len(bars) * BAR, chord_at):
            first = placed(start)
            bass.append((first + late(), first + end - start, midi, 0.7))
    hits = {
        voice: [real + late() for at in places if (real := placed(at)) is not None]
        for voice, places in drummer(pick, len(bars)).items()
    }
    for first, length in bars:
        if length == HALF and pick.random() < 0.5:  # a fill often leads out of the half bar
            fill = first + pick.choice((0, 1))
            hits["snares"] = [at for at in hits["snares"] if not fill - 0.1 < at < first + 1.9]
            hits["snares"] += [fill + step / 4 + late() for step in range((first + HALF - fill) * 4) if pick.random() < 0.75]
    like_kick = pick.uniform(0, 0.12)
    hits["kicks"] += [note[0] + late() for note in bass if pick.random() < like_kick]

    skipped = pick.randrange(BAR)
    kept = lambda places: [at - skipped for at in places if at - skipped > -0.4]  # noqa: E731
    signs = beat_signs(
        [(start - skipped, end - skipped, midi, weight) for start, end, midi, weight in notes + bass], beats - skipped, seconds,
        kept(hits["kicks"]), kept(hits["snares"]), kept(hits["others"]), kept([note[0] for note in bass]),
    )
    starts = np.zeros(beats - skipped, dtype=bool)
    starts[[first - skipped for first, _length in bars if first >= skipped]] = True
    return signs.astype(np.float32), starts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--takes", type=int, default=10, help="passages per song")
    parser.add_argument("--output", type=Path, default=drummed_bars._MODEL_PATH)
    options = parser.parse_args()
    folders = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    jobs = [(str(folder), take) for folder in folders for take in range(options.takes)]
    with workers.pool() as pool:
        made = [found for found in pool.map(passage, jobs, chunksize=16) if found is not None]

    from sklearn.ensemble import HistGradientBoostingClassifier

    signs, starts = (np.concatenate(part) for part in zip(*made))
    model = HistGradientBoostingClassifier(
        max_iter=300, max_leaf_nodes=16, learning_rate=0.07, l2_regularization=10.0, min_samples_leaf=50, random_state=0
    ).fit(signs, starts)
    saved = {
        "version": drummed_bars.DRUMMED_BARS_VERSION, "signs": drummed_bars.FEATURE_COUNT, "passages": len(made), **dump_trees(model),
    }
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(made), "passages of", len(folders), "songs,", len(starts), "beats;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
