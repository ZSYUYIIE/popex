"""Songs for training and measuring are finished as in a studio (Cycle 235)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import studio  # noqa: E402

RATE = 22_050


def notes() -> np.ndarray:
    """A short note every second for eight seconds, each after half a second of silence."""
    time = np.arange(8 * RATE) / RATE
    return np.where(time % 1 >= 0.5, np.sin(2 * np.pi * 440 * time) * np.exp(-8 * (time % 1 - 0.5)), 0.0)


@pytest.mark.parametrize("seed", range(6))
def test_a_finished_note_starts_where_it_was_played(seed: int) -> None:
    desk = np.random.default_rng(seed)
    done = studio.master(studio.part(notes(), RATE, desk), RATE, desk)
    assert len(done) == 8 * RATE and np.isfinite(done).all() and np.abs(done).max() < 1.0
    level = np.sqrt(np.mean(done.reshape(-1, RATE // 50) ** 2, axis=1))  # every 20 ms
    for second in range(1, 8):
        place = 50 * second + 25
        assert level[place : place + 2].max() > 1.5 * level[place - 3 : place - 1].max()


def test_the_same_choices_give_the_same_song_and_silence_stays() -> None:
    first, second = (studio.part(notes(), RATE, np.random.default_rng(3)) for _ in range(2))
    assert np.array_equal(first, second)
    assert not studio.part(np.zeros(RATE), RATE, np.random.default_rng(3)).any()
