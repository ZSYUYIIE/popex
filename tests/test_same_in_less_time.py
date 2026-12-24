"""Work done faster gives the same result (Cycle 171)."""

from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np
import pytest
import soundfile as sf

from app import analysis, chosen_tempo
from app.audio_chords import ANALYSIS_SAMPLE_RATE, _harmonic_and_percussive
from test_recording_tuning import band


def beaten(seconds: float = 12.0, rate: int = ANALYSIS_SAMPLE_RATE) -> np.ndarray:
    """Chords with a short noise on every beat of 100 per minute."""
    song = band(0.0)[: int(seconds * rate)]
    noise = np.random.default_rng(2).standard_normal(1_500).astype(np.float32) * np.linspace(0.3, 0, 1_500, dtype=np.float32)
    for beat in range(int(seconds / 0.6) - 1):
        first = int((0.1 + beat * 0.6) * rate)
        song[first : first + 1_500] += noise
    return song


@pytest.mark.parametrize("cores", [1, 4, 64])
def test_harmony_is_told_from_noise_as_before(monkeypatch, cores: int) -> None:
    monkeypatch.setattr("os.cpu_count", lambda: cores)
    song = beaten()
    for before, now in zip(librosa.effects.hpss(song, margin=3.0), _harmonic_and_percussive(song)):
        assert np.array_equal(before, now) and before.dtype == now.dtype


def test_a_recording_of_a_moment_is_told_apart_too() -> None:
    song = beaten()[:3_000]
    for before, now in zip(librosa.effects.hpss(song, margin=3.0), _harmonic_and_percussive(song)):
        assert np.array_equal(before, now)


def test_tempos_are_tried_on_one_reading_of_the_recording(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "analysis.wav"
    sf.write(path, np.stack([beaten()] * 2, axis=1), ANALYSIS_SAMPLE_RATE, subtype="FLOAT")
    state = path.stat()
    read = []
    original = chosen_tempo._read_wav
    monkeypatch.setattr(chosen_tempo, "_read_wav", lambda file: read.append(file) or original(file))
    chosen_tempo._timing_at.cache_clear()
    chosen_tempo._envelope_of.cache_clear()
    found = {bpm: chosen_tempo._timing_at(str(path), state.st_mtime_ns, state.st_size, bpm) for bpm in (50.0, 100.0, 150.0)}
    assert len(read) == 1
    # The same as following the beat from the audio each time.
    audio, rate = original(path)
    mono = np.mean(audio, axis=1, dtype=np.float64)
    first = analysis._track_beat(analysis._onset_envelope(mono, rate), rate, bpm=100.0)
    beats = first["beatsSeconds"]
    again = analysis._track_beat(analysis._onset_envelope(mono, rate), rate, bpm=60.0 * (len(beats) - 1) / (beats[-1] - beats[0]))
    assert found[100.0] == again and found[100.0]["tempoBpm"] == pytest.approx(100, abs=3)
    # Nobody can change what the next tempo is tried on.
    with pytest.raises(ValueError):
        chosen_tempo._envelope_of(str(path), state.st_mtime_ns, state.st_size)[0][0] = 1.0
