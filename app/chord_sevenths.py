"""Whether a major or minor chord carries a seventh, learned from songs with known chords.

:mod:`app.audio_chords` finds the triads. Its thresholds for sevenths were set on synthetic tones, and from a full
mix they were no better than writing none. Here small decision trees look at each chord from its root: how much of
its seventh the accompaniment plays beside the triad and beside other tones, on how many of its beats, how often it
is struck, what sounds there, what the bass has, and how common the tone is in the whole song. They answer two
questions, whether there is a minor seventh and, for a major triad, whether there is a major one.

A chord that comes back mostly keeps its colour. So every chord is judged twice, the second time knowing how likely
the seventh was where the same chord stands elsewhere, and how common sevenths are in the song.

``scripts/train_chord_sevenths.py`` makes the trees; see docs/audio-chords.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import NamedTuple

import numpy as np

from app.small_trees import Trees, load_trees, probabilities

CHORD_SEVENTHS_VERSION = "chord-sevenths-v1"
#: What was heard: a whole mix, or a separated accompaniment.
SOUNDS = ("mix", "stems")
#: The first two are the questions, the last two the same with what is known of the other chords.
QUESTIONS = ("minorSeventh", "majorSeventh", "minorSeventhAgain", "majorSeventhAgain")
#: From this chance on a seventh is written. In cross-validation a limit of a half is as good; in whole drafts of songs
#: left out of the training, where sevenths are missed more often than made up, a lower one names more of them rightly.
LEAST_CHANCE = 0.4
_MODEL_PATH = Path(__file__).with_name("models") / f"{CHORD_SEVENTHS_VERSION}.json"
_ACCOMPANIMENT, _TUNE, _BASS = frozenset({"other", "mix_chords"}), frozenset({"vocals", "mix_melody", "full_mix"}), frozenset({"bass", "mix_bass"})
_MINOR_SEVENTH, _MAJOR_SEVENTH = 10, 11
_OTHER_TONES = (1, 2, 5, 6, 8, 9)
_LEAST_SOUND, _NEAR_SECONDS, _AFTER_SECONDS = 0.02, 0.05, 0.15
SIGN_COUNT = 25
AGAIN_COUNT = SIGN_COUNT + 6


class HeardNote(NamedTuple):
    start: float
    end: float
    midi: int
    confidence: float
    source: str
    echo: bool  # probably an overtone or an echo
    soft: bool


class Triad(NamedTuple):
    first: int  # its first step and the one after its last
    after: int
    root: int
    minor: bool


def seventh_signs(
    triads: Sequence[Triad], notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]], middle: np.ndarray, *, steps_per_beat: int = 1
) -> np.ndarray:
    """One row for every chord. ``middle`` is what sounds in each step, by pitch class, without the bass where that is known."""
    chords = [note for note in notes if note.source in _ACCOMPANIMENT and not note.echo]
    played, low = pitch_classes(chords, edges), pitch_classes([note for note in notes if note.source in _BASS], edges)
    whole = played.sum(axis=0) + low.sum(axis=0) + pitch_classes([note for note in notes if note.source in _TUNE], edges).sum(axis=0)
    whole = whole / (whole.sum() + 1e-9)
    starts = np.array([note.start for note in chords])
    classes = np.array([note.midi % 12 for note in chords], dtype=int)
    rows = []
    for triad in triads:
        here = slice(triad.first, triad.after)
        begin, end = edges[triad.first][0], edges[triad.after - 1][1]
        tones = [0, 3 if triad.minor else 4, 7]
        accompaniment = np.roll(played[here], -triad.root, axis=1)
        level = accompaniment.sum(axis=0)
        weakest, middling, _strongest = np.sort(level[tones])
        bass = np.roll(low[here].sum(axis=0), -triad.root)
        sound = np.roll(np.asarray(middle[here]).mean(axis=0), -triad.root)
        struck = (starts >= begin - _NEAR_SECONDS) & (starts < end - _NEAR_SECONDS)
        next_struck = (starts >= end - 2 * _NEAR_SECONDS) & (starts < end + _AFTER_SECONDS)
        sevenths = (_MINOR_SEVENTH, _MAJOR_SEVENTH)
        rows.append([
            (triad.after - triad.first) / steps_per_beat, triad.minor,
            *(level[tone] / (middling + _LEAST_SOUND) for tone in sevenths),
            *(level[tone] / (level.sum() + 1e-6) for tone in sevenths),
            level[list(_OTHER_TONES)].max() / (middling + _LEAST_SOUND), weakest / (middling + _LEAST_SOUND), level.sum() / (end - begin),
            *(bass[tone] / (np.sort(bass[tones])[1] + _LEAST_SOUND) for tone in sevenths),
            *((accompaniment[:, tone] > _LEAST_SOUND).mean() for tone in sevenths),
            *(np.sum(struck & (classes == (triad.root + tone) % 12)) for tone in sevenths),
            *(sound[tone] for tone in sevenths), *np.sort(sound[tones])[:2], np.delete(sound, [*sevenths, *tones]).max(),
            *(np.roll(whole, -triad.root)[tone] for tone in (*sevenths, 0)),
            *(np.any(next_struck & (classes == (triad.root + tone) % 12)) for tone in sevenths),
        ])
    return np.array(rows, dtype=float).reshape(len(rows), SIGN_COUNT)


def signs_again(triads: Sequence[Triad], signs: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """The same ``signs`` with the ``chances`` (chords, 2) of each chord, of the same chord elsewhere, and of all."""
    beats = signs[:, 0]
    usual = float((chances.sum(axis=1) * beats).sum() / (beats.sum() + 1e-9))
    rows = []
    for index, triad in enumerate(triads):
        same = [other for other, each in enumerate(triads) if other != index and (each.root, each.minor) == (triad.root, triad.minor)]
        heard = float(beats[same].sum()) if same else 0.0
        elsewhere = (chances[same] * beats[same][:, None]).sum(axis=0) / heard if heard else np.array([-1.0, -1.0])
        rows.append([*elsewhere, heard, *chances[index], usual])
    return np.hstack([signs, np.array(rows, dtype=float).reshape(len(rows), AGAIN_COUNT - SIGN_COUNT)])


def seventh_names(
    triads: Sequence[Triad],
    notes: Sequence[HeardNote],
    edges: Sequence[tuple[float, float]],
    middle: np.ndarray,
    *,
    sound: str = "mix",
    steps_per_beat: int = 1,
) -> list[str]:
    """``"7"``, ``"maj7"`` or nothing for each chord."""
    if not triads:
        return []
    trees = _model()[sound]
    signs = seventh_signs(triads, notes, edges, middle, steps_per_beat=steps_per_beat)
    minor = signs[:, 1] > 0

    def ask(questions: Sequence[str], rows: np.ndarray) -> np.ndarray:
        chances = np.stack([probabilities(trees[question], rows) for question in questions], axis=1)
        chances[minor, 1] = 0.0  # the major seventh of a minor triad is not asked for
        return chances

    chances = ask(QUESTIONS[2:], signs_again(triads, signs, ask(QUESTIONS[:2], signs)))
    return ["" if max(each) < LEAST_CHANCE else ("7", "maj7")[int(np.argmax(each))] for each in chances]


def pitch_classes(notes: Sequence[HeardNote], edges: Sequence[tuple[float, float]]) -> np.ndarray:
    """How long and how surely each pitch class is heard in every step."""
    levels = np.zeros((len(edges), 12))
    begins = np.array([begin for begin, _end in edges])
    for note in notes:
        for step in range(max(0, int(np.searchsorted(begins, note.start, "right")) - 1), len(edges)):
            begin, end = edges[step]
            if begin >= note.end:
                break
            levels[step, note.midi % 12] += max(0.0, min(note.end, end) - max(note.start, begin)) * note.confidence
    return levels


@lru_cache(maxsize=1)
def _model() -> dict[str, dict[str, Trees]]:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != CHORD_SEVENTHS_VERSION or saved["signs"] != [SIGN_COUNT, AGAIN_COUNT]:
        raise RuntimeError("The model of sevenths does not match this version of PopEx.")
    return {sound: {question: load_trees(saved[sound][question]) for question in QUESTIONS} for sound in SOUNDS}


__all__ = [
    "AGAIN_COUNT", "CHORD_SEVENTHS_VERSION", "HeardNote", "LEAST_CHANCE", "QUESTIONS", "SIGN_COUNT", "SOUNDS", "Triad",
    "pitch_classes", "seventh_names", "seventh_signs", "signs_again",
]
