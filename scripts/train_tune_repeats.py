"""Make app/models/tune-repeats-v1.json from whole songs with a known tune. Contributor tool.

    python scripts/train_tune_repeats.py --lieder ~/Lieder --pop909 ~/POP909-Dataset \\
        --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The songs come from the OpenScore Lieder Corpus (CC0) and POP909 (MIT). Each is played from its start to its end,
up to four minutes, and PopEx hears it as it hears any recording. The trees learn from what the notes were at the
other places where the same music is played whether a note belongs to the tune.

The songs of POP909 repeat a phrase to the millisecond, as a copy does and nobody plays. So every song is loosened first:
its tempo drifts, every note is a little early or late, and here and there the tune takes another note. Neither the
songs nor their audio are kept or shipped. The songs PopEx is tested on are left out. Needs ``fluidsynth`` on PATH,
scikit-learn and lxml.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import pickle
import random
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import note_model, tune_repeats  # noqa: E402
from app.melody_line import MIN_CANDIDATES  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import measure_pop_songs as pop  # noqa: E402
from train_bass_strikes import PATTERNS  # noqa: E402
import train_melody_line as songs  # noqa: E402
import workers  # noqa: E402

SECONDS = 240.0
#: How far a note of the tune and of the band lies beside its place, at most for a whole song (a standard deviation).
TUNE_LOOSE, BAND_LOOSE = 0.035, 0.015
#: So many notes of the tune are left out or take another pitch, at most.
CHANGED = 0.08
#: How many trees and how many leaves each.
SIZE = 200, 16
_STEPS_ASIDE = (-3, -2, -1, 1, 2, 3)


def loosened(song: dict[str, Any], pick: random.Random) -> dict[str, Any]:
    """The song as people play it, no two verses alike."""
    tune_loose, band_loose = pick.uniform(0.005, TUNE_LOOSE), pick.uniform(0.003, BAND_LOOSE)
    changed, slow, swing = pick.uniform(0, CHANGED), pick.uniform(25, 60), pick.uniform(0, 0.02)
    turn = pick.uniform(0, 2 * math.pi)

    def at(time: float) -> float:
        # The tempo lies up to ``swing`` above and below its middle.
        return time + swing * slow / (2 * math.pi) * (math.sin(2 * math.pi * time / slow + turn) - math.sin(turn))

    def moved(notes: list[tuple[float, float, int, int]], loose: float) -> list[tuple[float, float, int, int]]:
        found = []
        for start, end, pitch, velocity in notes:
            aside = max(-2.5 * loose, min(2.5 * loose, pick.gauss(0, loose)))
            first = max(0.0, at(start) + aside)
            found.append((first, max(first + 0.05, at(end) + aside), pitch, max(25, min(124, round(velocity + pick.gauss(0, 6))))))
        return sorted(found)

    tune = []
    for note in sorted(song["melody"]):
        chance = pick.random()
        if chance >= changed / 2:
            tune.append((*note[:2], note[2] + (pick.choice(_STEPS_ASIDE) if chance < changed else 0), note[3]))
    result = {**song, "melody": moved(tune, tune_loose), "end": at(song["end"])}
    result.update({line: moved(song[line], band_loose) for line in ("accompaniment", "bass")})
    result["drums"] = sorted((max(0.0, at(time) + pick.gauss(0, band_loose / 2)), pitch, velocity) for time, pitch, velocity in song["drums"])
    return result


def whole_song(folder: Path, pick: random.Random) -> dict[str, Any] | None:
    """A song of POP909 from the bar where the tune begins, with made-up drums and bass, whatever its bars are."""
    lines = lambda name: [line.split() for line in (folder / name).read_text().split("\n") if line.strip()]  # noqa: E731
    rows, tracks = lines("beat_midi.txt"), songs.read_midi(folder / f"{folder.name}.mid")
    times, bars = [float(row[0]) for row in rows], [index for index, row in enumerate(rows) if float(row[2]) == 1]
    if not pop.beats_fit(tracks, times) or len(bars) < 8:
        return None
    sung = min(note[0] for note in tracks["MELODY"])
    bars = [index for index in bars if index >= max((bar for bar in bars if times[bar] <= sung), default=bars[0])]
    origin = times[bars[0]] - 0.5
    end = min(SECONDS, times[bars[-1]] - origin)
    moved = lambda notes: [(a - origin, min(b - origin, end), p, v) for a, b, p, v in notes if 0 <= a - origin < end - 0.05]  # noqa: E731
    tune, others = moved(tracks["MELODY"]), moved([note for name, notes in tracks.items() if name != "MELODY" for note in notes])
    beats = [time - origin for time in times]
    chords = [(float(a) - origin, float(b) - origin, name) for a, b, name in lines("chord_midi.txt")]
    drum_bar = pop.drum_pattern(pick, np.interp([note[0] for note in tune + others], beats, range(len(beats))).tolist())
    bass_bars = pick.choices([kind for _often, kind in PATTERNS], weights=[often for often, _kind in PATTERNS], k=2)
    drums, bass = [], []
    for number, (first, after) in enumerate(zip(bars, bars[1:])):
        for start in range(first, after, pop.BAR):
            inside = min(pop.BAR, after - start)
            at = lambda place: float(np.interp(start + place, range(len(beats)), beats))  # noqa: B023, E731
            if at(inside) > end:
                break
            drums += [(at(place), p, v) for place, p, v in pop.varied(pick, drum_bar, pop.BAR, 0.05) if place < inside]
            for place, length, tone in bass_bars[number // 8 % 2]:
                name = next((name for a, b, name in chords if a <= at(place) + 0.05 < b), "N")
                if name != "N" and place < inside:
                    root = songs.STEPS[name[0]] + name.split(":")[0].count("#") - name.split(":")[0][1:].count("b")
                    bass.append((at(place), at(min(inside, place + 0.95 * length)), 28 + (root - 28) % 12 + (0, 7, 12, -1)[tone], 88))
    return {"melody": tune, "accompaniment": others, "bass": bass, "drums": drums, "end": end}


def whole_lied(path: Path, pick: random.Random) -> dict[str, Any] | None:
    played = songs.lied(path, pick)
    if played is None:
        return None
    tune, others = ([(a, b, p, max(25, min(124, v))) for a, b, p, v in notes if a < SECONDS] for notes in played[:2])
    end = max(note[1] for note in tune + others)
    return {"melody": tune, "accompaniment": others, "bass": [], "drums": [], "end": min(SECONDS, end) + 0.5}


def heard(wav: Path, tune: list[tuple[float, float, int, int]]) -> dict[str, Any] | None:
    """The notes that may be the tune, how likely the first two looks find each, and which of them are."""
    kept: dict[str, Any] = {}
    chances = note_model.tune_chances

    def listen(notes: Any, candidates: Any, *rest: Any) -> np.ndarray:
        found = chances(notes, candidates, *rest)
        kept.update(notes=list(notes), candidates=list(candidates), chances=found)
        return found

    note_model.tune_chances = listen
    try:
        note_model._full_mix_notes(wav)
    finally:
        note_model.tune_chances = chances
    if not kept:
        return None
    kept["tune"] = sorted((start, pitch) for start, _end, pitch, _velocity in tune)
    kept["truth"] = songs.in_tune(kept["notes"], kept["candidates"], kept["tune"])
    return kept


def hear(job: tuple[str, int, str, str]) -> dict[str, Any] | None:
    kind, index, path, soundfont = job
    pick = random.Random(f"whole{kind}{index}")
    song = whole_lied(Path(path), pick) if kind == "lied" else whole_song(Path(path), pick)
    if song is None or len(song["melody"]) < 30:
        return None
    song = loosened(song, pick)
    how = {"lied": {"soft_drums": True}, "pop": {"soft_drums": True}, "band": {}, "studio": {"finished": True}}[kind]
    if index % 5 < 2 and kind != "lied":  # the levels of a soft mix are those of the instruments, which a singer has not
        how = {"sung": True, "finished": kind == "studio"}
    with tempfile.TemporaryDirectory() as folder:
        found = heard(pop.recording(song, f"{kind}{index}", soundfont, Path(folder), **how), song["melody"])
    return found and {**found, "job": job[:3]}


def fit(rows: list[np.ndarray], truth: list[np.ndarray], size: tuple[int, int] = SIZE) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=size[0], max_leaf_nodes=size[1], learning_rate=0.06, l2_regularization=10.0, min_samples_leaf=60, random_state=0
    )
    return dump_trees(model.fit(np.vstack(rows), np.concatenate(truth)))


def signs_of(song: dict[str, Any]) -> np.ndarray:
    return tune_repeats.repeat_signs(song["notes"], song["candidates"], song["chances"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, help="a clone of OpenScore/Lieder")
    parser.add_argument("--pop909", type=Path, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--soundfont", action="append", default=[], help="give several to share the songs among them")
    parser.add_argument("--songs", type=int, default=120, help="songs of each kind")
    parser.add_argument("--save-songs", type=Path)
    parser.add_argument("--load-songs", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{tune_repeats.TUNE_REPEATS_VERSION}.json")
    options = parser.parse_args()
    if options.load_songs:
        heard_songs = pickle.loads(options.load_songs.read_bytes())
    else:
        with workers.pool() as pool:
            heard_songs = [song for song in pool.map(hear, jobs_of(options)) if song]
        if options.save_songs:
            options.save_songs.write_bytes(pickle.dumps(heard_songs))
    ready = [song for song in heard_songs if len(song["candidates"]) >= MIN_CANDIDATES]
    trees = fit([signs_of(song) for song in ready], [song["truth"] for song in ready])
    model = {"version": tune_repeats.TUNE_REPEATS_VERSION, "features": tune_repeats.SIGN_COUNT, "songs": len(ready), **trees}
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(ready), "songs,", sum(len(song["truth"]) for song in ready), "notes;", options.output.stat().st_size, "bytes")


def jobs_of(options: argparse.Namespace) -> list[tuple[str, int, str, str]]:
    from train_played_notes import LEFT_OUT  # every song PopEx is tested on by now

    lieder = [p for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    pop_songs = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    pick = random.Random(5)
    pick.shuffle(lieder)
    pick.shuffle(pop_songs)
    return [
        (kind, index, str(path), options.soundfont[number % len(options.soundfont)])
        for number in range(options.songs)
        for index, (kind, path) in enumerate(
            zip(("pop", "band", "studio", "lied"), (*pop_songs[3 * number : 3 * number + 3], lieder[number])), start=4_000 + 4 * number
        )
    ]


if __name__ == "__main__":
    main()
