"""A presto in 6/8 without drums, whose eighths are too fast to be followed by themselves."""

from __future__ import annotations

import statistics

import pytest

from app import score_api
from app.beats_in_threes import more_on_thirds
from test_dotted_quarters import lively, shuffle
from test_three_or_six import FIRST, raw_of

EIGHTH = 60 / 330  # dotted quarters at 110


def written(monkeypatch: pytest.MonkeyPatch, notes: list, record: dict | None = None):
    follow = score_api.beats_of_the_notes
    dotted = {"beatsSeconds": [FIRST + 3 * beat * EIGHTH for beat in range(64)], "tempoBpm": 110.0, "tempoStable": True}
    monkeypatch.setattr(score_api, "beats_of_the_notes", lambda given, tempo=None: follow(given, tempo) if tempo else dict(dotted))
    raw = raw_of(notes, EIGHTH)
    timing = score_api.score_timing("job", None, record or {}, {"beatsSeconds": [], "tempoBpm": None}, raw)
    analysis = {"timing": timing}
    meter = score_api.score_meter(analysis, raw)
    compound = score_api.score_compound(analysis, raw, beats_per_measure=meter[0], meter_source=meter[1])
    return timing, meter, compound, score_api.score_beat_grid(analysis, raw, beats_per_measure=meter[0], compound=compound)


def test_a_presto_gets_bars_of_six_eighths(monkeypatch) -> None:
    timing, meter, compound, grid = written(monkeypatch, lively())
    assert timing["dottedBeatsTracked"] and (meter[:2], compound) == ((3, "notes"), "eighth")
    assert grid.tempo_bpm == pytest.approx(165, rel=0.02)  # quarters
    starts = grid.times[:: grid.meter]
    assert statistics.median(b - a for a, b in zip(starts, starts[1:])) == pytest.approx(6 * EIGHTH, rel=0.02)
    assert all(min(abs(start - FIRST - 6 * bar * EIGHTH) for start in starts) < 0.06 for bar in range(2, 30))


def test_a_marked_bar_line_moves_a_presto(monkeypatch) -> None:
    line = FIRST + 14 * EIGHTH
    timing, _meter, _compound, grid = written(monkeypatch, lively(), {"score_bar_line_request": line})
    assert timing["dottedBeatsTracked"] and min(abs(start - line) for start in grid.times[:: grid.meter]) < 0.06


def test_a_fast_shuffle_stays_in_four(monkeypatch) -> None:
    timing, meter, compound, _grid = written(monkeypatch, shuffle())
    assert "dottedBeatsTracked" not in timing and (meter[0], compound) == (4, None)


def test_the_first_third_has_to_be_clearer_when_fast() -> None:
    notes = [*((beat + 2 / 3, 1.0) for beat in range(60)), *((beat + 1 / 3, 1.0) for beat in range(5)), *((float(beat), 1.0) for beat in range(40))]
    assert more_on_thirds(notes, 110.0) and not more_on_thirds(notes, 110.0, fast=True)
