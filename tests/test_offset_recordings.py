"""A recording whose samples all lie beside zero is heard like any other (Cycle 282)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import media
from app.media import remove_offset

RATE = 22050


def _song(seconds: float = 3.0, level: float = 0.05) -> np.ndarray:
    time = np.arange(int(RATE * seconds)) / RATE
    return level * (np.sin(2 * np.pi * 82 * time) + np.sin(2 * np.pi * 331 * time))


def _write(path: Path, *sides: np.ndarray) -> np.ndarray:
    sf.write(path, np.stack(sides, axis=1), RATE, subtype="PCM_16")
    return sf.read(path, dtype="int16", always_2d=True)[0]


def test_an_offset_is_removed_from_each_side_by_itself(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(media, "_BLOCK_FRAMES", 1_000)
    path, song = tmp_path / "analysis.wav", _song()
    plain = _write(path, song, song)
    _write(path, song + 0.1, song - 0.3)
    assert remove_offset(path)
    after, rate = sf.read(path, dtype="int16", always_2d=True)
    assert rate == RATE and sf.info(path).subtype == "PCM_16"
    assert np.abs(after.astype(int) - plain).max() <= 2
    # Nothing is left to remove, and no working file stays behind.
    assert not remove_offset(path)
    assert [item.name for item in tmp_path.iterdir()] == ["analysis.wav"]


def test_nothing_beside_zero_is_nothing(tmp_path: Path) -> None:
    path = tmp_path / "analysis.wav"
    _write(path, np.full(RATE, 0.02))
    assert remove_offset(path)
    assert not sf.read(path, dtype="int16")[0].any()


def test_the_loudest_samples_do_not_wrap_around(tmp_path: Path) -> None:
    path = tmp_path / "analysis.wav"
    sf.write(path, np.array([-32768] * 100 + [32767] * 500, dtype=np.int16), RATE, subtype="PCM_16")
    assert remove_offset(path)
    after = sf.read(path, dtype="int16")[0]
    assert after[0] == -32768 and 0 < after[-1] < 32767


@pytest.mark.parametrize("offset", [0.0, 0.0005, -0.004])
def test_other_recordings_stay_as_they_are(tmp_path: Path, offset: float) -> None:
    path = tmp_path / "analysis.wav"
    _write(path, _song() + offset, _song())
    before = path.read_bytes()
    assert not remove_offset(path)
    assert path.read_bytes() == before


def test_a_file_that_cannot_be_read_is_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "analysis.wav"
    path.write_bytes(b"not a recording")
    assert not remove_offset(path)
    assert path.read_bytes() == b"not a recording"
