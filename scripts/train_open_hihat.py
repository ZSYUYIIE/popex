"""Make app/models/open-hihat-v1.json from generated clips. Contributor tool.

    python scripts/train_open_hihat.py --soundfont FluidR3_GM.sf2 MuseScore_General.sf3 --kits KITS --clips CLIPS

The clips are those of ``train_drum_voices.py`` with drummers who use the hi-hat foot the way drummers do: never, on
the last eighth of the bar, on every offbeat, now and then, or open all the time. From clip 2,700 on they keep time on
the hi-hat in one part of the song and on the ride, a crash or the open hi-hat in another. Seven recorded kits play 14
clips of 17 (``recorded_kits.py``), from clip 1,200 on mostly with cymbals that fade faster or slower than they did,
since a washy closed hi-hat of one kit rings like an open one of another. Some clips are finished as in a studio, sung
over, or played back by a phone. ``drum-voices-v8`` says what it hears in them, as it will in a user's song.

What is needed of each clip is kept in the folder CLIPS, so that a stopped run goes on where it was. No recording of
music and no dataset is used. With ``--without rusty`` the clips of a kit are left out, to measure on it.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app.drum_voices import KINDS, drum_onsets, drum_probabilities, levelled  # noqa: E402
from app.open_hihat import OPEN_HIHAT_VERSION, SOUNDS, envelopes, habit_signs, ring_signs  # noqa: E402
from app.small_trees import dump_trees  # noqa: E402
import recorded_kits  # noqa: E402
import train_drum_voices as drums  # noqa: E402
import workers  # noqa: E402

CLIPS, BENT_FROM, SWITCHING_FROM = 3_700, 1_200, 2_700
KINDS_OF_CLIP = ("lively", "studio lively", "studio lively sung", "worn lively", "studio lively", "lively")
KIT_OF = (*recorded_kits.KITS, *recorded_kits.KITS, None, None, None)
BENT = 0.75
SOUND_OF = {**dict.fromkeys((42, 44, 54, 70), "closed"), 46: "open", **dict.fromkeys((51, 53), "ride"), **dict.fromkeys((49, 57), "crash")}
LOUDEST_LAST = ("closed", "open", "ride", "crash")  # what an onset with two of them is
FEWEST = 9
#: A cymbal that is written as an open hi-hat was right before. So rides and crashes weigh more.
CYMBAL_WEIGHT = 3.0
FOLDS = 3


class FootDrummer(drums.LivelyDrummer):
    """A made-up drummer with the usual habits of the foot on the hi-hat."""

    def __init__(self, pick: random.Random, beats: int) -> None:
        super().__init__(pick, beats)
        steps = beats * self.grid
        self.habit = habit = pick.choice(("none", "none", "last", "last", "random", "offbeats", "two", "sloshy", "crashy"))
        if habit in ("last", "two", "offbeats") and self.keeper == 51:
            self.keeper = 42
        between = [step for step in range(steps) if step % self.grid and 2 * step % self.grid == 0]
        between = between or [step for step in range(steps) if step % self.grid]
        if habit == "none":
            self.opened = set()
        elif habit == "last":
            self.opened = {between[-1]}
        elif habit == "two":
            self.opened = set(pick.sample(between, min(2, len(between))))
        elif habit == "offbeats":
            self.opened = set(between)
        elif habit == "random":
            self.opened = {step for step in range(steps) if pick.random() < 0.15}
        if habit == "sloshy":
            self.keeper = 46
        elif habit == "crashy":
            self.keeper = pick.choice((49, 57, 51))
        elif self.keeper == 46:
            self.keeper = 42
        self.often, self.shuts = pick.choice((0.35, 0.7, 0.95)), pick.random() < 0.7

    def bar(self, number: int) -> list[tuple[float, int, int]]:
        hits = []
        for at, pitch, velocity in super().bar(number):
            if pitch == 46 and self.habit != "sloshy" and self.pick.random() > self.often:
                pitch = 42
            hits.append((at, pitch, velocity))
            if pitch == 46 and self.habit != "sloshy" and self.shuts and self.pick.random() < 0.4:
                hits.append((at + 1 / self.grid, 44, self.pick.randint(25, 80)))  # closed with the foot
        return hits


class SwitchingDrummer(FootDrummer):
    """Keeps time on the hi-hat in one part of the song, and on the ride, a crash or the open hi-hat in another."""

    def __init__(self, pick: random.Random, beats: int) -> None:
        super().__init__(pick, beats)
        self.main = self.keeper if self.keeper in (42, 46) else 42
        self.other = pick.choice((51, 51, 51, 51, 53, 49, 57, 46))
        self.length, self.turn = pick.choice((2, 4, 4, 8)), pick.randrange(2)
        self.bells, self.jazz, self.lift = pick.choice((0, 0, 0.1, 0.4)), pick.random() < 0.25, pick.uniform(0.6, 1.2)

    def bar(self, number: int) -> list[tuple[float, int, int]]:
        away = (number // self.length + self.turn) % 2 == 1
        self.keeper = self.other if away else self.main
        opened, self.opened = self.opened, set() if away else self.opened
        hits = super().bar(number)
        self.opened = opened
        if not away:
            return hits
        played = []
        for at, pitch, velocity in hits:
            if pitch == self.other:
                if self.jazz and pitch == 51 and self.beats == 4 and not (at % 1 == 0 or at % 2 > 1.5):
                    continue
                if pitch == 51 and self.pick.random() < self.bells:
                    pitch = 53
                velocity = int(min(127, max(8, velocity * self.lift)))
            played.append((at, pitch, velocity))
        return played


def make(job: tuple[int, list[str], Path]) -> None:
    """Play a clip, listen to it, and keep what was heard and what was played."""
    number, fonts, kept = job
    if kept.exists():
        return
    choice = random.Random(number)
    kind = choice.choice(KINDS_OF_CLIP)
    font = fonts[0] if choice.random() < 0.7 else fonts[-1]
    index, kit = 300_000 + number, KIT_OF[number % len(KIT_OF)]
    audio, hits = drums.clip(
        index, font, "studio" in kind, sung="sung" in kind, lively=True,
        drummer_of=SwitchingDrummer if number >= SWITCHING_FROM else FootDrummer,
        kit_of=lambda _index: kit, names={pitch: pitch for pitch in drums.KIND_OF}, bend=BENT if number >= BENT_FROM else 0.0,
    )
    if "worn" in kind:
        audio = drums.worn(audio, index)
    audio = levelled(audio, drums.RATE)
    times, strengths, features = drum_onsets(audio, drums.RATE)
    partial = kept.with_suffix(".part.npz")
    np.savez(
        partial, t=times, s=strengths, p=drum_probabilities(times, strengths, features), env=envelopes(audio).astype(np.float16),
        ht=np.array([time for time, _pitch in sorted(hits)]), hp=np.array([pitch for _time, pitch in sorted(hits)], dtype=int), kit=str(kit),
    )
    partial.replace(kept)


def sounds_at(times: np.ndarray, struck: np.ndarray, pitches: np.ndarray) -> np.ndarray:
    """What sounds at each onset, as a place in ``SOUNDS``, or -1."""
    known = np.array([pitch in SOUND_OF for pitch in pitches], dtype=bool)
    ranks = np.array([LOUDEST_LAST.index(SOUND_OF[pitch]) for pitch in pitches[known]], dtype=int)
    answer = np.full(len(times), -1)
    for place, time in enumerate(times):
        near = ranks[np.abs(struck[known] - time) < 0.035]
        if len(near):
            answer[place] = SOUNDS.index(LOUDEST_LAST[near.max()])
    return answer


Clip = tuple[np.ndarray, np.ndarray, np.ndarray]


def described(path: Path) -> tuple[str, Clip] | None:
    """The kit of a clip, and the signs, answers and times of its hi-hats and cymbals."""
    with np.load(path) as clip:
        kit, chances, times = str(clip["kit"]), clip["p"], clip["t"]
        hihat = 1 - (1 - chances[:, KINDS.index("closed_hihat")]) * (1 - chances[:, KINDS.index("cymbal")])
        if (hihat >= 0.33).sum() < FEWEST:
            return None
        signs, places = ring_signs(clip["env"], times, clip["s"], chances)
        return kit, (signs[places].astype(np.float32), sounds_at(times, clip["ht"], clip["hp"])[places], times[places])


def fit(job: tuple[np.ndarray, np.ndarray, np.ndarray | None]):
    from sklearn.ensemble import HistGradientBoostingClassifier

    rows, answers, weights = job
    return HistGradientBoostingClassifier(
        max_iter=150, max_leaf_nodes=15, learning_rate=0.08, min_samples_leaf=40, l2_regularization=10, max_features=0.3,
        random_state=0, early_stopping=False,
    ).fit(rows, answers, sample_weight=weights)


def learn(clips: list[Clip]) -> dict[str, object]:
    """Five sets of trees: one for each sound, and one that weighs them against the strokes around."""
    signs, answers = (np.concatenate([clip[part] for clip in clips]) for part in (0, 1))
    lengths = [len(clip[2]) for clip in clips]
    fold = np.repeat(np.arange(len(clips)) % FOLDS, lengths)
    # The second look learns from chances given by trees that never saw the clip, as they never saw a user's song.
    first = np.zeros((len(signs), len(SOUNDS)))
    jobs = [(part, column) for part in range(FOLDS) for column in range(len(SOUNDS))]
    with workers.pool() as pool:
        trained = pool.map(fit, ((signs[fold != part], answers[fold != part] == column, None) for part, column in jobs))
        for (part, column), trees in zip(jobs, trained):
            first[fold == part, column] = trees.predict_proba(signs[fold == part])[:, 1]
        trees = dict(zip(SOUNDS, pool.map(fit, ((signs, answers == column, None) for column in range(len(SOUNDS))))))
    ends = np.cumsum(lengths)
    habits = np.concatenate([habit_signs(clip[2], first[end - len(clip[2]) : end]) for clip, end in zip(clips, ends)])
    weights = np.where(answers >= SOUNDS.index("ride"), CYMBAL_WEIGHT, 1.0)
    trees["together"] = fit((np.hstack([habits, signs]).astype(np.float32), answers == SOUNDS.index("open"), weights))
    return trees


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--soundfont", nargs="+", required=True)
    parser.add_argument("--kits", type=Path, required=True, help="folder with the recorded kits (recorded_kits.py)")
    parser.add_argument("--clips", type=Path, required=True, help="folder in which what was heard is kept")
    parser.add_argument("--count", type=int, default=CLIPS)
    parser.add_argument("--without", nargs="*", default=(), choices=recorded_kits.KITS, help="kits to leave out")
    parser.add_argument("--output", type=Path, default=ROOT / "app" / "models" / f"{OPEN_HIHAT_VERSION}.json")
    options = parser.parse_args()
    options.clips.mkdir(parents=True, exist_ok=True)
    files = [options.clips / f"{number}.npz" for number in range(options.count)]
    if not all(path.exists() for path in files):
        drums._recorded.update(recorded_kits.load(options.kits))
        with workers.pool() as pool:
            list(pool.map(make, [(number, options.soundfont, path) for number, path in enumerate(files)], chunksize=2))
    with workers.pool() as pool:
        clips = [clip for kit, clip in filter(None, pool.map(described, files, chunksize=8)) if kit not in options.without]
    trees = learn(clips)
    model = {"version": OPEN_HIHAT_VERSION, "clips": len(clips), **{name: dump_trees(fitted) for name, fitted in trees.items()}}
    options.output.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf-8")
    print(options.output, options.output.stat().st_size, "bytes from", len(clips), "clips")


if __name__ == "__main__":
    main()
