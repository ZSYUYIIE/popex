"""The songs PopEx learns from can be mixed as a band is, every part about as loud as the others (Cycle 228)."""

from __future__ import annotations

from pathlib import Path
import random
import sys

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import train_melody_line as songs  # noqa: E402

RATE = 8_000
LEVELS = {0: (0.5, 200), 2: (0.02, 900), 9: (0.001, 2_000)}  # channel: how loud the soundfont plays it, and its pitch


def _play(events, _soundfont, folder: Path) -> Path:
    """Stands in for the synthesizer: a steady tone for every channel, some of them faint."""
    time = np.arange(RATE * 2) / RATE
    channels = {message[0] & 0x0F for _time, message in events}
    sound = sum(LEVELS[channel][0] * np.sin(2 * np.pi * LEVELS[channel][1] * time) for channel in channels)
    sf.write(folder / "song.wav", np.stack([sound, sound], axis=1), RATE, subtype="FLOAT")
    return folder / "song.wav"


@pytest.mark.parametrize("louder", [0.0, 5.0])
def test_every_part_is_about_as_loud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, louder: float) -> None:
    monkeypatch.setattr(songs, "play", _play)
    monkeypatch.setattr(songs, "SECONDS", 2)
    events = [(0.0, bytes((0x90 | channel, 60, 90))) for channel in LEVELS]
    mix, rate = sf.read(songs.play_even(events, "", tmp_path, random.Random(1), louder))
    spectrum = np.abs(np.fft.rfft(mix[:, 0]))
    loud = [20 * np.log10(spectrum[pitch * 2]) for _level, pitch in LEVELS.values()]
    assert rate == RATE and np.abs(mix).max() == pytest.approx(0.9, abs=0.01)
    assert max(loud) - min(loud) <= 2 * louder + 0.1
    assert louder == 0.0 or max(loud) - min(loud) > 0.5  # and no two songs are mixed alike
