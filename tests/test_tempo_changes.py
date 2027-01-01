"""A song that changes its tempo is counted right on both sides (Cycle 391)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from app import score_api
from app.score_api import score_evidence_warnings
from app.stops import Joined
from app.tempo_changes import SAME_CHANGE_SECONDS, stretched, tempo_changes, unstretched
from test_odd_metres import band, raw_of

BEAT = 0.5


def played(change, *, bars=40):
    """Kick, snare, other hits, notes of a song in 4/4, each moment moved by ``change``."""
    kicks, snares, others, notes = band(4, bars=bars)
    moved = lambda times: [float(change(at)) for at in times]  # noqa: E731
    return moved(kicks), moved(snares), moved(others), [(float(change(a)), float(change(b)), *rest) for a, b, *rest in notes]


def voices(song):
    kicks, snares, others, notes = song
    return [kicks, snares, others, [note[0] for note in notes if note[2] < 50], [note[0] for note in notes]]


def jump(at, speed):
    return lambda seconds: seconds if seconds < at else at + (seconds - at) / speed


def slide(start, end, speed):
    """The song gets ``speed`` times as fast between two moments."""
    at = np.arange(0.0, 200.0, 0.01)
    real = np.concatenate([[0.0], np.cumsum(0.01 / np.interp(at[:-1], [start, end], [1.0, speed]))])
    return lambda seconds: np.interp(seconds, at, real)


@pytest.mark.parametrize("speed", [0.8, 0.93, 1.06, 1.2])
def test_a_jump_is_found_at_its_bar(speed: float) -> None:
    (found,) = tempo_changes(voices(played(jump(40.0, speed))))
    assert found[0] == pytest.approx(40.0, abs=0.6) and found[1] == pytest.approx(speed, rel=0.012)
    # What matters is that the beat after it stays in its row.
    assert abs((found[0] - 40.0) * (1 - speed)) < 0.06


@pytest.mark.parametrize("speed", [0.9, 1.1])
def test_a_slow_change_is_given_in_steps(speed: float) -> None:
    found = tempo_changes(voices(played(slide(32.0, 46.0, speed))))
    assert len(found) == 8 and found[-1][1] == pytest.approx(speed, rel=0.015)
    assert all(b[0] - a[0] < SAME_CHANGE_SECONDS for a, b in zip(found, found[1:]))
    beats = np.array([slide(32.0, 46.0, speed)(beat * BEAT) for beat in range(156)])
    steps = np.diff(stretched(beats, found))
    assert np.abs(steps / BEAT - 1).max() < 0.05


def test_a_song_at_one_tempo_has_no_change() -> None:
    assert tempo_changes(voices(played(lambda seconds: seconds))) == ()
    assert tempo_changes(voices(played(jump(8.0, 1.2), bars=12))) == ()  # too short to tell
    assert tempo_changes([]) == () and tempo_changes([[], [1.0]]) == ()


def test_time_goes_there_and_back() -> None:
    changes = ((10.0, 1.25), (30.0, 0.8))
    for seconds in (-1.0, 0.0, 9.0, 10.0, 20.0, 30.0, 55.0):
        assert unstretched(stretched(seconds, changes), changes) == pytest.approx(seconds)
    assert stretched(20.0, changes) == pytest.approx(22.5) and stretched(5.0, ()) == 5.0
    joined = Joined([(12.0, 15.0, 0.5)], changes)  # the silence is meant at the tempo of the start
    for seconds in (3.0, 11.0, 12.5, 20.0, 40.0):
        assert joined.opened(joined.closed(seconds)) == pytest.approx(seconds)
    assert joined.goes_on_at == [pytest.approx(14.0)] and Joined(*joined.made).made == joined.made
    assert not joined.like(Joined([(12.0, 15.0, 0.5)]), 2.0) and joined.with_bars(2.0, full=True).changes == joined.changes


def test_the_strength_of_attacks_is_stretched_too() -> None:
    strength = np.zeros(400, dtype=np.float32)
    strength[[100, 300]] = 1.0
    moved = Joined(changes=((20.0, 2.0),)).envelope(strength, 0.1)
    assert len(moved) == 599 and moved[100] == 1.0 and moved[400] == 1.0 and moved.dtype == strength.dtype


def test_the_score_follows_it(monkeypatch) -> None:
    change = jump(40.0, 1.2)
    raw = raw_of(*played(change))
    timing = {"tempoBpm": 120.0, "tempoStable": False, "beatsSeconds": [number * BEAT for number in range(145)]}
    monkeypatch.setattr(score_api, "timing_through_stops", lambda _job, _settings, joined: {
        "tempoBpm": 120.0, "beatsSeconds": [number * BEAT for number in range(159)]
    })
    monkeypatch.setattr(score_api, "timing_the_drums_support", lambda _job, _settings, timing, **_more: dict(timing))
    monkeypatch.setattr(score_api, "timing_that_runs_evenly", lambda _job, _settings, timing, *_more, **_others: dict(timing))
    found = score_api.score_timing("job", SimpleNamespace(exports_dir="nowhere"), {}, timing, raw)
    grid = score_api.score_beat_grid({"timing": found}, raw, beats_per_measure=4)
    for bar in range(1, 39):
        assert min(abs(grid.seconds_at(4 * number) - change(bar * 4 * BEAT)) for number in range(42)) < 0.06
    assert grid.mode == "following" and score_api._tempo_changes_at(found) == [pytest.approx(40.0, abs=0.6)]


def test_a_note_names_the_place() -> None:
    evidence = {
        "tempoConfidence": 0.9, "meterConfidence": None, "tempoStable": False, "meterSource": "drums-and-bass",
        "tempoChangesAt": [61.0, 130.0], "beatsHalved": False, "percussionEventCount": 300, "beatsPerMeasure": 4, "compound": False,
        "beatGrid": SimpleNamespace(tempo_bpm=112.0, mode="following", bar_phase_source="drums", short_found=False),
    }
    warnings = score_evidence_warnings({"warnings": [], "measures": [{}]}, evidence)
    assert any("changes its tempo near 1:01, 2:10" in warning for warning in warnings)
    assert not any("tempo moves" in warning for warning in warnings)
    timing = {"joinedBy": ((), ((61.0, 1.02), (63.0, 1.04), (65.0, 1.06), (130.0, 0.9)))}
    assert score_api._tempo_changes_at(timing) == [61.0, 130.0] and score_api._tempo_changes_at({}) == []
