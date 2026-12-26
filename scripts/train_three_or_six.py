"""Make app/models/three-or-six-v1.json from songs with written bars. Contributor tool.

    python scripts/train_three_or_six.py --lieder ~/Lieder --soundfont FluidR3_GM.sf2 --soundfont MuseScore_General.sf3

The trees tell from the notes alone whether music in threes is in 3/4 or in 6/8, and whether a beat tracker counted
the quarters of 3/4 or its eighths. The songs for voice and piano come from the OpenScore Lieder Corpus (CC0). Notes
are lost, added and moved the way a transcription does it. Every metre is taken at the tempos its scores name.
Forty seconds of the songs in threes are also played by sampled instruments, two in five with a made-up singer, and
PopEx drafts them. So the trees also learn from what it really hears. That takes about half an hour on four
processors; ``--heard`` keeps the notes for the next time. The songs PopEx is tested on are left out, and no song is
part of PopEx. Needs scikit-learn, lxml, ``fluidsynth`` and FFmpeg.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import multiprocessing
from pathlib import Path
import random
import statistics
import sys
import tempfile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app import three_or_six  # noqa: E402
from app.bar_path import bar_start_odds  # noqa: E402
from app.beat_grid import MIN_DRUM_HITS, beat_position, smooth_beats  # noqa: E402
from app.note_beats import beats_of_the_notes  # noqa: E402
from app.note_model import SAMPLE_RATE  # noqa: E402
from app.score_api import _grid_notes  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
from app.three_or_six import EIGHTHS, KINDS, QUARTERS, SIX_EIGHT, three_signs  # noqa: E402
from measure_pop_songs import draft  # noqa: E402
import train_melody_line as songs  # noqa: E402

# How a tracker may count each metre: quarter notes per pulse, and what the pulses are. When it counts the quarters
# of 6/8, three of them are a bar as in 3/4, and app/six_eight.py tells the two apart.
COUNTED = {
    (3, 4): ((1.0, QUARTERS), (0.5, EIGHTHS)), (3, 2): ((2.0, QUARTERS), (1.0, EIGHTHS)),
    (3, 8): ((0.5, QUARTERS),), (9, 8): ((0.5, QUARTERS),),
    (6, 8): ((0.5, SIX_EIGHT), (1.0, QUARTERS)), (12, 8): ((0.5, SIX_EIGHT), (1.0, QUARTERS)),
    (6, 4): ((1.0, SIX_EIGHT), (2.0, QUARTERS)),
}  # fmt: skip
# Quarter notes a minute, and their spread as a logarithm, in the scores of the corpus that name a tempo.
TEMPOS = {
    (3, 4): (84.0, 0.34), (3, 2): (84.0, 0.34), (3, 8): (80.0, 0.42), (9, 8): (102.0, 0.30), (6, 8): (100.0, 0.30),
    (12, 8): (95.0, 0.33), (6, 4): (200.0, 0.30),
}  # fmt: skip
# Of all pulses of a song, a tracker likes the one nearest to this many a minute, and follows none outside the range.
LIKED_BPM, LIKING, FOLLOWED_BPM = 118.0, 0.35, (75.0, 200.0)
TAKES, PULSES, LEAST_PULSES = 4, (60, 200), 40
LEAST_BARS, LEAST_NOTES, SAME_BARS = 20, 150, 0.9
OVERTONES, OVERTONE_SHARE = (12, 19), 0.12
# The songs that are played: which ones, how much each counts, and at which shares of the tracked tempo they are read.
RENDERINGS, STRIDE = 1_618, 127
HEARD_WEIGHT, RELATED, HEARD_BPM = 6.0, (2.0, 0.5), (70.0, 230.0)
LAG_SECONDS = 0.03  # tracked beats come this much after the notes on them
LEAST_HEARD_PULSES, SAME_LENGTH, SAME_PLACE, TOGETHER = 32, 0.12, 0.3, 0.8

Passage = tuple[str, list[bool], np.ndarray]  # of a song: which way to count it is right, and the signs of every way


def followed(metre: tuple[int, int], pick: random.Random, only: str | None = None) -> tuple[float, str, float]:
    """A pulse a tracker may follow in a song of this metre at a usual tempo: its quarter notes, what it is, and its bpm."""
    usual, spread = TEMPOS[metre]
    while True:
        tempo = usual * math.exp(pick.gauss(0, spread))
        for quarters, kind in pick.sample(COUNTED[metre], len(COUNTED[metre])):
            bpm = tempo / quarters
            liked = math.exp(-(math.log(bpm / LIKED_BPM) ** 2) / (2 * LIKING**2))
            if only in (None, kind) and FOLLOWED_BPM[0] <= bpm <= FOLLOWED_BPM[1] and pick.random() < liked:
                return quarters, kind, bpm


def passages(path: str) -> list[Passage]:
    """Parts of one art song in threes, with noisy notes."""
    try:
        parts, (beats, unit), bars = songs.read_musicxml(Path(path))
    except Exception:  # a few files are damaged
        return []
    whole = 4 * beats / unit
    written = [(quarter, quarter + long, midi) for part in parts for quarter, long, midi in part if long > 0]
    if (beats, unit) not in COUNTED or len(bars) < LEAST_BARS or len(written) < LEAST_NOTES:
        return []
    if sum(abs(b - a - whole) < 1e-6 for a, b in zip(bars[1:], bars[2:])) < SAME_BARS * (len(bars) - 2):
        return []  # the metre changes on the way
    made = []
    for take in range(TAKES):
        pick = random.Random(f"{Path(path).parent.name}{Path(path).name}{take}")
        quarters, kind, bpm = followed((beats, unit), pick)
        first = pick.randrange(KINDS[kind])
        start = bars[1] - first * quarters
        pulses = int(min(pick.randint(*PULSES), (bars[-1] - start) / quarters))
        found, loose, ring = pick.uniform(0.5, 0.95), pick.uniform(0.01, 0.06), pick.uniform(0.5, 1)
        notes = []
        for a, b, midi in written:
            at = (a - start) / quarters
            if -0.1 <= at < pulses - 0.5 and pick.random() < found:
                at += pick.gauss(0, loose)
                notes.append((at, at + (b - a) / quarters * ring, midi, 0.7 * pick.uniform(0.6, 1.3)))
        notes += [
            (a, b, midi + pick.choice(OVERTONES), weight / 2) for a, b, midi, weight in notes if pick.random() < OVERTONE_SHARE
        ]
        if pulses < LEAST_PULSES or len(notes) < LEAST_PULSES:
            continue
        ways, signs = three_signs(notes, pulses, 60 / bpm, bar_start_odds(notes, pulses))
        made.append((path, [way == (kind, first) for way in ways], signs))
    return made


def hear(job: tuple[int, str, str, Path]) -> None:
    """Play forty seconds of a song in threes, draft it, and keep what was heard as JSON."""
    number, path, soundfont, kept = job
    target = kept / f"{number}.json"
    if target.exists():
        return
    try:
        parts, metre, bars = songs.read_musicxml(Path(path))
    except Exception:  # a few files are damaged
        return
    if metre not in COUNTED or (made := songs.played_song(("lied", number, path, soundfont))) is None:
        return
    first, at = songs.lied_clock(parts, metre[1], bars, random.Random(f"lied{number}"))
    lines = [seconds for bar in bars if bar >= first and 0.5 < (seconds := at(bar)) < len(made[0]) / SAMPLE_RATE - 0.5]
    with tempfile.TemporaryDirectory(prefix="popex-heard-") as space:
        wav = Path(space) / "song.wav"
        sf.write(wav, 0.99 * made[0] / np.abs(made[0]).max(), SAMPLE_RATE)
        draft(wav, Path(space) / "data")
        raw = json.loads(next(Path(space).glob("data/exports/*/transcription/raw-events.json")).read_text(encoding="utf-8"))
    target.write_text(json.dumps({
        "song": path, "metre": metre, "bars": lines, "notes": _grid_notes(raw), "drums": len(raw["percussionEvents"]),
    }), encoding="utf-8")  # fmt: skip


def heard_passages(path: Path) -> list[Passage]:
    """A heard song counted as the tracker counts it, twice as fast and half as fast, where that is a way to count it."""
    song = json.loads(path.read_text(encoding="utf-8"))
    timing = beats_of_the_notes(song["notes"])
    if timing is None or song["drums"] >= MIN_DRUM_HITS:
        return []
    beats = timing["beatsSeconds"]
    tempo = 60 / statistics.median(b - a for a, b in zip(beats, beats[1:]))
    tempos = [tempo * share for share in RELATED if HEARD_BPM[0] <= tempo * share <= HEARD_BPM[1]]
    found = [counted_so(song, tracked["beatsSeconds"]) for tracked in (timing, *(beats_of_the_notes(song["notes"], bpm) for bpm in tempos)) if tracked]
    return [passage for passage in found if passage is not None]


def counted_so(song: dict, beats: list[float]) -> Passage | None:
    """The song laid over these pulses, or ``None`` when they are no way to count its metre or slip."""
    pulses = smooth_beats(beats)
    if pulses is None or len(pulses) < LEAST_HEARD_PULSES:
        return None
    lines = np.array([beat_position(pulses, bar + LAG_SECONDS) for bar in song["bars"] if pulses[0] <= bar <= pulses[-1]])
    if len(lines) < 4:
        return None
    long = float(np.median(np.diff(lines)))
    # Two bars of 6/8 are one of 12/8, and in 9/8 and 3/8 three eighths sound like a bar.
    whole = 4 * song["metre"][0] / song["metre"][1]
    kind = next((kind for quarters, kind in COUNTED[tuple(song["metre"])] if abs(long - whole / quarters) <= SAME_LENGTH), None)
    if kind is None:
        return None
    turn = np.exp(2j * np.pi * lines / KINDS[kind]).mean()
    place = float(np.angle(turn)) / (2 * np.pi) * KINDS[kind]
    if abs(turn) < TOGETHER or abs(place - round(place)) > SAME_PLACE:
        return None
    notes = [(beat_position(pulses, start), beat_position(pulses, end), midi, weight) for start, end, midi, weight in song["notes"]]
    notes = [note for note in notes if -0.5 < note[0] < len(pulses) - 0.3]
    # The songs in eighths were played slower than such songs are, so the tempo is drawn as for the written ones.
    bpm = followed(tuple(song["metre"]), random.Random(f"{song['song']}{len(pulses)}"), kind)[2]
    ways, signs = three_signs(notes, len(pulses), 60 / bpm, bar_start_odds(notes, len(pulses)))
    return song["song"], [way == (kind, round(place) % KINDS[kind]) for way in ways], signs


def fitted(written: list[Passage], heard: list[Passage]) -> dict:
    """The trees of these passages, as they are saved."""
    made = written + heard
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=150, max_leaf_nodes=12, learning_rate=0.05, l2_regularization=5.0, min_samples_leaf=30, max_features=0.3,
        early_stopping=False, random_state=0,
    ).fit(np.vstack([passage[2] for passage in made]), np.concatenate([passage[1] for passage in made]),
        sample_weight=np.repeat([1.0] * len(written) + [HEARD_WEIGHT] * len(heard), len(made[0][1])),
    )
    return {
        "version": three_or_six.THREE_OR_SIX_VERSION, "features": three_or_six.FEATURE_COUNT, "passages": len(made), **dump_trees(model),
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--soundfont", action="append", required=True, help="give two to share the songs among them")
    parser.add_argument("--heard", type=Path, help="keep what PopEx hears in this folder, and use what is there")
    parser.add_argument("--workers", type=int, default=4, help="songs to draft at once; each needs about 2 GB")
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{three_or_six.THREE_OR_SIX_VERSION}.json")
    options = parser.parse_args()
    paths = [str(p) for p in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(p) for name in songs.KEPT_FOR_TESTS)]
    with ProcessPoolExecutor() as pool:
        written = [passage for group in pool.map(passages, paths, chunksize=8) for passage in group]
    with tempfile.TemporaryDirectory(prefix="popex-heard-") as space:
        kept = options.heard or Path(space)
        kept.mkdir(parents=True, exist_ok=True)
        jobs = [
            (number, paths[number * STRIDE % len(paths)], options.soundfont[number % len(options.soundfont)], kept)
            for number in range(RENDERINGS)
        ]
        with ProcessPoolExecutor(options.workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            for _done in pool.map(hear, jobs):
                pass
        heard = [passage for path in sorted(kept.glob("*.json")) for passage in heard_passages(path)]
    options.output.write_text(json.dumps(fitted(written, heard), separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(written), "written passages and", len(heard), "heard ones;", options.output.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
