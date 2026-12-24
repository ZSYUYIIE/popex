"""The melody of a voice stem is its likeliest line, without what the band leaves in it (Cycle 197)."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app import note_model
from app.faint_notes import SOFT_WARNING
from app.note_model import sung_line, transcribe_notes
from made_up_singer import with_singer
from test_faint_notes import tone

RATE = 22_050
TUNE = (67, 69, 71, 72, 71, 69, 67, 64)


def chances(notes: list, *likely: float) -> dict:
    return {(note[0], note[2]): chance for note, chance in zip(notes, likely)}


def test_the_line_is_the_likeliest_not_the_loudest() -> None:
    notes = [(0.0, 1.0, 67, 0.4), (0.0, 1.0, 55, 0.9), (1.0, 2.0, 69, 0.5)]
    assert [note[2] for note in sung_line(notes, chances(notes, 0.9, 0.2, 0.8))] == [67, 69]


def test_where_nobody_sings_nothing_is_written() -> None:
    notes = [(0.0, 1.0, 67, 0.5), (2.0, 3.0, 52, 0.7), (4.0, 5.0, 69, 0.5)]
    assert [note[2] for note in sung_line(notes, chances(notes, 0.9, 0.1, 0.9))] == [67, 69]


def test_a_note_ends_where_the_next_begins_and_a_waver_does_not_break_it() -> None:
    notes = [(0.0, 1.1, 67, 0.5), (1.0, 1.4, 69, 0.5), (1.42, 2.0, 69, 0.5), (2.02, 2.6, 69, 0.5)]
    line = sung_line(notes, chances(notes, 0.9, 0.9, 0.1, 0.9))
    assert [(note[0], note[1], note[2]) for note in line] == [(0.0, 1.0, 67), (1.0, 2.0, 69), (2.02, 2.6, 69)]


@pytest.fixture(scope="module")
def stem(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[tuple[float, int]]]:
    """A voice for eight bars, then nobody for four, with faint chords all through."""
    seconds = 26.0
    audio, tune = np.zeros(int(seconds * RATE), np.float32), []
    for beat in range(48):
        for midi in ((48, 55, 64), (45, 57, 60))[beat // 4 % 2]:
            sound = tone(midi, 0.48, 0.008)
            at = int((0.5 + beat * 0.5) * RATE)
            audio[at : at + len(sound)] += sound
    for note in range(32):
        tune.append((0.5 + note * 0.5, 0.5 + note * 0.5 + 0.45, TUNE[note % 8], 90))
    audio = with_singer(audio, tune, np.random.default_rng(197), seconds)
    path = tmp_path_factory.mktemp("voice") / "vocals.wav"
    sf.write(path, audio, RATE)
    return path, [(start, midi) for start, _end, midi, _loud in tune]


def test_a_sung_tune_is_found_and_the_band_is_not(stem) -> None:
    path, tune = stem
    result = transcribe_notes(path, source_kind="vocals")
    events = result["events"]
    right = [any(abs(event["startSeconds"] - start) < 0.1 and event["midiNote"] == midi for start, midi in tune) for event in events]
    assert np.mean(right) > 0.85 and sum(right) > 0.6 * len(tune)
    assert not [event for event in events if event["startSeconds"] > 17.0]  # only the band plays there
    assert all(later["startSeconds"] >= earlier["endSeconds"] - 1e-6 for earlier, later in zip(events, events[1:]))
    model = result["diagnostics"]["model"]
    assert model["faintNotes"] == sum(SOFT_WARNING in event["warnings"] for event in events)


def test_a_handful_of_notes_keeps_the_old_rule(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Too few to judge: nothing is known of any, and the strongest of two that sound together stays.
    monkeypatch.setattr(note_model, "model_activations", lambda _audio: {"note": np.zeros((400, 88)), "onset": np.zeros((400, 88))})
    monkeypatch.setattr(note_model, "_decoded", lambda *_args: [(0.0, 1.0, 67, 0.4), (0.0, 1.0, 72, 0.8), (1.5, 2.0, 69, 0.5)])
    sf.write(tmp_path / "vocals.wav", np.full(3 * RATE, 0.1, np.float32), RATE)
    events = transcribe_notes(tmp_path / "vocals.wav", source_kind="vocals")["events"]
    assert [event["midiNote"] for event in events] == [72, 69]
