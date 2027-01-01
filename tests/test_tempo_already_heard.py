"""A tempo the musician gives keeps the beats PopEx found at it in songs with drums (Cycle 417)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.chosen_tempo import ChosenTempoError
from test_groove_bars import _recording

BEAT, FIRST = 60 / 100, 0.4


def drafted(tmp_path, **record):
    """The timing and the bars of a plain groove at 100 a minute whose recording is gone, so nothing can be followed anew."""
    analysis, raw = _recording("plain", per_beat=1, beat_seconds=BEAT)
    settings = SimpleNamespace(exports_dir=tmp_path)
    timing = score_api.score_timing("job", settings, record, analysis["timing"], raw)
    meter, source, _chance = score_api.score_meter({"timing": timing}, raw, record.get("score_meter_request"))
    return timing, score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=meter)


@pytest.mark.parametrize("typed", (98, 100, 103))
def test_the_tempo_it_has_already_changes_nothing(tmp_path, typed: int) -> None:
    timing, grid = drafted(tmp_path)
    assert grid.tempo_bpm == pytest.approx(100, abs=1)
    kept, bars = drafted(tmp_path, score_tempo_request=typed)
    assert kept == timing and bars.times == grid.times and bars.summary() == grid.summary()


def test_the_bar_line_still_moves(tmp_path) -> None:
    line = FIRST + 17 * BEAT
    _timing, grid = drafted(tmp_path, score_tempo_request=100, score_bar_line_request=line)
    assert min(abs(grid.seconds_at(4 * bar) - line) for bar in range(len(grid.times) // 4)) < 0.1 * BEAT


@pytest.mark.parametrize("typed", (50, 200))
def test_twice_and_half_as_fast_keep_the_beats(tmp_path, typed: int) -> None:
    timing, grid = drafted(tmp_path, score_tempo_request=typed)
    assert timing["tempoSource"] == "musician" and grid.tempo_bpm == pytest.approx(typed, rel=0.02)
    places = (np.array(grid.times[4:40]) - FIRST) / BEAT * max(1, typed / 100)
    assert np.abs(places - np.rint(places)).max() < 0.1


def test_any_other_tempo_is_followed_in_the_sound(tmp_path) -> None:
    for record in ({"score_tempo_request": 133}, {"score_tempo_request": 100, "score_meter_request": "6/8"}):
        with pytest.raises(ChosenTempoError):
            drafted(tmp_path, **record)


def test_the_first_tempo_is_not_mentioned_once_it_is_checked(tmp_path, monkeypatch) -> None:
    follow = score_api._followed_beats
    monkeypatch.setattr(score_api, "_followed_beats", lambda *given: {**follow(*given), "unplayedBpm": 75.0})
    assert "unplayedBpm" in drafted(tmp_path)[0]
    assert "unplayedBpm" not in drafted(tmp_path, score_tempo_request=100)[0]
