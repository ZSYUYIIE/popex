"""Bars of three quarter beats whose notes fall in two groups are written in 6/8 (Cycle 186)."""

from __future__ import annotations

import pytest

from app import score_api
from app.six_eight import eighth_counts, six_eight_start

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


def lines(grid: object) -> list[float]:
    return [(time - 1.0) / QUARTER * 2 % 6 for time in grid.times[3:-3:3]]  # in eighths of the bar


def test_notes_in_two_groups_are_written_in_six_eight() -> None:
    meter, compound, grid = written(song(ROCKING))
    assert (meter, compound) == (3, "quarter")
    assert all(min(line, 6 - line) < 0.2 or abs(line - 3) < 0.2 for line in lines(grid))


@pytest.mark.parametrize("pattern", [WALTZ, FLOWING_WALTZ, HALVES])
def test_a_waltz_stays_in_three_four(pattern: tuple) -> None:
    raw = song(pattern)
    places = [((event["startSeconds"] - 1.0) / QUARTER, event["midiNote"]) for event in raw["pitchedNoteEvents"]]
    assert not six_eight_start(places)[1]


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
    assert score_api._bars_in_six_eight({"timing": timing}, raw, 3, "drums-and-bass") == (None, False)  # drums know better


def test_what_the_musician_says_decides() -> None:
    assert written(song(ROCKING), {"score_meter_request": "3/4"})[:2] == (3, None)
    raw = song(ROCKING)
    timing = {"tempoBpm": 100.0, "tempoSource": "musician", "beatsSeconds": [1.0 + beat * QUARTER for beat in range(72)]}
    assert score_api._bars_in_six_eight({"timing": timing}, raw, 3, "notes") == (None, False)  # they counted these beats
    # A bar line they set may lie between two quarter notes.
    line = 1.0 + 6 * QUARTER + 1.5 * QUARTER
    moved, _simple = score_api._bars_in_six_eight({"timing": {**timing, "tempoSource": None, "barLineSeconds": line}}, raw, 3, "notes")
    assert moved.bar_phase_source == "musician" and min(abs(time - line) for time in moved.times[::3]) < 0.03


def test_the_bars_may_start_an_eighth_away() -> None:
    places = [(bar * 3 + eighth / 2, 40 if low else 64) for bar in range(24) for low, group in ((True, (0, 3)), (False, ROCKING[1])) for eighth in group]
    assert six_eight_start(places) == (0, True)
    assert six_eight_start([(beat + 0.5, midi) for beat, midi in places]) == (1, True)
    assert six_eight_start([(beat + 1.0, midi) for beat, midi in places]) == (2, True)
    assert six_eight_start([(beat + 1.5, midi) for beat, midi in places]) == (0, True)  # both groups are alike


def test_little_says_nothing() -> None:
    assert six_eight_start([]) == (0, None)
    assert six_eight_start([(eighth / 2, 40) for eighth in (0, 1, 3, 5)] * 3) == (0, None)
    assert eighth_counts([(0.2, 60), (1.5, 40), (2.0, 60)]).tolist() == [[0, 0, 0, 1, 1, 0], [0, 0, 0, 1, 0, 0]]
