"""The accompaniment stem gets the second look and the soft notes of a full mix (Cycle 196)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import note_model
from app.faint_notes import SOFT_WARNING
from app.note_model import ECHO_WARNING, transcribe_notes
from test_faint_notes import CHORDS, tone

RATE = 22_050


@pytest.fixture(scope="module")
def stem(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Sixteen chords, each with its third note played softly."""
    audio = np.zeros(int(18 * RATE), np.float32)
    for beat in range(16):
        for place, midi in enumerate(CHORDS[beat // 4]):
            sound = tone(midi, 0.95, 0.018 if place == 2 else 0.12)
            at = int((0.5 + beat) * RATE)
            audio[at : at + len(sound)] += sound
    path = tmp_path_factory.mktemp("stem") / "other.wav"
    sf.write(path, audio, RATE)
    return path


def test_soft_notes_join_the_stem_with_their_mark(stem: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = transcribe_notes(stem, source_kind="other")
    soft = [event for event in result["events"] if SOFT_WARNING in event["warnings"]]
    assert result["diagnostics"]["model"]["faintNotes"] == len(soft)
    assert not any(ECHO_WARNING in event["warnings"] for event in soft)
    # Asked to be nearly certain, fewer are taken; asked for nothing, every one is.
    counts = []
    for limit in (0.99, 0.0):
        monkeypatch.setattr(note_model, "SOFT_CHANCE", limit)
        counts.append(transcribe_notes(stem, source_kind="other")["diagnostics"]["model"]["faintNotes"])
    assert counts[0] <= len(soft) <= counts[1] and counts[1] > 0


def test_only_the_accompaniment_is_heard_twice(stem: Path) -> None:
    for kind in ("vocals", "bass"):
        result = transcribe_notes(stem, source_kind=kind)
        assert result["diagnostics"]["model"]["faintNotes"] == 0
        assert not any(SOFT_WARNING in event["warnings"] for event in result["events"])
