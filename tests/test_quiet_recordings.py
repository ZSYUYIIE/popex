"""A recording made too quietly is heard like any other (Cycle 168)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import note_model
from app.note_model import transcribe_mix_lines
from test_recording_tuning import SR, band


def lines(tmp_path: Path, audio: np.ndarray, name: str) -> list[list[tuple[float, float, int]]]:
    sf.write(tmp_path / f"{name}.wav", audio, SR, subtype="FLOAT")
    return [
        [(event["startSeconds"], event["endSeconds"], event["midiNote"]) for event in line["events"]]
        for line in transcribe_mix_lines(tmp_path / f"{name}.wav")
    ]


def test_forty_decibels_less_change_no_note(tmp_path: Path) -> None:
    song = band(0.0)
    song = 0.5 * song / np.abs(song).max()
    usual, quiet = lines(tmp_path, song, "usual"), lines(tmp_path, song / 100, "quiet")
    assert sum(map(len, usual)) > 20 and quiet == usual


@pytest.mark.parametrize("peak", [0.1, 0.4, 1.0])
def test_a_usual_level_is_left_alone(peak: float) -> None:
    song = np.array([0.0, peak, -peak / 2], np.float32)
    assert note_model._loud_enough(song) is song


def test_silence_stays_silent(tmp_path: Path) -> None:
    noise = 1e-6 * np.random.default_rng(1).standard_normal(5 * SR).astype(np.float32)
    assert lines(tmp_path, noise, "silence") == [[], [], []]
    assert note_model._loud_enough(np.zeros(4, np.float32)).max() == 0.0
    # Nothing is raised more than a hundredfold.
    assert np.abs(note_model._loud_enough(np.array([1e-5], np.float32))).max() == pytest.approx(1e-3)
