"""What stands wide in a stereo recording is heard as well as what stands in the middle (Cycle 176)."""

from __future__ import annotations

import numpy as np
import pytest

from app import both_sides
from app.both_sides import one_channel

RATE = 22050


def tone(pitch: float, seconds: float = 6.0, phase: float = 0.0) -> np.ndarray:
    return np.sin(2 * np.pi * pitch * np.arange(int(RATE * seconds)) / RATE + phase).astype(np.float32)


def level(audio: np.ndarray, pitch: float) -> float:
    """How loud one pitch is, away from the ends."""
    middle = audio[RATE : 5 * RATE]
    return float(2 * abs(np.mean(middle * np.exp(-2j * np.pi * pitch * np.arange(len(middle)) / RATE))))


def test_a_wide_sound_keeps_its_loudness_and_the_middle_stays() -> None:
    middle, wide = 0.4 * tone(196), 0.1 * tone(880)
    samples = np.stack([middle + wide, middle - wide], axis=1)
    assert level(samples.mean(axis=1), 880) < 0.001  # added up, it is gone
    heard = one_channel(samples, RATE)
    assert heard.shape == (len(samples),) and heard.dtype == samples.dtype
    assert level(heard, 880) == pytest.approx(0.1, abs=0.005)
    assert level(heard, 196) == pytest.approx(0.4, abs=0.005)


def test_a_loud_synthesizer_of_two_opposite_sides_does_not_drown_the_rest() -> None:
    middle, pad = 0.1 * tone(196), 0.5 * tone(880)
    samples = np.stack([middle + pad, middle - pad], axis=1)
    assert np.array_equal(one_channel(samples, RATE), samples.mean(axis=1))


@pytest.mark.parametrize("kind", ["one channel", "both sides alike", "one side only", "very short", "six channels", "empty"])
def test_where_nothing_is_lost_the_plain_mean_stays(kind: str) -> None:
    sound = 0.3 * tone(330)
    samples = {
        "one channel": sound[:, None],
        "both sides alike": np.stack([sound, sound], axis=1),
        "one side only": np.stack([sound, 0 * sound], axis=1),
        "very short": np.stack([sound, -sound], axis=1)[:900],
        "six channels": np.stack([sound] * 6, axis=1),
        "empty": np.zeros((0, 2), np.float32),
    }[kind]
    if len(samples):
        assert np.array_equal(one_channel(samples, RATE), samples.mean(axis=1))
    else:
        with np.errstate(all="ignore"):
            assert one_channel(samples, RATE).shape == (0,)


def test_the_blocks_a_long_recording_is_heard_in_leave_no_seam(monkeypatch: pytest.MonkeyPatch) -> None:
    rng = np.random.default_rng(3)
    sides = 0.1 * rng.standard_normal((RATE * 6, 2)).astype(np.float32) + 0.2 * tone(196)[:, None]
    sides[:, 0] += 0.1 * tone(880)
    sides[:, 1] -= 0.1 * tone(880)
    whole = one_channel(sides, RATE)
    monkeypatch.setattr(both_sides, "_BLOCK_FRAMES", 40)
    assert np.abs(one_channel(sides, RATE) - whole).max() < 1e-4
