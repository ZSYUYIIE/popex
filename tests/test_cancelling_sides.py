from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app.media import turn_cancelling_side

RATE = 22050


def _music(seconds: float = 2.0) -> tuple[np.ndarray, np.ndarray]:
    time = np.arange(int(RATE * seconds)) / RATE
    middle = 0.4 * np.sin(2 * np.pi * 220 * time) + 0.2 * np.sin(2 * np.pi * 330 * time)
    wide = 0.1 * np.sin(2 * np.pi * 554 * time)
    return middle + wide, middle - wide


def _write(path: Path, *sides: np.ndarray) -> np.ndarray:
    sf.write(path, np.stack(sides, axis=1), RATE, subtype="PCM_16")
    return sf.read(path, dtype="int16", always_2d=True)[0]


def test_a_side_recorded_upside_down_is_turned(tmp_path: Path):
    left, right = _music()
    path = tmp_path / "analysis.wav"
    before = _write(path, left, -right)
    assert turn_cancelling_side(path)
    after, rate = sf.read(path, dtype="int16", always_2d=True)
    assert rate == RATE and sf.info(path).subtype == "PCM_16"
    assert np.array_equal(after[:, 0], before[:, 0]) and np.array_equal(after[:, 1], -before[:, 1])
    # Nothing is left to turn, and no working file stays behind.
    assert not turn_cancelling_side(path)
    assert [item.name for item in tmp_path.iterdir()] == ["analysis.wav"]


def test_the_quietest_sample_does_not_wrap_around(tmp_path: Path):
    path = tmp_path / "analysis.wav"
    sf.write(path, np.array([[32767, -32768]] * 1000, dtype=np.int16), RATE, subtype="PCM_16")
    assert turn_cancelling_side(path)
    assert sf.read(path, dtype="int16")[0].min() == 32767


@pytest.mark.parametrize("sides", ["ordinary", "one side only", "unrelated", "mono", "silent"])
def test_other_recordings_stay_as_they_are(tmp_path: Path, sides: str):
    left, right = _music()
    noise = np.random.default_rng(3).normal(0, 0.1, (2, len(left)))
    path = tmp_path / "analysis.wav"
    _write(
        path,
        *{
            "ordinary": (left, right),
            "one side only": (left, 0 * right),
            "unrelated": tuple(noise),
            "mono": (left,),
            "silent": (0 * left, 0 * left),
        }[sides],
    )
    before = path.read_bytes()
    assert not turn_cancelling_side(path)
    assert path.read_bytes() == before


def test_a_file_that_cannot_be_read_is_left_to_the_analysis(tmp_path: Path):
    path = tmp_path / "analysis.wav"
    path.write_bytes(b"RIFFsynthetic wav")
    assert not turn_cancelling_side(path)
    assert path.read_bytes() == b"RIFFsynthetic wav"
