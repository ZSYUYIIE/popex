"""A full mix is heard a second time without its drums."""

import numpy as np
import pytest

from app import note_model, second_view

SR = note_model.SAMPLE_RATE


def tone(seconds: float, midi: int = 72) -> np.ndarray:
    time = np.arange(round(seconds * SR)) / SR
    return (0.3 * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * time)).astype(np.float32)


def drums(seconds: float) -> np.ndarray:
    """A burst of noise of 40 ms every half second."""
    audio = np.zeros(round(seconds * SR), dtype=np.float32)
    noise = np.random.default_rng(3)
    for start in range(0, len(audio) - SR // 20, SR // 2):
        length = SR // 25
        audio[start : start + length] = 0.5 * noise.standard_normal(length) * np.linspace(1, 0, length)
    return audio


def test_hits_go_and_notes_stay() -> None:
    held, hits = tone(6), drums(6)
    left = second_view.without_drums(held + hits)
    assert left.dtype == np.float32 and len(left) == len(held)
    wrong = lambda audio: float(np.sqrt(np.mean((audio - held)[SR // 2 : -SR // 2] ** 2)))  # noqa: E731
    assert wrong(left) < 0.5 * wrong(held + hits)
    assert float(np.sqrt(np.mean(second_view.without_drums(hits) ** 2))) < 0.5 * float(np.sqrt(np.mean(hits**2)))


def test_the_seams_of_a_long_recording_are_not_heard(monkeypatch: pytest.MonkeyPatch) -> None:
    audio = tone(12) + drums(12)
    whole = second_view.without_drums(audio)
    monkeypatch.setattr(second_view, "_PIECE_FRAMES", 100)
    assert np.abs(second_view.without_drums(audio) - whole).max() < 1e-4


@pytest.mark.parametrize("length", [0, 1, 2_047, 2_048, 2_600, 20_000])
def test_any_length_comes_back_as_long(length: int) -> None:
    audio = np.random.default_rng(0).standard_normal(length).astype(np.float32)
    left = second_view.without_drums(audio)
    assert len(left) == length and np.isfinite(left).all()


def test_silence_stays_silent() -> None:
    assert not second_view.without_drums(np.zeros(SR, dtype=np.float32)).any()


def test_a_start_heard_in_one_view_only_counts_more_than_its_mean() -> None:
    views = iter([
        {"note": np.full((2, 88), 0.8), "onset": np.full((2, 88), 0.2), "contour": np.zeros((2, 264))},
        {"note": np.full((2, 88), 0.4), "onset": np.full((2, 88), 0.8), "contour": np.ones((2, 264))},
    ])
    both = second_view.heard_twice(np.zeros(SR, dtype=np.float32), lambda _audio: next(views))
    assert both["note"] == pytest.approx(0.6) and both["contour"] == pytest.approx(0.5)
    assert both["onset"] == pytest.approx(0.65)  # halfway between the mean and the surer view


def test_a_mix_is_heard_twice_and_a_stem_or_one_voice_once(monkeypatch: pytest.MonkeyPatch) -> None:
    heard = []
    empty = {"note": np.zeros((400, 88)), "onset": np.zeros((400, 88)), "contour": np.zeros((400, 264))}
    monkeypatch.setattr(note_model, "model_activations", lambda audio: heard.append(len(audio)) or empty)
    note_model.hear_chords(tone(4), "mix")
    assert len(heard) == 2
    note_model.hear_chords(tone(4), "stem")
    assert len(heard) == 3
    note_model.hear_chords(tone(4), "alone")
    assert len(heard) == 4
