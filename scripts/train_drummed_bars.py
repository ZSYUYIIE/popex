"""Make app/models/drummed-bars-v2.json from songs with known bar lines and made-up drums. Contributor tool.

    python scripts/train_drummed_bars.py --pop909 ~/POP909-Dataset

POP909 (MIT) has the notes, chords, beats and bar lines of 909 pop songs. A third of them have a bar of two beats
(or one of six, which is a whole bar and half a one) after which the chords go on changing on the new bar lines.
Passages with and without one get the bass and the drummers of ``train_groove_bars.py``: half of them play evenly,
half as freely as people do. Bass and drums start anew after half a bar, sometimes with a fill in it. Then notes and
hits are lost, added and moved the way a transcription of a full mix does it. Nothing is played or recorded, and no
song is part of PopEx. The songs PopEx is tested on are left out, and so are bar lines that the chords do not confirm.
"""

from __future__ import annotations

import argparse
import bisect
from collections import Counter
import json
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
Rows = list[list[str]]


def odd_bars(times: np.ndarray, lines: list[int], chords: Rows) -> tuple[list[int], dict[int, bool]]:
    """The length of every bar, and for each that has not four beats whether the chords on both sides confirm it."""
    lengths = [after - before for before, after in zip(lines, lines[1:])]
    changes = [bisect.bisect_left(times, float(row[0]) - 0.08) for row in chords]

    def on_the_line(first: int, last: int, line: int) -> bool:
        places = Counter((change - line) % BAR for change in changes if first <= change < last)
        return places.total() >= 3 and places[0] >= places.total() / 2 and places[0] > 1.5 * places[HALF]

    found = {}
    for bar, length in enumerate(lengths):
        if length == BAR:
            continue
        first, last = bar, bar + 1
        while first > 0 and lengths[first - 1] == BAR and bar - first < 8:
            first -= 1
        while last < len(lengths) and lengths[last] == BAR and last - bar < 9:
            last += 1
        found[bar] = (
            length in (HALF, BAR + HALF) and on_the_line(lines[bar + 1], lines[last], lines[bar + 1])
            and on_the_line(lines[first], lines[bar], lines[bar])
        )
    return lengths, found


def stretch(pick: random.Random, take: int, lengths: list[int], odd: dict[int, bool], lines: list[int]) -> tuple[int, int] | None:
    """The first and the last bar line of a passage whose bars can be trusted, every other one with half a bar if there is one."""
    confirmed = [bar for bar, sure in odd.items() if sure]
    beats = pick.randint(90, 200)
    if confirmed and take % 2 == 0:
        bar = confirmed[(take // 2) % len(confirmed)]
        doubtful = max((other for other, sure in odd.items() if not sure and other < bar), default=-1)
        first = max(doubtful + 1, bar - pick.randint(4, 28))
        while first < bar and lengths[first] != BAR:
            first += 1
        if bar - first < 3:
            return None
    else:
        first = pick.randrange(max(1, len(lengths) * 2 // 3))
    last = first
    while last < len(lengths) and lines[last + 1] - lines[first] <= beats and (lengths[last] == BAR or odd[last]):
        last += 1
    return (first, last) if last - first >= 10 and lengths[first] == BAR else None


def passage(job: tuple[str, int]) -> tuple[np.ndarray, np.ndarray] | None:
    """One stretch of a song as the app hears it: the signs of every beat, and whether a bar starts there."""
    folder, take = Path(job[0]), job[1]
    pick = random.Random(f"{folder.name}/{take}/half")
    rows = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    marks, chords = rows("beat_midi.txt"), rows("chord_midi.txt")
    times, lines = np.array([float(row[0]) for row in marks]), [index for index, row in enumerate(marks) if float(row[2]) == 1]
    lengths, odd = odd_bars(times, lines, chords)
    if len(lengths) < 20 or Counter(lengths).most_common(1)[0][0] != BAR:
        return None
    chosen = stretch(pick, take, lengths, odd, lines)
    if chosen is None:
        return None
    origin, beats = lines[chosen[0]], lines[chosen[1]] - lines[chosen[0]]
    bars: list[tuple[int, int]] = []  # first beat, length
    for bar in range(*chosen):
        first = lines[bar] - origin
        if lengths[bar] == BAR + HALF:
            bars += [(first, BAR), (first + BAR, HALF)] if pick.random() < 0.75 else [(first, HALF), (first + HALF, BAR)]
        else:
            bars.append((first, lengths[bar]))

    def placed(at: float) -> float | None:
        """Where a beat of the pattern, counted in whole bars, falls in the song."""
        bar, beat = int(at // BAR), at % BAR
        return None if bar >= len(bars) or beat >= bars[bar][1] - 1e-6 else bars[bar][0] + beat

    seconds = float(np.median(np.diff(times[origin : origin + beats])))
    beat_at = lambda time: float(np.interp(time, times, np.arange(len(times)))) - origin  # noqa: E731
    loose, ring = pick.uniform(0.005, 0.03) / seconds, pick.uniform(0.4, 1)
    late = lambda: pick.gauss(0, loose)  # noqa: E731

    notes, tune_found, rest_found = [], pick.uniform(0.6, 0.97), pick.uniform(0.4, 0.95)
    for name, played in songs.read_midi(folder / f"{folder.name}.mid").items():
        for start, end, midi, velocity in played:
            at = beat_at(start)
            if -0.1 <= at < beats and pick.random() < (tune_found if name == "MELODY" else rest_found):
                length = (beat_at(end) - at) * ring * pick.uniform(0.8, 1.1)
                notes.append((at + late(), at + max(0.05, length), midi, 0.3 + 0.6 * velocity / 127 * pick.uniform(0.7, 1.2)))
    false = pick.uniform(0, 0.2)
    for start, _end, midi, weight in list(notes):
        if pick.random() < false:
            at = (pick.randrange(beats * 4) / 4 if pick.random() < 0.6 else start) + late()
            notes.append((at, at + pick.uniform(0.1, 1), midi + pick.choice((1, 7, 12, 19, 24, -12)), 0.6 * weight))
    named = [(beat_at(float(row[0])), beat_at(float(row[1])), row[2]) for row in chords]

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
