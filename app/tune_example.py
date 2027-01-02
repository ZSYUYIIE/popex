"""The rest of the tune, found by the sound of one phrase that the musician points out.

Where two instruments could both play the tune, :mod:`app.melody_line` sometimes follows
the wrong one all through a song. A phrase of a few bars settles it: the notes the musician
chose are the tune, the others that sound with them are not. How those two kinds of notes
sound (:mod:`app.note_tones`) and where they lie is carried to all other notes, and the
trees of the melody then weigh it with the notes around. See docs/melody-line.md.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any

import numpy as np

from app import melody_line
from app.melody_line import Note, first_tune_signs, likeliest_line, second_tune_signs
from app.note_tones import TONE_COUNT, note_tones
from app.score_corrections import lines_by_hand
from app.small_trees import probabilities

#: Fewer notes than this, on either side, do not show how the tune sounds.
FEWEST_CHOSEN, FEWEST_OTHERS = 4, 4
_LOWEST_MIDI = 43  # G2, as for the melody of a full mix
_EVEN, _ROUNDS = 3.0, 25  # how little the few examples are trusted, and steps enough to settle
_WEIGHT = 0.5  # of the likeness at each further look, which has already seen the one before
_TRUST, _NO_TRUST = 3.0, 0.5  # log odds for a tune that had the whole phrase right, and from how right a phrase it counts
_LOOKS = ("together", "again", "again")
_KNOWN = 0.98
_ASIDE_SECONDS = 0.05


TUNE_LINE, REST_LINE, BASS_LINE = "mix_melody", "mix_chords", "mix_bass"


class TuneExampleError(ValueError):
    """The chosen notes do not show what the tune sounds like."""


def moves_to_the_tune(
    document: Mapping[str, Any],
    corrected: Mapping[str, Any],
    operations: Sequence[Mapping[str, Any]],
    note_ids: Collection[str],
    listen: Callable[[], tuple[np.ndarray, float]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The corrections that put the chosen notes, and then the rest of the tune, in the melody.

    ``document`` is the draft and ``corrected`` the same with ``operations``. ``listen`` returns the audio in standard
    tuning and how many seconds of the recording one of its seconds is. What the musician wrote or moved to
    another line stays there.
    """
    heard = [note for measure in corrected["measures"] for note in measure["notes"]]
    if not {TUNE_LINE, REST_LINE} & {note["sourceKind"] for note in heard}:
        raise TuneExampleError("Only a draft of the whole mix has a melody that can be found by its sound.")
    place = {note["id"]: index for index, note in enumerate(heard)}
    if not set(note_ids) <= set(place):
        raise TuneExampleError("One of the notes is not in this score.")
    chosen = {place[name] for name in note_ids}
    moved = lines_by_hand(document, operations)
    drafted = {note["id"]: note["sourceKind"] for measure in document["measures"] for note in measure["notes"]}
    drafted.update({name: line for name, (line, found) in moved.items() if found})
    decided = {index for index, note in enumerate(heard) if note.get("added") or not moved.get(note["id"], ("", True))[1]}
    written = lambda line: {index for index, note in enumerate(heard) if note["sourceKind"] == line}  # noqa: E731
    audio, pace = listen()
    line = set(rest_of_the_tune(
        audio,
        [(note["startSeconds"] / pace, note["endSeconds"] / pace, note["midiNote"], note["confidence"]) for note in heard],
        chosen,
        never=written(BASS_LINE) | (decided - written(TUNE_LINE)),
        always=decided & written(TUNE_LINE),
        before={index for index, note in enumerate(heard) if drafted.get(note["id"]) == TUNE_LINE},
    ))

    def to(name: str, those: Collection[int]) -> list[dict[str, Any]]:
        return [{"op": "set_line", "target": {"noteId": heard[index]["id"]}, "line": name} for index in sorted(those)]

    now = written(TUNE_LINE)
    return to(TUNE_LINE, chosen - now), [*to(TUNE_LINE, line - now - chosen), *to(REST_LINE, now - line)]


