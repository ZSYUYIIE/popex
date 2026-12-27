"""3/4 or 6/8 without drums, and the eighths of a 6/8 the musician chose (Cycle 262)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app import score_api, three_or_six
from app.bar_path import bar_start_odds, find_bars
from app.chosen_six_eight import eighths_of_six_eight
from app.score_api import score_beat_grid, score_compound, score_evidence_warnings, score_meter
from app.score_pipeline import score_outdated_reason
from app.three_or_six import EIGHTHS, KINDS, QUARTERS, SIX_EIGHT, in_threes, three_signs

FIRST = 0.9
ROOTS = (48, 45, 41, 43)
TUNE = ((0, 2, 28), (2, 1, 26), (3, 2, 24), (5, 1, 23))  # long and short, twice to the bar: 6/8


def rocking(bars: int = 20) -> list[tuple[float, float, int, float]]:
    """A song in 6/8 in eighths: bass on the two dotted quarters, a broken chord, and a tune that rocks."""
    notes = []
    for bar in range(bars):
        root, at = ROOTS[bar % 4], 6 * bar
        notes += [(at, at + 3, root - 12, 0.9), (at + 3, at + 6, root - 5, 0.7)]
        notes += [(at + n, at + n + 1, root + (0, 7, 12)[n % 3] + 4 * (n == 2), 0.5) for n in range(6)]
        notes += [(at + a, at + a + b, root + step, 0.9) for a, b, step in TUNE]
    return sorted(notes)


def waltz(bars: int = 32, pulse: float = 1.0) -> list[tuple[float, float, int, float]]:
    """A song in 3/4, in quarters: bass on 1, chords on 2 and 3, and a tune."""
    notes = []
    for bar in range(bars):
        root, at = ROOTS[bar % 4], 3 * bar
        notes += [(at, at + 1, root - 12, 0.9)]
        notes += [(at + n, at + n + 1, root + tone, 0.5) for n in (1, 2) for tone in (4, 7, 12)]
        notes += [(at, at + 2, root + 28, 0.9), (at + 2, at + 2.5, root + 26, 0.9), (at + 2.5, at + 3, root + 24, 0.9)]
    return sorted((a / pulse, b / pulse, midi, weight) for a, b, midi, weight in notes)


def raw_of(notes: list, eighth: float) -> dict:
    keys = ("startSeconds", "endSeconds", "midiNote", "confidence")
    events = [dict(zip(keys, (FIRST + a * eighth, FIRST + b * eighth, midi, weight))) for a, b, midi, weight in notes]
    return {"pitchedNoteEvents": events, "percussionEvents": [], "warnings": []}


def kind_of(notes: list, pulses: int, bpm: float) -> str:
    return in_threes(notes, pulses, 60 / bpm, bar_start_odds(notes, pulses))[0]


def test_every_way_to_count_is_described() -> None:
    ways, signs = three_signs(rocking(), 120, 0.4, np.zeros(120))
    assert ways == [(kind, first) for kind, length in KINDS.items() for first in range(length)]
    assert signs.shape == (15, three_or_six.FEATURE_COUNT) and np.isfinite(signs).all()


@pytest.mark.parametrize(("eighths", "quarters"), ((130, 75), (160, 95), (190, 115)))
def test_six_eight_and_both_ways_to_count_a_waltz_are_told_apart(eighths: float, quarters: float) -> None:
    assert kind_of(rocking(), 120, eighths) == SIX_EIGHT
    assert kind_of(waltz(), 96, quarters) == QUARTERS
    assert kind_of(waltz(pulse=0.5), 192, 2 * quarters) == EIGHTHS


def test_a_fast_waltz_and_six_eight_are_both_likely() -> None:
    odds = bar_start_odds(waltz(), 96)
    assert in_threes(waltz(), 96, 60 / 170, odds)[1] and not in_threes(waltz(), 96, 60 / 95, odds)[1]


def test_only_the_kinds_asked_for_are_answered() -> None:
    odds = bar_start_odds(rocking(), 120)
    assert in_threes(rocking(), 120, 0.4, odds, (QUARTERS, EIGHTHS))[0] != SIX_EIGHT
    bars = find_bars(rocking(), [n * 0.4 for n in range(120)], beats=3)
    assert bars.beats_per_bar == 3 and not bars.eighths_in_threes  # the musician chose 3/4


def test_a_song_in_six_eight_is_written_in_it() -> None:
    raw = raw_of(rocking(), 60 / 130)
    analysis = {"timing": score_api.score_timing("job", None, {}, {"beatsSeconds": [], "tempoBpm": None}, raw)}
    meter, source, _chance = score_meter(analysis, raw)
    compound = score_compound(analysis, raw, beats_per_measure=meter, meter_source=source)
    grid = score_beat_grid(analysis, raw, beats_per_measure=meter, compound=compound)
    assert (meter, source, compound is not None) == (3, "notes", True)
    assert grid.tempo_bpm == pytest.approx(65, rel=0.03)  # quarters
    assert abs(grid.beat_at(FIRST) - round(grid.beat_at(FIRST) / 3) * 3) < 0.15


@pytest.mark.parametrize("eighths", (110, 150, 200, 260))
@pytest.mark.parametrize("request_", ("6/8", "12/8"))
def test_the_eighths_of_a_chosen_six_eight_are_found_at_any_speed(eighths: float, request_: str) -> None:
    raw = raw_of(rocking(32), 60 / eighths)
    record = {"score_meter_request": request_}
    analysis = {"timing": score_api.score_timing("job", None, record, {"beatsSeconds": [], "tempoBpm": None}, raw)}
    meter, source, _chance = score_meter(analysis, raw, request_)
    compound = score_compound(analysis, raw, beats_per_measure=meter, meter_source=source, request=request_)
    grid = score_beat_grid(analysis, raw, beats_per_measure=meter, compound=compound)
    assert compound == "eighth" and grid.tempo_bpm == pytest.approx(eighths / 2, rel=0.03)
    assert abs(grid.beat_at(FIRST) - round(grid.beat_at(FIRST) / 3) * 3) < 0.2


@pytest.mark.parametrize(("dotted", "way"), ((50, "eighth"), (120, "quarter")))
def test_a_typed_tempo_says_how_long_the_eighths_are(dotted: int, way: str) -> None:
    raw = raw_of(rocking(32), 20 / dotted)
    record = {"score_meter_request": "6/8", "score_tempo_request": dotted}
    timing = score_api.score_timing("job", None, record, {"beatsSeconds": [], "tempoBpm": None}, raw)
    assert timing["tempoSource"] == "musician" and timing["dottedBeat"] is True
    analysis = {"timing": timing}
    # Eighths of more than 300 a minute are not read as beats, so there the quarters are followed.
    assert score_compound(analysis, raw, beats_per_measure=3, meter_source="musician", request="6/8") == way
    grid = score_beat_grid(analysis, raw, beats_per_measure=3, compound=way)
    assert grid.tempo_bpm == pytest.approx(1.5 * dotted, rel=0.03)


def test_a_bar_line_moves_the_bars_and_not_the_metre() -> None:
    times = [FIRST + n * 0.45 for n in range(120)]
    bars = find_bars(rocking(), times, bar_line_seconds=times[20])
    assert bars.eighths_in_threes
    lines = np.array(bars.beats[bars.first_bar :: 3])
    assert np.abs(lines - times[20]).min() < 1e-6


def test_too_few_notes_say_nothing() -> None:
    assert eighths_of_six_eight(rocking(1)) is None


def test_the_musician_is_told_where_both_are_likely() -> None:
    evidence = {
        "beatsPerMeasure": 3, "compound": False, "beatGrid": None, "tempoBpm": 100.0, "meterSource": "notes", "threeOrSix": True,
        "meterConfidence": 0.9, "tempoConfidence": 0.9, "tempoStable": True, "percussionEventCount": 0,
    }  # fmt: skip
    notes = lambda **change: score_evidence_warnings({"warnings": []}, {**evidence, **change}, single_draft_part_warning=False)  # noqa: E731
    assert any("could also be half of a 6/8 bar" in note and "choose 6/8" in note for note in notes())
    assert any("may also be in 3/4" in note for note in notes(compound=True))
    for compound in (False, True):  # what they chose is not questioned
        assert not any("3/4" in note or "6/8" in note for note in notes(compound=compound, meterSource="musician"))
    assert not any("3/4" in note or "6/8 bar" in note for change in ({}, {"compound": True}) for note in notes(threeOrSix=False, **change))


def test_only_older_scores_that_may_change_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v66", "score_note_count": 400, "score_measure_count": 30, "tempo_bpm": 90.0,
        "percussion_event_count": 0, "score_chord_symbol_count": 30, "score_time_signature": "3/4",
    }  # fmt: skip
    for changed in ({}, {"score_time_signature": "6/8"}, {"score_time_signature": "12/8", "score_meter_request": "12/8"}):
        assert score_outdated_reason({**record, **changed}) == "note-metre"
    later = {**record, "score_version": "score-pipeline-" + "v68"}  # these heard most of 6/8, but not flowing quarters
    assert score_outdated_reason(later) == "note-metre"
    assert score_outdated_reason({**later, "score_time_signature": "6/8"}) is None
    assert score_outdated_reason({**later, "score_time_signature": "12/8", "score_meter_request": "12/8"}) is None
    for changed in (
        {"score_version": "score-pipeline-v72"}, {"percussion_event_count": 90},
        {"score_meter_request": "3/4"}, {"score_chord_symbol_count": 0},
        {"score_tapped_beats_request": json.dumps([n * 0.52 for n in range(40)])},
    ):  # fmt: skip
        assert score_outdated_reason({**record, **changed}) is None
    assert score_outdated_reason({**record, "score_time_signature": "4/4"}) == "free-bars"  # half a bar, a later reason


def test_the_shipped_model_is_plain_bounded_numbers() -> None:
    saved = json.loads(three_or_six._MODEL_PATH.read_text(encoding="utf-8"))
    assert saved["version"] == three_or_six.THREE_OR_SIX_VERSION and saved["features"] == three_or_six.FEATURE_COUNT
    assert three_or_six._MODEL_PATH.stat().st_size < 200_000
