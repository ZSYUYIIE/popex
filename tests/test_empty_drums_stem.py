"""The drums stem of a song without drums does not become a drum part (Cycle 86)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import transcription_pipeline as pipeline
from app.audio_levels import usual_level
from app.percussion_transcription import events_in_drum_part
from test_drum_voices import SR, _drum_part


def _event(seconds: float, *kinds: str) -> dict:
    return {"timeSeconds": seconds, "hits": [{"kind": kind, "confidence": 0.8} for kind in kinds]}


def _groove(start: float = 0.0, bars: int = 6) -> list[dict]:
    events = []
    for beat in range(bars * 4):
        events.append(_event(start + beat * 0.5, "snare" if beat % 2 else "kick", "closed_hihat"))
        events.append(_event(start + beat * 0.5 + 0.25, "closed_hihat"))
    return events


def _output(events: list[dict]) -> pipeline._DetectorOutput:
    return pipeline._DetectorOutput("drums", "drum-voices-v3", tuple(events), (), "stem")


def _write(path: Path, audio: np.ndarray) -> Path:
    sf.write(path, audio.astype(np.float32), SR, subtype="FLOAT")
    return path


@pytest.fixture()
def recording(tmp_path: Path) -> Path:
    t = np.arange(SR * 13) / SR
    return _write(tmp_path / "mix.wav", 0.4 * np.sin(2 * np.pi * 220 * t))


def _stem(tmp_path: Path, recording: Path, below_db: float) -> Path:
    audio, rate = sf.read(recording)
    assert rate == SR
    return _write(tmp_path / "drums.wav", audio * 10 ** (-below_db / 20))


def test_the_usual_level_ignores_silence(tmp_path: Path) -> None:
    tone = 0.5 * np.sin(2 * np.pi * 220 * np.arange(SR * 4) / SR)
    whole = usual_level(_write(tmp_path / "a.wav", tone))
    assert whole == pytest.approx(20 * np.log10(0.5 / np.sqrt(2)), abs=0.1)
    # A line that rests for three quarters of the song is as loud as when it plays.
    assert usual_level(_write(tmp_path / "b.wav", np.concatenate([tone, np.zeros(SR * 12)]))) == pytest.approx(whole, abs=0.3)
    assert usual_level(_write(tmp_path / "c.wav", np.zeros(SR))) <= -139


def test_only_a_part_that_keeps_coming_back_counts() -> None:
    plucks = [_event(seconds, "snare") for seconds in (1.0, 3.5, 6.0, 8.5, 11.0, 13.0)]
    assert not any(events_in_drum_part(plucks))
    assert all(events_in_drum_part(_groove()))
    # A lone noise long before the drums come in is no part of them.
    assert events_in_drum_part([_event(1.0, "snare"), *_groove(start=40.0)])[:2] == [False, True]
    assert events_in_drum_part([]) == []


def test_leaks_in_a_faint_drums_stem_are_not_drums(tmp_path: Path, recording: Path) -> None:
    plucks = [_event(seconds, "tom") for seconds in range(1, 13)]
    warnings: list[str] = []
    kept = pipeline._played_drums(_output(plucks), _stem(tmp_path, recording, 21), recording, warnings)
    assert kept.events == () and "12 noise(s)" in warnings[0]


def test_a_quiet_drummer_and_a_loud_stem_keep_every_hit(tmp_path: Path, recording: Path) -> None:
    warnings: list[str] = []
    quiet = pipeline._played_drums(_output(_groove()), _stem(tmp_path, recording, 21), recording, warnings)
    assert len(quiet.events) == len(_groove())
    # A stem at a drum kit's level is trusted, even for a few single hits.
    single = [_event(4.0, "cymbal"), _event(9.0, "kick")]
    loud = pipeline._played_drums(_output(single), _stem(tmp_path, recording, 10), recording, warnings)
    assert len(loud.events) == 2 and warnings == []


def test_an_unreadable_stem_changes_nothing(tmp_path: Path, recording: Path) -> None:
    events = [_event(1.0, "kick")]
    broken = tmp_path / "broken.wav"
    broken.write_bytes(b"not audio")
    assert len(pipeline._played_drums(_output(events), broken, recording, []).events) == 1


def test_real_drums_stay_when_they_are_faint(tmp_path: Path) -> None:
    from app.percussion_transcription import transcribe_percussion_audio

    drums, truth = _drum_part()
    stem = _write(tmp_path / "drums.wav", drums * 0.02)
    tone = 0.4 * np.sin(2 * np.pi * 220 * np.arange(len(drums)) / SR)
    recording = _write(tmp_path / "mix.wav", tone + drums * 0.02)
    events = transcribe_percussion_audio(stem, source_kind="drums")["events"]
    kept = pipeline._played_drums(_output(events), stem, recording, [])
    assert len(kept.events) >= 0.9 * len(truth["hat"])
