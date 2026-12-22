"""Bars follow a tempo that moves, instead of cutting its corners (Cycle 93)."""

from __future__ import annotations

import math
import random

import numpy as np
import pytest

from app.beat_grid import _curve_at, _smooth, build_beat_grid


def played(change, count: int = 160, beat: float = 0.6) -> list[float]:
    """Beat times whose length at beat ``i`` is ``beat * (1 + change(i))``."""
    times, now = [], 0.5
    for index in range(count):
        times.append(now)
        now += beat * (1 + change(index))
    return times


def tracked(times: list[float], jitter: float = 0.02) -> list[float]:
    """What a tracker reports: each beat a little early or late."""
    noise = random.Random(5)
    return [time + noise.gauss(0, jitter) for time in times]


@pytest.mark.parametrize(
    "change",
    [
        lambda i: 0.04 * math.sin(2 * math.pi * i / 28),  # breathing with the phrase
        lambda i: 0.08 * math.sin(2 * math.pi * i / 32),
        lambda i: 0.3 * max(0, i - 140) / 20,  # slowing down at the end
        lambda i: 0.1 if i < 80 else 0.0,  # a faster second half
    ],
)
def test_the_grid_stays_with_a_tempo_that_moves(change) -> None:
    times = played(change)
    grid, mode = _smooth(tracked(times))
    assert mode == "following"
    errors = np.abs(np.array(grid) - np.array(times))
    assert np.sqrt(np.mean(errors**2)) < 0.015  # below the tracker's own 20 ms
    assert np.percentile(errors, 95) < 0.03


def test_a_steady_recording_still_gets_one_straight_line() -> None:
    times = played(lambda _i: 0.0)
    grid, mode = _smooth(tracked(times, 0.015))
    assert mode == "steady"
    steps = np.diff(grid)
    assert np.ptp(steps) < 1e-9 and np.abs(np.array(grid) - np.array(times)).max() < 0.01


def test_the_curve_is_the_least_squares_parabola() -> None:
    offsets = [-3, -2, -1, 0, 1, 2, 3, 4]
    values = [700.2, 700.9, 701.4, 702.1, 702.5, 703.3, 703.7, 704.6]
    assert _curve_at(offsets, values) == pytest.approx(np.polyval(np.polyfit(offsets, values, 2), 0), abs=1e-9)
    assert _curve_at([0, 1, 2], [1.0, 2.0, 3.0]) == pytest.approx(1.0)  # too few beats for a curve


def test_bar_lines_follow_the_player() -> None:
    times = played(lambda i: 0.05 * math.sin(2 * math.pi * i / 28))
    grid = build_beat_grid(tracked(times), meter=4, end_seconds=times[-1])
    assert grid is not None and grid.mode == "following"
    nearest = [min(abs(line - time) for line in grid.times) for time in times]
    assert max(nearest[4:-4]) < 0.04
