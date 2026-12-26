"""Bars of three quarter beats whose notes fall in two groups are written in 6/8 (Cycle 186)."""

from __future__ import annotations

import numpy as np
import pytest

from app import score_api
from app.six_eight import LEAN, WEIGHTS, Grouping, eighth_counts, eighths_grouped, signs

QUARTER = 0.6  # 100 per minute; a bar lasts 1.8 seconds
CHORDS = ((0, 4, 7), (9, 0, 4), (5, 9, 0), (7, 11, 2))
#: Where notes start in a bar, in eighths: low ones and higher ones.
ROCKING = (0, 3), (0, 1, 2, 3, 5)  # 6/8: two groups of three, with a pickup into the next bar
WALTZ = (0,), (0, 2, 4)
FLOWING_WALTZ = (0,), (0, 1, 2, 3, 4, 5)
HALVES = (0, 3), (0, 3)


def song(pattern: tuple[tuple[int, ...], tuple[int, ...]], bars: int = 24, late: float = 0.0) -> dict:
    notes = []
    for bar in range(bars):
        root, third, fifth = CHORDS[bar % 4]
        at = 1.0 + bar * 3 * QUARTER + late
        notes += [(at + eighth * QUARTER / 2, at + eighth * QUARTER / 2 + 0.6, 36 + root, "mix_bass") for eighth in pattern[0]]
        notes += [
            (at + eighth * QUARTER / 2, at + eighth * QUARTER / 2 + 0.25, 60 + tone, "mix_chords")
            for eighth in pattern[1] for tone in ((root, third) if eighth in (0, 3) else (fifth,))
        ]
    return {
        "pitchedNoteEvents": [
            {"id": f"p{i}", "sourceKind": kind, "startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": 0.7, "warnings": []}
            for i, (start, end, midi, kind) in enumerate(sorted(notes))
        ],
        "percussionEvents": [], "warnings": [],
    }


@pytest.fixture(autouse=True)
def tempo_as_tracked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "timing_the_drums_support", lambda _job, _settings, timing, **_kinds: dict(timing))
    monkeypatch.setattr(score_api, "beats_of_the_notes", lambda _notes, _tempo=None: None)


def written(raw: dict, record: dict | None = None, bars: int = 24, **timing: object) -> tuple[int, str | None, object]:
    beats = [1.0 + beat * QUARTER for beat in range(3 * bars)]
    tracked = {"tempoBpm": 100.0, "beatsSeconds": beats, "tempoStable": True, **timing}
    analysis = {"timing": score_api.score_timing("job", None, record or {}, tracked, raw)}
    request = (record or {}).get("score_meter_request")
    meter, source, _confidence = score_api.score_meter(analysis, raw, request)
    compound = score_api.score_compound(analysis, raw, beats_per_measure=meter, meter_source=source, request=request)
    return meter, compound, score_api.score_beat_grid(analysis, raw, beats_per_measure=meter, compound=compound)


def grouping(raw: dict, moved: float = 0.0) -> Grouping:
    """What the notes say about bars whose first beat is ``moved`` quarters before that of the song."""
    beat = lambda seconds: (seconds - 1.0) / QUARTER + moved  # noqa: E731
    notes = [(beat(e["startSeconds"]), beat(e["endSeconds"]), e["midiNote"], e["confidence"]) for e in raw["pitchedNoteEvents"]]
    return eighths_grouped(notes, 75, 60 / QUARTER)


def lines(grid: object) -> list[float]:
    return [(time - 1.0) / QUARTER * 2 % 6 for time in grid.times[3:-3:3]]  # in eighths of the bar


def test_notes_in_two_groups_are_written_in_six_eight() -> None:
    meter, compound, grid = written(song(ROCKING))
    assert (meter, compound) == (3, "quarter")
    assert all(min(line, 6 - line) < 0.2 or abs(line - 3) < 0.2 for line in lines(grid))


@pytest.mark.parametrize("pattern", [WALTZ, FLOWING_WALTZ, HALVES])
def test_a_waltz_stays_in_three_four(pattern: tuple) -> None:
    assert not grouping(song(pattern)).in_six


def test_a_waltz_is_drafted_as_before() -> None:
    meter, compound, _grid = written(song(WALTZ))
    assert (meter, compound) == (3, None)


