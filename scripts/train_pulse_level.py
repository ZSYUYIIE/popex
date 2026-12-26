"""Make app/models/pulse-level-v2.json from songs with known beats. Contributor tool.

    python scripts/train_pulse_level.py --pop909 ~/POP909-Dataset --lieder ~/Lieder --soundfont FluidR3_GM.sf2

The trees tell from the notes alone whether a beat tracker counted quarters or eighths.
Pop songs come from POP909 (MIT), with the made-up bass of ``train_groove_bars.py`` and no
drummer, and in half of the passages with plain made-up chords in place of the piano. Songs for voice and piano come from the OpenScore Lieder Corpus (CC0), each read
at the quarter and at the eighth note. Notes are lost, added and moved the way a
transcription does it.
A minute of the pop songs is also played without drums, by instruments or with a made-up singer, half of them
finished as in a studio, and PopEx drafts them (``measure_pop_songs.py``). So the trees also learn from what it really
hears. That takes about an hour and a half on four processors; ``--heard`` keeps the notes for the next time. No song is part of PopEx.
Ballads are common in POP909 and songs at 120 are not, so every passage counts by how often songs of
its tempo are taken to be played at large. The songs PopEx is tested on are left out. Needs
scikit-learn, lxml, ``fluidsynth`` and FFmpeg.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import multiprocessing
from pathlib import Path
import random
import sys
import tempfile
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import pulse_level  # noqa: E402
from app.bar_path import bar_start_odds  # noqa: E402
from app.beat_grid import beat_position, smooth_beats  # noqa: E402
from app.pulse_level import BEATS_PER_BAR, pulse_signs  # noqa: E402
from app.score_api import _grid_notes  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
from measure_pop_songs import arrange, draft, recording  # noqa: E402
from train_groove_bars import counted  # noqa: E402
import train_melody_line as songs  # noqa: E402
from train_played_notes import LEFT_OUT  # noqa: E402

PATTERNS = (  # in beats
    (0,), (0, 2), (0, 1, 2, 3), (0, 1, 2, 3), (1, 2, 3), (1, 3), (0, 1.5, 2, 3.5), (0, 1, 1.5, 2.5, 3, 3.5),
    tuple(step / 2 for step in range(8)), tuple(step / 2 for step in range(8)), tuple(step / 4 for step in range(16)),
)  # fmt: skip
# Quarters a minute of the art songs, whose tempo is not in the files, and what a tracker may follow.
USUAL_BPM, SPREAD, FOLLOWED_BPM = 88.0, 0.3, (70.0, 185.0)
LIED_WEIGHT = 3.0  # there are fewer of them
# How the tempos of songs without drums are taken to be spread, in quarters a minute and as a logarithm, and
# the least and the most that one passage may count for it. Around 90, fast songs get lost; around 110, slow ones.
SONGS_BPM, SONGS_SPREAD, TEMPO_STEP, TEMPO_WEIGHTS = 100.0, 0.4, 0.1, (0.1, 6.0)
# How the songs are played that PopEx drafts, one way each. Tempos that few of the songs have are heard in every way.
HOW = ({"sung": True}, {"finished": True}, {"finished": True, "sung": True}, {})
COMMON_BPM, HEARD_SECONDS, HEARD_WEIGHT = (60.0, 108.0), 60.0, 4.0
ORDER = 260  # any number: the order the songs are taken in
# With so many drum hits heard, the drums tell the beat.
FEW_DRUMS = 24
Passage = tuple[list[bool], np.ndarray, float, float]  # which ways are right, their signs, a weight, quarters a minute


def plain_chords(pick: random.Random, beats: int, chord_at) -> list[tuple[float, float, int]]:
    """Chords as many people play them to a song: one pattern, struck, strummed or broken, for a few bars or for good."""
    chosen, stay = [pick.choice(PATTERNS) for _ in range(pick.choice((1, 1, 2)))], pick.choice((4, 8, 8))
    broken, middle = pick.random() < 0.25, pick.randint(50, 62)
    played = []
    for first in range(0, beats - BEATS_PER_BAR, BEATS_PER_BAR):
        pattern = chosen[(first // BEATS_PER_BAR // stay) % len(chosen)]
        for number, place in enumerate(pattern):
            name = chord_at(first + place)
            if name == "N":
                continue
            root, kind = name.split("/")[0].split(":")
            tones = (0, 3 if kind.startswith(("min", "dim", "hdim")) else 4, 7)
            pitch = songs.STEPS[root[0]] + root.count("#") - root[1:].count("b")
            midis = sorted(middle + (pitch + tone - middle) % 12 for tone in tones)
            until = pattern[number + 1] if number + 1 < len(pattern) else BEATS_PER_BAR
            struck = [midis[(0, 1, 2, 1)[number % 4]]] if broken else midis
            played += [(first + place, until - place, midi) for midi in struck]
    return played


def pop_passage(job: tuple[str, int]) -> list[Passage]:
    made = counted(job, plain_chords if job[1] % 2 else None)
    if made is None:
        return []
    right, heard = made
    notes = [note for note in heard.notes if -0.5 < note[0] < heard.pulses - 0.3]
    ways, signs = pulse_signs(notes, heard.pulses, heard.pulse_seconds, bar_start_odds(notes, heard.pulses))
    bpm = 60 / heard.pulse_seconds * BEATS_PER_BAR / right[0]
    return [([way == right for way in ways], signs, 1.0, bpm)]


def lied_passages(path: str) -> list[Passage]:
    try:
        parts, (beats, unit), bars = songs.read_musicxml(Path(path))
    except Exception:  # a few files are not readable as MusicXML
        return []
    full = 4 * beats / unit  # in quarters
    whole = sum(abs(b - a - full) < 1e-6 for a, b in zip(bars[1:], bars[2:]))
    written = [(q, q + d, midi) for part in parts for q, d, midi in part if d > 0]
    if full not in (2.0, 4.0) or unit == 8 or whole < 0.9 * (len(bars) - 2) or len(written) < 150 or len(bars) < 20:
        return []  # not two or four quarters to the bar throughout
    pick = random.Random(path.rsplit("/scores/", 1)[-1])
    made = []
    for per_quarter in (2, 1):
        bar = int(full * per_quarter)
        skipped = pick.randrange(bar)
        origin = bars[1] - skipped / per_quarter
        pulses = int(min(pick.randint(80, 200), (bars[-1] - origin) * per_quarter))
        if pulses < 40:
            continue
        found, loose, ring = pick.uniform(0.5, 0.95), pick.uniform(0.01, 0.05), pick.uniform(0.5, 1)
        notes = []
        for start, end, midi in written:
            at = (start - origin) * per_quarter
            if -0.1 <= at < pulses - 0.5 and pick.random() < found:
                at += pick.gauss(0, loose)
                notes.append((at, at + (end - start) * per_quarter * ring, midi, 0.7 * pick.uniform(0.6, 1.3)))
        notes += [(a, b, midi + pick.choice((12, 19)), w * 0.5) for a, b, midi, w in notes if pick.random() < 0.12]
        bpm = 0.0
        while not FOLLOWED_BPM[0] <= bpm <= FOLLOWED_BPM[1]:
            bpm = per_quarter * USUAL_BPM * math.exp(pick.gauss(0, SPREAD))
        ways, signs = pulse_signs(notes, pulses, 60 / bpm, bar_start_odds(notes, pulses))
        # Two bars of two quarters make one of four, from either of them.
        right = [length == BEATS_PER_BAR * per_quarter and first % bar == skipped for length, first in ways]
        made.append((right, signs, LIED_WEIGHT, bpm / per_quarter))
    return made


def songs_to_hear(folders: list[Path]) -> list[tuple[Path, int]]:
    """The songs, each with the number of a way to play it."""
    chosen, folders = [], list(folders)
    random.Random(ORDER).shuffle(folders)
    for number, folder in enumerate(folders):
        times = [float(line.split()[0]) for line in (folder / "beat_midi.txt").read_text().splitlines() if line.strip()]
        common = COMMON_BPM[0] <= 60 / np.median(np.diff(times)) < COMMON_BPM[1]
        chosen += [(folder, how) for how in range(len(HOW)) if not common or how == number % len(HOW)]
    return chosen


def hear(job: tuple[Path, int, str, Path]) -> None:
    """Play a minute of a song without drums, draft it, and keep what was heard as JSON."""
    folder, how, soundfont, kept = job
    target = kept / f"{folder.name}_{how}.json"
    if target.exists() or (song := arrange(folder, HEARD_SECONDS)) is None:
        return
    with tempfile.TemporaryDirectory(prefix="popex-heard-") as space:
        data = Path(space) / "data"
        draft(recording({**song, "drums": []}, folder.name, soundfont, Path(space), **HOW[how]), data)
        timing = json.loads(next(data.glob("exports/*/analysis/audio-analysis.json")).read_text(encoding="utf-8"))["timing"]
        raw = json.loads(next(data.glob("exports/*/transcription/raw-events.json")).read_text(encoding="utf-8"))
    target.write_text(json.dumps({
        "tracked": timing.get("beatsSeconds"), "notes": _grid_notes(raw), "drums": len(raw["percussionEvents"]),
        "beats": [float(time) for time in song["beats"]], "downbeats": [float(time) for time in song["downbeats"]],
    }), encoding="utf-8")  # fmt: skip


def heard_passages(path: Path) -> list[Passage]:
    """A heard song counted as the tracker did, and in its true quarters and eighths where a tracker may follow those."""
    song = json.loads(path.read_text(encoding="utf-8"))
    if song["drums"] >= FEW_DRUMS:
        return []
    beats = np.array(song["beats"])
    counts = [(smooth_beats(song["tracked"]), FOLLOWED_BPM[1] * 2)]
    counts += [(times, FOLLOWED_BPM[1]) for times in (beats, np.sort(np.r_[beats, (beats[1:] + beats[:-1]) / 2]))]
    made = []
    for number, (pulses, fastest) in enumerate(counts):
        if pulses is None or number and not FOLLOWED_BPM[0] <= 60 / np.median(np.diff(pulses)) <= fastest:
            continue
        found = counted_so(song, [float(time) for time in pulses])
        made += [found] if found is not None else []
    return made


def counted_so(song: dict[str, Any], pulses: list[float]) -> Passage | None:
    """The song laid over these pulses, or ``None`` when they are neither its quarters nor its eighths."""
    beats, times = np.array(song["beats"]), np.array(pulses)
    inside = (times > beats[0]) & (times < beats[-1])
    if inside.sum() < 24:
        return None
    at = np.interp(times[inside], beats, np.arange(len(beats)))
    per_beat = round(ratio := float(1 / np.median(np.diff(at))))
    if per_beat not in (1, 2) or abs(ratio - per_beat) > 0.06 or np.mean(np.abs(at * per_beat - np.rint(at * per_beat)) < 0.2) < 0.8:
        return None
    notes = [(beat_position(pulses, start), beat_position(pulses, end), midi, weight) for start, end, midi, weight in song["notes"]]
    notes = [note for note in notes if -0.5 < note[0] < len(pulses) - 0.3]
    length = BEATS_PER_BAR * per_beat
    bars = [time for time in song["downbeats"] if max(beats[0], times[0] - 0.1) <= time < times[-1]]
    places, often = np.unique([int(np.abs(times - time).argmin()) % length for time in bars], return_counts=True)
    if len(notes) < 24 or often.max() < 0.6 * len(bars):
        return None
    step = float(np.median(np.diff(times)))
    ways, signs = pulse_signs(notes, len(pulses), step, bar_start_odds(notes, len(pulses)))
    right = (length, places[often.argmax()])
    return [way == right for way in ways], signs, HEARD_WEIGHT, 60 / step / per_beat


def weights(made: list[Passage]) -> np.ndarray:
    """How much each passage counts, so that its tempo counts as often as songs have it."""
    weight, tempo = np.array([passage[2] for passage in made]), np.log([passage[3] for passage in made])
    steps = np.floor(tempo / TEMPO_STEP).astype(int)
    here = np.bincount(steps, weights=weight)[steps] / weight.sum()
    at_large = np.exp(-((tempo - math.log(SONGS_BPM)) ** 2) / (2 * SONGS_SPREAD**2))
    at_large *= TEMPO_STEP / (SONGS_SPREAD * math.sqrt(2 * math.pi))
    return weight * np.clip(at_large / here, *TEMPO_WEIGHTS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pop909", type=Path, required=True, help="a clone of music-x-lab/POP909-Dataset")
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--soundfont", required=True)
    parser.add_argument("--heard", type=Path, help="keep what PopEx hears in this folder, and use what is there")
    parser.add_argument("--workers", type=int, default=4, help="songs to draft at once; each needs about 2 GB")
    parser.add_argument("--takes", type=int, default=8, help="passages per pop song")
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{pulse_level.PULSE_LEVEL_VERSION}.json")
    options = parser.parse_args()
    folders = [p for p in sorted((options.pop909 / "POP909").iterdir()) if p.is_dir() and p.name not in LEFT_OUT]
    lieder = [str(p) for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    with ProcessPoolExecutor() as pool:
        takes = [(str(folder), take) for folder in folders for take in range(options.takes)]
        made = [passage for group in pool.map(pop_passage, takes, chunksize=16) for passage in group]
        pop = len(made)
        made += [passage for group in pool.map(lied_passages, lieder, chunksize=8) for passage in group]
    written = len(made)
    with tempfile.TemporaryDirectory(prefix="popex-heard-") as space:
        kept = options.heard or Path(space)
        kept.mkdir(parents=True, exist_ok=True)
        jobs = [(folder, how, options.soundfont, kept) for folder, how in songs_to_hear(folders)]
        with ProcessPoolExecutor(options.workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            for _done in pool.map(hear, jobs):
                pass
        made += [passage for path in sorted(kept.glob("*.json")) for passage in heard_passages(path)]

    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=400, max_leaf_nodes=16, learning_rate=0.05, l2_regularization=5.0, min_samples_leaf=30, max_features=0.3, random_state=0
    ).fit(
        np.vstack([passage[1] for passage in made]),
        np.concatenate([passage[0] for passage in made]),
        sample_weight=np.repeat(weights(made), [len(passage[0]) for passage in made]),
    )
    saved = {
        "version": pulse_level.PULSE_LEVEL_VERSION, "features": pulse_level.FEATURE_COUNT, "passages": len(made), **dump_trees(model),
    }  # fmt: skip
    options.output.write_text(json.dumps(saved, separators=(",", ":")) + "\n", encoding="utf-8")
    print(pop, "passages of", len(folders), "pop songs,", written - pop, "of art songs,", len(made) - written, "heard;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