def rest_of_the_tune(
    audio: np.ndarray,
    notes: Sequence[Note],
    chosen: Collection[int],
    *,
    never: Collection[int] = (),
    always: Collection[int] = (),
    before: Collection[int] = (),
) -> list[int]:
    """Which ``notes`` are the tune when those ``chosen`` are, in time order.

    ``audio`` is mono at 22,050 Hz in standard tuning. Notes that are ``never`` the tune and those that
    ``always`` are stay so. The tune as it was written ``before`` counts as far as it was right in the phrase.
    """
    picked, out, kept, written = set(chosen), set(never) - set(chosen), set(always) | set(chosen), set(before)
    if len(picked) < FEWEST_CHOSEN:
        raise TuneExampleError(f"Choose at least {FEWEST_CHOSEN} notes of the melody.")
    candidates = [
        index for index, note in enumerate(notes)
        if index in kept or (note[2] >= _LOWEST_MIDI and index not in out)
    ]
    first, last = min(notes[index][0] for index in picked), max(notes[index][0] for index in picked)
    place = np.array([index in picked for index in candidates])
    inside = np.array([first - _ASIDE_SECONDS <= notes[index][0] <= last + _ASIDE_SECONDS for index in candidates])
    if (inside & ~place).sum() < FEWEST_OTHERS:
        raise TuneExampleError("Choose a phrase that other notes sound with, so that the two can be told apart.")
    tones = note_tones(audio, notes)
    like = _likeness(notes, candidates, tones, place, inside)
    like = like + _trust(np.array([index in written for index in candidates]), place, inside)
    known = np.array([index in kept for index in candidates])

    def settled(chances: np.ndarray) -> np.ndarray:
        return np.where(known, _KNOWN, np.where(inside, 1 - _KNOWN, chances))

    model = melody_line._model()
    signs = first_tune_signs(notes, candidates, {}, tones, _LOWEST_MIDI)
    chances = _moved(probabilities(model["alone"], signs), like)
    for look in _LOOKS:
        seen = second_tune_signs(notes, candidates, tones, signs, settled(chances))
        chances = _moved(probabilities(model[look], seen), _WEIGHT * like)
    line = set(likeliest_line(notes, candidates, settled(chances))) | kept
    return sorted(line, key=lambda index: notes[index][:3])


def _trust(before: np.ndarray, of_tune: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Log odds for the tune as it was written, as far as it was right in the phrase."""
    there, right = (before & known).sum(), (before & known & of_tune).sum()
    agreed = 2 * right / (there + of_tune.sum())
    return _TRUST * max(0.0, agreed - _NO_TRUST) / (1 - _NO_TRUST) * np.where(before, 1.0, -1.0)


def _moved(chances: np.ndarray, odds: np.ndarray) -> np.ndarray:
    sure = np.clip(chances, 1e-4, 1 - 1e-4)
    return 1 / (1 + np.exp(-np.log(sure / (1 - sure)) - odds))


def _likeness(
    notes: Sequence[Note], candidates: Sequence[int], tones: np.ndarray, of_tune: np.ndarray, known: np.ndarray
) -> np.ndarray:
    """Log odds that each candidate belongs with the chosen notes, by its tone and height: a small logistic regression."""
    heights = np.array([[notes[index][2] / 12] for index in candidates])
    signs = np.hstack([tones[list(candidates)][:, :TONE_COUNT], heights]).astype(float)
    signs = np.hstack([(signs - signs.mean(axis=0)) / (signs.std(axis=0) + 1e-3), np.ones((len(signs), 1))])
    shown, answer = signs[known], of_tune[known].astype(float)
    share = np.where(answer > 0, 0.5 / answer.sum(), 0.5 / (1 - answer).sum()) * len(answer)
    even = np.eye(signs.shape[1]) * _EVEN
    even[-1, -1] = 0.01
    weights = np.zeros(signs.shape[1])
    for _ in range(_ROUNDS):
        odds = np.clip(shown @ weights, -30, 30)
        chance = 1 / (1 + np.exp(-odds))
        slope = shown.T @ (share * (chance - answer)) + even @ weights
        bend = (shown * (share * chance * (1 - chance))[:, None]).T @ shown + even
        weights -= np.linalg.solve(bend, slope)
    return signs @ weights


__all__ = ["FEWEST_CHOSEN", "FEWEST_OTHERS", "TUNE_LINE", "TuneExampleError", "moves_to_the_tune", "rest_of_the_tune"]