def test_the_notes_overrule_a_bass_that_sounds_like_six_eight(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(score_api, "infer_compound", lambda *_beats, **_heard: "quarter")
    assert written(song(FLOWING_WALTZ))[:2] == (3, None)
    assert written(song(ROCKING))[:2] == (3, "quarter")
    hits = [{"timeSeconds": 1.0 + beat * QUARTER, "hits": [{"kind": "kick", "confidence": 0.9}]} for beat in range(0, 72, 3)]
    timing = {"beatsSeconds": [1.0 + beat * QUARTER for beat in range(72)]}
    raw = {**song(FLOWING_WALTZ), "percussionEvents": hits}
    assert score_api._bars_in_six_eight({"timing": timing}, raw, 3, "drums-and-bass") == (None, False, False)  # drums know better


def test_what_the_musician_says_decides() -> None:
    assert written(song(ROCKING), {"score_meter_request": "3/4"})[:2] == (3, None)
    raw = song(ROCKING)
    timing = {"tempoBpm": 100.0, "tempoSource": "musician", "beatsSeconds": [1.0 + beat * QUARTER for beat in range(72)]}
    assert score_api._bars_in_six_eight({"timing": timing}, raw, 3, "notes") == (None, False, False)  # they counted these beats
    # A bar line they set may lie between two quarter notes.
    line = 1.0 + 6 * QUARTER + 1.5 * QUARTER
    moved, _simple, _doubtful = score_api._bars_in_six_eight({"timing": {**timing, "tempoSource": None, "barLineSeconds": line}}, raw, 3, "notes")
    assert moved.bar_phase_source == "musician" and min(abs(time - line) for time in moved.times[::3]) < 0.03


def test_the_bars_may_start_an_eighth_away() -> None:
    found = [grouping(song(ROCKING), later) for later in (0, 0.5, 1.0, 1.5)]
    assert [(group.start, group.in_six) for group in found] == [(0, True), (1, True), (2, True), (0, True)]


def test_little_says_nothing() -> None:
    assert eighths_grouped([], 75, 100.0) == (0, None, False)
    assert eighths_grouped([(eighth / 2, eighth / 2 + 0.4, 40, 0.7) for eighth in (0, 1, 3, 5)] * 3, 75, 100.0) == (0, None, False)
    assert eighth_counts([(0.2, 60), (1.5, 40), (2.0, 60)]).tolist() == [[0, 0, 0, 1, 1, 0], [0, 0, 0, 1, 0, 0]]


def flowing(tune: tuple[tuple[int, int], ...], bars: int = 24) -> dict:
    """A low note on beat 1, a broken chord on every eighth, and a tune of (eighth, length)."""
    notes = []
    for bar in range(bars):
        root, third, fifth = CHORDS[bar % 4]
        played = [(0, 6, 36 + root), *((eighth, 1, 55 + (tone - 7) % 12) for eighth, tone in enumerate((root, third, fifth, third, fifth, third)))]
        played += [(eighth, length, 72 + (root, fifth, third, fifth)[(bar + i) % 4]) for i, (eighth, length) in enumerate(tune)]
        for eighth, length, midi in played:
            at = 1.0 + (6 * bar + eighth) * QUARTER / 2
            notes.append({"startSeconds": at, "endSeconds": at + length * QUARTER / 2 - 0.02, "midiNote": midi, "confidence": 0.7})
    return {"pitchedNoteEvents": [
        {**note, "id": f"p{i}", "sourceKind": "mix_chords", "warnings": []} for i, note in enumerate(notes)
    ], "percussionEvents": [], "warnings": []}


@pytest.mark.parametrize("tune", [((0, 2), (2, 1), (3, 2), (5, 1)), ((0, 3), (3, 3)), ((0, 3), (3, 2), (5, 1))])
def test_a_flowing_six_eight_is_heard_by_more_than_counts(tune: tuple) -> None:
    raw = flowing(tune)
    counts = eighth_counts([((event["startSeconds"] - 1.0) / QUARTER, event["midiNote"]) for event in raw["pitchedNoteEvents"]])
    assert signs(counts) @ np.array(WEIGHTS) + LEAN < 0  # by the counts alone it was in 3/4
    assert grouping(raw)[:2] == (0, True)
    assert written(raw)[:2] == (3, "quarter")


def test_a_flowing_waltz_with_a_tune_stays_in_three_four() -> None:
    assert written(flowing(((0, 2), (2, 2), (4, 2))))[:2] == (3, None)


def test_a_close_call_is_passed_on_to_the_review_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    tracked = {"tempoBpm": 100.0, "beatsSeconds": [1.0 + beat * QUARTER for beat in range(72)], "tempoStable": True}
    for in_six in (True, False):
        for doubtful in (True, False):
            monkeypatch.setattr(score_api, "eighths_grouped", lambda *_song: Grouping(0, in_six, doubtful))
            timing = score_api.score_timing("job", None, {}, tracked, song(ROCKING))
            assert (timing.get("threeOrSix", False), "barsInThrees" in timing) == (doubtful, in_six)
