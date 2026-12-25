"""Which notes heard in a full mix or a stem were played, and which are overtones and echoes of others.

Most wrong notes of an accompaniment lie an octave from a right one: the model hears the overtones of a
note as notes. The signs of :mod:`app.struck_notes` say what sounds around a note and :mod:`app.note_tones` how
it sounds. Two more things tell a played octave from an overtone:

- how loud its partials are beside those that only the lower note has, and whether that is more than what the
  same instrument usually shows on that note in this recording;
- how likely the other notes are. The notes are judged twice, the second time knowing how likely the ones
  struck with it, the ones it could be an overtone of, and the same pitch elsewhere in the song were at first.

Small decision trees weigh the signs, one set for the notes the model is sure of and one for the soft ones of
:mod:`app.faint_notes`, each for a mix, for an accompaniment stem and for a voice stem, where the rest of the
band is faint. ``scripts/train_played_notes.py`` makes them; see docs/struck-notes.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from app.note_tones import TONE_COUNT, note_tones, spectrum_of
from app.small_trees import Trees, load_trees, probabilities
from app.struck_notes import FEATURE_COUNT as ECHO_COUNT, MIN_NOTES, Note, echo_signs

PLAYED_NOTES_VERSION = "played-notes-v6"
#: What the notes were heard in: a whole mix, the separated accompaniment, or the separated voice.
SOUNDS = ("mix", "stem", "voice")
#: A note less likely than this is an echo. A real note lost costs more than an echo kept.
LEAST_CHANCE = 0.4
#: From this chance on a soft note is written, and from this one on it may be a note of the tune (:mod:`app.melody_line`).
SOFT_CHANCE, POSSIBLE_CHANCE = 0.5, 0.2
#: Trees for the sure and the soft notes, at the first look and at the second.
LOOKS = ("sure", "soft", "sureAgain", "softAgain")
_MODEL_PATH = Path(__file__).with_name("models") / f"{PLAYED_NOTES_VERSION}.json"

_RATE, _HOP, _BLOCK_FRAMES = 22_050, 256, 40 * 22_050 // 256
_SHORT, _LONG = 2_048, 4_096  # windows: around the start, and for what is held
_BEFORE, _AFTER, _HELD, _LONGEST = (-9, -3), (3, 9), 5, 60  # frames from the start
#: Where the partials of a note lie, and those of the notes an octave and a twelfth below it, by its own frequency.
_PLACES = np.array([1 / 3, 1 / 2, 2 / 3, 1, 4 / 3, 3 / 2, 5 / 3, 2, 5 / 2, 3, 7 / 2, 4, 5, 6, 7, 8])
_AT = {round(float(place), 2): column for column, place in enumerate(_PLACES)}
#: For a note an octave, a twelfth and two octaves above another: which of its places both have and which only the
#: lower one, and the same two groups seen from the lower one.
_SHARED = {
    12: ((1, 2, 3), (0.5, 1.5, 2.5), (2, 4, 6), (1, 3, 5)),
    19: ((1, 2), (0.33, 0.67, 1.33, 1.67), (3, 6), (1, 2, 4, 5)),
    24: ((1, 2), (0.5, 1.5), (4, 8), (2, 6)),
}
_LIKE_PITCHES, _LEAST_LIKE = 2, 3
_QUIET = 1e-4
OVERTONE_COUNT = 4 * len(_SHARED) + 17
FIRST_COUNT = ECHO_COUNT + TONE_COUNT + OVERTONE_COUNT
_TOGETHER_SECONDS, _NEAR_SECONDS = 0.05, 4.0
_STEPS = (-12, -19, -24, 12, 19, -7, -5)
AROUND_COUNT = 10 + len(_STEPS) - 1
SECOND_COUNT = FIRST_COUNT + 1 + AROUND_COUNT


def partial_levels(audio: np.ndarray, notes: Sequence[Note]) -> np.ndarray:
    """Logs of how loud ``_PLACES`` are before, just after and well after the start of each note (notes, 3, places)."""
    frames = 1 + len(audio) // _HOP
    levels = np.full((len(notes), 3, len(_PLACES)), np.log(_QUIET), dtype=np.float32)
    starts = [min(frames - 1, max(0, round(note[0] * _RATE / _HOP))) for note in notes]
    bins = {midi: [_bins(midi, window) for window in (_SHORT, _LONG)] for midi in {note[2] for note in notes}}
    for block in range(0, frames, _BLOCK_FRAMES):
        here = [index for index, start in enumerate(starts) if block <= start < block + _BLOCK_FRAMES]
        if not here:
            continue
        first, last = max(0, block + _BEFORE[0]), min(frames, max(starts[index] for index in here) + _LONGEST)
        short, long = (spectrum_of(audio, first, last, window).T / (window / 4) for window in (_SHORT, _LONG))
        for index in here:
            start, (begin, end, midi, _strength) = starts[index] - first, notes[index]
            until = min(_LONGEST, max(8, int((end - begin) * _RATE / _HOP)))
            spans = ((short, 0, _BEFORE), (short, 0, _AFTER), (long, 1, (_HELD, until)))
            for row, (spectrum, window, (after, to)) in enumerate(spans):
                low, high, inside = bins[midi][window]
                at = min(len(spectrum) - 1, max(0, start + after))
                mean = spectrum[at : max(at + 1, start + to)].mean(axis=0)
                loudest = [mean[a:b].max() for a, b in zip(low[inside], high[inside])]
                levels[index, row, inside] = np.log(np.array(loudest) + _QUIET)
    return levels


def _bins(midi: int, window: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """First and last spectrum bins of each place, and which of them are inside the spectrum."""
    centre = 440.0 * 2 ** ((midi - 69) / 12) * _PLACES * window / _RATE
    reach = np.maximum(1.0, centre * 0.03)
    low, high = np.maximum(1, np.round(centre - reach)).astype(int), np.round(centre + reach).astype(int) + 1
    return low, high, np.flatnonzero(high < window // 2 + 1)


def overtone_signs(levels: np.ndarray, notes: Sequence[Note], sure: int) -> np.ndarray:
    """What the partials say, beside what is usual for the first ``sure`` notes, of which the model is sure."""
    before, after, held = levels[:, 0], levels[:, 1], levels[:, 2]
    rise = after - before
    start = np.array([note[0] for note in notes])
    pitch = np.array([note[2] for note in notes])

    def mean(values: np.ndarray, places: Sequence[float]) -> np.ndarray:
        return values[:, [_AT[place] for place in places]].mean(axis=1)

    columns = []
    for step, (shared, only_lower, shared_below, only_below) in _SHARED.items():
        excess = mean(held, shared) - mean(held, only_lower)
        usual = (mean(held, shared_below) - mean(held, only_below))[:sure]
        middle = np.full(len(notes), np.median(usual))
        weak = np.full(len(notes), np.quantile(usual, 0.25))
        often = np.full(len(notes), -1.0)
        for value in np.unique(pitch):
            of_value = pitch == value
            like = usual[np.abs(pitch[:sure] - (value - step)) <= _LIKE_PITCHES]
            if len(like) >= _LEAST_LIKE:
                middle[of_value], weak[of_value] = np.median(like), np.quantile(like, 0.25)
            lower, mine = start[:sure][pitch[:sure] == value - step], np.sort(start[of_value])
            if len(lower):
                at = np.searchsorted(mine, lower - _TOGETHER_SECONDS)
                with_it = mine[np.minimum(at, len(mine) - 1)]
                often[of_value] = np.mean(np.abs(with_it - lower) <= _TOGETHER_SECONDS)
        columns += [excess, excess - middle, excess - weak, often]
    own = mean(held, (1, 2, 3))
    columns += [rise[:, _AT[place]] for place in (1, 2, 3, 0.5, 1.5)]
    columns += [
        rise[:, _AT[1]] - rise[:, _AT[0.5]], mean(rise, (1, 2, 3)) - mean(rise, (0.5, 1.5, 2.5)),
        mean(rise, (1, 2)) - mean(rise, (0.33, 0.67, 1.33, 1.67)),
    ]
    columns += [held[:, _AT[place]] - own for place in (0.33, 0.5, 0.67, 1.33, 1.5, 1.67, 2.5)]
    counts = dict(zip(*np.unique(pitch[:sure], return_counts=True)))
    columns += [own, np.array([100.0 * counts.get(value, 0) / sure for value in pitch])]
    return np.stack(columns, axis=1)


def signs_around(notes: Sequence[Note], chances: np.ndarray) -> np.ndarray:
    """How likely the notes are that sound with each one, and the same pitch elsewhere."""
    start = np.array([note[0] for note in notes])
    pitch = np.array([note[2] for note in notes])
    order = np.argsort(start, kind="stable")
    first, last = (np.searchsorted(start[order], start + aside, side) for aside, side in ((-_TOGETHER_SECONDS, "left"), (_TOGETHER_SECONDS, "right")))
    of_pitch = {int(value): np.flatnonzero(pitch == value) for value in np.unique(pitch)}
    in_all = {value: chances[places].sum() for value, places in of_pitch.items()}
    everything = chances.sum() + 1e-6
    rows = np.zeros((len(notes), AROUND_COUNT))
    for note, row in enumerate(rows):
        same = of_pitch[int(pitch[note])]
        same = same[same != note]
        if len(same):
            near = np.exp(-np.abs(start[same] - start[note]) / _NEAR_SECONDS)
            row[:4] = len(same), chances[same].mean(), (chances[same] * near).sum() / (near.sum() + 1e-6), chances[same].max()
        else:
            row[:4] = 0, -1, -1, -1
        together = order[first[note] : last[note]]
        together = together[together != note]
        steps, likely = pitch[together] - pitch[note], chances[together]

        def best(which: np.ndarray) -> float:
            return float(likely[which].max()) if which.any() else 0.0

        row[4], row[5] = likely.sum(), likely.mean() if len(likely) else -1.0
        row[6 : 6 + len(_STEPS)] = [best(steps == step) for step in _STEPS]
        row[-3], row[-2] = best((np.abs(steps) >= 1) & (np.abs(steps) <= 2)), best(steps % 12 == 0)
        row[-1] = sum(in_all.get(int(pitch[note]) + step, 0.0) for step in (-24, -12, 12, 24)) / everything
    return rows


def first_signs(
    notes: Sequence[Note],
    soft: Sequence[Note],
    struck: Mapping[tuple[float, int], float],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    audio: np.ndarray,
    *,
    tones: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """One row of signs for every one of ``notes``, and one for every one of ``soft``; ``struck`` knows both."""
    everything = [*notes, *soft]
    partials = overtone_signs(partial_levels(audio, everything), everything, len(notes))
    colours = note_tones(audio, notes) if tones is None else tones
    sure = np.hstack([echo_signs(notes, struck, activations, times), colours, partials[: len(notes)]])
    if not soft:
        return sure, np.zeros((0, FIRST_COUNT))
    echoes = echo_signs(everything, struck, activations, times)[len(notes) :]
    return sure, np.hstack([echoes, note_tones(audio, soft), partials[len(notes) :]])


def second_signs(
    notes: Sequence[Note], soft: Sequence[Note], signs: tuple[np.ndarray, np.ndarray], chances: tuple[np.ndarray, np.ndarray]
) -> tuple[np.ndarray, np.ndarray]:
    """The same ``signs`` with how likely each note was at first, and those around it."""
    likely = np.concatenate(chances)
    around = np.hstack([likely[:, None], signs_around([*notes, *soft], likely)])
    return np.hstack([signs[0], around[: len(notes)]]), np.hstack([signs[1], around[len(notes) :]])


def played_chances(
    notes: Sequence[Note],
    soft: Sequence[Note],
    struck: Mapping[tuple[float, int], float],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    audio: np.ndarray,
    *,
    tones: np.ndarray | None = None,
    sound: str = "mix",
) -> tuple[dict[tuple[float, int], float], np.ndarray]:
    """How likely each of ``notes`` is played, by start and pitch, and each of ``soft``. Nothing when there are too few."""
    if len(notes) < MIN_NOTES:
        return {}, np.zeros(len(soft))
    trees = _model()[sound]
    signs = first_signs(notes, soft, struck, activations, times, audio, tones=tones)
    first = probabilities(trees["sure"], signs[0]), probabilities(trees["soft"], signs[1])
    again = second_signs(notes, soft, signs, first)
    sure, faint = probabilities(trees["sureAgain"], again[0]), probabilities(trees["softAgain"], again[1])
    return {(note[0], note[2]): float(chance) for note, chance in zip(notes, sure)}, faint


@lru_cache(maxsize=1)
def _model() -> dict[str, dict[str, Trees]]:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != PLAYED_NOTES_VERSION or saved["signs"] != [FIRST_COUNT, SECOND_COUNT]:
        raise RuntimeError("The model of played notes does not match this version of PopEx.")
    return {sound: {look: load_trees(saved[sound][look]) for look in LOOKS} for sound in SOUNDS}


__all__ = [
    "FIRST_COUNT", "LEAST_CHANCE", "LOOKS", "PLAYED_NOTES_VERSION", "POSSIBLE_CHANCE", "SECOND_COUNT", "SOFT_CHANCE", "SOUNDS",
    "first_signs", "overtone_signs", "partial_levels", "played_chances", "second_signs", "signs_around",
]
