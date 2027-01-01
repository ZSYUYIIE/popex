"""A few bars whose accents fall on another beat do not move the bar lines there and back."""

from __future__ import annotations

import numpy as np
import pytest

from app import bar_path

BARS = 40


def found(monkeypatch, beats: int, moved: range, by: int = 1) -> bar_path.BarPath:
    """Bars of ``beats`` steady but human beats whose accents lie ``by`` beats later in the bars ``moved``."""
    pulses = BARS * beats
    odds = np.full(pulses, -2.0)
    for bar in range(BARS):
        odds[min(pulses - 1, bar * beats + (by if bar in moved else 0))] = 1.0
    monkeypatch.setattr(bar_path, "bar_start_odds", lambda _notes, count: odds.copy() if count == pulses else np.full(count, -2.0))
    times = [0.5 * pulse + 0.01 * (pulse % 2) for pulse in range(pulses)]
    notes = [(float(pulse), pulse + 0.9, 60 + pulse % 5, 0.8) for pulse in range(pulses)]
    path = bar_path.find_bars(notes, times, beats=beats, pulses_are_beats=True)
    assert path is not None and path.beats_per_bar == beats
    return path


@pytest.mark.parametrize("beats", [3, 4])
def test_accents_against_the_bar_for_a_while_do_not_move_it(monkeypatch, beats: int) -> None:
    path = found(monkeypatch, beats, range(15, 18))
    assert path.slips == 0 and path.first_bar == 0


@pytest.mark.parametrize("beats", [3, 4])
def test_a_beat_lost_for_good_is_still_followed(monkeypatch, beats: int) -> None:
    path = found(monkeypatch, beats, range(20, BARS))
    assert path.slips == 1 and path.first_bar == 0


def test_bars_against_a_few_accents_are_less_sure(monkeypatch) -> None:
    plain, doubted = found(monkeypatch, 3, range(0)), found(monkeypatch, 3, range(15, 18))
    assert doubted.place_chance < plain.place_chance
