"""Half bars are found without drums, with the help of music that comes again (Cycle 310)."""

from __future__ import annotations

import json
import random

import numpy as np
import pytest

from app import score_api
from app.bar_path import find_bars
from app.repeats import bars_that_repeat, find_repeats
from app.score_api import score_beat_grid, score_evidence_warnings
from app.score_pipeline import score_outdated_reason
from test_note_metre import recording

A, B, C = ((48, 45, 41, 43), (41, 43, 40, 45), (45, 41, 48, 43))  # the lowest notes of four bars
FORM = (A, B, C, A, B, C)  # each played twice: 48 bars


def song(half: int | None = None, *, eighths: int = 1, seed: int = 310):
    """A song in 4/4 of three parts that all come again, with half a bar as bar ``half``: notes in pulses, bar starts."""
    pick = random.Random(seed)
    tunes = {part: [[pick.choice((0, 2, 4, 7, 9, 12)) for _ in range(4)] for _ in range(8)] for part in (A, B, C)}
    notes, starts, at = [], [], 0.0
    for bar in range(48):
        part, inside = FORM[bar // 8], bar % 8
        root, beats = part[inside % 4], 2 if bar == half else 4
        starts.append(round(at * eighths))
        notes += [(at, at + beats * 0.95, root - 12, 0.8), *((at, at + 0.45, root + tone, 0.6) for tone in (12, 16, 19))]
        notes += [(at + beat, at + beat + 0.9, 72 + tunes[part][inside][beat], 0.8) for beat in range(beats)]
        # Struck between the beats, so that the pulse is clear.
        notes += [(at + beat + 0.5, at + beat + 0.95, root + tone, 0.5) for beat in range(beats) for tone in (12, 16, 19)]
        notes += [(at + beat, at + beat + 0.45, root + tone, 0.5) for beat in range(1, beats) for tone in (12, 16, 19)]
        at += beats
    return [(a * eighths, b * eighths, midi, weight) for a, b, midi, weight in notes], starts, round(at * eighths)


def test_every_beat_finds_the_place_where_its_music_comes_again() -> None:
    notes, starts, beats = song()
    repeats = find_repeats(notes, beats)
    assert repeats.other[40] == 40 + 96 and repeats.other[140] == 140 - 96
    assert repeats.sure.min() >= 0.0 and repeats.sure.max() == 1.0
    assert repeats.agreement(starts) == pytest.approx(repeats.sure.sum())
    # Half a bar in the first verse puts the second one elsewhere.
    wrong = [start if start < 40 else start + 2 for start in starts]
    assert repeats.agreement(wrong) < repeats.agreement(starts) - 50


def test_music_that_never_comes_again_says_nothing() -> None:
    pick = random.Random(1)
    notes = [(beat, beat + 1, pick.randrange(40, 80), 0.8) for beat in range(200)]
    repeats = find_repeats(notes, 200)
    assert repeats.sure.mean() < 0.1
    odds = np.zeros(200)
    assert bars_that_repeat([0, 4, 8], odds, {4: 0.0, 2: 9.0}, find_repeats([], 200)) == [0, 4, 8]


def test_the_repeats_move_a_half_bar_that_the_beats_put_elsewhere() -> None:
    _notes, starts, beats = song(20)
    odds = np.full(beats, -1.0)
    odds[starts] = 0.2  # hardly any evidence for the bars themselves
    placed = [*range(0, 88, 4), *range(86, beats, 4)]
    steps = {4: 0.0, 2: 9.0}
    assert bars_that_repeat(placed, odds, steps, find_repeats(_notes, beats)) == starts


@pytest.mark.parametrize("eighths", [1, 2])
@pytest.mark.parametrize("half", [14, 23, 31])
def test_half_a_bar_is_found_without_drums(eighths: int, half: int) -> None:
    notes, starts, pulses = song(half, eighths=eighths)
    times = [index * 0.6 / eighths for index in range(pulses)]
    bars = find_bars(notes, times, beats=4, half_bars=True)
    assert bars.halved == (eighths == 2) and bars.slips == 0
    beat = bars.half_bars[0]
    assert len(bars.half_bars) == 1 and bars.beats[beat] == pytest.approx(times[starts[half]])
    assert bars.beats[beat + 2] == pytest.approx(times[starts[half + 1]])
    # Only when asked, and only in bars of four.
    assert find_bars(notes, times, beats=4).half_bars == ()
    assert find_bars(notes, times, beats=3, half_bars=True).half_bars == ()


@pytest.mark.parametrize("seed", range(4))
def test_a_song_without_one_keeps_its_bars(seed: int) -> None:
    notes, _starts, pulses = song(seed=seed)
    bars = find_bars(notes, [index * 0.6 for index in range(pulses)], beats=4, half_bars=True)
    assert bars.half_bars == () and bars.slips == 0


def test_half_a_bar_at_the_very_start_or_end_is_not_written() -> None:
    for half in (1, 46):
        notes, _starts, pulses = song(half)
        assert find_bars(notes, [index * 0.6 for index in range(pulses)], beats=4, half_bars=True).half_bars == ()


def _grid(half: int | None, **timing):
    notes, starts, pulses = song(half)
    analysis, raw = recording(notes, pulses, 100.0)
    analysis["timing"].update(timing)
    at = lambda bar: analysis["timing"]["beatsSeconds"][starts[bar]]  # noqa: E731
    return score_beat_grid(analysis, raw, beats_per_measure=4), at


def test_the_draft_writes_it_and_every_bar_after_it_starts_on_beat_one() -> None:
    grid, at = _grid(22)
    assert grid.short == {22: 2} and grid.short_found
    for bar in range(48):
        assert grid.seconds_at(bar * 4) == pytest.approx(at(bar), abs=0.03)
    evidence = {
        "meterSource": "notes", "beatsPerMeasure": 4, "tempoBpm": 100.0, "tempoConfidence": 0.9, "meterConfidence": 0.9,
        "tempoStable": True, "percussionEventCount": 0, "beatGrid": grid, "beatsHalved": False, "compound": False,
    }  # fmt: skip
    measures = [{"beats": 2} if bar == 22 else {} for bar in range(48)]
    assert any(text.startswith("Bar 23 has 2 beats") for text in score_evidence_warnings({"warnings": [], "measures": measures}, evidence))


def test_what_the_musician_decided_comes_first() -> None:
    whole, _at = _grid(22, shortBars=[])
    assert whole.short == {} and not whole.short_found
    _found, at = _grid(22)
    marked, _at = _grid(22, shortBars=[{"seconds": at(22), "beats": 2}])
    assert marked.short == {22: 2} and not marked.short_found
    elsewhere, _at = _grid(22, shortBars=[{"seconds": at(30), "beats": 2}])
    assert elsewhere.short == {30: 2}  # the list decides, not what would be found
    # Bar lines moved by one beat take the found bar along.
    beat = 0.6
    moved, _at = _grid(22, barLineSeconds=at(30) + beat)
    assert list(moved.short.values()) == [2] and moved.bar_phase_source == "musician"
    lines = [moved.seconds_at(bar * 4) for bar in range(46)]
    assert min(abs(line - at(30) - beat) for line in lines) < 0.05
    [bar] = moved.short
    assert moved.seconds_at(bar * 4) == pytest.approx(at(22) + beat, abs=0.05)


@pytest.mark.parametrize(("listed", "asked"), [(None, True), ([], False), ([{"seconds": 9.0, "beats": 2}], True)])
def test_the_beats_around_a_listed_half_bar_are_not_taken_for_lost(listed, asked: bool, monkeypatch) -> None:
    seen = []
    monkeypatch.setattr(score_api, "find_bars", lambda *_notes, half_bars, **_choices: seen.append(half_bars))
    _grid(22, shortBars=listed)
    assert seen == [asked]


def test_only_older_scores_in_four_without_drums_are_flagged_for_it() -> None:
    record = {
        "score_version": "score-pipeline-" + "v70", "score_note_count": 400, "score_measure_count": 40, "tempo_bpm": 90.0,
        "percussion_event_count": 0, "score_time_signature": "4/4", "score_chord_symbol_count": 30,
    }  # fmt: skip
    assert score_outdated_reason(record) == "free-bars"
    for changed in (
        {"score_version": "score-pipeline-v72"}, {"percussion_event_count": 90}, {"score_time_signature": "3/4"},
        {"score_measure_count": 8}, {"score_note_count": 5},
        {"score_short_bars_request": json.dumps({"bars": [], "barLine": None})},
        {"score_tapped_beats_request": json.dumps([n * 0.52 for n in range(40)])},
    ):  # fmt: skip
        assert score_outdated_reason({**record, **changed}) is None, changed
