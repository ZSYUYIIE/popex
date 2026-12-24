"""The applause around a live recording is not written as music (Cycle 175)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import transcription_pipeline as pipeline
from app.applause import MusicSpan, applause_note, applause_note_of, music_span, recording_music_span, within
from test_recording_tuning import SR, band


def crowd(seconds: float, seed: int = 1, hands: int = 160) -> np.ndarray:
    """Many people clapping: short bursts of noise, each pair of hands with its own sound."""
    rng = np.random.default_rng(seed)
    audio = np.zeros(int(SR * (seconds + 1)))
    fall = np.exp(-np.arange(int(0.02 * SR)) / (0.004 * SR))
    for start in rng.integers(0, int(SR * seconds), int(hands * seconds)):
        audio[start : start + len(fall)] += rng.uniform(0.2, 1) * rng.standard_normal(len(fall)) * fall
    audio = audio[: int(SR * seconds)]
    return 0.1 * audio / audio.std()


def song() -> np.ndarray:
    audio = np.tile(band(0.0), 3).astype(np.float64)
    return 0.15 * audio / audio.std()


def drums(seconds: float) -> np.ndarray:
    """Kick, snare and hi-hat, as before many a song."""
    rng = np.random.default_rng(5)
    audio = np.zeros(int(SR * (seconds + 1)))
    time = np.arange(int(0.2 * SR)) / SR
    kick = np.sin(2 * np.pi * 55 * time) * np.exp(-time / 0.06)
    snare = rng.standard_normal(len(time)) * np.exp(-time / 0.05)
    hat = np.diff(rng.standard_normal(len(time) + 1)) * np.exp(-time / 0.015)
    for index in range(int(seconds * 4)):
        at = int(index * SR / 4)
        for sound, level, played in ((kick, 1.0, index % 4 == 0), (snare, 0.5, index % 4 == 2), (hat, 0.15, True)):
            if played:
                audio[at : at + len(time)] += level * sound
    return 0.4 * audio[: int(SR * seconds)]


def test_the_music_is_found_between_its_applause() -> None:
    music = song()
    length = len(music) / SR
    start, end = music_span(np.concatenate([crowd(8), music, crowd(6, seed=2)]), SR)
    assert 7.0 <= start <= 8.0
    assert 8 + length <= end + 1.0 and end <= 8 + length + 1.0


def test_only_one_end_may_have_an_audience() -> None:
    music = song()
    length = len(music) / SR
    assert music_span(np.concatenate([music, crowd(6)]), SR)[0] == 0.0
    start, end = music_span(np.concatenate([crowd(6), music]), SR)
    assert start > 5.0 and end == pytest.approx(length + 6)


@pytest.mark.parametrize("kind", ["song", "drums first", "silence around", "a moment of applause", "only applause", "too short"])
def test_nothing_else_is_cut(kind: str) -> None:
    music, silence = song(), np.zeros(5 * SR)
    audio = {
        "song": music,
        "drums first": np.concatenate([drums(8), music]),
        "silence around": np.concatenate([silence, music, silence]),
        "a moment of applause": np.concatenate([crowd(1.5), music]),
        "only applause": crowd(20),
        "too short": crowd(2),
    }[kind]
    assert music_span(audio, SR) == (0.0, len(audio) / SR)


def test_a_file_that_cannot_be_read_keeps_its_notes(tmp_path: Path) -> None:
    assert recording_music_span(tmp_path / "gone.wav") is None
    sf.write(tmp_path / "song.wav", song(), SR)
    assert recording_music_span(tmp_path / "song.wav") is None


def test_notes_and_hits_in_the_applause_are_left_out_and_the_review_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    output = lambda key, moments: pipeline._DetectorOutput("full_mix", "v", tuple({key: moment} for moment in moments), (), "full_mix")
    notes, hits = [output("startSeconds", [2.0, 12.8, 40.0, 95.0])], [output("timeSeconds", [1.0, 13.0, 99.0])]
    monkeypatch.setattr(pipeline, "recording_music_span", lambda path: MusicSpan(12.6, 90.0, 110.2))
    warnings: list[str] = []
    kept_notes, kept_hits = pipeline._between_applause(notes, hits, Path("analysis.wav"), warnings)
    assert [event["startSeconds"] for event in kept_notes[0].events] == [12.8, 40.0]
    assert [event["timeSeconds"] for event in kept_hits[0].events] == [13.0]
    assert warnings == ["The first 13 seconds and the last 20 seconds hold applause or background noise and no music, so nothing was written there."]
    # Without an audience, or with nothing heard in it, there is nothing to say.
    warnings.clear()
    assert pipeline._between_applause(kept_notes, kept_hits, Path("analysis.wav"), warnings) == (kept_notes, kept_hits)
    monkeypatch.setattr(pipeline, "recording_music_span", lambda path: None)
    assert pipeline._between_applause(notes, hits, Path("analysis.wav"), warnings) == (notes, hits)
    assert warnings == []


def test_the_note_names_only_the_end_that_was_cut() -> None:
    assert applause_note(MusicSpan(0.0, 90.0, 96.0)) == "The last 6 seconds hold applause or background noise and no music, so nothing was written there."
    assert applause_note(MusicSpan(4.2, 90.0, 90.0)) == "The first 4 seconds hold applause or background noise and no music, so nothing was written there."
    note = applause_note(MusicSpan(4.2, 90.0, 96.0))
    assert applause_note_of(["Something else.", 3, note]) == note and applause_note_of(["Something else."]) is None
    assert within(MusicSpan(1.0, 2.0, 3.0), [0.9, 1.0, 2.0, 2.1]) == [False, True, True, False]
